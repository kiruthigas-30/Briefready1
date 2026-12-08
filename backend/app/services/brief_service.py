from io import BytesIO
from pathlib import Path
from typing import Any, Optional
from xml.sax.saxutils import escape

import reportlab
from docx import Document as DocxDocument
from fastapi import HTTPException, status
from pymongo import ASCENDING, DESCENDING
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer

from app.database.models import (
    BriefVersionDocument,
    ProjectBriefDocument,
    clean_doc,
    insert_doc,
    next_id,
    utc_now,
)
from app.schemas.brief import ProjectBriefUpdate
from app.services.activity_service import record_activity
from app.utils.validators import unique_nonempty

BRIEF_SECTIONS: tuple[tuple[str, str, str], ...] = (
    ("project_overview", "1. Project Overview", "text"),
    ("executive_summary", "2. Executive Summary", "text"),
    ("problem_statement", "3. Problem Statement", "text"),
    ("project_objectives", "4. Project Objectives", "list"),
    ("target_users", "5. Target Users", "list"),
    ("scope", "6. Project Scope", "list"),
    ("out_of_scope", "7. Out-of-Scope / Deferred", "list"),
    ("functional_requirements", "8. Functional Requirements", "list"),
    ("non_functional_requirements", "9. Non-Functional Requirements", "list"),
    ("acceptance_criteria", "10. Acceptance Criteria", "list"),
    ("implementation_considerations", "11. Implementation Considerations", "list"),
    ("assumptions", "12. Assumptions", "list"),
    ("constraints", "13. Constraints", "list"),
    ("dependencies", "14. Dependencies", "list"),
    ("unresolved_questions", "15. Unresolved Questions", "list"),
    ("risks_and_recommendations", "16. Risks & Recommendations", "list"),
)
BRIEF_SECTION_KEYS = {key for key, _, _ in BRIEF_SECTIONS}
TEXT_SECTION_KEYS = {key for key, _, kind in BRIEF_SECTIONS if kind == "text"}

_FONT_FAMILY_REGISTERED = False


def _ensure_pdf_fonts() -> tuple[str, str]:
    global _FONT_FAMILY_REGISTERED
    if _FONT_FAMILY_REGISTERED:
        return "Vera", "VeraBd"
    font_dir = Path(reportlab.__file__).resolve().parent / "fonts"
    normal = font_dir / "Vera.ttf"
    bold = font_dir / "VeraBd.ttf"
    italic = font_dir / "VeraIt.ttf"
    bold_italic = font_dir / "VeraBI.ttf"
    if normal.exists() and bold.exists():
        pdfmetrics.registerFont(TTFont("Vera", str(normal)))
        pdfmetrics.registerFont(TTFont("VeraBd", str(bold)))
        if italic.exists():
            pdfmetrics.registerFont(TTFont("VeraIt", str(italic)))
        if bold_italic.exists():
            pdfmetrics.registerFont(TTFont("VeraBI", str(bold_italic)))
        registerFontFamily(
            "Vera",
            normal="Vera",
            bold="VeraBd",
            italic="VeraIt" if italic.exists() else "Vera",
            boldItalic="VeraBI" if bold_italic.exists() else "VeraBd",
        )
        _FONT_FAMILY_REGISTERED = True
        return "Vera", "VeraBd"
    return "Helvetica", "Helvetica-Bold"


class _NumberedCanvas(canvas.Canvas):
    def __init__(self, *args: Any, header_label: str = "", font_name: str = "Vera", **kwargs: Any):
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict[str, Any]] = []
        self._header_label = header_label
        self._font_name = font_name

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_chrome(total_pages)
            super().showPage()
        super().save()

    def _draw_chrome(self, total_pages: int) -> None:
        width, height = LETTER
        self.saveState()
        self.setFont(self._font_name, 8)
        self.setFillColor(colors.HexColor("#6B7280"))
        if self._header_label and self._pageNumber > 1:
            self.drawString(48, height - 28, self._header_label[:95])
        self.drawRightString(width - 48, 26, f"Page {self._pageNumber} of {total_pages}")
        self.drawString(48, 26, "BriefReady Project Brief")
        self.restoreState()


def _compute_incomplete_sections(fields: dict[str, Any]) -> list[str]:
    incomplete: list[str] = []
    for key, _, kind in BRIEF_SECTIONS:
        val = fields.get(key)
        if kind == "text":
            if not isinstance(val, str) or not val.strip():
                incomplete.append(key)
        else:
            if not isinstance(val, list) or len([item for item in val if str(item).strip()]) == 0:
                incomplete.append(key)
    return incomplete


def _brief_to_snapshot(brief: dict[str, Any]) -> dict[str, Any]:
    snap: dict[str, Any] = {}
    for key, _, kind in BRIEF_SECTIONS:
        if kind == "text":
            snap[key] = brief.get(key) or ""
        else:
            snap[key] = list(brief.get(key) or [])
    snap["generated_by"] = brief.get("generated_by", "deterministic_fallback")
    snap["version"] = int(brief.get("version") or 1)
    snap["approval_status"] = brief.get("approval_status", "draft")
    return snap


async def _record_brief_version(
    db: AsyncDatabase,
    brief: dict[str, Any],
    *,
    change_note: str,
    created_by_user_id: Optional[int] = None,
) -> dict[str, Any]:
    for attempt in range(3):
        latest = await (
            db["brief_versions"]
            .find({"project_id": brief["project_id"]}, {"version_number": 1})
            .sort("version_number", DESCENDING)
            .limit(1)
            .to_list(length=1)
        )
        max_ver = int(latest[0]["version_number"]) if latest else 0
        doc = BriefVersionDocument(
            id=await next_id(db, "brief_versions"),
            project_id=brief["project_id"],
            brief_id=brief["id"],
            version_number=max_ver + 1,
            change_note=change_note[:255],
            created_by_user_id=created_by_user_id,
            snapshot=_brief_to_snapshot(brief),
            created_at=utc_now(),
        )
        try:
            return await insert_doc(db, "brief_versions", doc)
        except DuplicateKeyError:
            if attempt == 2:
                raise
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="Concurrent brief update conflict. Please try again.",
    )


async def _upsert_project_brief(
    db: AsyncDatabase,
    project_id: int,
    fields: dict[str, Any],
    created_at,
) -> dict[str, Any]:
    existing_brief = clean_doc(await db["project_briefs"].find_one({"project_id": project_id}))
    if existing_brief is None:
        doc = ProjectBriefDocument(
            id=await next_id(db, "project_briefs"),
            project_id=project_id,
            generated_at=created_at,
            **fields,
        )
        try:
            return await insert_doc(db, "project_briefs", doc)
        except DuplicateKeyError:
            existing_brief = clean_doc(await db["project_briefs"].find_one({"project_id": project_id}))
            if existing_brief is None:
                raise

    await db["project_briefs"].update_one({"id": existing_brief["id"]}, {"$set": fields})
    return clean_doc(await db["project_briefs"].find_one({"id": existing_brief["id"]})) or {
        **existing_brief,
        **fields,
    }


async def _build_generated_fields(db: AsyncDatabase, project: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    project_id = project["id"]
    requirements = [
        clean_doc(d)
        async for d in db["requirements"].find({"project_id": project_id}).sort("id", ASCENDING)
    ]
    ambiguities = [clean_doc(d) async for d in db["ambiguities"].find({"project_id": project_id})]
    conflicts = [clean_doc(d) async for d in db["conflicts"].find({"project_id": project_id})]
    questions = [
        clean_doc(d) async for d in db["clarification_questions"].find({"project_id": project_id})
    ]
    latest_runs = await (
        db["analysis_runs"]
        .find({"project_id": project_id})
        .sort("created_at", DESCENDING)
        .limit(1)
        .to_list(length=1)
    )
    latest_run = clean_doc(latest_runs[0]) if latest_runs else None
    latest_convs = await (
        db["conversations"]
        .find({"project_id": project_id})
        .sort("created_at", DESCENDING)
        .limit(1)
        .to_list(length=1)
    )
    latest_conversation = clean_doc(latest_convs[0]) if latest_convs else None

    confirmed = [r for r in requirements if r["status"] in {"confirmed", "validated"}]
    unresolved_reqs = [r for r in requirements if r["status"] in {"unclear", "missing", "pending_review"}]

    functional = [
        f"{r['requirement_title']}: {r['requirement_description']}"
        for r in confirmed
        if r["requirement_type"] in {"functional", "user"}
    ]
    non_functional = [
        f"{r['requirement_title']}: {r['requirement_description']}"
        for r in confirmed
        if r["requirement_type"] == "non_functional"
    ]
    snapshot = latest_run.get("result_snapshot", {}) if latest_run else {}
    constraints = unique_nonempty(
        [
            f"{r['requirement_title']}: {r['requirement_description']}"
            for r in requirements
            if r["requirement_type"] in {"technical_constraint", "business"}
            and r["status"] in {"confirmed", "validated"}
        ]
        + list(snapshot.get("constraints") or [])
    )
    assumptions = unique_nonempty(
        list(snapshot.get("assumptions") or [])
        + [r["requirement_description"] for r in requirements if r["requirement_type"] == "assumption"]
    )
    recommendations = unique_nonempty(snapshot.get("recommendations") or [])

    acceptance_criteria = unique_nonempty(
        [
            f"{r['requirement_title']}: {crit}"
            for r in confirmed
            for crit in (r.get("acceptance_criteria") or [])
        ]
        + list(snapshot.get("acceptance_criteria") or [])
    )
    if not acceptance_criteria and confirmed:
        acceptance_criteria = [
            f"{r['requirement_title']} satisfies the agreed behavior with automated verification."
            for r in confirmed[:5]
        ]

    unresolved_questions = unique_nonempty(
        [q["question"] for q in questions if q["status"] == "pending"]
        + [f"Pending review: {r['requirement_title']}" for r in unresolved_reqs if r["status"] == "pending_review"]
        + [
            f"Unresolved requirement ({r['status']}): {r['requirement_title']}"
            for r in unresolved_reqs
            if r["status"] != "pending_review"
        ]
    )

    risks = unique_nonempty(
        [
            f"Conflict: {c['conflicting_statement']} — {c['explanation']}"
            for c in conflicts
            if c["resolution_status"] == "open"
        ]
        + [
            f"Ambiguity ({a['severity']}): {a['ambiguous_statement']} — {a['explanation']}"
            for a in ambiguities
            if a["resolution_status"] == "open"
        ]
        + list(snapshot.get("risks") or [])
        + recommendations
    )

    overview = (
        (latest_run["summary"] if latest_run and latest_run.get("summary") else None)
        or project.get("project_description")
        or (
            latest_conversation["original_content"][:300]
            if latest_conversation
            else project["project_name"]
        )
    )
    executive_summary = (
        f"Project '{project['project_name']}' currently has {len(confirmed)} confirmed requirement(s) "
        f"and {len(unresolved_reqs)} item(s) requiring clarification or confirmation."
    )
    problem_statement = (
        project.get("project_description", "").strip()
        or "Convert unstructured stakeholder notes into an unambiguous, agreed delivery scope before build."
    )
    objectives = unique_nonempty([r["requirement_title"] for r in confirmed[:5]]) or [
        f"Deliver core scope for {project['project_name']}."
    ]
    target_users = unique_nonempty(list(snapshot.get("user_roles") or [])) or [
        "End Users / Customers",
        "Project Stakeholders / Administrators",
    ]
    scope = unique_nonempty([r["requirement_title"] for r in confirmed])
    out_of_scope = [f"Deferred pending decision: {r['requirement_title']}" for r in unresolved_reqs]
    dependencies = unique_nonempty(
        [
            r["requirement_title"]
            for r in requirements
            if r["category"].lower() in {"integration", "commercial", "timeline"}
        ]
        + list(snapshot.get("dependencies") or [])
    )
    implementation_considerations = unique_nonempty(
        non_functional[:4]
        + [f"Respect constraint: {c}" for c in constraints[:3]]
        + [f"Coordinate dependency: {d}" for d in dependencies[:3]]
        + ["Validate role-based access control and audit logging prior to release."]
    )
    generated_by = latest_run["provider"] if latest_run else "deterministic_fallback"

    fields: dict[str, Any] = {
        "project_overview": overview,
        "executive_summary": executive_summary,
        "problem_statement": problem_statement,
        "project_objectives": objectives,
        "target_users": target_users,
        "scope": scope,
        "out_of_scope": out_of_scope,
        "functional_requirements": functional,
        "non_functional_requirements": non_functional,
        "acceptance_criteria": acceptance_criteria,
        "implementation_considerations": implementation_considerations,
        "assumptions": assumptions,
        "constraints": constraints,
        "dependencies": dependencies,
        "unresolved_questions": unresolved_questions,
        "risks_and_recommendations": risks,
        "generated_by": generated_by,
    }
    return fields, confirmed, unresolved_reqs


async def generate_project_brief(
    db: AsyncDatabase,
    project: dict[str, Any],
    *,
    preserve_manual_edits: bool = True,
    actor_user_id: Optional[int] = None,
) -> dict[str, Any]:
    project_id = project["id"]
    fields, confirmed, unresolved_reqs = await _build_generated_fields(db, project)
    existing_brief = clean_doc(await db["project_briefs"].find_one({"project_id": project_id}))
    now = utc_now()

    edited_sections = list(existing_brief.get("edited_sections") or []) if (existing_brief and preserve_manual_edits) else []
    section_sources: dict[str, str] = {}
    for key, _, _ in BRIEF_SECTIONS:
        if existing_brief and preserve_manual_edits and key in edited_sections and key in existing_brief:
            fields[key] = existing_brief[key]
            section_sources[key] = "edited"
        else:
            section_sources[key] = "generated"

    next_version = int((existing_brief or {}).get("version") or 0) + 1
    fields["edited_sections"] = unique_nonempty(edited_sections)
    fields["section_sources"] = section_sources
    fields["incomplete_sections"] = _compute_incomplete_sections(fields)
    fields["approval_status"] = "draft"
    fields["approved_at"] = None
    fields["approved_by_user_id"] = None
    fields["version"] = next_version
    fields["updated_at"] = now

    brief = await _upsert_project_brief(db, project_id, fields, now)

    if len(unresolved_reqs) == 0 and len(confirmed) > 0:
        await db["projects"].update_one(
            {"id": project_id, "project_status": {"$ne": "archived"}},
            {"$set": {"project_status": "brief_ready", "updated_at": now}},
        )

    await _record_brief_version(
        db,
        brief,
        change_note=f"Generated brief v{next_version} ({brief['generated_by']})",
        created_by_user_id=actor_user_id or project["user_id"],
    )
    await record_activity(
        db,
        user_id=actor_user_id or project["user_id"],
        project_id=project_id,
        organization_id=project.get("organization_id"),
        action="brief_generated",
        entity_type="project_brief",
        entity_id=brief["id"],
        summary=f"Generated project brief v{next_version} for '{project['project_name']}'.",
        metadata={"version": next_version, "preserved_sections": len(fields["edited_sections"])},
    )
    return brief


async def update_project_brief(
    db: AsyncDatabase,
    brief: dict[str, Any],
    payload: ProjectBriefUpdate,
    *,
    updated_by_user_id: Optional[int] = None,
) -> dict[str, Any]:
    current_version = int(brief.get("version") or 1)
    if payload.expected_version is not None and payload.expected_version != current_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Brief version conflict: expected v{payload.expected_version}, current brief is v{current_version}. Refresh and retry.",
        )

    updates = payload.model_dump(exclude_unset=True, exclude={"expected_version"})
    changed_sections = [k for k in updates.keys() if k in BRIEF_SECTION_KEYS]
    edited_sections = unique_nonempty(list(brief.get("edited_sections") or []) + changed_sections)
    section_sources = dict(brief.get("section_sources") or {})
    for sec in changed_sections:
        section_sources[sec] = "edited"

    merged_preview = {**brief, **updates}
    next_version = current_version + 1
    updates["edited_sections"] = edited_sections
    updates["section_sources"] = section_sources
    updates["incomplete_sections"] = _compute_incomplete_sections(merged_preview)
    updates["approval_status"] = "draft"
    updates["approved_at"] = None
    updates["approved_by_user_id"] = None
    updates["version"] = next_version
    updates["updated_at"] = utc_now()

    await db["project_briefs"].update_one({"id": brief["id"]}, {"$set": updates})
    updated = clean_doc(await db["project_briefs"].find_one({"id": brief["id"]})) or {**brief, **updates}
    await _record_brief_version(
        db,
        updated,
        change_note=f"Manual brief edit v{next_version}" + (f" ({', '.join(changed_sections[:3])})" if changed_sections else ""),
        created_by_user_id=updated_by_user_id,
    )
    await record_activity(
        db,
        user_id=updated_by_user_id,
        project_id=brief["project_id"],
        action="brief_edited",
        entity_type="project_brief",
        entity_id=brief["id"],
        summary=f"Edited project brief (v{next_version}): {', '.join(changed_sections[:4]) or 'metadata'}.",
        metadata={"edited_sections": changed_sections, "version": next_version},
    )
    return updated


async def regenerate_brief_section(
    db: AsyncDatabase,
    project: dict[str, Any],
    brief: dict[str, Any],
    section: str,
    *,
    regenerated_by_user_id: Optional[int] = None,
) -> dict[str, Any]:
    if section not in BRIEF_SECTION_KEYS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown brief section '{section}'.")

    fresh_fields, _, _ = await _build_generated_fields(db, project)
    now = utc_now()
    next_version = int(brief.get("version") or 1) + 1
    edited_sections = [s for s in (brief.get("edited_sections") or []) if s != section]
    section_sources = dict(brief.get("section_sources") or {})
    section_sources[section] = "regenerated"

    updates = {
        section: fresh_fields[section],
        "edited_sections": edited_sections,
        "section_sources": section_sources,
        "approval_status": "draft",
        "approved_at": None,
        "approved_by_user_id": None,
        "version": next_version,
        "updated_at": now,
    }
    updates["incomplete_sections"] = _compute_incomplete_sections({**brief, **updates})

    await db["project_briefs"].update_one({"id": brief["id"]}, {"$set": updates})
    updated = clean_doc(await db["project_briefs"].find_one({"id": brief["id"]})) or {**brief, **updates}
    await _record_brief_version(
        db,
        updated,
        change_note=f"Regenerated section '{section}' (v{next_version})",
        created_by_user_id=regenerated_by_user_id,
    )
    await record_activity(
        db,
        user_id=regenerated_by_user_id,
        project_id=project["id"],
        organization_id=project.get("organization_id"),
        action="brief_section_regenerated",
        entity_type="project_brief",
        entity_id=brief["id"],
        summary=f"Regenerated brief section '{section}' to v{next_version}.",
        metadata={"section": section, "version": next_version},
    )
    return updated


async def approve_project_brief(
    db: AsyncDatabase,
    project: dict[str, Any],
    brief: dict[str, Any],
    *,
    approved_by_user_id: int,
) -> dict[str, Any]:
    missing_core = [
        key
        for key in ("project_overview", "executive_summary", "problem_statement")
        if not str(brief.get(key) or "").strip()
    ]
    if missing_core:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot approve brief while core sections are empty: {', '.join(missing_core)}.",
        )
    if not (brief.get("scope") or []) and not (brief.get("functional_requirements") or []):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot approve brief without at least one scope or functional requirement item.",
        )

    now = utc_now()
    next_version = int(brief.get("version") or 1) + 1
    updates = {
        "approval_status": "approved",
        "approved_at": now,
        "approved_by_user_id": approved_by_user_id,
        "incomplete_sections": _compute_incomplete_sections(brief),
        "version": next_version,
        "updated_at": now,
    }
    await db["project_briefs"].update_one({"id": brief["id"]}, {"$set": updates})
    await db["projects"].update_one(
        {"id": project["id"], "project_status": {"$ne": "archived"}},
        {"$set": {"project_status": "brief_ready", "updated_at": now}},
    )
    updated = clean_doc(await db["project_briefs"].find_one({"id": brief["id"]})) or {**brief, **updates}
    await _record_brief_version(
        db,
        updated,
        change_note=f"Approved brief v{next_version}",
        created_by_user_id=approved_by_user_id,
    )
    await record_activity(
        db,
        user_id=approved_by_user_id,
        project_id=project["id"],
        organization_id=project.get("organization_id"),
        action="brief_approved",
        entity_type="project_brief",
        entity_id=brief["id"],
        summary=f"Approved project brief v{next_version} for '{project['project_name']}'.",
        metadata={"version": next_version},
    )
    return updated


async def list_brief_versions(db: AsyncDatabase, project_id: int) -> list[dict[str, Any]]:
    cursor = db["brief_versions"].find({"project_id": project_id}).sort("version_number", DESCENDING)
    return [clean_doc(doc) async for doc in cursor]


async def compare_brief_versions(
    db: AsyncDatabase,
    project_id: int,
    from_version: int,
    to_version: int,
) -> dict[str, Any]:
    left = clean_doc(
        await db["brief_versions"].find_one({"project_id": project_id, "version_number": from_version})
    )
    right = clean_doc(
        await db["brief_versions"].find_one({"project_id": project_id, "version_number": to_version})
    )
    if not left or not right:
        missing = from_version if not left else to_version
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Brief version {missing} not found.",
        )

    left_snap = left.get("snapshot") or {}
    right_snap = right.get("snapshot") or {}
    diffs: list[dict[str, Any]] = []
    added_sections: list[str] = []
    removed_sections: list[str] = []
    modified_sections: list[str] = []
    unchanged_sections: list[str] = []

    for key, label, kind in BRIEF_SECTIONS:
        default_val: Any = "" if kind == "text" else []
        a_val = left_snap.get(key, default_val)
        b_val = right_snap.get(key, default_val)
        a_empty = (not str(a_val).strip()) if kind == "text" else (len(a_val or []) == 0)
        b_empty = (not str(b_val).strip()) if kind == "text" else (len(b_val or []) == 0)

        if a_val == b_val:
            diff_status = "unchanged"
            unchanged_sections.append(key)
        elif a_empty and not b_empty:
            diff_status = "added"
            added_sections.append(key)
        elif not a_empty and b_empty:
            diff_status = "removed"
            removed_sections.append(key)
        else:
            diff_status = "modified"
            modified_sections.append(key)

        diffs.append(
            {
                "section": key,
                "label": label,
                "changed": diff_status != "unchanged",
                "status": diff_status,
                "from_value": a_val,
                "to_value": b_val,
            }
        )
    changed_count = len(added_sections) + len(removed_sections) + len(modified_sections)
    return {
        "project_id": project_id,
        "from_version": from_version,
        "to_version": to_version,
        "changed_count": changed_count,
        "added_sections": added_sections,
        "removed_sections": removed_sections,
        "modified_sections": modified_sections,
        "unchanged_sections": unchanged_sections,
        "diffs": diffs,
    }


async def restore_brief_version(
    db: AsyncDatabase,
    project: dict[str, Any],
    version_number: int,
    *,
    restored_by_user_id: Optional[int] = None,
) -> dict[str, Any]:
    target = clean_doc(
        await db["brief_versions"].find_one(
            {"project_id": project["id"], "version_number": version_number}
        )
    )
    if not target:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Brief version {version_number} not found.",
        )

    existing_brief = clean_doc(await db["project_briefs"].find_one({"project_id": project["id"]}))
    next_version = int((existing_brief or {}).get("version") or 1) + 1
    snapshot = target.get("snapshot") or {}
    now = utc_now()
    allowed_fields = tuple(BRIEF_SECTION_KEYS) + ("generated_by",)
    restored_fields = {k: snapshot[k] for k in allowed_fields if k in snapshot}
    restored_fields["edited_sections"] = []
    restored_fields["section_sources"] = {key: "restored" for key, _, _ in BRIEF_SECTIONS}
    restored_fields["incomplete_sections"] = _compute_incomplete_sections(restored_fields)
    restored_fields["approval_status"] = "draft"
    restored_fields["approved_at"] = None
    restored_fields["approved_by_user_id"] = None
    restored_fields["version"] = next_version
    restored_fields["updated_at"] = now

    brief = await _upsert_project_brief(db, project["id"], restored_fields, now)

    await _record_brief_version(
        db,
        brief,
        change_note=f"Restored from version v{version_number} -> v{next_version}",
        created_by_user_id=restored_by_user_id,
    )
    await record_activity(
        db,
        user_id=restored_by_user_id,
        project_id=project["id"],
        organization_id=project.get("organization_id"),
        action="brief_restored",
        entity_type="project_brief",
        entity_id=brief["id"],
        summary=f"Restored project brief from v{version_number} to v{next_version}.",
        metadata={"restored_from": version_number, "version": next_version},
    )
    return brief


def render_brief_markdown(project: dict[str, Any], brief: dict[str, Any]) -> str:
    lines = [
        f"# {project.get('project_name') or 'BriefReady Project'} — Project Brief",
        "",
        (
            f"- **Project Status:** {project.get('project_status', 'draft')}  \n"
            f"- **Brief Version:** v{brief.get('version', 1)}  \n"
            f"- **Approval Status:** {brief.get('approval_status', 'draft')}  \n"
            f"- **Generated By:** {brief.get('generated_by', 'deterministic_fallback')}"
        ),
        "",
    ]
    for key, title, kind in BRIEF_SECTIONS:
        lines.append(f"## {title}")
        lines.append("")
        if kind == "text":
            lines.append(str(brief.get(key) or "Not specified yet."))
        else:
            items = list(brief.get(key) or [])
            if not items:
                lines.append("_None recorded._")
            else:
                for item in items:
                    lines.append(f"- {item}")
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def render_brief_docx(project: dict[str, Any], brief: dict[str, Any]) -> bytes:
    doc = DocxDocument()
    doc.add_heading(f"{project.get('project_name') or 'BriefReady Project'} — Project Brief", level=0)
    doc.add_paragraph(
        f"Status: {project.get('project_status', 'draft')} | "
        f"Brief v{brief.get('version', 1)} | "
        f"Approval: {brief.get('approval_status', 'draft')} | "
        f"Source: {brief.get('generated_by', 'deterministic_fallback')}"
    )
    for key, title, kind in BRIEF_SECTIONS:
        doc.add_heading(title, level=1)
        if kind == "text":
            doc.add_paragraph(str(brief.get(key) or "Not specified yet."))
        else:
            items = list(brief.get(key) or [])
            if not items:
                doc.add_paragraph("None recorded.")
            else:
                for item in items:
                    doc.add_paragraph(str(item), style="List Bullet")

    buffer = BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def render_brief_pdf(project: dict[str, Any], brief: dict[str, Any]) -> bytes:
    font_regular, font_bold = _ensure_pdf_fonts()
    buffer = BytesIO()
    project_name = project.get("project_name") or "BriefReady Project"
    version = int(brief.get("version") or 1)
    header_label = f"{project_name} · Brief v{version} ({brief.get('approval_status', 'draft')})"

    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=48,
        rightMargin=48,
        topMargin=52,
        bottomMargin=48,
        title=f"{project_name} - Project Brief",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "BriefTitle",
        parent=styles["Title"],
        fontName=font_bold,
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#160B2C"),
        spaceAfter=6,
    )
    meta_style = ParagraphStyle(
        "BriefMeta",
        parent=styles["Normal"],
        fontName=font_regular,
        fontSize=9,
        textColor=colors.HexColor("#6D28D9"),
        spaceAfter=16,
    )
    heading_style = ParagraphStyle(
        "BriefHeading",
        parent=styles["Heading2"],
        fontName=font_bold,
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#6D28D9"),
        spaceBefore=12,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "BriefBody",
        parent=styles["BodyText"],
        fontName=font_regular,
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#160B2C"),
        spaceAfter=4,
    )

    story: list[Any] = [
        Paragraph(escape(project_name), title_style),
        Paragraph(
            escape(
                f"BriefReady Project Brief · v{version} · Approval: {brief.get('approval_status', 'draft')} · "
                f"Project Status: {project.get('project_status', 'draft')} · Source: {brief.get('generated_by', 'deterministic_fallback')}"
            ),
            meta_style,
        ),
    ]

    for key, title, kind in BRIEF_SECTIONS:
        block: list[Any] = [Paragraph(escape(title), heading_style)]
        if kind == "text":
            block.append(Paragraph(escape(str(brief.get(key) or "Not specified yet.")), body_style))
            story.append(KeepTogether(block))
        else:
            items = list(brief.get(key) or [])
            if not items:
                block.append(Paragraph("None recorded.", body_style))
                story.append(KeepTogether(block))
            else:
                block.append(Paragraph(f"\u2022 {escape(str(items[0]))}", body_style))
                story.append(KeepTogether(block))
                for item in items[1:]:
                    story.append(Paragraph(f"\u2022 {escape(str(item))}", body_style))

    story.append(Spacer(1, 12))

    doc.build(
        story,
        canvasmaker=lambda *args, **kwargs: _NumberedCanvas(
            *args,
            header_label=header_label,
            font_name=font_regular,
            **kwargs,
        ),
    )
    return buffer.getvalue()
