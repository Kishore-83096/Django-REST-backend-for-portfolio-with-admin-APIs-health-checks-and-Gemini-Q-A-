import os

from django.db import connection
from google.cloud import storage
from rest_framework import generics, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response

from .models import Contact, Education, Experience, Profile, Project, Resume, Skill
from .serializers import (
    ContactSerializer,
    EducationSerializer,
    ExperienceSerializer,
    HealthCheckSerializer,
    ProfileDetailSerializer,
    ProfileSerializer,
    ProjectSerializer,
    ResumeSerializer,
    SkillSerializer,
)


class IsSuperUser(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_superuser)


@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request):
    payload = {
        "status": "ok",
        "app": "ok",
        "database": "ok",
        "db_error": None,
        "cloud_storage": "ok",
        "cloud_storage_error": None,
    }

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1;")
            cursor.fetchone()
    except Exception as exc:
        payload["status"] = "degraded"
        payload["database"] = "down"
        payload["db_error"] = str(exc)

    try:
        bucket_name = os.getenv("GS_BUCKET_NAME", "").strip()
        if not bucket_name:
            raise ValueError("GS_BUCKET_NAME is not configured.")

        project_id = os.getenv("GS_PROJECT_ID", "").strip() or None
        client = storage.Client(project=project_id)
        bucket = client.bucket(bucket_name)
        exists = bucket.exists(client=client)
        if not exists:
            raise ValueError(f"GCS bucket '{bucket_name}' does not exist or is not accessible.")
    except Exception as exc:
        payload["status"] = "degraded"
        payload["cloud_storage"] = "down"
        payload["cloud_storage_error"] = str(exc)

    serializer = HealthCheckSerializer(payload)
    http_status = (
        status.HTTP_200_OK
        if payload["status"] == "ok"
        else status.HTTP_503_SERVICE_UNAVAILABLE
    )
    return Response(serializer.data, status=http_status)


@api_view(["GET"])
@permission_classes([AllowAny])
def portfolio_all_data(request):
    profiles = (
        Profile.objects.select_related("resume")
        .prefetch_related(
            "skills",
            "experiences",
            "projects",
            "education",
            "contacts",
        )
        .all()
    )
    serializer = ProfileDetailSerializer(profiles, many=True)
    return Response({"profiles": serializer.data}, status=status.HTTP_200_OK)


class ProfileCreateAPIView(generics.CreateAPIView):
    queryset = Profile.objects.all()
    serializer_class = ProfileSerializer
    permission_classes = [IsSuperUser]
    parser_classes = [MultiPartParser, FormParser, JSONParser]


class SkillCreateAPIView(generics.CreateAPIView):
    queryset = Skill.objects.all()
    serializer_class = SkillSerializer
    permission_classes = [IsSuperUser]
    parser_classes = [MultiPartParser, FormParser, JSONParser]


class ExperienceCreateAPIView(generics.CreateAPIView):
    queryset = Experience.objects.all()
    serializer_class = ExperienceSerializer
    permission_classes = [IsSuperUser]
    parser_classes = [MultiPartParser, FormParser, JSONParser]


class ProjectCreateAPIView(generics.CreateAPIView):
    queryset = Project.objects.all()
    serializer_class = ProjectSerializer
    permission_classes = [IsSuperUser]
    parser_classes = [MultiPartParser, FormParser, JSONParser]


class EducationCreateAPIView(generics.CreateAPIView):
    queryset = Education.objects.all()
    serializer_class = EducationSerializer
    permission_classes = [IsSuperUser]
    parser_classes = [MultiPartParser, FormParser, JSONParser]


class ContactCreateAPIView(generics.CreateAPIView):
    queryset = Contact.objects.all()
    serializer_class = ContactSerializer
    permission_classes = [IsSuperUser]
    parser_classes = [MultiPartParser, FormParser, JSONParser]


class ResumeCreateAPIView(generics.CreateAPIView):
    queryset = Resume.objects.all()
    serializer_class = ResumeSerializer
    permission_classes = [IsSuperUser]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
