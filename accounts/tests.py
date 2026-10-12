from types import SimpleNamespace

from django.test import SimpleTestCase, TestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient, APIRequestFactory, force_authenticate

from ai.views import ResumeParseView
from accounts.models import User

class ResumePermissionTests(SimpleTestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.view = ResumeParseView.as_view()

    def make_user(self, role, authenticated=True):
        return SimpleNamespace(
            is_authenticated=authenticated,
            role=role,
            pk=1 if authenticated else None,
        )

    def test_unauthenticated_user_is_rejected(self):
        request = self.factory.post("/api/ai/parse-resume/")
        response = self.view(request)
        self.assertEqual(response.status_code, 401)

    def test_job_seeker_can_reach_resume_validation(self):
        request = self.factory.post("/api/ai/parse-resume/")
        force_authenticate(
            request,
            user=self.make_user("JOB_SEEKER"),
        )
        response = self.view(request)
        self.assertEqual(response.status_code, 400)

    def test_hr_is_forbidden(self):
        request = self.factory.post("/api/ai/parse-resume/")
        force_authenticate(
            request,
            user=self.make_user("HR"),
        )
        response = self.view(request)
        self.assertEqual(response.status_code, 403)

    def test_employee_is_forbidden(self):
        request = self.factory.post("/api/ai/parse-resume/")
        force_authenticate(
            request,
            user=self.make_user("EMPLOYEE"),
        )
        response = self.view(request)
        self.assertEqual(response.status_code, 403)



class ResumeUploadValidationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User(
            username="test-job-seeker",
            email="test-job-seeker@example.com",
            role=User.Role.JOB_SEEKER,
        )
        self.client.force_authenticate(user=self.user)

    def test_rejects_txt_file(self):
        file = SimpleUploadedFile(
            "resume.txt",
            b"Test resume content",
            content_type="text/plain",
        )
        response = self.client.post(
            "/api/ai/parse-resume/",
            {"resume": file},
            format="multipart",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data["error"],
            "Only PDF and DOCX files are supported.",
        )

    def test_rejects_file_over_5mb(self):
        file = SimpleUploadedFile(
            "resume.pdf",
            b"x" * (5 * 1024 * 1024 + 1),
            content_type="application/pdf",
        )
        response = self.client.post(
            "/api/ai/parse-resume/",
            {"resume": file},
            format="multipart",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data["error"],
            "File is too large (max 5 MB).",
        )
