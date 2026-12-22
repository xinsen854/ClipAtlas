import asyncio
import json
import shutil
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request

from clipatlas.concurrency import drain_on_cancel
from clipatlas.domain.models import AnnotationOrigin, SemanticAnnotation
from clipatlas.library.models import LibraryItemStatus

router = APIRouter(prefix='/api/v1/examples', tags=['examples'])
DESCRIPTIONS = {
    'blue.mp4': '蓝色背景，中央有一个白色方块。',
    'green.mp4': '绿色背景，左侧有一个黄色长方形。',
    'red.mp4': '红色背景，右侧有一个白色方块。',
}


@router.post('/import')
async def import_examples(request: Request):
    state = request.app.state
    worker = state.library_worker
    if worker.operation_lock.locked():
        raise HTTPException(409, '请等待当前素材处理完成后再导入示例')

    async def seed():
        root = (state.library_maintenance.db_path.parent / 'examples-v1').resolve()
        # Existing timelines may point directly into the old sample folder.
        for registered in state.library_store.list_roots(enabled_only=True):
            path = Path(registered.path)
            if path.name != 'examples-v1' or registered.project_id is None:
                continue
            try:
                data = json.loads((path / 'project.json').read_text(encoding='utf-8'))
                if UUID(str(data['project_id'])) == registered.project_id:
                    root = path
                    break
            except (OSError, ValueError, TypeError, KeyError):
                continue
        root.mkdir(parents=True, exist_ok=True)
        marker = root / 'project.json'
        project = None
        if marker.exists():
            try:
                project = state.project_store.get(UUID(json.loads(marker.read_text())['project_id']))
            except (ValueError, KeyError):
                pass
        if project is None:
            project = state.project_store.create('示例素材 · 本地试用', '内置原创图形与预置人工标注，不是 AI 解析结果。')
            marker.write_text(json.dumps({'project_id': str(project.id)}), encoding='utf-8')
        media = Path(__file__).resolve().parents[2] / 'examples' / 'media'
        for name in DESCRIPTIONS:
            if not (root / name).exists():
                await asyncio.to_thread(shutil.copy2, media / name, root / name)
        library_root = state.library_store.add_root(root, project_id=project.id)
        state.library_scanner.scan_root(library_root)
        for item in state.library_store.list_items(root_id=library_root.id):
            if Path(item.source_path).name not in DESCRIPTIONS:
                continue
            if item.status == LibraryItemStatus.COMPLETED:
                continue
            claimed = state.library_store.claim_item(item.id)
            if claimed is None:
                state.library_store.retry(item.id)
                claimed = state.library_store.claim_item(item.id)
            if claimed is None:
                raise HTTPException(409, '示例素材当前不可处理，请重试')
            try:
                prepared = await worker._load_or_prepare(
                    claimed, lambda status: state.library_store.set_status(item.id, status),
                )
                for segment in prepared.segments:
                    state.library_catalog.save_annotation(SemanticAnnotation(
                        segment_id=segment.id, origin=AnnotationOrigin.HUMAN,
                        description=DESCRIPTIONS[Path(item.source_path).name],
                        raw_payload={'example': True, 'note': '预置人工标注；未调用 AI'},
                    ))
                state.library_catalog.rebuild_semantic_spans(prepared.video.id)
                state.library_catalog.rebuild_timeline_protocol(prepared.video.id)
                state.library_store.complete(item.id, prepared.video.id)
            except Exception:
                state.library_store.fail(item.id, '示例导入失败，请检查 FFmpeg 后重试')
                raise
        return {'project_id': str(project.id), 'video_count': 3,
                'message': '已导入三条本地图形素材与预置人工标注；可用蓝色、白色方块、绿色搜索。'}

    async with worker.operation_lock:
        return await drain_on_cancel(seed())
