"""
classifier.py — File classification by extension and magic bytes.
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class FileClassification:
    """Result of classifying a file."""

    file_type: str
    category: str
    valid_header: bool
    confidence: float  # 0.0 – 1.0


# ──────────────────────────────────────────────────────────────────────────────
# Extension → category mapping
# ──────────────────────────────────────────────────────────────────────────────

EXTENSION_CATEGORY: dict[str, str] = {
    # Images
    "jpg": "Images", "jpeg": "Images", "png": "Images", "gif": "Images",
    "bmp": "Images", "webp": "Images", "heic": "Images", "heif": "Images",
    "tiff": "Images", "tif": "Images", "ico": "Images", "raw": "Images",
    "cr2": "Images", "nef": "Images", "arw": "Images",
    # Videos
    "mp4": "Videos", "mkv": "Videos", "avi": "Videos", "mov": "Videos",
    "wmv": "Videos", "flv": "Videos", "webm": "Videos", "3gp": "Videos",
    "m4v": "Videos", "ts": "Videos", "mts": "Videos",
    # Audio
    "mp3": "Audio", "aac": "Audio", "flac": "Audio", "wav": "Audio",
    "ogg": "Audio", "m4a": "Audio", "wma": "Audio", "opus": "Audio",
    "aiff": "Audio", "mid": "Audio", "midi": "Audio",
    # Documents
    "pdf": "Documents", "doc": "Documents", "docx": "Documents",
    "xls": "Documents", "xlsx": "Documents", "ppt": "Documents",
    "pptx": "Documents", "txt": "Documents", "odt": "Documents",
    "ods": "Documents", "odp": "Documents", "rtf": "Documents",
    "csv": "Documents", "epub": "Documents", "pages": "Documents",
    "numbers": "Documents", "keynote": "Documents",
    # Archives
    "zip": "Archives", "rar": "Archives", "7z": "Archives",
    "tar": "Archives", "gz": "Archives", "bz2": "Archives",
    "xz": "Archives", "cab": "Archives",
    # APKs
    "apk": "APK", "aab": "APK", "xapk": "APK",
}

EXTENSION_FILE_TYPE: dict[str, str] = {
    "jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "gif": "GIF", "bmp": "BMP",
    "webp": "WebP", "heic": "HEIC", "heif": "HEIF",
    "mp4": "MP4", "mkv": "MKV", "avi": "AVI", "mov": "MOV", "3gp": "3GP",
    "mp3": "MP3", "aac": "AAC", "flac": "FLAC", "wav": "WAV", "ogg": "OGG",
    "pdf": "PDF", "doc": "DOC", "docx": "DOCX", "xls": "XLS", "xlsx": "XLSX",
    "ppt": "PPT", "pptx": "PPTX", "txt": "TXT",
    "zip": "ZIP", "rar": "RAR", "7z": "7Z",
    "apk": "APK", "aab": "AAB",
}


# ──────────────────────────────────────────────────────────────────────────────
# Magic byte signatures
# ──────────────────────────────────────────────────────────────────────────────

# Each entry: (offset_bytes, hex_prefix, file_type, category)
FILE_SIGNATURES: list[tuple[int, bytes, str, str]] = [
    (0, bytes.fromhex("FFD8FF"),         "JPEG",    "Images"),
    (0, bytes.fromhex("89504E47"),       "PNG",     "Images"),
    (0, bytes.fromhex("47494638"),       "GIF",     "Images"),
    (0, bytes.fromhex("424D"),           "BMP",     "Images"),
    (0, bytes.fromhex("52494646"),       "RIFF",    "Images"),   # WebP container
    (0, bytes.fromhex("25504446"),       "PDF",     "Documents"),
    (0, bytes.fromhex("504B0304"),       "ZIP",     "Archives"),  # ZIP / APK / DOCX
    (0, bytes.fromhex("526172211A0700"), "RAR4",    "Archives"),
    (0, bytes.fromhex("526172211A070100"), "RAR5",  "Archives"),
    (0, bytes.fromhex("377ABCAF271C"),   "7Z",      "Archives"),
    (0, bytes.fromhex("1F8B"),           "GZIP",    "Archives"),
    (0, bytes.fromhex("494433"),         "MP3",     "Audio"),    # ID3 tag
    (0, bytes.fromhex("FFFB"),           "MP3",     "Audio"),    # MPEG frame sync
    (0, bytes.fromhex("664C6143"),       "FLAC",    "Audio"),
    (0, bytes.fromhex("52494646"),       "WAV",     "Audio"),    # RIFF
    (0, bytes.fromhex("4F676753"),       "OGG",     "Audio"),
    # MP4 / MOV / 3GP — 'ftyp' box at offset 4
    (4, b"ftyp",                         "MP4",     "Videos"),
    (0, bytes.fromhex("1A45DFA3"),       "MKV",     "Videos"),
    (0, bytes.fromhex("52494646"),       "AVI",     "Videos"),   # RIFF AVI
    (0, b"\x00\x00\x01\xB3",            "MPEG",    "Videos"),
    (0, b"\x00\x00\x01\xBA",            "MPEG-PS", "Videos"),
]


class FileClassifier:
    """
    Classifies files by their extension and/or magic byte header.
    """

    # ──────────────────────────────────────────
    # Extension-based classification
    # ──────────────────────────────────────────

    def classify_by_extension(self, filename: str) -> str:
        """
        Return a category string based on the file extension.
        Possible values: Images, Videos, Documents, Audio, Archives, APK, Other.
        """
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        return EXTENSION_CATEGORY.get(ext, "Other")

    def get_file_type_by_extension(self, filename: str) -> str:
        """Return a file type label (e.g. 'JPEG') based on extension."""
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        return EXTENSION_FILE_TYPE.get(ext, "Unknown")

    # ──────────────────────────────────────────
    # Signature-based classification
    # ──────────────────────────────────────────

    def classify_by_signature(
        self, header_bytes: bytes
    ) -> tuple[str, str, bool]:
        """
        Match header_bytes against known magic byte signatures.
        Returns (file_type, category, valid_header).
        valid_header is True only if a signature matched.
        """
        for offset, sig, file_type, category in FILE_SIGNATURES:
            if len(header_bytes) >= offset + len(sig):
                chunk = header_bytes[offset: offset + len(sig)]
                if chunk == sig:
                    # Extra check: distinguish APK (ZIP with AndroidManifest)
                    # At scan time we won't have the full ZIP, so we rely on extension.
                    return file_type, category, True
        return "Unknown", "Other", False

    # ──────────────────────────────────────────
    # Combined classification
    # ──────────────────────────────────────────

    def classify_file(
        self,
        path: str,
        header_bytes: Optional[bytes] = None,
    ) -> FileClassification:
        """
        Classify a file using both extension and (optionally) magic bytes.
        When header_bytes is supplied, signature matching is performed and
        header validity is recorded.
        """
        filename = path.rsplit("/", 1)[-1]
        ext_category = self.classify_by_extension(filename)
        ext_file_type = self.get_file_type_by_extension(filename)

        if header_bytes is None:
            return FileClassification(
                file_type=ext_file_type,
                category=ext_category,
                valid_header=False,
                confidence=0.6,
            )

        sig_file_type, sig_category, valid_header = self.classify_by_signature(
            header_bytes
        )

        if valid_header:
            # Trust signature over extension, but boost confidence if they agree
            confidence = 0.95 if sig_category == ext_category else 0.75
            # APK is a special case — ZIP signature but really APK
            if sig_file_type == "ZIP" and ext_file_type == "APK":
                sig_file_type = "APK"
                sig_category = "APK"
            return FileClassification(
                file_type=sig_file_type,
                category=sig_category,
                valid_header=True,
                confidence=confidence,
            )

        # Signature unknown — fall back to extension
        return FileClassification(
            file_type=ext_file_type,
            category=ext_category,
            valid_header=False,
            confidence=0.5,
        )
