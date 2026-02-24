from unittest.mock import MagicMock, patch
from datetime import date

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Contact, Education, Experience, Profile, Project, Resume, Skill


class HealthCheckAPITests(APITestCase):
    def test_health_check_returns_ok_when_db_is_reachable(self):
        cursor_context = MagicMock()
        cursor = MagicMock()
        cursor_context.__enter__.return_value = cursor
        mock_client = MagicMock()
        mock_client.bucket.return_value.exists.return_value = True

        with (
            patch("apps.portfolio.views.connection.cursor", return_value=cursor_context),
            patch("apps.portfolio.views.storage.Client", return_value=mock_client),
            patch.dict("os.environ", {"GS_BUCKET_NAME": "test-bucket", "GS_PROJECT_ID": "test-project"}),
        ):
            response = self.client.get(reverse("portfolio-health-check"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "ok")
        self.assertEqual(response.data["database"], "ok")
        self.assertEqual(response.data["cloud_storage"], "ok")

    def test_health_check_returns_degraded_when_db_fails(self):
        mock_client = MagicMock()
        mock_client.bucket.return_value.exists.return_value = True
        with (
            patch("apps.portfolio.views.connection.cursor", side_effect=Exception("db down")),
            patch("apps.portfolio.views.storage.Client", return_value=mock_client),
            patch.dict("os.environ", {"GS_BUCKET_NAME": "test-bucket", "GS_PROJECT_ID": "test-project"}),
        ):
            response = self.client.get(reverse("portfolio-health-check"))

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertEqual(response.data["status"], "degraded")
        self.assertEqual(response.data["database"], "down")
        self.assertEqual(response.data["cloud_storage"], "ok")

    def test_health_check_returns_degraded_when_gcs_fails(self):
        cursor_context = MagicMock()
        cursor = MagicMock()
        cursor_context.__enter__.return_value = cursor

        with (
            patch("apps.portfolio.views.connection.cursor", return_value=cursor_context),
            patch("apps.portfolio.views.storage.Client", side_effect=Exception("gcs down")),
            patch.dict("os.environ", {"GS_BUCKET_NAME": "test-bucket", "GS_PROJECT_ID": "test-project"}),
        ):
            response = self.client.get(reverse("portfolio-health-check"))

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertEqual(response.data["status"], "degraded")
        self.assertEqual(response.data["database"], "ok")
        self.assertEqual(response.data["cloud_storage"], "down")


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    },
    MEDIA_ROOT="test_media",
)
class PortfolioAdminCreateAPITests(APITestCase):
    def setUp(self):
        self.user_model = get_user_model()
        self.admin_user = self.user_model.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="adminpass123",
        )
        self.staff_user = self.user_model.objects.create_user(
            username="staff",
            email="staff@example.com",
            password="staffpass123",
            is_staff=True,
        )

    def test_profile_create_requires_admin(self):
        payload = {
            "full_name": "Jay Kumar",
            "title": "Software Engineer",
            "email": "jay@example.com",
        }
        response = self.client.post(reverse("portfolio-create-profile"), payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_create_profile(self):
        payload = {
            "full_name": "Jay Kumar",
            "title": "Software Engineer",
            "email": "jay@example.com",
            "phone": "9999999999",
            "summary": "Backend developer",
            "location": "Bengaluru",
        }
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.post(reverse("portfolio-create-profile"), payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Profile.objects.count(), 1)
        self.assertEqual(Profile.objects.first().full_name, payload["full_name"])

    def test_staff_user_cannot_create_profile(self):
        payload = {
            "full_name": "Staff User",
            "title": "Developer",
            "email": "staff.user@example.com",
        }
        self.client.force_authenticate(user=self.staff_user)
        response = self.client.post(reverse("portfolio-create-profile"), payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Profile.objects.count(), 0)

    def test_admin_can_create_contact(self):
        profile = Profile.objects.create(full_name="Jay", email="jay@example.com")
        payload = {
            "profile": profile.id,
            "linkedin": "https://www.linkedin.com/in/jay",
            "github": "https://github.com/jay",
            "email": "contact@example.com",
        }
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.post(reverse("portfolio-create-contact"), payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Contact.objects.count(), 1)
        self.assertEqual(Contact.objects.first().email, payload["email"])

    def test_admin_can_create_resume(self):
        profile = Profile.objects.create(full_name="Jay", email="jay@example.com")
        pdf_file = SimpleUploadedFile(
            "resume.pdf",
            b"%PDF-1.4 test resume content",
            content_type="application/pdf",
        )
        payload = {
            "profile": profile.id,
            "title": "Backend Resume",
            "file": pdf_file,
        }
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.post(reverse("portfolio-create-resume"), payload, format="multipart")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Resume.objects.count(), 1)
        self.assertTrue(Resume.objects.first().file.name.startswith("resumes/"))


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    },
    MEDIA_ROOT="test_media",
)
class PortfolioAllDataAPITests(APITestCase):
    def test_public_can_fetch_all_portfolio_data(self):
        profile = Profile.objects.create(
            full_name="Jay Kumar",
            title="Software Engineer",
            email="jay@example.com",
        )
        Skill.objects.create(
            profile=profile,
            frontend="React, HTML, CSS",
            backend="Django, FastAPI",
            databases="PostgreSQL, MySQL",
            design_architecture_concepts="Microservices, REST",
        )
        Experience.objects.create(
            profile=profile,
            company_name="Example Corp",
            role="Backend Engineer",
            start_date=date(2023, 1, 1),
            description="Worked on APIs",
            technologies="Python, Django",
            is_freelance=False,
        )
        Project.objects.create(
            profile=profile,
            title="Portfolio API",
            description="Single API for portfolio data",
            tech_stack="Django REST Framework",
            is_personal=True,
        )
        Education.objects.create(
            profile=profile,
            degree="B.Tech",
            institution="ABC University",
            start_year=2019,
            end_year=2023,
        )
        Contact.objects.create(
            profile=profile,
            linkedin="https://www.linkedin.com/in/jay",
            github="https://github.com/jay",
            email="contact@example.com",
        )
        Resume.objects.create(
            profile=profile,
            title="Main Resume",
            file=SimpleUploadedFile(
                "resume.pdf",
                b"%PDF-1.4 profile resume content",
                content_type="application/pdf",
            ),
        )

        response = self.client.get(reverse("portfolio-all-data"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("profiles", response.data)
        self.assertEqual(len(response.data["profiles"]), 1)
        self.assertEqual(response.data["profiles"][0]["full_name"], "Jay Kumar")
        self.assertEqual(len(response.data["profiles"][0]["skills"]), 1)
        self.assertEqual(len(response.data["profiles"][0]["experiences"]), 1)
        self.assertEqual(len(response.data["profiles"][0]["projects"]), 1)
        self.assertEqual(len(response.data["profiles"][0]["education"]), 1)
        self.assertEqual(len(response.data["profiles"][0]["contacts"]), 1)
        self.assertIn("resume", response.data["profiles"][0])
        self.assertEqual(response.data["profiles"][0]["resume"]["title"], "Main Resume")
        self.assertIn("/resumes/", response.data["profiles"][0]["resume"]["file"])
        self.assertTrue(response.data["profiles"][0]["resume"]["file"].endswith(".pdf"))

# Create your tests here.
