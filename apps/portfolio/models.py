from django.db import models


def _delete_file(field_file):
    if field_file and field_file.name:
        field_file.storage.delete(field_file.name)


# ==========================
# User / Portfolio Owner
# ==========================
class Profile(models.Model):
    full_name = models.CharField(max_length=255)
    title = models.CharField(max_length=255, blank=True)
    email = models.EmailField()
    phone = models.CharField(max_length=20, blank=True)
    summary = models.TextField(blank=True)  # Bio/Experience summary
    location = models.CharField(max_length=255, blank=True)
    profile_image = models.ImageField(upload_to="profiles/", blank=True, null=True)

    def __str__(self):
        return self.full_name

    def save(self, *args, **kwargs):
        old_image = None
        if self.pk:
            try:
                old_image = Profile.objects.only("profile_image").get(pk=self.pk).profile_image
            except Profile.DoesNotExist:
                old_image = None

        super().save(*args, **kwargs)

        new_image_name = self.profile_image.name if self.profile_image else ""
        if old_image and old_image.name and old_image.name != new_image_name:
            _delete_file(old_image)

    def delete(self, *args, **kwargs):
        image = self.profile_image
        super().delete(*args, **kwargs)
        _delete_file(image)


# ==========================
# Skills
# ==========================
class Skill(models.Model):
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="skills")
    frontend = models.TextField(blank=True, default="")
    backend = models.TextField(blank=True, default="")
    databases = models.TextField(blank=True, default="")
    design_architecture_concepts = models.TextField(
        "Design & Architecture Concepts",
        blank=True,
        default="",
    )

    def __str__(self):
        return f"Skills - {self.profile.full_name}"


# ==========================
# Work Experience
# ==========================
class Experience(models.Model):
    profile = models.ForeignKey(
        Profile, on_delete=models.CASCADE, related_name="experiences"
    )
    company_name = models.CharField(max_length=255)
    role = models.CharField(max_length=255)
    start_date = models.DateField()
    end_date = models.DateField(blank=True, null=True)  # Null if current
    description = models.TextField()
    technologies = models.TextField(blank=True)  # Optional, e.g., Python, Django, React
    is_freelance = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.role} at {self.company_name}"


# ==========================
# Projects
# ==========================
class Project(models.Model):
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="projects")
    title = models.CharField(max_length=255)
    description = models.TextField()
    tech_stack = models.TextField(blank=True)  # e.g., Python, Django REST, React
    live_link = models.URLField(blank=True)
    github_link = models.URLField(blank=True)
    readme_link = models.URLField(blank=True)  # Optional for detailed readme
    image = models.ImageField(upload_to="projects/", blank=True, null=True)
    is_personal = models.BooleanField(default=False)

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        old_image = None
        if self.pk:
            try:
                old_image = Project.objects.only("image").get(pk=self.pk).image
            except Project.DoesNotExist:
                old_image = None

        super().save(*args, **kwargs)

        new_image_name = self.image.name if self.image else ""
        if old_image and old_image.name and old_image.name != new_image_name:
            _delete_file(old_image)

    def delete(self, *args, **kwargs):
        image = self.image
        super().delete(*args, **kwargs)
        _delete_file(image)


# ==========================
# Education
# ==========================
class Education(models.Model):
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="education")
    degree = models.CharField(max_length=255)
    institution = models.CharField(max_length=255)
    board_university = models.CharField(max_length=255, blank=True)
    percentage = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    start_year = models.IntegerField()
    end_year = models.IntegerField()

    def __str__(self):
        return f"{self.degree} - {self.institution}"


# ==========================
# Contacts
# ==========================
class Contact(models.Model):
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="contacts")
    linkedin = models.URLField(blank=True)
    github = models.URLField(blank=True)
    email = models.EmailField()

    def __str__(self):
        return self.email


class Resume(models.Model):
    profile = models.OneToOneField(Profile, on_delete=models.CASCADE, related_name="resume")
    title = models.CharField(max_length=255, blank=True, default="")
    file = models.FileField(upload_to="resumes/")
    uploaded_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Resume - {self.profile.full_name}"

    def save(self, *args, **kwargs):
        old_file = None
        if self.pk:
            try:
                old_file = Resume.objects.only("file").get(pk=self.pk).file
            except Resume.DoesNotExist:
                old_file = None

        super().save(*args, **kwargs)

        new_file_name = self.file.name if self.file else ""
        if old_file and old_file.name and old_file.name != new_file_name:
            _delete_file(old_file)

    def delete(self, *args, **kwargs):
        resume_file = self.file
        super().delete(*args, **kwargs)
        _delete_file(resume_file)
