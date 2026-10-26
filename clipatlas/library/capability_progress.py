"""Project the fourteen product layers from saved outputs, without new model calls."""
from typing import Literal

from pydantic import BaseModel

from clipatlas.library.index_progress import LibraryIndexProgressReader, VideoIndexProgress
from clipatlas.library.models import LibraryItem


class CapabilityProgress(BaseModel):
    number: int
    label: str
    status: Literal['pending', 'processing', 'completed', 'failed', 'disabled', 'empty']
    completed: int = 0
    total: int = 0
    detail: str = ''


def capability_progress(
    reader: LibraryIndexProgressReader, item: LibraryItem, video_id, indexes: VideoIndexProgress | None,
) -> list[CapabilityProgress]:
    labels = [
        '媒体结构与元数据', '镜头边界', '代表帧与时间采样', '画面整体描述',
        '人物、主体与物体', '动作与事件', '场景与环境', '情绪、氛围与视觉表现',
        '画面文字 OCR', '语音转录 ASR', '镜头级语义描述', '段落级语义片段',
        '多模态语义索引', '时间、连续性与可用性',
    ]
    active = item.status in {'PROBING', 'SCENE_DETECTION', 'FRAME_EXTRACTION'}
    terminal = item.status in {'COMPLETED', 'FAILED', 'MISSING'}
    layers = [CapabilityProgress(number=i + 1, label=label, status='pending')
              for i, label in enumerate(labels)]

    def set_count(index: int, completed: int, total: int, detail: str = '') -> None:
        layer = layers[index]
        layer.completed, layer.total, layer.detail = completed, total, detail
        layer.status = ('completed' if total > 0 and completed >= total else
                        'failed' if item.status == 'FAILED' else
                        'empty' if terminal else 'processing' if active else 'pending')

    if video_id is None:
        stage = {'PROBING': 0, 'SCENE_DETECTION': 1, 'FRAME_EXTRACTION': 2}.get(item.status)
        for i in range(3):
            if stage is not None and i < stage:
                set_count(i, 1, 1)
            elif stage == i:
                layers[i].status = 'processing'
            elif item.status in {'FAILED', 'MISSING'}:
                layers[i].status = 'failed'
        return layers

    with reader._connect() as db:
        def count(sql: str) -> int:
            return int(db.execute(sql, (str(video_id),)).fetchone()[0])

        segments = count('SELECT COUNT(*) FROM catalog_segments WHERE video_id=?')
        frames = count('SELECT COUNT(DISTINCT f.segment_id) FROM catalog_segment_frames f '
                       'JOIN catalog_segments s ON s.id=f.segment_id WHERE s.video_id=?')
        annotated = count('SELECT COUNT(DISTINCT a.segment_id) FROM catalog_annotations a '
                          'JOIN catalog_segments s ON s.id=a.segment_id WHERE s.video_id=?')
        embedded = count('SELECT COUNT(DISTINCT e.segment_id) FROM catalog_embeddings e '
                         'JOIN catalog_segments s ON s.id=e.segment_id '
                         'WHERE e.effective=1 AND s.video_id=?')
        spans = count('SELECT COUNT(*) FROM catalog_semantic_spans WHERE video_id=?')
        events = count('SELECT COUNT(*) FROM catalog_timeline_events WHERE video_id=?')
    set_count(0, 1, 1)
    set_count(1, segments, segments)
    set_count(2, frames, segments)
    for i in (3, 4, 5, 6, 7, 10):
        set_count(i, annotated, segments, '共用镜头分析进度；没有可见证据的字段会留空')
    for i, source in ((8, indexes.ocr if indexes else None), (9, indexes.asr if indexes else None)):
        if source is None or not source.enabled:
            layers[i].status = 'disabled'
        elif not source.applicable:
            layers[i].status = 'empty'
            layers[i].detail = '无音轨' if i == 9 else '不适用'
        else:
            set_count(i, source.completed, source.total)
            if source.failed:
                layers[i].status = 'failed'
    set_count(11, spans, max(1, spans), '按已有镜头组织段落')
    visual = indexes.visual if indexes else None
    set_count(12, embedded + (visual.completed if visual and visual.enabled else 0),
              segments + (visual.total if visual and visual.enabled else 0))
    if terminal and embedded == 0 and (visual is None or not visual.enabled):
        layers[12].status = 'disabled'
    set_count(13, events, max(1, events))
    return layers
