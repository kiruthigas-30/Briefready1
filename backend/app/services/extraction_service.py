import re
from typing import Any


def split_sentences(text: str) -> list[str]:
    raw = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    return [s.strip() for s in raw if s and len(s.strip()) > 3]


def _extract_clause_title(sentence: str, max_words: int = 8) -> str:
    cleaned = re.sub(r"^[\-\*\d\.\)\s]+", "", sentence).strip()
    words = cleaned.split()
    title = " ".join(words[:max_words]).rstrip(".,;:")
    if len(words) > max_words:
        title += "..."
    return title[:220] or "Project requirement"


def deterministic_extract_requirements(text: str) -> dict[str, Any]:
    """
    Deterministic baseline requirement extractor used only when no external LLM
    provider is configured or reachable.
    """
    sentences = split_sentences(text)
    lowered_all = text.lower()

    functional: list[dict[str, Any]] = []
    non_functional: list[dict[str, Any]] = []
    business: list[dict[str, Any]] = []
    assumptions: list[str] = []
    missing: list[dict[str, Any]] = []
    recommendations: list[str] = []

    nfr_keywords = (
        "fast", "quickly", "performance", "load", "latency", "uptime", "scalable",
        "scale", "secure", "security", "encryption", "ssl", "gdpr", "hipaa",
        "mobile-friendly", "responsive", "accessible", "accessibility", "concurrent",
        "availability", "reliable", "reliability",
    )
    business_keywords = (
        "budget", "cost", "revenue", "pricing", "subscription", "launch", "deadline",
        "asap", "timeline", "roi", "brand", "market", "business", "conversion",
    )
    constraint_keywords = ("must use", "only", "cannot", "budget is", "deadline is", "hosted on", "postgres", "aws")

    for sentence in sentences:
        low = sentence.lower()
        req_type = "functional"
        category = "Functional"
        priority = "medium"
        confidence = 0.78
        status = "confirmed"

        if any(k in low for k in nfr_keywords):
            req_type = "non_functional"
            category = "Non-functional"
            priority = "high" if any(k in low for k in ("secure", "security", "fast", "mobile")) else "medium"
        elif any(k in low for k in business_keywords):
            req_type = "business"
            category = "Commercial" if ("budget" in low or "cost" in low) else "Timeline"
            priority = "high"
        elif any(k in low for k in constraint_keywords):
            req_type = "technical_constraint"
            category = "Constraint"

        matched_vague = [
            vague
            for vague in (
                "not sure", "maybe", "probably", "asap", "fast", "quickly",
                "modern", "many users", "user-friendly", "etc", "flexible",
            )
            if vague in low
        ]
        if matched_vague:
            status = "unclear"
            confidence = 0.52
            classification_reason = (
                f"Client mentioned this need, but used ambiguous/unbounded phrasing ({', '.join(matched_vague)})."
            )
            rec_question = f"Can you specify exact measurable expectations or scope for '{_extract_clause_title(sentence)}'?"
        else:
            classification_reason = "Explicitly stated by the client in the source request."
            rec_question = None

        item = {
            "requirement_title": _extract_clause_title(sentence),
            "requirement_description": sentence,
            "requirement_type": req_type,
            "category": category,
            "priority": priority,
            "confidence_score": confidence,
            "status": status,
            "source_reference": sentence,
            "original_statement": sentence,
            "classification_reason": classification_reason,
            "recommended_clarification_question": rec_question,
        }

        if req_type == "non_functional":
            non_functional.append(item)
        elif req_type in {"business", "technical_constraint"}:
            business.append(item)
        else:
            functional.append(item)

    # Identify common missing requirements based on domain cues
    if any(w in lowered_all for w in ("payment", "pay", "checkout", "purchase", "buy", "stripe", "paypal")):
        if not any(g in lowered_all for g in ("stripe", "paypal", "razorpay", "adyen", "braintree", "square")):
            missing.append(
                {
                    "requirement_title": "Preferred payment gateway",
                    "requirement_description": "Payments are requested, but no payment provider, supported currencies, or fee/settlement model is specified.",
                    "requirement_type": "functional",
                    "category": "Integration",
                    "priority": "high",
                    "confidence_score": 0.45,
                    "status": "missing",
                    "source_reference": None,
                    "original_statement": None,
                    "classification_reason": "Payment capability is requested, but gateway provider and currency rules are missing from client input.",
                    "recommended_clarification_question": "Which payment gateway provider do you prefer?",
                    "question": "Which payment gateway provider do you prefer?",
                    "reason": "Payment provider selection directly determines API integration scope, compliance, and checkout UX.",
                }
            )
        if "refund" not in lowered_all and "return" not in lowered_all:
            recommendations.append("Consider defining refund, cancellation, and return workflow rules.")
        if "order tracking" not in lowered_all and "shipping" not in lowered_all:
            recommendations.append("Consider clarifying order status tracking and shipping notification expectations.")

    if any(w in lowered_all for w in ("e-commerce", "shopping", "store", "register", "admin", "account", "login")):
        if not any(w in lowered_all for w in ("role", "permission", "rbac", "admin", "moderator")):
            missing.append(
                {
                    "requirement_title": "User roles and access control",
                    "requirement_description": "User accounts are referenced without defining distinct permission levels or administrative controls.",
                    "requirement_type": "non_functional",
                    "category": "Security",
                    "priority": "high",
                    "confidence_score": 0.45,
                    "status": "missing",
                    "source_reference": None,
                    "original_statement": None,
                    "classification_reason": "Authentication or user accounts are mentioned, but authorization roles and permission boundaries are missing.",
                    "recommended_clarification_question": "What user roles exist and what permissions should each role have?",
                    "question": "What user roles exist and what permissions should each role have?",
                    "reason": "Access boundaries must be established before designing data models and authorization guards.",
                }
            )

    if not any(w in lowered_all for w in ("budget", "$", "usd", "inr", "eur", "cost")):
        missing.append(
            {
                "requirement_title": "Project budget range",
                "requirement_description": "No budget or cost ceiling is specified, preventing informed scope and build-vs-buy trade-offs.",
                "requirement_type": "business",
                "category": "Commercial",
                "priority": "medium",
                "confidence_score": 0.4,
                "status": "missing",
                "source_reference": None,
                "original_statement": None,
                "classification_reason": "Commercial budget constraints were omitted from the client request.",
                "recommended_clarification_question": "What is the target budget range or commercial constraint for this release?",
                "question": "What is the target budget range or commercial constraint for this release?",
                "reason": "Budget clarity guides prioritization between MVP features and nice-to-have integrations.",
            }
        )

    if not any(w in lowered_all for w in ("deadline", "date", "week", "month", "q1", "q2", "q3", "q4", "january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")):
        if "asap" not in lowered_all:
            missing.append(
                {
                    "requirement_title": "Target delivery timeline",
                    "requirement_description": "No launch date or milestone schedule is stated in the request.",
                    "requirement_type": "business",
                    "category": "Timeline",
                    "priority": "medium",
                    "confidence_score": 0.4,
                    "status": "missing",
                    "source_reference": None,
                    "original_statement": None,
                    "classification_reason": "Target delivery timeline and launch milestones were not provided in the request.",
                    "recommended_clarification_question": "What is your target launch date or milestone schedule?",
                    "question": "What is your target launch date or milestone schedule?",
                    "reason": "Delivery dates anchor sprint planning and MVP scope decisions.",
                }
            )

    if "mobile-friendly" in lowered_all or "responsive" in lowered_all:
        assumptions.append("The solution is assumed to be a responsive web application unless native mobile apps are explicitly requested.")
    if "admin" in lowered_all:
        assumptions.append("Admin capabilities are assumed to live in a role-protected management interface.")

    summary = sentences[0] if sentences else text[:200]
    return {
        "project_summary": summary,
        "requirements": {
            "functional": functional,
            "non_functional": non_functional,
            "business": business,
        },
        "missing_requirements": missing,
        "assumptions": assumptions,
        "recommendations": recommendations,
    }
