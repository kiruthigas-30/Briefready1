from typing import Any

from app.services.extraction_service import split_sentences

CONFLICT_RULES: list[tuple[tuple[str, ...], tuple[str, ...], str]] = [
    (
        ("must register before", "account required", "must sign up", "no guest", "login required before"),
        ("without creating an account", "guest checkout", "without registering", "no registration"),
        "Mandatory account registration conflicts with allowing anonymous or guest checkout. Clarify whether guest checkout should be enabled alongside optional accounts.",
    ),
    (
        ("web only", "browser only", "no mobile app"),
        ("native ios", "native android", "mobile app"),
        "A web-only scope conflicts with native mobile application expectations.",
    ),
    (
        ("offline", "without internet", "work offline"),
        ("real-time sync", "live streaming", "always online"),
        "Full offline operation may conflict with strict real-time connectivity requirements unless offline queuing and conflict resolution are scoped.",
    ),
    (
        ("free for all", "completely free", "no cost to users"),
        ("paid subscription", "charge users", "monthly fee", "paywall"),
        "Free access expectations conflict with paid subscription or paywall monetization unless a freemium tier is intended.",
    ),
]


def deterministic_detect_conflicts(text: str) -> list[dict[str, Any]]:
    sentences = split_sentences(text)
    lowered_sentences = [(s, s.lower()) for s in sentences]
    conflicts: list[dict[str, Any]] = []

    for group_a, group_b, explanation in CONFLICT_RULES:
        match_a = next((orig for orig, low in lowered_sentences if any(k in low for k in group_a)), None)
        match_b = next((orig for orig, low in lowered_sentences if any(k in low for k in group_b)), None)
        if match_a and match_b:
            conflicts.append(
                {
                    "conflicting_statement": f'"{match_a}" vs. "{match_b}"',
                    "explanation": explanation,
                    "severity": "high",
                }
            )

    return conflicts
