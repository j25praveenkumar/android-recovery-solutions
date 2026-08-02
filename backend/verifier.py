"""
verifier.py — File integrity verification engine.
Computes SHA-256, checks headers, validates sizes.
"""

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from classifier import FileClassifier
from logger import get_logger

logger = get_logger()


@dataclass
class VerificationResult:
    """Outcome of verifying a single file."""

    valid: bool
    sha256: str
    header_valid: bool
    size_valid: bool
    error: str = ""

    def to_dict(self) -> dict:
        return {
            "valid": self.valid,
            "sha256": self.sha256,
            "header_valid": self.header_valid,
            "size_valid": self.size_valid,
            "error": self.error,
        }


HEADER_READ_BYTES = 16  # bytes to read for magic check


class VerificationEngine:
    """
    Verifies recovered files for integrity.
    Checks SHA-256, file header, and size validity.
    """

    def __init__(self) -> None:
        self._classifier = FileClassifier()

    # ──────────────────────────────────────────
    # SHA-256
    # ──────────────────────────────────────────

    def compute_sha256(self, file_path: str) -> str:
        """
        Compute and return the SHA-256 hex digest of a local file.
        Returns empty string on failure.
        """
        try:
            h = hashlib.sha256()
            with open(file_path, "rb") as f:
                for chunk in iter(lambda: f.read(65536), b""):
                    h.update(chunk)
            return h.hexdigest()
        except OSError as exc:
            logger.error(
                f"compute_sha256({file_path}) failed: {exc}", module="VerificationEngine"
            )
            return ""

    # ──────────────────────────────────────────
    # File integrity
    # ──────────────────────────────────────────

    def verify_file_integrity(
        self,
        file_path: str,
        expected_sha256: Optional[str] = None,
    ) -> VerificationResult:
        """
        Verify a local file's integrity:
          - Checks file exists and size > 0
          - Reads magic bytes and checks header against extension
          - Computes SHA-256
          - Optionally compares against expected_sha256

        Returns a VerificationResult.
        """
        path = Path(file_path)
        header_valid = False
        size_valid = False
        sha256 = ""
        error = ""

        try:
            if not path.exists():
                return VerificationResult(
                    valid=False, sha256="", header_valid=False,
                    size_valid=False, error="File not found"
                )

            stat = path.stat()
            size_valid = stat.st_size > 0

            if not size_valid:
                return VerificationResult(
                    valid=False, sha256="", header_valid=False,
                    size_valid=False, error="File is empty"
                )

            # Read magic bytes
            with open(file_path, "rb") as f:
                header = f.read(HEADER_READ_BYTES)

            _, _, header_valid = self._classifier.classify_by_signature(header)

            # SHA-256
            sha256 = self.compute_sha256(file_path)

            # Hash comparison
            if expected_sha256 and sha256:
                if sha256 != expected_sha256:
                    return VerificationResult(
                        valid=False,
                        sha256=sha256,
                        header_valid=header_valid,
                        size_valid=size_valid,
                        error="SHA-256 mismatch — file may be corrupted or altered",
                    )

        except OSError as exc:
            error = str(exc)
            logger.error(
                f"verify_file_integrity({file_path}) failed: {exc}",
                module="VerificationEngine",
            )
            return VerificationResult(
                valid=False, sha256=sha256, header_valid=header_valid,
                size_valid=size_valid, error=error
            )

        valid = size_valid and bool(sha256) and not error
        return VerificationResult(
            valid=valid,
            sha256=sha256,
            header_valid=header_valid,
            size_valid=size_valid,
            error=error,
        )

    # ──────────────────────────────────────────
    # Recovery verification
    # ──────────────────────────────────────────

    def verify_recovery(
        self, source_sha256: str, dest_path: str
    ) -> bool:
        """
        Confirm a recovered file matches the original SHA-256.
        Returns True only if both hashes are non-empty and match.
        """
        if not source_sha256:
            logger.warning(
                "verify_recovery: source SHA-256 is empty, cannot verify",
                module="VerificationEngine",
            )
            return False

        result = self.verify_file_integrity(dest_path, expected_sha256=source_sha256)
        if result.valid:
            logger.info(
                f"Recovery verified: {dest_path} matches source hash",
                module="VerificationEngine",
            )
        else:
            logger.warning(
                f"Recovery verification FAILED for {dest_path}: {result.error}",
                module="VerificationEngine",
            )
        return result.valid
