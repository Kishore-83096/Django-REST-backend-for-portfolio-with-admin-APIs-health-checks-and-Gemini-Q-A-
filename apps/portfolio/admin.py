from django.contrib import admin

from .models import Contact, Education, Experience, Profile, Project, Resume, Skill

admin.site.register(Profile)
admin.site.register(Skill)
admin.site.register(Experience)
admin.site.register(Project)
admin.site.register(Education)
admin.site.register(Contact)
admin.site.register(Resume)

# Register your models here.
