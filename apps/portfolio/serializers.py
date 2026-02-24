from rest_framework import serializers

from .models import Contact, Education, Experience, Profile, Project, Resume, Skill


class SafeImageField(serializers.ImageField):
    def to_representation(self, value):
        if not value:
            return None
        try:
            return super().to_representation(value)
        except Exception:
            return value.name


class SafeFileField(serializers.FileField):
    def to_representation(self, value):
        if not value:
            return None
        try:
            return super().to_representation(value)
        except Exception:
            return value.name


class HealthCheckSerializer(serializers.Serializer):
    status = serializers.CharField()
    app = serializers.CharField()
    database = serializers.CharField()
    db_error = serializers.CharField(allow_null=True)
    cloud_storage = serializers.CharField()
    cloud_storage_error = serializers.CharField(allow_null=True)


class ProfileSerializer(serializers.ModelSerializer):
    profile_image = SafeImageField(required=False, allow_null=True)

    class Meta:
        model = Profile
        fields = "__all__"


class SkillSerializer(serializers.ModelSerializer):
    class Meta:
        model = Skill
        fields = "__all__"


class ExperienceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Experience
        fields = "__all__"


class ProjectSerializer(serializers.ModelSerializer):
    image = SafeImageField(required=False, allow_null=True)

    class Meta:
        model = Project
        fields = "__all__"


class EducationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Education
        fields = "__all__"


class ContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = Contact
        fields = "__all__"


class ResumeSerializer(serializers.ModelSerializer):
    file = SafeFileField(required=True)

    class Meta:
        model = Resume
        fields = "__all__"


class ProfileDetailSerializer(serializers.ModelSerializer):
    profile_image = SafeImageField(read_only=True)
    skills = SkillSerializer(many=True, read_only=True)
    experiences = ExperienceSerializer(many=True, read_only=True)
    projects = ProjectSerializer(many=True, read_only=True)
    education = EducationSerializer(many=True, read_only=True)
    contacts = ContactSerializer(many=True, read_only=True)
    resume = ResumeSerializer(read_only=True)

    class Meta:
        model = Profile
        fields = (
            "id",
            "full_name",
            "title",
            "email",
            "phone",
            "summary",
            "location",
            "profile_image",
            "skills",
            "experiences",
            "projects",
            "education",
            "contacts",
            "resume",
        )
