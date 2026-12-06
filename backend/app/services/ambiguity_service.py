from typing import Any

from app.services.extraction_service import split_sentences

AMBIGUITY_PATTERNS: list[tuple[tuple[str, ...], str, str, str]] = [
    (
        ("fast", "quickly", "high performance", "low latency", "snappy"),
        "The performance expectation is subjective and has no measurable threshold.",
        "What is the target maximum page-load or API response time under normal load?",
        "high",
    ),
    (
        ("asap", "soon as possible", "urgently", "right away"),
        "Urgency is expressed without a concrete calendar date or milestone.",
        "What is the exact target launch date or key milestone deadline?",
        "high",
    ),
    (
        ("many users", "lots of users", "scalable", "high traffic", "large scale"),
        "Expected concurrency and traffic volume are not quantified.",
        "How many concurrent users and peak requests should the system support?",
        "high",
    ),
    (
        ("modern", "clean design", "user-friendly", "nice ui", "sleek", "intuitive"),
        "Visual style and UX expectations are subjective without brand guidelines or references.",
        "Do you have brand guidelines, design tokens, or reference applications to follow?",
        "medium",
    ),
    (
        ("not sure", "maybe", "might need", "undecided", "possibly", "whether"),
        "The client expressed uncertainty about whether this capability is in scope.",
        "Should this capability be included in the initial release or deferred to a later phase?",
        "high",
    ),
    (
        ("secure", "security", "safe"),
        "Security is requested without specifying compliance standards, auth policies, or data protections.",
        "Are there specific security standards (e.g., MFA, PCI-DSS, GDPR, audit logs) required?",
        "medium",
    ),
]


def deterministic_detect_ambiguities(text: str) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    seen_statements: set[str] = set()

    for sentence in split_sentences(text):
        low = sentence.lower()
        for keywords, explanation, clarification, severity in AMBIGUITY_PATTERNS:
            if any(kw in low for kw in keywords):
                key = f"{sentence.lower()}::{clarification}"
                if key in seen_statements:
                    continue
                seen_statements.add(key)
                findings.append(
                    {
                        "ambiguous_statement": sentence,
                        "explanation": explanation,
                        "suggested_clarification": clarification,
                        "severity": severity,
                    }
                )
    return findings
