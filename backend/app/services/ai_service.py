import asyncio
import json
import logging
import re
import threading
import time
from typing import Any, Callable, Optional

import httpx
from pydantic import BaseModel, Field, ValidationError
from pymongo import ASCENDING, DESCENDING, UpdateOne
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import get_settings
from app.database.models import (
    AmbiguityDocument,
    AnalysisRunDocument,
    ClarificationQuestionDocument,
    ConflictDocument,
    ConversationDocument,
    RequirementDocument,
    clean_doc,
    insert_doc,
    insert_docs,
    next_id,
    reserve_ids,
    utc_now,
)
from app.services.activity_service import record_activity
from app.services.ambiguity_service import deterministic_detect_ambiguities
from app.services.conflict_service import deterministic_detect_conflicts
from app.services.extraction_service import deterministic_extract_requirements
from app.utils.validators import unique_nonempty

logger = logging.getLogger(__name__)


class AIProviderUnavailableError(Exception):
    """Raised when an AI provider fails or is unconfigured and fallback is disabled."""


class AIRequirementItem(BaseModel):
    requirement_title: str = Field(min_length=2, max_length=240)
    requirement_description: str = Field(min_length=3, max_length=5000)
    requirement_type: str = "functional"
    category: str = "Functional"
    priority: str = "medium"
    confidence_score: float = Field(default=0.75, ge=0.0, le=1.0)
    status: str = "confirmed"
    source_reference: Optional[str] = None
    original_statement: Optional[str] = None
    evidence_source: Optional[str] = None
    classification_reason: Optional[str] = None
    recommended_clarification_question: Optional[str] = None
    acceptance_criteria: list[str] = Field(default_factory=list)
    question: Optional[str] = None
    reason: Optional[str] = None


class AIAmbiguityItem(BaseModel):
    ambiguous_statement: str = Field(min_length=2, max_length=2000)
    explanation: str = Field(min_length=3, max_length=3000)
    suggested_clarification: str = ""
    severity: str = "medium"


class AIConflictItem(BaseModel):
    conflicting_statement: str = Field(min_length=2, max_length=2000)
    explanation: str = Field(min_length=3, max_length=3000)
    severity: str = "high"


class AIClarificationItem(BaseModel):
    question: str = Field(min_length=5, max_length=2000)
    reason: str = ""
    related_requirement_title: Optional[str] = None


class AIAnalysisPayload(BaseModel):
    project_summary: str = ""
    requirements: dict[str, list[AIRequirementItem]] = Field(
        default_factory=lambda: {"functional": [], "non_functional": [], "business": []}
    )
    ambiguities: list[AIAmbiguityItem] = Field(default_factory=list)
    missing_requirements: list[AIRequirementItem] = Field(default_factory=list)
    conflicts: list[AIConflictItem] = Field(default_factory=list)
    clarification_questions: list[AIClarificationItem] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    user_roles: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(default_factory=list)

    def total_requirement_items(self) -> int:
        bucket_count = sum(len(items) for items in self.requirements.values())
        return bucket_count + len(self.missing_requirements)


ANALYSIS_SYSTEM_PROMPT = """You are BriefReady, a senior software requirements analyst.
Analyse the client conversation or project description and return ONLY valid JSON matching this exact structure:
{
  "project_summary": "concise 1-2 sentence summary",
  "requirements": {
    "functional": [
      {
        "requirement_title": "short title",
        "requirement_description": "clear requirement statement",
        "requirement_type": "functional",
        "category": "Functional",
        "priority": "high|medium|low",
        "confidence_score": 0.85,
        "status": "confirmed|unclear|assumption",
        "source_reference": "exact quote from input or null",
        "original_statement": "verbatim client sentence or null",
        "evidence_source": "Client request | Uploaded document | Inferred context",
        "classification_reason": "short evidence-based explanation of classification",
        "recommended_clarification_question": "clarification question if unclear/assumption, else null"
      }
    ],
    "non_functional": [],
    "business": []
  },
  "ambiguities": [
    {
      "ambiguous_statement": "quoted vague phrase",
      "explanation": "why this is ambiguous",
      "suggested_clarification": "specific question to resolve it",
      "severity": "high|medium|low"
    }
  ],
  "missing_requirements": [
    {
      "requirement_title": "missing area",
      "requirement_description": "what is missing and why it matters",
      "requirement_type": "functional|non_functional|business",
      "category": "Integration|Security|Timeline|Commercial|Scope",
      "priority": "high|medium|low",
      "confidence_score": 0.45,
      "status": "missing",
      "source_reference": null,
      "question": "clarification question for client",
      "reason": "why this decision blocks or shapes delivery"
    }
  ],
  "conflicts": [
    {
      "conflicting_statement": "statement A vs statement B",
      "explanation": "why they contradict",
      "severity": "high|medium"
    }
  ],
  "clarification_questions": [
    {
      "question": "actionable question",
      "reason": "why it matters",
      "related_requirement_title": "optional matching requirement_title"
    }
  ],
  "assumptions": ["explicit assumption"],
  "recommendations": ["optional recommendation"]
}
Rules:
- Classify explicit, unambiguous statements as "confirmed", vague or incomplete statements as "unclear", omitted essentials in "missing_requirements" with status "missing", and inferred non-explicit expectations as "assumption" (never mark an assumption as "confirmed").
- Keep explicitly requested capabilities (such as "responsive design", "user registration", "shopping cart", "admin dashboard") as separate "confirmed" requirements even if aesthetic details (such as "modern look" or "color scheme") are unspecified; represent the unspecified aesthetic/detail separately as an "unclear" requirement or ambiguity.
- Assign meaningful priority ("high", "medium", or "low") to every requirement.
- Do not invent conflicts when statements are compatible.
- Distinguish actual missing requirements from optional recommendations.
- Never invent confirmed client decisions.
- Ground source_reference in actual phrases from the input."""


def _normalize_status(value: str, req_type: str = "") -> str:
    if (req_type or "").strip().lower() == "assumption":
        return "assumption"
    allowed = {"confirmed", "unclear", "missing", "assumption", "pending_review", "validated"}
    low = (value or "").strip().lower()
    return low if low in allowed else "confirmed"


def _normalize_priority(value: str) -> str:
    low = (value or "").strip().lower()
    return low if low in {"high", "medium", "low"} else "medium"


def _normalize_req_type(value: str) -> str:
    allowed = {"functional", "non_functional", "business", "user", "technical_constraint", "assumption"}
    low = (value or "").strip().lower()
    return low if low in allowed else "functional"


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    fence_match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, re.DOTALL | re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        first_brace = cleaned.find("{")
        last_brace = cleaned.rfind("}")
        if first_brace != -1 and last_brace > first_brace:
            parsed = json.loads(cleaned[first_brace : last_brace + 1])
        else:
            raise

    if not isinstance(parsed, dict):
        raise ValueError("LLM response JSON root must be an object.")
    return parsed


_RETRYABLE_STATUS_CODES = {429, 502, 503, 504}
_PROVIDER_HEALTH_LOCK = threading.Lock()
_PROVIDER_HEALTH: dict[str, Any] = {
    "last_provider": None,
    "last_status": "idle",
    "last_error": None,
    "last_duration_ms": None,
}


def get_provider_status() -> dict[str, Any]:
    """Return provider configuration and recent health without exposing secrets."""
    settings = get_settings()
    with _PROVIDER_HEALTH_LOCK:
        health_snapshot = dict(_PROVIDER_HEALTH)
    return {
        "configured_provider": settings.AI_PROVIDER,
        "allow_fallback": settings.ALLOW_AI_FALLBACK,
        "gemini_configured": bool(settings.GEMINI_API_KEY.strip()),
        "gemini_model": settings.GEMINI_MODEL,
        "openai_configured": bool(settings.OPENAI_API_KEY.strip()),
        "openai_model": settings.OPENAI_MODEL,
        "timeout_seconds": settings.AI_TIMEOUT_SECONDS,
        "max_retries": settings.AI_MAX_RETRIES,
        **health_snapshot,
    }


def _run_with_retries(fn: Callable[[], Any], *, max_retries: int, backoff_seconds: float, is_test: bool) -> Any:
    attempts = max(1, max_retries + 1)
    for attempt in range(attempts):
        delay = backoff_seconds * (2**attempt)
        try:
            return fn()
        except httpx.TimeoutException:
            if attempt >= attempts - 1:
                raise
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code not in _RETRYABLE_STATUS_CODES or attempt >= attempts - 1:
                raise
            resp_headers = getattr(exc.response, "headers", None)
            retry_after = resp_headers.get("retry-after") if resp_headers else None
            if retry_after:
                try:
                    delay = min(5.0, max(0.0, float(retry_after)))
                except ValueError:
                    pass
        except httpx.TransportError:
            if attempt >= attempts - 1:
                raise
        if not is_test and delay > 0:
            time.sleep(delay)
    raise RuntimeError("Unreachable retry state.")


def _call_gemini(text: str, api_key: str, model: str, timeout: int) -> tuple[dict[str, Any], str]:
    clean_model = model.strip().removeprefix("models/")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{clean_model}:generateContent"
    headers = {
        "x-goog-api-key": api_key,
        "Content-Type": "application/json",
    }
    payload = {
        "systemInstruction": {"parts": [{"text": ANALYSIS_SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": text}]}],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
        },
    }
    with httpx.Client(timeout=timeout) as client:
        response = client.post(url, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()

    candidates = data.get("candidates") or []
    if not candidates:
        raise ValueError("Gemini returned no candidates.")
    parts = candidates[0].get("content", {}).get("parts", [])
    raw_text = "".join(part.get("text", "") for part in parts).strip()
    if not raw_text:
        raise ValueError("Gemini returned empty content.")
    model_version = str(data.get("modelVersion") or clean_model)
    return _extract_json_object(raw_text), model_version


def _call_openai_compatible(
    text: str, api_key: str, model: str, base_url: str, timeout: int
) -> dict[str, Any]:
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {
        "model": model,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": ANALYSIS_SYSTEM_PROMPT},
            {"role": "user", "content": text},
        ],
    }
    with httpx.Client(timeout=timeout) as client:
        response = client.post(url, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()

    choices = data.get("choices") or []
    if not choices:
        raise ValueError("OpenAI-compatible provider returned no choices.")
    content = choices[0].get("message", {}).get("content", "")
    if not isinstance(content, str) or not content.strip():
        raise ValueError("OpenAI-compatible provider returned empty message content.")
    return _extract_json_object(content)


def _extract_auxiliary_signals(text: str) -> dict[str, list[str]]:
    low = text.lower()
    user_roles: list[str] = []
    for role_kw, label in (
        ("admin", "Administrators"),
        ("customer", "Customers"),
        ("client", "Clients"),
        ("reviewer", "Reviewers"),
        ("developer", "Development Team"),
        ("manager", "Project Managers"),
        ("user", "End Users"),
    ):
        if role_kw in low:
            user_roles.append(label)

    constraints: list[str] = []
    if any(k in low for k in ("gdpr", "soc2", "hipaa", "pci", "compliance")):
        constraints.append("Regulatory/security compliance mentioned in source notes.")
    if any(k in low for k in ("budget", "$", "usd", "inr", "deadline", "launch", "milestone")):
        constraints.append("Schedule or budget limits referenced; confirm explicit milestones.")
    if any(k in low for k in ("wcag", "accessibility", "mobile", "responsive")):
        constraints.append("Responsive UI / accessibility support expected across target devices.")

    dependencies: list[str] = []
    for dep_kw, dep_label in (
        ("stripe", "Stripe payment gateway API"),
        ("paypal", "PayPal checkout integration"),
        ("oauth", "OAuth / SSO identity provider"),
        ("google", "Google third-party integration"),
        ("email", "Transactional email / SMTP provider"),
        ("pdf", "PDF export engine"),
    ):
        if dep_kw in low:
            dependencies.append(dep_label)

    risks: list[str] = []
    if any(k in low for k in ("asap", "fast", "quickly", "scalable", "seamless")):
        risks.append("Vague performance or timeline wording can cause delivery scope creep.")
    if "offline" in low and ("real-time" in low or "live" in low):
        risks.append("Conflicting offline vs real-time expectations require architecture sign-off.")

    return {
        "user_roles": unique_nonempty(user_roles) or ["End Users / Stakeholders"],
        "constraints": unique_nonempty(constraints),
        "dependencies": unique_nonempty(dependencies),
        "risks": unique_nonempty(risks),
    }


def _compute_quality_metrics(
    requirements: list[dict[str, Any]],
    ambiguities: list[dict[str, Any]],
    conflicts: list[dict[str, Any]],
    *,
    duplicate_count: int = 0,
) -> dict[str, Any]:
    total = max(1, len(requirements))
    confirmed = sum(1 for r in requirements if r.get("status") in {"confirmed", "validated"})
    unclear = sum(1 for r in requirements if r.get("status") == "unclear")
    missing = sum(1 for r in requirements if r.get("status") == "missing")
    assumptions = sum(1 for r in requirements if r.get("status") == "assumption")
    with_criteria = sum(1 for r in requirements if r.get("acceptance_criteria"))
    open_ambiguities = sum(1 for a in ambiguities if a.get("resolution_status", "open") == "open")
    open_conflicts = sum(1 for c in conflicts if c.get("resolution_status", "open") == "open")

    clarity = round(max(0.15, min(1.0, 1.0 - (open_ambiguities * 0.12) - (unclear * 0.08))), 2)
    completeness = round(max(0.15, min(1.0, (confirmed / total) * (1.0 - min(0.5, (missing + assumptions * 0.5) * 0.1)))), 2)
    testability = round(max(0.2, min(1.0, (confirmed + with_criteria * 0.5) / total)), 2)

    warnings: list[str] = []
    if open_ambiguities > 0:
        warnings.append(f"{open_ambiguities} open ambiguous phrase(s) need measurable criteria.")
    if open_conflicts > 0:
        warnings.append(f"{open_conflicts} open conflict(s) detected across statements.")
    if missing > 0:
        warnings.append(f"{missing} essential project area(s) are currently unspecified.")
    if assumptions > 0:
        warnings.append(f"{assumptions} inferred assumption(s) require explicit client confirmation.")
    if duplicate_count > 0:
        warnings.append(f"{duplicate_count} duplicate requirement candidate(s) deduplicated.")

    clarity_explanation = (
        f"Based on {open_ambiguities} open ambiguity item(s) and {unclear} unclear requirement(s) out of {len(requirements)}."
    )
    completeness_explanation = (
        f"{confirmed} of {len(requirements)} requirement(s) are confirmed, with {missing} missing area(s) and {assumptions} unconfirmed assumption(s)."
    )
    testability_explanation = (
        f"{confirmed} confirmed requirement(s) and {with_criteria} requirement(s) with explicit acceptance criteria."
    )

    improvement_actions: list[str] = []
    if open_ambiguities > 0 or unclear > 0:
        improvement_actions.append("Resolve open ambiguities and convert vague adjectives/timelines into measurable SLAs.")
    if missing > 0:
        improvement_actions.append("Answer pending clarification questions for missing gateways, roles, budget, or dates.")
    if assumptions > 0:
        improvement_actions.append("Confirm or reject inferred AI assumptions with the client before locking scope.")
    if with_criteria < len(requirements):
        improvement_actions.append("Add verifiable acceptance criteria to requirements before generating the final brief.")
    if open_conflicts > 0:
        improvement_actions.append("Reconcile conflicting client statements before engineering estimation.")
    if not improvement_actions:
        improvement_actions.append("All extracted requirements are clear, complete, and ready for brief sign-off.")

    return {
        "clarity_score": clarity,
        "completeness_score": completeness,
        "testability_score": testability,
        "clarity_explanation": clarity_explanation,
        "completeness_explanation": completeness_explanation,
        "testability_explanation": testability_explanation,
        "improvement_actions": improvement_actions,
        "duplicate_count": duplicate_count,
        "conflict_count": open_conflicts,
        "ambiguity_count": open_ambiguities,
        "missing_count": missing,
        "warnings": warnings,
    }


def _run_deterministic_analysis(text: str) -> AIAnalysisPayload:
    extracted = deterministic_extract_requirements(text)
    ambiguities = deterministic_detect_ambiguities(text)
    conflicts = deterministic_detect_conflicts(text)
    aux = _extract_auxiliary_signals(text)

    clarifications: list[dict[str, Any]] = []
    seen_q: set[str] = set()

    for idx, assumption_text in enumerate(extracted.get("assumptions") or [], start=1):
        extracted["requirements"]["business"].append(
            {
                "requirement_title": f"Unconfirmed assumption #{idx}",
                "requirement_description": assumption_text,
                "requirement_type": "assumption",
                "category": "Assumption",
                "priority": "medium",
                "confidence_score": 0.5,
                "status": "assumption",
                "source_reference": None,
                "original_statement": None,
                "evidence_source": "Inferred by AI from context (unconfirmed)",
                "classification_reason": "Inferred from project context without explicit client confirmation; kept as Assumption rather than Confirmed.",
                "recommended_clarification_question": f"Can you explicitly confirm this assumption: {assumption_text}",
            }
        )

    for amb in ambiguities:
        q = amb["suggested_clarification"].strip()
        if q and q.lower() not in seen_q:
            seen_q.add(q.lower())
            matched_title = next(
                (
                    r["requirement_title"]
                    for bucket in extracted["requirements"].values()
                    for r in bucket
                    if (r.get("source_reference") or "").strip().lower() == amb["ambiguous_statement"].strip().lower()
                ),
                None,
            )
            clarifications.append(
                {
                    "question": q,
                    "reason": amb["explanation"],
                    "related_requirement_title": matched_title,
                }
            )

    for bucket in extracted["requirements"].values():
        for req_item in bucket:
            if req_item.get("status") in {"unclear", "assumption"}:
                q = (req_item.get("recommended_clarification_question") or "").strip()
                if q and q.lower() not in seen_q:
                    seen_q.add(q.lower())
                    clarifications.append(
                        {
                            "question": q,
                            "reason": req_item.get("classification_reason") or req_item["requirement_description"],
                            "related_requirement_title": req_item["requirement_title"],
                        }
                    )

    for miss in extracted["missing_requirements"]:
        q = (miss.get("question") or "").strip()
        if q and q.lower() not in seen_q:
            seen_q.add(q.lower())
            clarifications.append(
                {
                    "question": q,
                    "reason": miss.get("reason") or miss["requirement_description"],
                    "related_requirement_title": miss["requirement_title"],
                }
            )

    acceptance_criteria = unique_nonempty(
        [
            f"{item['requirement_title']}: verify testable completion before sign-off."
            for item in extracted["requirements"].get("functional", [])[:5]
        ]
    )

    raw_payload = {
        "project_summary": extracted["project_summary"],
        "requirements": extracted["requirements"],
        "ambiguities": ambiguities,
        "missing_requirements": extracted["missing_requirements"],
        "conflicts": conflicts,
        "clarification_questions": clarifications,
        "assumptions": extracted["assumptions"],
        "recommendations": extracted["recommendations"],
        "constraints": aux["constraints"],
        "dependencies": aux["dependencies"],
        "user_roles": aux["user_roles"],
        "risks": aux["risks"],
        "acceptance_criteria": acceptance_criteria,
    }
    return AIAnalysisPayload.model_validate(raw_payload)


def _validate_nonempty_ai_payload(raw: dict[str, Any]) -> AIAnalysisPayload:
    validated = AIAnalysisPayload.model_validate(raw)
    if validated.total_requirement_items() == 0:
        raise ValueError("AI provider returned zero extracted requirements.")
    return validated


def _describe_provider_error(provider: str, exc: Exception, model: str = "") -> str:
    if isinstance(exc, httpx.TimeoutException):
        return f"{provider} request timed out."
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        if code in (401, 403):
            return f"{provider} API key is invalid or unauthorized (HTTP {code})."
        if code == 404:
            return f"{provider} model '{model}' is unavailable or unsupported (HTTP 404)."
        if code == 429:
            return f"{provider} API quota or rate limit exceeded (HTTP 429)."
        if code == 503:
            return f"{provider} model '{model}' is temporarily unavailable due to high demand (HTTP 503)."
        if code == 400:
            return f"{provider} rejected the request payload or API key (HTTP 400)."
        return f"{provider} returned HTTP {code}."
    if isinstance(exc, httpx.HTTPError):
        return f"{provider} network error ({type(exc).__name__})."
    if isinstance(exc, (ValidationError, json.JSONDecodeError, ValueError, KeyError)):
        return f"{provider} returned an invalid structured JSON response."
    return f"{provider} analysis failed ({type(exc).__name__})."


def analyse_text_with_provider(text: str) -> tuple[AIAnalysisPayload, str, bool, Optional[str]]:
    """
    Runs requirement intelligence using the configured LLM provider if credentials are
    present. Falls back to the deterministic analyzer only when explicitly configured
    or when ALLOW_AI_FALLBACK is enabled, always returning transparent metadata.
    """
    settings = get_settings()
    provider_pref = settings.AI_PROVIDER.strip().lower()
    fallback_reason: Optional[str] = None

    if provider_pref in {"deterministic", "deterministic_fallback"}:
        return (
            _run_deterministic_analysis(text),
            "deterministic_fallback",
            True,
            "AI_PROVIDER is explicitly configured to deterministic_fallback.",
        )

    attempt_gemini = provider_pref == "gemini" or (
        provider_pref == "auto" and bool(settings.GEMINI_API_KEY.strip())
    )
    attempt_openai = provider_pref == "openai" or (
        provider_pref == "auto" and not attempt_gemini and bool(settings.OPENAI_API_KEY.strip())
    )

    if attempt_gemini:
        api_key = settings.GEMINI_API_KEY.strip()
        if not api_key:
            fallback_reason = "GEMINI_API_KEY is not configured."
        else:
            try:
                raw, actual_model = _run_with_retries(
                    lambda: _call_gemini(
                        text, api_key, settings.GEMINI_MODEL, settings.AI_TIMEOUT_SECONDS
                    ),
                    max_retries=settings.AI_MAX_RETRIES,
                    backoff_seconds=settings.AI_RETRY_BACKOFF_SECONDS,
                    is_test=(settings.ENVIRONMENT.strip().lower() == "test"),
                )
                validated = _validate_nonempty_ai_payload(raw)
                with _PROVIDER_HEALTH_LOCK:
                    _PROVIDER_HEALTH.update(
                        {"last_provider": f"gemini:{actual_model}", "last_status": "ok", "last_error": None}
                    )
                return validated, f"gemini:{actual_model}", False, None
            except Exception as exc:
                fallback_reason = _describe_provider_error("Gemini", exc, settings.GEMINI_MODEL)
                with _PROVIDER_HEALTH_LOCK:
                    _PROVIDER_HEALTH.update(
                        {"last_provider": f"gemini:{settings.GEMINI_MODEL}", "last_status": "error", "last_error": fallback_reason}
                    )
                logger.warning("Gemini analysis failed: %s", fallback_reason)

    elif attempt_openai:
        api_key = settings.OPENAI_API_KEY.strip()
        if not api_key:
            fallback_reason = "OPENAI_API_KEY is not configured."
        else:
            try:
                raw = _run_with_retries(
                    lambda: _call_openai_compatible(
                        text,
                        api_key,
                        settings.OPENAI_MODEL,
                        settings.OPENAI_BASE_URL,
                        settings.AI_TIMEOUT_SECONDS,
                    ),
                    max_retries=settings.AI_MAX_RETRIES,
                    backoff_seconds=settings.AI_RETRY_BACKOFF_SECONDS,
                    is_test=(settings.ENVIRONMENT.strip().lower() == "test"),
                )
                validated = _validate_nonempty_ai_payload(raw)
                with _PROVIDER_HEALTH_LOCK:
                    _PROVIDER_HEALTH.update(
                        {"last_provider": f"openai:{settings.OPENAI_MODEL}", "last_status": "ok", "last_error": None}
                    )
                return validated, f"openai:{settings.OPENAI_MODEL}", False, None
            except Exception as exc:
                fallback_reason = _describe_provider_error("OpenAI", exc, settings.OPENAI_MODEL)
                with _PROVIDER_HEALTH_LOCK:
                    _PROVIDER_HEALTH.update(
                        {"last_provider": f"openai:{settings.OPENAI_MODEL}", "last_status": "error", "last_error": fallback_reason}
                    )
                logger.warning("OpenAI analysis failed: %s", fallback_reason)

    else:
        fallback_reason = (
            "No AI provider credentials configured."
            if provider_pref == "auto"
            else f"Unsupported AI_PROVIDER '{provider_pref}'."
        )

    if not settings.ALLOW_AI_FALLBACK:
        raise AIProviderUnavailableError(
            fallback_reason or "AI analysis provider is unavailable."
        )

    with _PROVIDER_HEALTH_LOCK:
        _PROVIDER_HEALTH.update(
            {"last_provider": "deterministic_fallback", "last_status": "fallback", "last_error": fallback_reason}
        )
    logger.info("Using deterministic fallback for analysis: %s", fallback_reason)
    return _run_deterministic_analysis(text), "deterministic_fallback", True, fallback_reason


def _match_requirement_for_statement(
    statement: str,
    created_requirements: list[dict[str, Any]],
    req_by_source: dict[str, dict[str, Any]],
) -> Optional[dict[str, Any]]:
    low = statement.strip().lower()
    if not low:
        return None
    exact = req_by_source.get(low)
    if exact:
        return exact
    for req in created_requirements:
        src = req.get("source_reference")
        if src and (low in src.lower() or src.lower() in low):
            return req
        if low in req["requirement_description"].lower():
            return req
    return None


async def run_project_analysis(
    db: AsyncDatabase,
    project: dict[str, Any],
    content: str,
    conversation_id: Optional[int] = None,
    input_type: str = "text",
    *,
    mode: str = "safe_merge",
    confirm_replace: bool = False,
    user_id: Optional[int] = None,
) -> dict[str, Any]:
    if mode == "replace" and not confirm_replace:
        raise ValueError(
            "Replacing existing confirmed requirements requires explicit confirmation (confirm_replace=true)."
        )

    started = time.monotonic()
    project_id = project["id"]

    if conversation_id is not None:
        conversation = clean_doc(
            await db["conversations"].find_one({"id": conversation_id, "project_id": project_id})
        )
        if not conversation:
            raise ValueError("Specified conversation does not belong to this project.")
    else:
        conv_doc = ConversationDocument(
            id=await next_id(db, "conversations"),
            project_id=project_id,
            original_content=content,
            input_type=input_type,
            created_at=utc_now(),
        )
        conversation = await insert_doc(db, "conversations", conv_doc)

    payload, provider_label, is_fallback, fallback_reason = await asyncio.to_thread(
        analyse_text_with_provider, content
    )

    latest_run_list = await (
        db["analysis_runs"]
        .find({"project_id": project_id}, {"version_number": 1})
        .sort("version_number", DESCENDING)
        .limit(1)
        .to_list(length=1)
    )
    next_version = (int(latest_run_list[0]["version_number"]) if latest_run_list else 0) + 1

    conv_source = (
        f"Uploaded document: {conversation['source_filename']}"
        if conversation.get("input_type") == "document" and conversation.get("source_filename")
        else "Original client request"
    )

    def _build_evidence(item: AIRequirementItem, norm_status: str, is_missing: bool = False) -> dict[str, Optional[str]]:
        stmt = (item.original_statement or item.source_reference or "").strip() or None
        if is_missing:
            ev_source = (item.evidence_source or "Missing from client input").strip()
            reason_text = (item.classification_reason or item.reason or "Essential information omitted from client input.").strip()
            rec_q = (item.recommended_clarification_question or item.question or "").strip() or None
        elif norm_status == "assumption":
            ev_source = (item.evidence_source or f"Inferred from context ({conv_source})").strip()
            reason_text = (item.classification_reason or "Inferred by AI from project context without explicit client confirmation.").strip()
            rec_q = (item.recommended_clarification_question or item.question or "").strip() or None
        elif norm_status == "unclear":
            ev_source = (item.evidence_source or conv_source).strip()
            reason_text = (item.classification_reason or item.reason or "Mentioned by the client, but contains ambiguity or lacks measurable detail.").strip()
            rec_q = (item.recommended_clarification_question or item.question or "").strip() or None
        else:
            ev_source = (item.evidence_source or conv_source).strip()
            reason_text = (item.classification_reason or "Explicitly supported by the client statement.").strip()
            rec_q = (item.recommended_clarification_question or "").strip() or None
        return {
            "source_reference": stmt,
            "original_statement": stmt,
            "evidence_source": ev_source,
            "classification_reason": reason_text,
            "recommended_clarification_question": rec_q,
        }

    if mode == "preview":
        existing_confirmed_count = await db["requirements"].count_documents(
            {"project_id": project_id, "status": {"$in": ["confirmed", "validated"]}}
        )
        now = utc_now()
        preview_reqs: list[dict[str, Any]] = []
        idx = 1
        for default_type, items in (
            ("functional", payload.requirements.get("functional", [])),
            ("non_functional", payload.requirements.get("non_functional", [])),
            ("business", payload.requirements.get("business", [])),
        ):
            for item in items:
                req_type_norm = _normalize_req_type(item.requirement_type or default_type)
                status_norm = _normalize_status(item.status, req_type_norm)
                ev = _build_evidence(item, status_norm)
                preview_reqs.append(
                    {
                        "id": -idx,
                        "project_id": project_id,
                        "conversation_id": conversation["id"],
                        "requirement_title": item.requirement_title.strip(),
                        "requirement_description": item.requirement_description.strip(),
                        "requirement_type": req_type_norm,
                        "category": item.category.strip() or "Functional",
                        "priority": _normalize_priority(item.priority),
                        "confidence_score": float(item.confidence_score),
                        "status": status_norm,
                        **ev,
                        "acceptance_criteria": unique_nonempty(item.acceptance_criteria),
                        "manually_edited": False,
                        "created_at": now,
                        "updated_at": now,
                    }
                )
                idx += 1
        for miss in payload.missing_requirements:
            ev = _build_evidence(miss, "missing", is_missing=True)
            preview_reqs.append(
                {
                    "id": -idx,
                    "project_id": project_id,
                    "conversation_id": conversation["id"],
                    "requirement_title": miss.requirement_title.strip(),
                    "requirement_description": miss.requirement_description.strip(),
                    "requirement_type": _normalize_req_type(miss.requirement_type),
                    "category": miss.category.strip() or "Missing",
                    "priority": _normalize_priority(miss.priority),
                    "confidence_score": float(miss.confidence_score),
                    "status": "missing",
                    **ev,
                    "acceptance_criteria": unique_nonempty(miss.acceptance_criteria),
                    "manually_edited": False,
                    "created_at": now,
                    "updated_at": now,
                }
            )
            idx += 1

        preview_ambs = [
            {
                "id": -(i + 1),
                "project_id": project_id,
                "requirement_id": None,
                "ambiguous_statement": a.ambiguous_statement.strip(),
                "explanation": a.explanation.strip(),
                "suggested_clarification": a.suggested_clarification.strip(),
                "severity": _normalize_priority(a.severity),
                "resolution_status": "open",
                "created_at": now,
            }
            for i, a in enumerate(payload.ambiguities)
        ]
        preview_confs = [
            {
                "id": -(i + 1),
                "project_id": project_id,
                "requirement_id": None,
                "conflicting_statement": c.conflicting_statement.strip(),
                "explanation": c.explanation.strip(),
                "severity": _normalize_priority(c.severity),
                "resolution_status": "open",
                "created_at": now,
            }
            for i, c in enumerate(payload.conflicts)
        ]
        preview_qs = [
            {
                "id": -(i + 1),
                "project_id": project_id,
                "requirement_id": None,
                "question": q.question.strip(),
                "reason": q.reason.strip(),
                "answer": None,
                "status": "pending",
                "created_at": now,
                "updated_at": now,
            }
            for i, q in enumerate(payload.clarification_questions)
        ]
        preview_counts = {
            "confirmed": sum(1 for r in preview_reqs if r["status"] in {"confirmed", "validated"}),
            "unclear": sum(1 for r in preview_reqs if r["status"] == "unclear"),
            "missing": sum(1 for r in preview_reqs if r["status"] == "missing"),
            "assumption": sum(1 for r in preview_reqs if r["status"] == "assumption"),
            "pending_review": sum(1 for r in preview_reqs if r["status"] == "pending_review"),
        }
        assumptions = unique_nonempty(payload.assumptions)
        recommendations = unique_nonempty(payload.recommendations)
        constraints = unique_nonempty(payload.constraints)
        dependencies = unique_nonempty(payload.dependencies)
        user_roles = unique_nonempty(payload.user_roles)
        risks = unique_nonempty(payload.risks)
        acceptance_criteria = unique_nonempty(payload.acceptance_criteria)
        quality_metrics = _compute_quality_metrics(
            preview_reqs, preview_ambs, preview_confs
        )

        run_doc = AnalysisRunDocument(
            id=await next_id(db, "analysis_runs"),
            project_id=project_id,
            conversation_id=conversation["id"],
            provider=provider_label,
            is_fallback=is_fallback,
            mode="preview",
            version_number=next_version,
            summary=payload.project_summary,
            result_snapshot={
                "project_summary": payload.project_summary,
                "counts": preview_counts,
                "assumptions": assumptions,
                "recommendations": recommendations,
                "constraints": constraints,
                "dependencies": dependencies,
                "user_roles": user_roles,
                "risks": risks,
                "acceptance_criteria": acceptance_criteria,
                "quality_metrics": quality_metrics,
                "fallback_reason": fallback_reason,
                "mode": "preview",
            },
            created_at=now,
        )
        await insert_doc(db, "analysis_runs", run_doc)
        await record_activity(
            db,
            user_id=user_id,
            project_id=project_id,
            organization_id=project.get("organization_id"),
            action="analysis_previewed",
            entity_type="analysis_run",
            entity_id=run_doc.id,
            summary=f"Previewed analysis v{next_version} for '{project['project_name']}'.",
            metadata={"provider": provider_label, "is_fallback": is_fallback},
        )
        duration_ms = int((time.monotonic() - started) * 1000)
        _PROVIDER_HEALTH["last_duration_ms"] = duration_ms
        logger.info(
            "Analysis preview project_id=%s provider=%s is_fallback=%s duration_ms=%s",
            project_id,
            provider_label,
            is_fallback,
            duration_ms,
        )
        return {
            "project_id": project_id,
            "project_summary": payload.project_summary,
            "provider": provider_label,
            "is_fallback": is_fallback,
            "fallback_reason": fallback_reason,
            "mode": "preview",
            "preserved_confirmed_count": existing_confirmed_count,
            "requirements": preview_reqs,
            "ambiguities": preview_ambs,
            "conflicts": preview_confs,
            "clarification_questions": preview_qs,
            "assumptions": assumptions,
            "recommendations": recommendations,
            "constraints": constraints,
            "dependencies": dependencies,
            "user_roles": user_roles,
            "risks": risks,
            "acceptance_criteria": acceptance_criteria,
            "quality_metrics": quality_metrics,
            "counts": preview_counts,
        }

    preserved_requirements: list[dict[str, Any]] = []
    preserved_questions: list[dict[str, Any]] = []
    preserved_ambiguities: list[dict[str, Any]] = []
    preserved_conflicts: list[dict[str, Any]] = []

    if mode == "replace":
        await db["clarification_questions"].delete_many({"project_id": project_id})
        await db["ambiguities"].delete_many({"project_id": project_id})
        await db["conflicts"].delete_many({"project_id": project_id})
        await db["requirements"].delete_many({"project_id": project_id})
    else:
        preserved_requirements = [
            clean_doc(d)
            async for d in db["requirements"]
            .find(
                {
                    "project_id": project_id,
                    "$or": [
                        {"status": {"$in": ["confirmed", "validated", "pending_review"]}},
                        {"manually_edited": True},
                    ],
                }
            )
            .sort("id", ASCENDING)
        ]
        preserved_req_ids = [r["id"] for r in preserved_requirements]
        preserved_questions = [
            clean_doc(d)
            async for d in db["clarification_questions"]
            .find({"project_id": project_id, "status": {"$in": ["answered", "confirmed"]}})
            .sort("id", ASCENDING)
        ]
        preserved_ambiguities = [
            clean_doc(d)
            async for d in db["ambiguities"]
            .find({"project_id": project_id, "resolution_status": {"$in": ["resolved", "dismissed"]}})
            .sort("id", ASCENDING)
        ]
        preserved_conflicts = [
            clean_doc(d)
            async for d in db["conflicts"]
            .find({"project_id": project_id, "resolution_status": {"$in": ["resolved", "dismissed"]}})
            .sort("id", ASCENDING)
        ]

        await db["clarification_questions"].delete_many({"project_id": project_id, "status": "pending"})
        await db["ambiguities"].delete_many({"project_id": project_id, "resolution_status": "open"})
        await db["conflicts"].delete_many({"project_id": project_id, "resolution_status": "open"})
        if preserved_req_ids:
            await db["requirements"].delete_many(
                {"project_id": project_id, "id": {"$nin": preserved_req_ids}}
            )
        else:
            await db["requirements"].delete_many({"project_id": project_id})

    now = utc_now()
    created_requirements: list[dict[str, Any]] = list(preserved_requirements)
    preserved_id_set = {r["id"] for r in preserved_requirements}
    req_by_title: dict[str, dict[str, Any]] = {
        r["requirement_title"].strip().lower(): r for r in preserved_requirements
    }
    req_by_source: dict[str, dict[str, Any]] = {
        r["source_reference"].strip().lower(): r
        for r in preserved_requirements
        if r.get("source_reference")
    }

    all_buckets: list[tuple[str, list[AIRequirementItem]]] = [
        ("functional", payload.requirements.get("functional", [])),
        ("non_functional", payload.requirements.get("non_functional", [])),
        ("business", payload.requirements.get("business", [])),
    ]

    pending_reqs_specs: list[dict[str, Any]] = []
    seen_req_titles: set[str] = set(req_by_title.keys())
    for default_type, items in all_buckets:
        for item in items:
            title_key = item.requirement_title.strip().lower()
            if title_key in seen_req_titles:
                continue
            seen_req_titles.add(title_key)
            req_type_norm = _normalize_req_type(item.requirement_type or default_type)
            status_norm = _normalize_status(item.status, req_type_norm)
            ev = _build_evidence(item, status_norm)
            pending_reqs_specs.append(
                {
                    "title_key": title_key,
                    "requirement_title": item.requirement_title.strip(),
                    "requirement_description": item.requirement_description.strip(),
                    "requirement_type": req_type_norm,
                    "category": item.category.strip() or "Functional",
                    "priority": _normalize_priority(item.priority),
                    "confidence_score": float(item.confidence_score),
                    "status": status_norm,
                    **ev,
                    "acceptance_criteria": unique_nonempty(item.acceptance_criteria),
                }
            )
    for miss in payload.missing_requirements:
        title_key = miss.requirement_title.strip().lower()
        if title_key in seen_req_titles:
            continue
        seen_req_titles.add(title_key)
        ev = _build_evidence(miss, "missing", is_missing=True)
        pending_reqs_specs.append(
            {
                "title_key": title_key,
                "requirement_title": miss.requirement_title.strip(),
                "requirement_description": miss.requirement_description.strip(),
                "requirement_type": _normalize_req_type(miss.requirement_type),
                "category": miss.category.strip() or "Missing",
                "priority": _normalize_priority(miss.priority),
                "confidence_score": float(miss.confidence_score),
                "status": "missing",
                **ev,
                "acceptance_criteria": unique_nonempty(miss.acceptance_criteria),
            }
        )

    if pending_reqs_specs:
        first_req_id = await reserve_ids(db, "requirements", len(pending_reqs_specs))
        req_models = [
            RequirementDocument(
                id=first_req_id + idx,
                project_id=project_id,
                conversation_id=conversation["id"],
                requirement_title=spec["requirement_title"],
                requirement_description=spec["requirement_description"],
                requirement_type=spec["requirement_type"],
                category=spec["category"],
                priority=spec["priority"],
                confidence_score=spec["confidence_score"],
                status=spec["status"],
                source_reference=spec["source_reference"],
                original_statement=spec["original_statement"],
                evidence_source=spec["evidence_source"],
                classification_reason=spec["classification_reason"],
                recommended_clarification_question=spec["recommended_clarification_question"],
                acceptance_criteria=spec["acceptance_criteria"],
                created_at=now,
                updated_at=now,
            )
            for idx, spec in enumerate(pending_reqs_specs)
        ]
        inserted_reqs = await insert_docs(db, "requirements", req_models)
        for req in inserted_reqs:
            created_requirements.append(req)
            req_by_title[req["requirement_title"].strip().lower()] = req
            if req.get("source_reference"):
                req_by_source[req["source_reference"].strip().lower()] = req

    seen_ambiguities = {a["ambiguous_statement"].strip().lower() for a in preserved_ambiguities}
    created_ambiguities: list[dict[str, Any]] = list(preserved_ambiguities)
    pending_amb_specs: list[dict[str, Any]] = []
    req_status_updates: list[UpdateOne] = []
    for amb in payload.ambiguities:
        stmt_key = amb.ambiguous_statement.strip().lower()
        if stmt_key in seen_ambiguities:
            continue
        seen_ambiguities.add(stmt_key)
        matched_req = _match_requirement_for_statement(
            amb.ambiguous_statement, created_requirements, req_by_source
        )
        if (
            matched_req
            and is_fallback
            and matched_req["status"] == "confirmed"
            and matched_req["id"] not in preserved_id_set
        ):
            matched_req["status"] = "unclear"
            matched_req["classification_reason"] = amb.explanation.strip()
            matched_req["recommended_clarification_question"] = (
                matched_req.get("recommended_clarification_question") or amb.suggested_clarification.strip() or None
            )
            req_status_updates.append(
                UpdateOne(
                    {"id": matched_req["id"]},
                    {
                        "$set": {
                            "status": "unclear",
                            "classification_reason": matched_req["classification_reason"],
                            "recommended_clarification_question": matched_req["recommended_clarification_question"],
                            "updated_at": now,
                        }
                    },
                )
            )
        pending_amb_specs.append(
            {
                "requirement_id": matched_req["id"] if matched_req else None,
                "ambiguous_statement": amb.ambiguous_statement.strip(),
                "explanation": amb.explanation.strip(),
                "suggested_clarification": amb.suggested_clarification.strip(),
                "severity": _normalize_priority(amb.severity),
            }
        )

    if req_status_updates:
        await db["requirements"].bulk_write(req_status_updates)
    if pending_amb_specs:
        first_amb_id = await reserve_ids(db, "ambiguities", len(pending_amb_specs))
        amb_models = [
            AmbiguityDocument(
                id=first_amb_id + idx,
                project_id=project_id,
                requirement_id=spec["requirement_id"],
                ambiguous_statement=spec["ambiguous_statement"],
                explanation=spec["explanation"],
                suggested_clarification=spec["suggested_clarification"],
                severity=spec["severity"],
                resolution_status="open",
                created_at=now,
            )
            for idx, spec in enumerate(pending_amb_specs)
        ]
        created_ambiguities.extend(await insert_docs(db, "ambiguities", amb_models))

    seen_conflicts = {c["conflicting_statement"].strip().lower() for c in preserved_conflicts}
    created_conflicts: list[dict[str, Any]] = list(preserved_conflicts)
    pending_conf_specs: list[dict[str, Any]] = []
    for conf in payload.conflicts:
        conf_key = conf.conflicting_statement.strip().lower()
        if conf_key in seen_conflicts:
            continue
        seen_conflicts.add(conf_key)
        pending_conf_specs.append(
            {
                "conflicting_statement": conf.conflicting_statement.strip(),
                "explanation": conf.explanation.strip(),
                "severity": _normalize_priority(conf.severity),
            }
        )
    if pending_conf_specs:
        first_conf_id = await reserve_ids(db, "conflicts", len(pending_conf_specs))
        conf_models = [
            ConflictDocument(
                id=first_conf_id + idx,
                project_id=project_id,
                requirement_id=None,
                conflicting_statement=spec["conflicting_statement"],
                explanation=spec["explanation"],
                severity=spec["severity"],
                resolution_status="open",
                created_at=now,
            )
            for idx, spec in enumerate(pending_conf_specs)
        ]
        created_conflicts.extend(await insert_docs(db, "conflicts", conf_models))

    created_questions: list[dict[str, Any]] = list(preserved_questions)
    seen_questions: set[str] = {q["question"].strip().lower() for q in preserved_questions}
    pending_question_specs: list[dict[str, Any]] = []
    for cq in payload.clarification_questions:
        q_text = cq.question.strip()
        if not q_text or q_text.lower() in seen_questions:
            continue
        seen_questions.add(q_text.lower())

        linked_req: Optional[dict[str, Any]] = None
        if cq.related_requirement_title:
            linked_req = req_by_title.get(cq.related_requirement_title.strip().lower())
        if linked_req is None:
            linked_req = next(
                (r for r in created_requirements if r["status"] in {"unclear", "missing"}),
                None,
            )
        pending_question_specs.append(
            {
                "requirement_id": linked_req["id"] if linked_req else None,
                "question": q_text,
                "reason": cq.reason.strip(),
            }
        )
    if pending_question_specs:
        first_q_id = await reserve_ids(db, "clarification_questions", len(pending_question_specs))
        q_models = [
            ClarificationQuestionDocument(
                id=first_q_id + idx,
                project_id=project_id,
                requirement_id=spec["requirement_id"],
                question=spec["question"],
                reason=spec["reason"],
                status="pending",
                created_at=now,
                updated_at=now,
            )
            for idx, spec in enumerate(pending_question_specs)
        ]
        created_questions.extend(await insert_docs(db, "clarification_questions", q_models))

    counts = {
        "confirmed": sum(1 for r in created_requirements if r["status"] in {"confirmed", "validated"}),
        "unclear": sum(1 for r in created_requirements if r["status"] == "unclear"),
        "missing": sum(1 for r in created_requirements if r["status"] == "missing"),
        "assumption": sum(1 for r in created_requirements if r["status"] == "assumption"),
        "pending_review": sum(1 for r in created_requirements if r["status"] == "pending_review"),
    }

    assumptions = unique_nonempty(payload.assumptions)
    recommendations = unique_nonempty(payload.recommendations)
    constraints = unique_nonempty(payload.constraints)
    dependencies = unique_nonempty(payload.dependencies)
    user_roles = unique_nonempty(payload.user_roles)
    risks = unique_nonempty(payload.risks)
    acceptance_criteria = unique_nonempty(payload.acceptance_criteria)
    quality_metrics = _compute_quality_metrics(
        created_requirements, created_ambiguities, created_conflicts
    )
    new_project_status = "clarifying" if (counts["unclear"] + counts["missing"]) > 0 else "analysed"
    await db["projects"].update_one(
        {"id": project_id},
        {"$set": {"project_status": new_project_status, "updated_at": now}},
    )

    snapshot = {
        "project_summary": payload.project_summary,
        "counts": counts,
        "assumptions": assumptions,
        "recommendations": recommendations,
        "constraints": constraints,
        "dependencies": dependencies,
        "user_roles": user_roles,
        "risks": risks,
        "acceptance_criteria": acceptance_criteria,
        "quality_metrics": quality_metrics,
        "fallback_reason": fallback_reason,
        "mode": mode,
        "preserved_confirmed_count": len(preserved_requirements),
        "ambiguities_count": len(created_ambiguities),
        "conflicts_count": len(created_conflicts),
        "clarifications_count": len(created_questions),
    }

    run_doc = AnalysisRunDocument(
        id=await next_id(db, "analysis_runs"),
        project_id=project_id,
        conversation_id=conversation["id"],
        provider=provider_label,
        is_fallback=is_fallback,
        mode=mode,
        version_number=next_version,
        summary=payload.project_summary,
        result_snapshot=snapshot,
        created_at=now,
    )
    await insert_doc(db, "analysis_runs", run_doc)
    await record_activity(
        db,
        user_id=user_id,
        project_id=project_id,
        organization_id=project.get("organization_id"),
        action="analysis_completed",
        entity_type="analysis_run",
        entity_id=run_doc.id,
        summary=f"Completed analysis v{next_version} ({mode}) with {len(created_requirements)} requirements.",
        metadata={"provider": provider_label, "mode": mode, "is_fallback": is_fallback},
    )

    duration_ms = int((time.monotonic() - started) * 1000)
    with _PROVIDER_HEALTH_LOCK:
        _PROVIDER_HEALTH["last_duration_ms"] = duration_ms
    logger.info(
        "Analysis complete project_id=%s provider=%s is_fallback=%s mode=%s version=%s duration_ms=%s",
        project_id,
        provider_label,
        is_fallback,
        mode,
        next_version,
        duration_ms,
    )

    return {
        "project_id": project_id,
        "project_summary": payload.project_summary,
        "provider": provider_label,
        "is_fallback": is_fallback,
        "fallback_reason": fallback_reason,
        "mode": mode,
        "preserved_confirmed_count": len(preserved_requirements),
        "requirements": created_requirements,
        "ambiguities": created_ambiguities,
        "conflicts": created_conflicts,
        "clarification_questions": created_questions,
        "assumptions": assumptions,
        "recommendations": recommendations,
        "constraints": constraints,
        "dependencies": dependencies,
        "user_roles": user_roles,
        "risks": risks,
        "acceptance_criteria": acceptance_criteria,
        "quality_metrics": quality_metrics,
        "counts": counts,
    }
