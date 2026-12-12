"""Validation helpers for uploaded resumes and certificates.

The client-supplied content type is never trusted. The type is decided from the
file's leading bytes and must agree with the filename extension.
"""
import hashlib
import re
import zipfile
from dataclasses import dataclass
from io import BytesIO
from unicodedata import category

from rest_framework import serializers

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_CERTIFICATES_PER_REQUEST = 5
MAX_CERTIFICATES_PER_USER = 25
MAX_ZIP_ENTRIES = 2000
MAX_ZIP_UNCOMPRESSED_BYTES = 100 * 1024 * 1024

PDF = ("application/pdf", ".pdf", {".pdf"})
DOCX = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".docx",
    {".docx"},
)
PNG = ("image/png", ".png", {".png"})
JPEG = ("image/jpeg", ".jpg", {".jpg", ".jpeg"})

RESUME_TYPES = (PDF, DOCX)
CERTIFICATE_TYPES = (PDF, PNG, JPEG)


@dataclass(frozen=True)
class ValidatedUpload:
    original_filename: str
    content_type: str
    extension: str
    size_bytes: int
    sha256: str
    data: bytes


def clean_filename(name):
    name = (name or "").replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(char for char in name if category(char) not in {"Cc", "Cs", "Cf"})
    name = " ".join(name.split())
    return name[:255]


def _extension(name):
    match = re.search(r"(\.[A-Za-z0-9]{1,5})$", name)
    return match.group(1).lower() if match else ""


def _looks_like_docx(data):
    if not data.startswith(b"PK\x03\x04"):
        return False
    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            entries = archive.infolist()
            if len(entries) > MAX_ZIP_ENTRIES:
                return False
            if sum(entry.file_size for entry in entries) > MAX_ZIP_UNCOMPRESSED_BYTES:
                return False
            names = {entry.filename for entry in entries}
    except (zipfile.BadZipFile, OSError, ValueError):
        return False
    return "[Content_Types].xml" in names and "word/document.xml" in names


def _sniff(data):
    if data.startswith(b"%PDF-"):
        return PDF
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return PNG
    if data.startswith(b"\xff\xd8\xff"):
        return JPEG
    if _looks_like_docx(data):
        return DOCX
    return None


def validate_upload(uploaded, allowed_types, allowed_label):
    """Return a ValidatedUpload or raise a DRF ValidationError (string message)."""
    if uploaded.size == 0:
        raise serializers.ValidationError("The file is empty.")
    if uploaded.size > MAX_FILE_BYTES:
        raise serializers.ValidationError(f"The file exceeds the {MAX_FILE_BYTES // (1024 * 1024)} MB limit.")
    data = uploaded.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise serializers.ValidationError(f"The file exceeds the {MAX_FILE_BYTES // (1024 * 1024)} MB limit.")

    filename = clean_filename(uploaded.name)
    detected = _sniff(data)
    if detected is None or detected not in allowed_types:
        raise serializers.ValidationError(f"Unsupported file type. Allowed: {allowed_label}.")
    content_type, extension, accepted_extensions = detected
    if _extension(filename) not in accepted_extensions:
        raise serializers.ValidationError("The file extension does not match the file contents.")
    return ValidatedUpload(
        original_filename=filename,
        content_type=content_type,
        extension=extension,
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        data=data,
    )
