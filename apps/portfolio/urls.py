from django.urls import path

from .views import (
    ContactCreateAPIView,
    EducationCreateAPIView,
    ExperienceCreateAPIView,
    ProfileCreateAPIView,
    ProjectCreateAPIView,
    ResumeCreateAPIView,
    SkillCreateAPIView,
    health_check,
    portfolio_all_data,
)

urlpatterns = [
    path("health/", health_check, name="portfolio-health-check"),
    path("all-data/", portfolio_all_data, name="portfolio-all-data"),
    path("admin/profiles/", ProfileCreateAPIView.as_view(), name="portfolio-create-profile"),
    path("admin/skills/", SkillCreateAPIView.as_view(), name="portfolio-create-skill"),
    path(
        "admin/experiences/",
        ExperienceCreateAPIView.as_view(),
        name="portfolio-create-experience",
    ),
    path("admin/projects/", ProjectCreateAPIView.as_view(), name="portfolio-create-project"),
    path(
        "admin/education/",
        EducationCreateAPIView.as_view(),
        name="portfolio-create-education",
    ),
    path("admin/contacts/", ContactCreateAPIView.as_view(), name="portfolio-create-contact"),
    path("admin/resumes/", ResumeCreateAPIView.as_view(), name="portfolio-create-resume"),
]
