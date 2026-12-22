import asyncio
import re
from clipatlas.concurrency import drain_on_cancel
from clipatlas.managed_files import remove_tree
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

_SAFE_EXTENSION = re.compile(r"^\.[a-z0-9]{1,10}$")


@dataclass(frozen=True, slots=True)
class StoredVideo:
    video_id: UUID
    path: Path
    source_name: str


class UploadTooLarge(ValueError):
    pass


class LocalVideoStore:
    def __init__(self, root: Path, *, max_bytes: int = 4 * 1024**3) -> None:
        self._root = root
        self.max_bytes = max_bytes

    def discard(self, video_id: UUID) -> None:
        remove_tree(self._root, self._root / str(video_id))

    async def save(
        self,
        video_id: UUID,
        source_name: str,
        chunks: AsyncIterator[bytes],
    ) -> StoredVideo:
        suffix = Path(source_name).suffix.lower()
        extension = suffix if _SAFE_EXTENSION.fullmatch(suffix) else ".bin"
        directory = self._root / str(video_id)
        directory.mkdir(parents=True, exist_ok=False)
        target = directory / f"source{extension}"
        size = 0
        try:
            with target.open("xb") as output:
                async for chunk in chunks:
                    size += len(chunk)
                    if size > self.max_bytes:
                        raise UploadTooLarge("视频超过上传大小限制，请改用本地素材目录")
                    if chunk:
                        await drain_on_cancel(asyncio.to_thread(output.write, chunk))
        except BaseException:
            self.discard(video_id)
            raise
        return StoredVideo(video_id=video_id, path=target, source_name=source_name)
