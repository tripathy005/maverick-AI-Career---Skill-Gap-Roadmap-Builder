import zipfile
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Certificate, Resume
from .storage import DocumentStorageError

User = get_user_model()

PDF = b"%PDF-1.4\n" + b"a" * 50 + b"\n%%EOF"
PNG = b"\x89PNG\r\n\x1a\n" + b"b" * 50
JPEG = b"\xff\xd8\xff\xe0" + b"c" * 50


def make_docx(extra=b""):
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", "<w:document/>" + extra.decode())
    return buffer.getvalue()


class FakeStorage:
    def __init__(self):
        self.objects = {}
        self.fail_put_after = None
        self.deleted = []

    def object_key(self, user_id, kind, name):
        return f"test/users/{user_id}/{kind}/{name}"

    def put(self, key, body, content_type):
        if self.fail_put_after is not None and len(self.objects) >= self.fail_put_after:
            raise DocumentStorageError("boom")
        self.objects[key] = (body, content_type)

    def delete(self, key):
        self.deleted.append(key)
        self.objects.pop(key, None)

    def presigned_download_url(self, key, name):
        return f"https://s3.example/{key}?sig=1"


def auth_client(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(user).access_token}")
    return client


def upload(name, data):
    return SimpleUploadedFile(name, data)


class DocumentTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.user = User.objects.create_user(username="a@example.com", email="a@example.com")
        self.other = User.objects.create_user(username="b@example.com", email="b@example.com")
        self.client = auth_client(self.user)
        self.storage = FakeStorage()
        patcher = patch("apps.onboarding.document_views.get_document_storage", return_value=self.storage)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.resume_url = reverse("onboarding-resume")
        self.certs_url = reverse("onboarding-certificates")

    def post_resume(self, name="cv.pdf", data=PDF, client=None):
        return (client or self.client).post(self.resume_url, {"file": upload(name, data)}, format="multipart")

    def post_certs(self, *files, client=None):
        return (client or self.client).post(
            self.certs_url, {"files": [upload(n, d) for n, d in files]}, format="multipart")

    def test_authentication_required(self):
        anon = APIClient()
        for method, url in ((anon.get, self.resume_url), (anon.post, self.resume_url),
                            (anon.get, self.certs_url), (anon.post, self.certs_url)):
            self.assertEqual(method(url).status_code, 401)

    def test_resume_optional_and_initially_absent(self):
        data = self.client.get(self.resume_url).json()
        self.assertFalse(data["has_resume"])
        self.assertIsNone(data["resume"])

    def test_upload_pdf_and_docx_resume(self):
        response = self.post_resume()
        self.assertEqual(response.status_code, 201)
        self.assertNotIn("s3_key", response.json()["resume"])
        self.assertEqual(response.json()["resume"]["content_type"], "application/pdf")
        self.assertEqual(self.post_resume("cv.docx", make_docx()).status_code, 200)
        self.assertEqual(Resume.objects.get().content_type.split(".")[-1], "document")

    def test_new_resume_replaces_old_in_db_and_s3(self):
        self.post_resume()
        old_key = Resume.objects.get().s3_key
        self.post_resume("new.pdf", PDF + b"x")
        self.assertEqual(Resume.objects.filter(user=self.user).count(), 1)
        resume = Resume.objects.get()
        self.assertNotEqual(resume.s3_key, old_key)
        self.assertEqual(resume.original_filename, "new.pdf")
        self.assertNotIn(old_key, self.storage.objects)
        self.assertIn(resume.s3_key, self.storage.objects)
        self.assertEqual(len(self.storage.objects), 1)

    def test_resume_rejections(self):
        self.assertEqual(self.post_resume("cv.png", PNG).status_code, 400)
        self.assertEqual(self.post_resume("cv.pdf", b"not a pdf").status_code, 400)
        self.assertEqual(self.post_resume("cv.docx", PDF).status_code, 400)
        self.assertEqual(self.post_resume("cv.pdf", make_docx()).status_code, 400)
        self.assertEqual(self.post_resume("cv.pdf", b"").status_code, 400)
        self.assertEqual(self.post_resume("cv.exe", b"MZ" + b"0" * 20).status_code, 400)
        with patch("apps.onboarding.documents.MAX_FILE_BYTES", 10):
            self.assertEqual(self.post_resume().status_code, 400)
        self.assertFalse(Resume.objects.exists())
        self.assertFalse(self.storage.objects)

    def test_resume_missing_file_and_json_body(self):
        self.assertEqual(self.client.post(self.resume_url, {}, format="multipart").status_code, 400)
        self.assertEqual(self.client.post(self.resume_url, {"file": "x"}, format="json").status_code, 415)

    def test_storage_failure_keeps_old_resume(self):
        self.post_resume()
        before = Resume.objects.get().s3_key
        self.storage.fail_put_after = 1
        self.assertEqual(self.post_resume("n.pdf", PDF + b"y").status_code, 503)
        self.assertEqual(Resume.objects.get().s3_key, before)

    def test_db_failure_cleans_up_new_object(self):
        with patch("apps.onboarding.document_views.Resume.objects.create", side_effect=RuntimeError("db")):
            with self.assertRaises(RuntimeError):
                self.post_resume()
        self.assertFalse(self.storage.objects)

    def test_delete_resume(self):
        self.assertEqual(self.client.delete(self.resume_url).status_code, 404)
        self.post_resume()
        self.assertEqual(self.client.delete(self.resume_url).status_code, 200)
        self.assertFalse(Resume.objects.exists())
        self.assertFalse(self.storage.objects)

    def test_multiple_certificates_pdf_and_images(self):
        response = self.post_certs(("a.pdf", PDF), ("b.png", PNG), ("c.JPG", JPEG))
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Certificate.objects.filter(user=self.user).count(), 3)
        self.assertEqual(len(self.storage.objects), 3)
        listing = self.client.get(self.certs_url).json()
        self.assertEqual(listing["count"], 3)
        self.assertTrue(all("s3_key" not in c for c in listing["certificates"]))

    def test_certificates_can_be_added_later(self):
        self.post_certs(("a.pdf", PDF))
        self.assertEqual(self.post_certs(("b.png", PNG)).status_code, 201)
        self.assertEqual(Certificate.objects.count(), 2)

    def test_certificate_rejections_are_atomic(self):
        response = self.post_certs(("a.pdf", PDF), ("b.docx", make_docx()))
        self.assertEqual(response.status_code, 400)
        self.assertIn("1", response.json()["errors"]["files"])
        self.assertFalse(Certificate.objects.exists())
        self.assertFalse(self.storage.objects)

    def test_duplicate_certificate_rejected(self):
        self.post_certs(("a.pdf", PDF))
        self.assertEqual(self.post_certs(("again.pdf", PDF)).status_code, 400)
        self.assertEqual(self.post_certs(("x.png", PNG), ("y.png", PNG)).status_code, 400)
        self.assertEqual(Certificate.objects.count(), 1)

    def test_certificate_limits(self):
        files = [(f"{i}.pdf", PDF + bytes([i])) for i in range(6)]
        self.assertEqual(self.post_certs(*files).status_code, 400)
        with patch("apps.onboarding.documents.MAX_CERTIFICATES_PER_USER", 2):
            self.assertEqual(self.post_certs(files[0], files[1]).status_code, 201)
            self.assertEqual(self.post_certs(files[2]).status_code, 400)

    def test_partial_storage_failure_cleans_up(self):
        self.storage.fail_put_after = 1
        self.assertEqual(self.post_certs(("a.pdf", PDF), ("b.png", PNG)).status_code, 503)
        self.assertFalse(Certificate.objects.exists())
        self.assertFalse(self.storage.objects)

    def test_certificate_isolation_between_users(self):
        self.post_certs(("a.pdf", PDF))
        cert = Certificate.objects.get()
        other = auth_client(self.other)
        self.assertEqual(other.get(self.certs_url).json()["count"], 0)
        url = reverse("onboarding-certificate", args=[cert.id])
        self.assertEqual(other.delete(url).status_code, 404)
        self.assertEqual(other.get(reverse("onboarding-certificate-download", args=[cert.id])).status_code, 404)
        self.assertEqual(Certificate.objects.count(), 1)
        self.assertEqual(self.post_certs(("a.pdf", PDF), client=other).status_code, 201)  # same bytes, other user

    def test_delete_certificate_and_download_link(self):
        self.post_certs(("a.pdf", PDF))
        cert = Certificate.objects.get()
        link = self.client.get(reverse("onboarding-certificate-download", args=[cert.id])).json()
        self.assertTrue(link["url"].startswith("https://"))
        self.assertEqual(self.client.delete(reverse("onboarding-certificate", args=[cert.id])).status_code, 200)
        self.assertFalse(Certificate.objects.exists())
        self.assertFalse(self.storage.objects)

    def test_resume_download_link(self):
        self.assertEqual(self.client.get(reverse("onboarding-resume-download")).status_code, 404)
        self.post_resume()
        self.assertEqual(self.client.get(reverse("onboarding-resume-download")).status_code, 200)

    def test_profile_reports_document_status(self):
        from .tests import onboarding_data
        self.client.post(reverse("onboarding-profile"), onboarding_data(), format="json")
        profile = self.client.get(reverse("onboarding-profile")).json()["profile"]
        self.assertEqual((profile["has_resume"], profile["certificate_files_count"]), (False, 0))
        self.post_resume()
        self.post_certs(("a.pdf", PDF))
        profile = self.client.get(reverse("onboarding-profile")).json()["profile"]
        self.assertEqual((profile["has_resume"], profile["certificate_files_count"]), (True, 1))
