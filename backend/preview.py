"""
preview.py — Preview / thumbnail generation engine.
Uses Pillow for images, OpenCV for video first-frame.
Temp files stored in backend/temp/.
"""

import asyncio
import base64
import os
import time
from pathlib import Path
from typing import Optional

from adb_manager import ADBManager
from logger import get_logger

logger = get_logger()

TEMP_DIR = Path(__file__).parent / "temp"
DEFAULT_THUMB_SIZE = (200, 200)
TEMP_MAX_AGE_SECONDS = 3600  # 1 hour


class PreviewEngine:
    """
    Generates thumbnails and base64 previews for images and videos.
    Pulls remote files to a local temp directory when needed.
    """

    def __init__(self) -> None:
        self._adb: Optional[ADBManager] = None
        TEMP_DIR.mkdir(parents=True, exist_ok=True)

    async def _get_adb(self) -> ADBManager:
        if self._adb is None:
            self._adb = await ADBManager.get_instance()
        return self._adb

    # ──────────────────────────────────────────
    # Thumbnail generation (local file)
    # ──────────────────────────────────────────

    def generate_thumbnail(
        self,
        local_file_path: str,
        output_path: str,
        size: tuple[int, int] = DEFAULT_THUMB_SIZE,
    ) -> Optional[str]:
        """
        Generate a thumbnail from a local file.
        Uses Pillow for images, OpenCV for videos.
        Returns the output_path on success, None on failure.
        """
        ext = Path(local_file_path).suffix.lower().lstrip(".")

        if ext in {"jpg", "jpeg", "png", "gif", "bmp", "webp", "heic", "tiff"}:
            return self._thumbnail_image(local_file_path, output_path, size)
        elif ext in {"mp4", "mkv", "avi", "mov", "3gp", "webm", "m4v"}:
            return self._thumbnail_video(local_file_path, output_path, size)
        else:
            logger.debug(
                f"No thumbnail support for extension '{ext}'", module="PreviewEngine"
            )
            return None

    def _thumbnail_image(
        self, src: str, dst: str, size: tuple[int, int]
    ) -> Optional[str]:
        """Generate image thumbnail with Pillow."""
        try:
            from PIL import Image

            with Image.open(src) as img:
                img.thumbnail(size, Image.LANCZOS)
                # Convert palette/transparency images to RGB for JPEG output
                if img.mode in ("RGBA", "P", "LA"):
                    bg = Image.new("RGB", img.size, (255, 255, 255))
                    if img.mode == "P":
                        img = img.convert("RGBA")
                    bg.paste(img, mask=img.split()[-1] if img.mode in ("RGBA", "LA") else None)
                    img = bg
                elif img.mode != "RGB":
                    img = img.convert("RGB")
                img.save(dst, "JPEG", quality=80)
            return dst
        except Exception as exc:
            logger.warning(
                f"Image thumbnail failed for {src}: {exc}", module="PreviewEngine"
            )
            return None

    def _thumbnail_video(
        self, src: str, dst: str, size: tuple[int, int]
    ) -> Optional[str]:
        """Extract first readable frame from video using OpenCV."""
        try:
            import cv2
            from PIL import Image

            cap = cv2.VideoCapture(src)
            if not cap.isOpened():
                return None

            # Seek to ~10% into the video for a more representative frame
            total_frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
            if total_frames > 10:
                cap.set(cv2.CAP_PROP_POS_FRAMES, int(total_frames * 0.1))

            success, frame = cap.read()
            cap.release()

            if not success or frame is None:
                return None

            # Convert BGR -> RGB
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(rgb)
            img.thumbnail(size, Image.LANCZOS)
            img.save(dst, "JPEG", quality=80)
            return dst
        except Exception as exc:
            logger.warning(
                f"Video thumbnail failed for {src}: {exc}", module="PreviewEngine"
            )
            return None

    # ──────────────────────────────────────────
    # Preview generation (remote file → base64)
    # ──────────────────────────────────────────

    async def generate_preview(
        self,
        serial: str,
        remote_path: str,
        file_type: str,
    ) -> Optional[str]:
        """
        Pull a remote file to temp, generate a thumbnail, return base64-encoded JPEG.
        Returns None if preview cannot be generated.
        """
        adb = await self._get_adb()
        ext = Path(remote_path).suffix.lower().lstrip(".")
        safe_name = remote_path.replace("/", "_").replace("\\", "_")
        local_path = str(TEMP_DIR / f"prev_{safe_name}")
        thumb_path = str(TEMP_DIR / f"thumb_{safe_name}.jpg")

        try:
            ok = await adb.pull_file(serial, remote_path, local_path)
            if not ok or not Path(local_path).exists():
                logger.warning(
                    f"Could not pull {remote_path} for preview", module="PreviewEngine"
                )
                return None

            # Run blocking thumbnail generation in executor
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None, self.generate_thumbnail, local_path, thumb_path
            )

            if result and Path(thumb_path).exists():
                with open(thumb_path, "rb") as f:
                    data = f.read()
                b64 = base64.b64encode(data).decode("utf-8")
                return f"data:image/jpeg;base64,{b64}"
        except Exception as exc:
            logger.error(
                f"generate_preview failed for {remote_path}: {exc}",
                module="PreviewEngine",
            )
        finally:
            # Clean up pulled file immediately; thumb cleaned by cleanup_temp()
            if Path(local_path).exists():
                try:
                    os.remove(local_path)
                except OSError:
                    pass

        return None

    # ──────────────────────────────────────────
    # Temp cleanup
    # ──────────────────────────────────────────

    def cleanup_temp(self) -> int:
        """
        Remove temp files older than TEMP_MAX_AGE_SECONDS.
        Returns number of files deleted.
        """
        count = 0
        cutoff = time.time() - TEMP_MAX_AGE_SECONDS
        try:
            for entry in TEMP_DIR.iterdir():
                if entry.is_file() and entry.stat().st_mtime < cutoff:
                    entry.unlink(missing_ok=True)
                    count += 1
        except Exception as exc:
            logger.warning(f"cleanup_temp error: {exc}", module="PreviewEngine")
        if count:
            logger.info(f"Cleaned up {count} temp file(s)", module="PreviewEngine")
        return count
