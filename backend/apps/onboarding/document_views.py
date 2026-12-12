import logging
import uuid

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from . import documents
from .models import Certificate, Resume
from .storage import DocumentStorageError, get_document_storage

logger = logging.getLogger("maverick.documents")
User = get_user_model()


class DocumentUploadThrottle(UserRateThrottle):
    scope = "document_upload"


def storage_unavailable():
    return Response(
        {"success": False, "message": "Document storage is temporarily unavailable."},
        status=status.HTTP_503_SERVICE_UNAVAILABLE,
    )


def document_data(document):
    return {
        "original_filename": document.original_filename,
        "content_type": document.content_type,
        "size_bytes": document.size_bytes,
        "uploaded_at": document.uploaded_at,
    }


def resume_data(resume):
    return {**document_data(resume), "updated_at": resume.updated_at}


def certificate_data(certificate):
    return {"id": str(certificate.id), **document_data(certificate)}


def discard_object(storage, key):
    """Best-effort removal of an S3 object that is no longer referenced."""
    try:
        storage.delete(key)
    except DocumentStorageError:
        logger.error("Orphaned document object could not be deleted.", extra={"s3_key": key})


class UploadViewMixin:
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]

    def get_throttles(self):
        throttles = super().get_throttles()
        if self.request.method == "POST":
            throttles.append(DocumentUploadThrottle())
        return throttles


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Student Documents"])
class ResumeView(UploadViewMixin, APIView):
    """GET metadata, POST (multipart `file`) to upload or replace, DELETE to remove. PDF or DOCX, optional."""

    def get(self, request):
        resume = Resume.objects.filter(user=request.user).first()
        return Response({"success": True, "has_resume": resume is not None,
                         "resume": resume_data(resume) if resume else None})

    def post(self, request):
        uploaded = request.data.get("file")
        if uploaded is None or not hasattr(uploaded, "read") or len(request.FILES) != 1:
            raise serializers.ValidationError({"file": ["Upload exactly one file in the 'file' field."]})
        try:
            upload = documents.validate_upload(uploaded, documents.RESUME_TYPES, "PDF or DOCX")
        except serializers.ValidationError as error:
            raise serializers.ValidationError({"file": error.detail}) from None

        try:
            storage = get_document_storage()
            key = storage.object_key(request.user.pk, "resume", f"{uuid.uuid4()}{upload.extension}")
            storage.put(key, upload.data, upload.content_type)
        except DocumentStorageError:
            logger.exception("Resume upload to storage failed.")
            return storage_unavailable()

        fields = dict(
            s3_key=key, original_filename=upload.original_filename, content_type=upload.content_type,
            size_bytes=upload.size_bytes, sha256=upload.sha256,
        )
        old_key = None
        try:
            with transaction.atomic():
                User.objects.select_for_update().get(pk=request.user.pk)
                resume = Resume.objects.filter(user=request.user).first()
                if resume is None:
                    resume = Resume.objects.create(user=request.user, **fields)
                else:
                    old_key = resume.s3_key
                    for name, value in fields.items():
                        setattr(resume, name, value)
                    resume.save()
        except Exception:
            discard_object(storage, key)
            raise
        if old_key:
            discard_object(storage, old_key)
        resume.refresh_from_db()
        return Response({"success": True, "has_resume": True, "resume": resume_data(resume)},
                        status=status.HTTP_201_CREATED if old_key is None else status.HTTP_200_OK)

    def delete(self, request):
        with transaction.atomic():
            resume = Resume.objects.select_for_update().filter(user=request.user).first()
            if resume is None:
                return Response({"success": False, "message": "No resume has been uploaded."},
                                status=status.HTTP_404_NOT_FOUND)
            key = resume.s3_key
            resume.delete()
        try:
            discard_object(get_document_storage(), key)
        except DocumentStorageError:
            logger.error("Orphaned resume object could not be deleted.", extra={"s3_key": key})
        return Response({"success": True, "has_resume": False})


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Student Documents"])
class ResumeDownloadView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        resume = Resume.objects.filter(user=request.user).first()
        if resume is None:
            return Response({"success": False, "message": "No resume has been uploaded."},
                            status=status.HTTP_404_NOT_FOUND)
        try:
            url = get_document_storage().presigned_download_url(resume.s3_key, resume.original_filename)
        except DocumentStorageError:
            logger.exception("Resume download link failed.")
            return storage_unavailable()
        return Response({"success": True, "url": url, "expires_in": 300})


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Student Documents"])
class CertificateListView(UploadViewMixin, APIView):
    """GET lists certificate files. POST (multipart, repeated `files` field) adds more at any time."""

    def get(self, request):
        items = Certificate.objects.filter(user=request.user)
        return Response({"success": True, "count": len(items), "certificates": [certificate_data(c) for c in items]})

    def post(self, request):
        files = request.FILES.getlist("files")
        if not files:
            raise serializers.ValidationError({"files": ["Upload one or more files in the 'files' field."]})
        if len(request.FILES) != 1:
            raise serializers.ValidationError({"files": ["Only the 'files' field may contain files."]})
        if len(files) > documents.MAX_CERTIFICATES_PER_REQUEST:
            raise serializers.ValidationError(
                {"files": [f"Upload at most {documents.MAX_CERTIFICATES_PER_REQUEST} files per request."]})

        existing = set(Certificate.objects.filter(user=request.user).values_list("sha256", flat=True))
        if len(existing) + len(files) > documents.MAX_CERTIFICATES_PER_USER:
            raise serializers.ValidationError(
                {"files": [f"A maximum of {documents.MAX_CERTIFICATES_PER_USER} certificate files is allowed."]})

        validated, errors, seen = [], {}, set(existing)
        for index, uploaded in enumerate(files):
            try:
                upload = documents.validate_upload(uploaded, documents.CERTIFICATE_TYPES, "PDF, PNG or JPEG")
                if upload.sha256 in seen:
                    raise serializers.ValidationError("This file has already been uploaded.")
                seen.add(upload.sha256)
                validated.append(upload)
            except serializers.ValidationError as error:
                errors[str(index)] = error.detail
        if errors:
            raise serializers.ValidationError({"files": errors})

        stored = []
        try:
            storage = get_document_storage()
            for upload in validated:
                key = storage.object_key(request.user.pk, "certificates", f"{uuid.uuid4()}{upload.extension}")
                storage.put(key, upload.data, upload.content_type)
                stored.append((key, upload))
        except DocumentStorageError:
            logger.exception("Certificate upload to storage failed.")
            for key, _ in stored:
                discard_object(storage, key)
            return storage_unavailable()

        try:
            with transaction.atomic():
                User.objects.select_for_update().get(pk=request.user.pk)
                if Certificate.objects.filter(user=request.user).count() + len(stored) > documents.MAX_CERTIFICATES_PER_USER:
                    raise serializers.ValidationError(
                        {"files": [f"A maximum of {documents.MAX_CERTIFICATES_PER_USER} certificate files is allowed."]})
                created = [
                    Certificate.objects.create(
                        user=request.user, s3_key=key, original_filename=upload.original_filename,
                        content_type=upload.content_type, size_bytes=upload.size_bytes, sha256=upload.sha256,
                    )
                    for key, upload in stored
                ]
        except IntegrityError:
            for key, _ in stored:
                discard_object(storage, key)
            raise serializers.ValidationError({"files": ["A file has already been uploaded."]}) from None
        except Exception:
            for key, _ in stored:
                discard_object(storage, key)
            raise
        return Response({"success": True, "certificates": [certificate_data(c) for c in created]},
                        status=status.HTTP_201_CREATED)


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Student Documents"])
class CertificateDetailView(APIView):
    """DELETE removes one of the caller's certificate files. Other users' ids return 404."""

    permission_classes = [IsAuthenticated]

    def delete(self, request, certificate_id):
        with transaction.atomic():
            certificate = Certificate.objects.select_for_update().filter(user=request.user, pk=certificate_id).first()
            if certificate is None:
                return Response({"success": False, "message": "Certificate not found."},
                                status=status.HTTP_404_NOT_FOUND)
            key = certificate.s3_key
            certificate.delete()
        try:
            discard_object(get_document_storage(), key)
        except DocumentStorageError:
            logger.error("Orphaned certificate object could not be deleted.", extra={"s3_key": key})
        return Response({"success": True})


@method_decorator(never_cache, name="dispatch")
@extend_schema(tags=["Student Documents"])
class CertificateDownloadView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, certificate_id):
        certificate = Certificate.objects.filter(user=request.user, pk=certificate_id).first()
        if certificate is None:
            return Response({"success": False, "message": "Certificate not found."},
                            status=status.HTTP_404_NOT_FOUND)
        try:
            url = get_document_storage().presigned_download_url(certificate.s3_key, certificate.original_filename)
        except DocumentStorageError:
            logger.exception("Certificate download link failed.")
            return storage_unavailable()
        return Response({"success": True, "url": url, "expires_in": 300})
