from types import SimpleNamespace

from django.core.cache import cache
from django.test import override_settings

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


@override_settings(
    REST_FRAMEWORK={
        "DEFAULT_PERMISSION_CLASSES": (
            "rest_framework.permissions.IsAuthenticated",
        ),
        "DEFAULT_AUTHENTICATION_CLASSES": (
            "rest_framework_simplejwt.authentication.JWTAuthentication",
        ),
        "DEFAULT_THROTTLE_CLASSES": [
            "rest_framework.throttling.AnonRateThrottle",
            "rest_framework.throttling.UserRateThrottle",
        ],
        "DEFAULT_THROTTLE_RATES": {
            "anon": "100/hour",
            "user": "1000/hour",
            "login": "5/minute",
        },
    }
)
class LoginRateLimitTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_sixth_login_attempt_is_throttled(self):
        for attempt in range(5):
            response = self.client.post(
                "/api/token/",
                {
                    "username": "nonexistent-test-user",
                    "password": "WrongPassword123!",
                },
                format="json",
            )
            self.assertEqual(
                response.status_code,
                401,
                f"Attempt {attempt + 1} returned {response.status_code}",
            )

        response = self.client.post(
            "/api/token/",
            {
                "username": "nonexistent-test-user",
                "password": "WrongPassword123!",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 429)
