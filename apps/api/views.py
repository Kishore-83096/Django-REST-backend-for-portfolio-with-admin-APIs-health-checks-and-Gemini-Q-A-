import json
import re
import time
from collections import OrderedDict
from difflib import SequenceMatcher
from functools import lru_cache
from urllib import error, request

from django.conf import settings
from rest_framework import status
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

DATASET_PATH = settings.BASE_DIR / "dataset.txt"
UNKNOWN_RESPONSE = "I do not have that information in this dataset."
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "did", "do", "does", "for",
    "from", "have", "how", "i", "in", "is", "it", "me", "my", "of", "on", "or", "the",
    "to", "we", "what", "when", "where", "which", "who", "why", "you", "your",
}
QUESTION_PREFIX = "QUESTION:"
ANSWER_PREFIX = "ANSWER:"
ASK_RESPONSE_CACHE = OrderedDict()
SUGGESTIONS_CACHE = {
    "questions": [],
    "dataset_version": 0,
    "expires_at": 0.0,
}
SUGGESTIONS_CACHE_TTL_SECONDS = 600
MULTI_FIELD_ALIASES = {
    "name": ("name",),
    "location": ("location", "city", "country", "address"),
    "education": ("education", "eduction", "degree", "qualification"),
    "experience": ("experience", "work experience", "professional experience", "internship"),
}

LEGACY_MODEL_MAP = {
    "gemini-1.5-flash": "gemini-2.0-flash",
    "gemini-1.5-pro": "gemini-2.0-flash",
    "gemini 1.5 flash": "gemini-2.0-flash",
    "gemini 1.5 pro": "gemini-2.0-flash",
    "gemini 2 flash": "gemini-2.0-flash",
    "gemini 2 flash lite": "gemini-2.5-flash-lite",
    "gemini 2.5 flash": "gemini-2.5-flash",
    "gemini 2.5 flash lite": "gemini-2.5-flash-lite",
    "gemini 2.5 pro": "gemini-2.5-pro",
}


def normalize_model_name(model_name):
    normalized = str(model_name or "").strip()
    if not normalized:
        return normalized
    lookup_key = normalized.lower().replace("_", "-")
    lookup_key = " ".join(lookup_key.split())
    return LEGACY_MODEL_MAP.get(lookup_key, normalized)


def clean_answer_text(text):
    cleaned = str(text or "")
    cleaned = re.sub(r"[*_`#>~-]", "", cleaned)
    cleaned = re.sub(r"\[(.*?)\]\((.*?)\)", r"\1", cleaned)
    cleaned = cleaned.replace('"', "").replace("'", "")
    cleaned = re.sub(r"\s*\n\s*", " ", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    return cleaned.strip()


def tokenize(text):
    tokens = set(re.findall(r"[a-z0-9]+", str(text).lower()))
    return {token for token in tokens if token not in STOPWORDS and len(token) > 2}


def normalize_question_text(text):
    cleaned = re.sub(r"[^a-z0-9\s]", " ", str(text).lower())
    replacements = {
        "rchitecture": "architecture",
        "aiintegrated": "ai integrated",
        "multiplatform": "multi platform",
    }
    for wrong, right in replacements.items():
        cleaned = re.sub(rf"\b{re.escape(wrong)}\b", right, cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def read_dataset_text():
    try:
        return DATASET_PATH.read_text(encoding="utf-8")
    except FileNotFoundError:
        return ""


def chunk_dataset(text):
    chunks = []
    current = []
    for line in str(text).splitlines():
        if line.strip() == "":
            if current:
                chunk = "\n".join(current).strip()
                if chunk:
                    chunks.append(chunk)
                current = []
            continue
        current.append(line)
    if current:
        chunk = "\n".join(current).strip()
        if chunk:
            chunks.append(chunk)
    return chunks


@lru_cache(maxsize=1)
def build_dataset_index(dataset_text):
    lines = dataset_text.splitlines()
    qa_map = {}
    qa_items = []
    questions = []
    for idx, line in enumerate(lines):
        if not line.startswith(QUESTION_PREFIX):
            continue
        q_text = line.split(QUESTION_PREFIX, 1)[1].strip()
        q_key = normalize_question_text(q_text)
        if not q_key:
            continue
        answer = None
        for next_idx in range(idx + 1, min(idx + 5, len(lines))):
            next_line = lines[next_idx]
            if next_line.startswith(ANSWER_PREFIX):
                answer = next_line.split(ANSWER_PREFIX, 1)[1].strip()
                break
            if next_line.startswith(QUESTION_PREFIX):
                break
        if answer:
            qa_map[q_key] = answer
            qa_items.append((q_key, tokenize(q_key), answer))
            questions.append(q_text)

    chunks = []
    for chunk in chunk_dataset(dataset_text):
        chunk_tokens = tokenize(chunk)
        if chunk_tokens:
            chunks.append((chunk, chunk_tokens))

    deduped_questions = list(dict.fromkeys(questions))
    return {
        "qa_map": qa_map,
        "qa_items": qa_items,
        "chunks": chunks,
        "questions": deduped_questions,
    }


def get_dataset_index():
    return build_dataset_index(read_dataset_text())


def extract_header_fact(dataset_text, label):
    pattern = rf"(?m)^{re.escape(label)}:\s*(.+)$"
    match = re.search(pattern, dataset_text)
    if not match:
        return None
    value = match.group(1).strip()
    return value if value else None


def answer_multi_field_profile_question(question, dataset_index):
    q = normalize_question_text(question)
    requested_fields = []
    for field, aliases in MULTI_FIELD_ALIASES.items():
        if any(alias in q for alias in aliases):
            requested_fields.append(field)

    if len(requested_fields) < 2:
        return None

    dataset_text = read_dataset_text()
    name = extract_header_fact(dataset_text, "NAME")
    location = extract_header_fact(dataset_text, "LOCATION")
    experience = dataset_index["qa_map"].get(
        normalize_question_text("What professional experience do you have?")
    )
    education = dataset_index["qa_map"].get(normalize_question_text("What is their degree?"))

    parts = []
    if "name" in requested_fields:
        parts.append(f"Name: {name if name else UNKNOWN_RESPONSE}")
    if "location" in requested_fields:
        parts.append(f"Location: {location if location else UNKNOWN_RESPONSE}")
    if "education" in requested_fields:
        if education and "do not have" not in education.lower():
            parts.append(f"Education: {education}")
        else:
            parts.append("Education: I do not have education details in this dataset.")
    if "experience" in requested_fields:
        parts.append(f"Experience: {experience if experience else UNKNOWN_RESPONSE}")

    if not parts:
        return None
    return " ".join(parts)


def extract_project_names(dataset_text):
    return re.findall(r"(?m)^PROJECT:\s*(.+)$", dataset_text)


def _extract_section_value(block, section_name):
    pattern = rf"(?ms)^{re.escape(section_name)}:\s*\n(.*?)(?:\n[A-Z][A-Z\s\-/()]+:\s*\n|\Z)"
    match = re.search(pattern, block)
    if not match:
        return ""
    return re.sub(r"\s+", " ", match.group(1)).strip()


def build_project_index(dataset_text):
    chunks = re.split(r"(?m)^PROJECT:\s*", dataset_text)
    project_map = {}
    for chunk in chunks[1:]:
        lines = chunk.splitlines()
        if not lines:
            continue
        name = lines[0].strip()
        block = "\n".join(lines[1:])
        project_map[name] = {
            "what_it_does": _extract_section_value(block, "WHAT IT DOES"),
            "architecture": _extract_section_value(block, "ARCHITECTURE"),
            "technologies": _extract_section_value(block, "TECHNOLOGIES USED"),
        }
    return project_map


def answer_specific_project_question(question):
    q = normalize_question_text(question)

    # Broad list/overview requests should be handled by the overview path, not single-project path.
    if any(term in q for term in ("all projects", "list all", "list projects", "all the project")):
        return None

    project_map = build_project_index(read_dataset_text())
    if not project_map:
        return None

    matched_name = None
    generic_name_tokens = {"project", "platform", "integrated", "multi", "from", "scratch"}
    for name in project_map.keys():
        name_tokens = [
            t for t in normalize_question_text(name).split()
            if len(t) > 2 and t not in generic_name_tokens
        ]
        if not name_tokens:
            continue
        if any(token in q for token in name_tokens):
            matched_name = name
            break

    if not matched_name:
        return None

    details = project_map[matched_name]
    wants_architecture = any(term in q for term in ("architecture", "architectural", "design"))
    wants_tech = any(term in q for term in ("technologies", "technology", "stack", "used"))
    description = details.get("what_it_does", "").strip()
    architecture = details.get("architecture", "").strip()
    technologies = details.get("technologies", "").strip()
    if description.lower().startswith(matched_name.lower() + " is"):
        description_sentence = description
    else:
        description_sentence = f"{matched_name} is {description}" if description else ""

    if wants_architecture and description_sentence and architecture:
        return f"{description_sentence} Architecture: {architecture}"
    if wants_architecture and architecture:
        return f"Architecture used in {matched_name}: {architecture}"
    if wants_tech and description_sentence and technologies:
        return f"{description_sentence} Technologies used: {technologies}"
    if wants_tech and technologies:
        return f"Technologies used in {matched_name}: {technologies}"
    if description_sentence:
        return description_sentence
    return None


def answer_projects_overview_question(question):
    q = normalize_question_text(question)
    is_broad_project_query = (
        "projects" in q
        or "all projects" in q
        or "all the project" in q
        or "list all the project" in q
    )
    is_overview_intent = any(
        term in q for term in ("describe", "about", "list", "tell", "overview", "summary")
    )
    if not (is_broad_project_query and is_overview_intent):
        return None

    projects = extract_project_names(read_dataset_text())
    if not projects:
        return None

    project_text = ", ".join(projects)
    return f"My projects are: {project_text}."


def find_best_qa_answer(question, dataset_index):
    q_key = normalize_question_text(question)
    if not q_key:
        return None

    exact = dataset_index["qa_map"].get(q_key)
    if exact:
        return exact

    q_tokens = tokenize(q_key)
    if not q_tokens:
        return None

    best_answer = None
    best_score = 0.0
    for _, item_tokens, answer in dataset_index["qa_items"]:
        overlap = len(q_tokens & item_tokens)
        if overlap < 2:
            continue
        score = overlap / len(q_tokens)
        if score > best_score:
            best_score = score
            best_answer = answer

    if best_score >= 0.6:
        return best_answer
    return None


def get_dataset_version():
    try:
        return DATASET_PATH.stat().st_mtime_ns
    except FileNotFoundError:
        return 0


def get_question_suggestions(query, limit=8):
    all_questions = get_cached_suggestion_questions()
    if not all_questions:
        return []

    normalized_query = normalize_question_text(query)
    if not normalized_query:
        return all_questions[:limit]

    query_tokens = tokenize(normalized_query)
    scored = []
    for question in all_questions:
        normalized_question = normalize_question_text(question)
        starts = normalized_question.startswith(normalized_query)
        contains = normalized_query in normalized_question
        question_tokens = tokenize(normalized_question)
        overlap = len(query_tokens & question_tokens) if query_tokens else 0
        fuzzy = int(SequenceMatcher(None, normalized_query, normalized_question).ratio() * 100)
        score = (120 if starts else 0) + (45 if contains else 0) + (overlap * 6) + fuzzy
        if score > 0:
            scored.append((score, question))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [question for _, question in scored[:limit]]


def refresh_suggestions_cache(force=False):
    now = time.time()
    dataset_version = get_dataset_version()
    should_refresh = (
        force
        or SUGGESTIONS_CACHE["expires_at"] <= now
        or SUGGESTIONS_CACHE["dataset_version"] != dataset_version
    )
    if not should_refresh:
        return False

    dataset_index = get_dataset_index()
    SUGGESTIONS_CACHE["questions"] = dataset_index["questions"]
    SUGGESTIONS_CACHE["dataset_version"] = dataset_version
    SUGGESTIONS_CACHE["expires_at"] = now + SUGGESTIONS_CACHE_TTL_SECONDS
    return True


def get_cached_suggestion_questions():
    refresh_suggestions_cache(force=False)
    return SUGGESTIONS_CACHE["questions"]


def make_cache_key(question, model):
    # Exact-match cache key: only identical question text (ignoring leading/trailing spaces)
    # should reuse a cached response.
    return (str(question).strip(), model, get_dataset_version())


def get_cached_answer(cache_key):
    cached = ASK_RESPONSE_CACHE.get(cache_key)
    if cached is None:
        return None
    ASK_RESPONSE_CACHE.move_to_end(cache_key)
    return cached


def set_cached_answer(cache_key, answer_payload):
    cache_limit = int(getattr(settings, "ASK_RESPONSE_CACHE_SIZE", 300))
    ASK_RESPONSE_CACHE[cache_key] = answer_payload
    ASK_RESPONSE_CACHE.move_to_end(cache_key)
    while len(ASK_RESPONSE_CACHE) > cache_limit:
        ASK_RESPONSE_CACHE.popitem(last=False)


def retrieve_relevant_context(question, indexed_chunks, top_k=6):
    q_tokens = tokenize(question)
    if not q_tokens:
        return []

    min_overlap = 1 if len(q_tokens) <= 3 else 2
    scored = []
    for chunk, c_tokens in indexed_chunks:
        overlap = len(q_tokens & c_tokens)
        if overlap < min_overlap:
            continue
        score = overlap / len(q_tokens)
        if score < 0.2:
            continue
        scored.append((score, overlap, chunk))

    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [item[2] for item in scored[:top_k]]


def is_profile_intro_question(question):
    q = str(question).lower()
    intro_markers = [
        "tell me about yourself",
        "introduce yourself",
        "about yourself",
        "professional summary",
        "profile summary",
        "background",
        "who are you",
    ]
    return any(marker in q for marker in intro_markers)


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def health(request_obj):
    return Response({"status": "ok"})


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def gemini_key_status(request_obj):
    api_key = str(getattr(settings, "GEMINI_API_KEY", "")).strip()
    if not api_key:
        return Response(
            {
                "configured": False,
                "status": "missing",
                "message": "GEMINI_API_KEY is not configured.",
            }
        )

    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
    req = request.Request(endpoint, method="GET")
    try:
        with request.urlopen(req, timeout=10) as api_response:
            response_data = json.loads(api_response.read().decode("utf-8"))
    except error.HTTPError as exc:
        raw_error = exc.read().decode("utf-8", errors="ignore")
        return Response(
            {
                "configured": True,
                "status": "invalid",
                "message": "Gemini API key is invalid or not authorized.",
                "details": raw_error or str(exc),
            }
        )
    except Exception as exc:
        return Response(
            {
                "configured": True,
                "status": "unreachable",
                "message": "Could not verify Gemini key due to network or timeout issue.",
                "details": str(exc),
            }
        )

    return Response(
        {
            "configured": True,
            "status": "valid",
            "message": "Gemini API key is valid.",
            "models_found": len(response_data.get("models", [])),
        }
    )


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def question_suggestions(request_obj):
    query = str(request_obj.query_params.get("q", "")).strip()
    raw_limit = str(request_obj.query_params.get("limit", "8")).strip()
    try:
        limit = max(1, min(int(raw_limit), 20))
    except ValueError:
        limit = 8

    suggestions = get_question_suggestions(query, limit)
    return Response({"query": query, "suggestions": suggestions})


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def build_suggestions_cache(request_obj):
    refreshed = refresh_suggestions_cache(force=True)
    ttl_seconds = max(0, int(SUGGESTIONS_CACHE["expires_at"] - time.time()))
    return Response(
        {
            "status": "ok",
            "refreshed": refreshed,
            "cached_questions": len(SUGGESTIONS_CACHE["questions"]),
            "ttl_seconds": ttl_seconds,
        }
    )


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def ask_gemini(request_obj):
    api_key = settings.GEMINI_API_KEY
    if not api_key:
        return Response(
            {"error": "GEMINI_API_KEY is not configured."},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    question = str(request_obj.data.get("question", "")).strip()
    if not question:
        return Response(
            {"error": "Field 'question' is required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    requested_model = str(
        request_obj.data.get("model", getattr(settings, "GEMINI_DEFAULT_MODEL", "gemini-2.5-flash-lite"))
    ).strip()
    model = normalize_model_name(requested_model)
    cache_key = make_cache_key(question, model)
    cached_payload = get_cached_answer(cache_key)
    if cached_payload is not None:
        return Response(cached_payload)

    dataset_index = get_dataset_index()
    multi_field_answer = answer_multi_field_profile_question(question, dataset_index)
    if multi_field_answer:
        response_payload = {"answer": clean_answer_text(multi_field_answer), "model": model}
        set_cached_answer(cache_key, response_payload)
        return Response(response_payload)

    projects_overview_answer = answer_projects_overview_question(question)
    if projects_overview_answer:
        response_payload = {"answer": clean_answer_text(projects_overview_answer), "model": model}
        set_cached_answer(cache_key, response_payload)
        return Response(response_payload)

    specific_project_answer = answer_specific_project_question(question)
    if specific_project_answer:
        response_payload = {"answer": clean_answer_text(specific_project_answer), "model": model}
        set_cached_answer(cache_key, response_payload)
        return Response(response_payload)

    direct_answer = find_best_qa_answer(question, dataset_index)
    if direct_answer:
        response_payload = {"answer": clean_answer_text(direct_answer), "model": model}
        set_cached_answer(cache_key, response_payload)
        return Response(response_payload)

    relevant_chunks = retrieve_relevant_context(question, dataset_index["chunks"])
    if not relevant_chunks:
        response_payload = {"answer": UNKNOWN_RESPONSE, "model": model}
        set_cached_answer(cache_key, response_payload)
        return Response(response_payload)

    context = "\n\n".join(relevant_chunks)
    wants_long_intro = is_profile_intro_question(question)
    style_instruction = (
        "For this question, provide a detailed and professional response in around 8 to 12 sentences."
        if wants_long_intro
        else "Keep the response concise and professional."
    )
    endpoint = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )
    payload = {
        "system_instruction": {
            "parts": [
                {
                    "text": (
                        "You are a recruiter assistant. Answer only using the supplied dataset context. "
                        "Do not use external knowledge. If the answer is not explicitly present in the "
                        "context, reply exactly: I do not have that information in this dataset. "
                        "Return plain text only, no markdown, no bullets, no quotes. "
                        f"{style_instruction}"
                    )
                }
            ]
        },
        "contents": [
            {
                "parts": [
                    {
                        "text": (
                            f"DATASET CONTEXT:\n{context}\n\n"
                            f"QUESTION:\n{question}\n\n"
                            "Answer from the dataset context only."
                        )
                    }
                ],
            }
        ],
        "generationConfig": {"responseMimeType": "text/plain"},
    }

    req = request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=45) as api_response:
            response_data = json.loads(api_response.read().decode("utf-8"))
    except error.HTTPError as exc:
        raw_error = exc.read().decode("utf-8", errors="ignore")
        extra_hint = None
        if exc.code == 404:
            extra_hint = (
                "Model not found. Use a current Gemini model, for example "
                "'gemini-2.5-flash-lite', or set GEMINI_DEFAULT_MODEL in .env."
            )
        return Response(
            {
                "error": "Gemini API request failed.",
                "details": raw_error or str(exc),
                "hint": extra_hint,
            },
            status=exc.code if exc.code else status.HTTP_502_BAD_GATEWAY,
        )
    except Exception as exc:
        return Response(
            {"error": "Unexpected error while calling Gemini API.", "details": str(exc)},
            status=status.HTTP_502_BAD_GATEWAY,
        )

    candidates = response_data.get("candidates", [])
    answer = ""
    if candidates:
        parts = candidates[0].get("content", {}).get("parts", [])
        answer = "".join(part.get("text", "") for part in parts).strip()
    answer = clean_answer_text(answer)
    if not answer:
        answer = UNKNOWN_RESPONSE
    lowered = answer.lower()
    if "do not have" in lowered and "dataset" in lowered:
        answer = UNKNOWN_RESPONSE

    response_payload = {"answer": answer, "model": model}
    set_cached_answer(cache_key, response_payload)
    return Response(response_payload)
