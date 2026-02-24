from django.urls import path

from .views import (
    ask_gemini,
    build_suggestions_cache,
    gemini_key_status,
    health,
    question_suggestions,
)

urlpatterns = [
    path("health/", health, name="health"),
    path("gemini-key-status/", gemini_key_status, name="gemini-key-status"),
    path("suggestions/cache-build/", build_suggestions_cache, name="suggestions-cache-build"),
    path("suggestions/", question_suggestions, name="question-suggestions"),
    path("ask/", ask_gemini, name="ask-gemini"),
]
