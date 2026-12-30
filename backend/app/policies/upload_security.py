"""Pure post-upload file signature, polyglot, and integrity checks (no I/O).

Note: Full malware/antivirus scanning (e.g. ClamAV or storage-event worker)
requires external object storage & scanning infrastructure; this module enforces
strict magic-byte, declared-MIME, size, and active-content checks in Python.
"""

import hashlib
from dataclasses import dataclass

_JPEG_MAGIC = b"\xff\xd8\xff"
_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
_PDF_MAGIC = b"%PDF-"
_DANGEROUS_SIGNATURES: tuple[bytes, ...] = (
    b"MZ",        # Windows PE/EXE/DLL
    b"\x7fELF",   # Linux ELF executable
    b"PK\x03\x04",  # ZIP/JAR/DOCX masquerading as image/PDF
    b"#!/",       # Shell script
)
_ACTIVE_MARKERS: tuple[bytes, ...] = (
    b"<svg",
    b"<script",
    b"<!doctype html",
    b"<html",
    b"<?php",
)


@dataclass(frozen=True)
class FileScanResult:
    safe: bool
    detected_mime: str | None
    sha256: str
    reason: str | None = None


def detect_mime_from_magic(header: bytes) -> str | None:
    """Identify allowed MIME types strictly from leading file magic bytes."""
    if header.startswith(_JPEG_MAGIC):
        return "image/jpeg"
    if header.startswith(_PNG_MAGIC):
        return "image/png"
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "image/webp"
    if header.startswith(_PDF_MAGIC):
        return "application/pdf"
    return None


def scan_uploaded_bytes(
    *,
    data: bytes,
    declared_content_type: str,
    expected_size_bytes: int | None = None,
    max_bytes: int = 10 * 1024 * 1024,
) -> FileScanResult:
    """Verify uploaded content matches declared MIME, magic bytes, and size limits."""
    digest = hashlib.sha256(data).hexdigest()

    if not data:
        return FileScanResult(False, None, digest, "Uploaded file is empty.")
    if len(data) > max_bytes:
        return FileScanResult(False, None, digest, "Uploaded file exceeds maximum allowed size.")
    if expected_size_bytes is not None and len(data) != expected_size_bytes:
        return FileScanResult(
            False, None, digest, "Uploaded file size does not match declared size_bytes."
        )

    head = data[:512]
    for sig in _DANGEROUS_SIGNATURES:
        if head.startswith(sig):
            return FileScanResult(False, None, digest, "Executable or archive payload rejected.")

    detected = detect_mime_from_magic(head)
    if detected is None:
        return FileScanResult(False, None, digest, "File signature does not match an allowed type.")
    if detected != declared_content_type:
        return FileScanResult(
            False,
            detected,
            digest,
            (
                f"Declared content type '{declared_content_type}' "
                f"does not match detected '{detected}'."
            ),
        )

    # Reject active HTML/SVG/script polyglots anywhere inside bounded image payloads
    if detected.startswith("image/"):
        sample_low = data.lower()
        for marker in _ACTIVE_MARKERS:
            if marker in sample_low:
                return FileScanResult(
                    False,
                    detected,
                    digest,
                    "Suspicious embedded markup detected in image file.",
                )

    return FileScanResult(True, detected, digest, None)
