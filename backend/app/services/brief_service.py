from io import BytesIO
from typing import Any, Optional
from xml.sax.saxutils import escape

from fastapi import HTTPException, status
from pymongo import ASCENDING, DESCENDING
from pymongo.asynchronous.database import AsyncDatabase
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from app.database.models import (
    BriefVersionDocument,
    ProjectBriefDocument,
    clean_doc,
    insert_doc,
    next_id,
    utc_now,
)
from app.schemas.brief import ProjectBriefUpdate
from app.utils.validators import unique_nonempty


def _brief_to_snapshot(brief: dict[str, Any]) -> dict[str, Any]:
    return {
        "project_overview": brief["project_overview"],
        "executive_summary": brief["executive_summary"],
        "problem_statement": brief["problem_statement"],
        "project_objectives": list(brief.get("project_objectives") or []),
        "target_users": list(brief.get("target_users") or []),
        "scope": list(brief.get("scope") or []),
        "out_of_scope": list(brief.get("out_of_scope") or []),
        "functional_requirements": list(brief.get("functional_requirements") or []),
        "non_functional_requirements": list(brief.get("non_functional_requirements") or []),
        "assumptions": list(brief.get("assumptions") or []),
        "constraints": list(brief.get("constraints") or []),
        "dependencies": list(brief.get("dependencies") or []),
        "unresolved_questions": list(brief.get("unresolved_questions") or []),
        "risks_and_recommendations": list(brief.get("risks_and_recommendations") or []),
        "generated_by": brief["generated_by"],
    }


async def _record_brief_version(
    db: AsyncDatabase,
    brief: dict[str, Any],
    *,
    change_note: str,
    created_by_user_id: Optional[int] = None,
) -> dict[str, Any]:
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
    return await insert_doc(db, "brief_versions", doc)


async def generate_project_brief(db: AsyncDatabase, project: dict[str, Any]) -> dict[str, Any]:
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
    constraints = [
        f"{r['requirement_title']}: {r['requirement_description']}"
        for r in requirements
        if r["requirement_type"] in {"technical_constraint", "business"}
        and r["status"] in {"confirmed", "validated"}
    ]

    snapshot = latest_run.get("result_snapshot", {}) if latest_run else {}
    assumptions = unique_nonempty(
        list(snapshot.get("assumptions") or [])
        + [r["requirement_description"] for r in requirements if r["requirement_type"] == "assumption"]
    )
    recommendations = unique_nonempty(snapshot.get("recommendations") or [])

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
    target_users = ["End Users / Customers", "Project Stakeholders / Administrators"]
    scope = unique_nonempty([r["requirement_title"] for r in confirmed])
    out_of_scope = [f"Deferred pending decision: {r['requirement_title']}" for r in unresolved_reqs]
    dependencies = unique_nonempty(
        [
            r["requirement_title"]
            for r in requirements
            if r["category"].lower() in {"integration", "commercial", "timeline"}
        ]
    )
    generated_by = latest_run["provider"] if latest_run else "deterministic_fallback"
    now = utc_now()

    existing_brief = clean_doc(await db["project_briefs"].find_one({"project_id": project_id}))
    fields = {
        "project_overview": overview,
        "executive_summary": executive_summary,
        "problem_statement": problem_statement,
        "project_objectives": objectives,
        "target_users": target_users,
        "scope": scope,
        "out_of_scope": out_of_scope,
        "functional_requirements": functional,
        "non_functional_requirements": non_functional,
        "assumptions": assumptions,
        "constraints": constraints,
        "dependencies": dependencies,
        "unresolved_questions": unresolved_questions,
        "risks_and_recommendations": risks,
        "generated_by": generated_by,
        "updated_at": now,
    }
    if existing_brief is None:
        doc = ProjectBriefDocument(
            id=await next_id(db, "project_briefs"),
            project_id=project_id,
            generated_at=now,
            **fields,
        )
        brief = await insert_doc(db, "project_briefs", doc)
    else:
        await db["project_briefs"].update_one({"id": existing_brief["id"]}, {"$set": fields})
        brief = clean_doc(await db["project_briefs"].find_one({"id": existing_brief["id"]})) or {
            **existing_brief,
            **fields,
        }

    if len(unresolved_reqs) == 0 and len(confirmed) > 0:
        await db["projects"].update_one(
            {"id": project_id},
            {"$set": {"project_status": "brief_ready", "updated_at": now}},
        )

    await _record_brief_version(
        db,
        brief,
        change_note=f"Generated brief ({brief['generated_by']})",
        created_by_user_id=project["user_id"],
    )
    return brief


async def update_project_brief(
    db: AsyncDatabase,
    brief: dict[str, Any],
    payload: ProjectBriefUpdate,
    *,
    updated_by_user_id: Optional[int] = None,
) -> dict[str, Any]:
    updates = payload.model_dump(exclude_unset=True)
    updates["updated_at"] = utc_now()
    await db["project_briefs"].update_one({"id": brief["id"]}, {"$set": updates})
    updated = clean_doc(await db["project_briefs"].find_one({"id": brief["id"]})) or {**brief, **updates}
    await _record_brief_version(
        db,
        updated,
        change_note="Manual brief edit",
        created_by_user_id=updated_by_user_id,
    )
    return updated


async def list_brief_versions(db: AsyncDatabase, project_id: int) -> list[dict[str, Any]]:
    cursor = db["brief_versions"].find({"project_id": project_id}).sort("version_number", DESCENDING)
    return [clean_doc(doc) async for doc in cursor]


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

    snapshot = target.get("snapshot") or {}
    now = utc_now()
    allowed_fields = (
        "project_overview",
        "executive_summary",
        "problem_statement",
        "project_objectives",
        "target_users",
        "scope",
        "out_of_scope",
        "functional_requirements",
        "non_functional_requirements",
        "assumptions",
        "constraints",
        "dependencies",
        "unresolved_questions",
        "risks_and_recommendations",
        "generated_by",
    )
    restored_fields = {k: snapshot[k] for k in allowed_fields if k in snapshot}
    restored_fields["updated_at"] = now

    existing_brief = clean_doc(await db["project_briefs"].find_one({"project_id": project["id"]}))
    if existing_brief is None:
        doc = ProjectBriefDocument(
            id=await next_id(db, "project_briefs"),
            project_id=project["id"],
            generated_at=now,
            **restored_fields,
        )
        brief = await insert_doc(db, "project_briefs", doc)
    else:
        await db["project_briefs"].update_one(
            {"id": existing_brief["id"]},
            {"$set": restored_fields},
        )
        brief = clean_doc(await db["project_briefs"].find_one({"id": existing_brief["id"]})) or {
            **existing_brief,
            **restored_fields,
        }

    await _record_brief_version(
        db,
        brief,
        change_note=f"Restored from version v{version_number}",
        created_by_user_id=restored_by_user_id,
    )
    return brief


def render_brief_pdf(project: dict[str, Any], brief: dict[str, Any]) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=48,
        rightMargin=48,
        topMargin=52,
        bottomMargin=48,
        title=f"{project['project_name']} - Project Brief",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "BriefTitle",
        parent=styles["Title"],
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#160B2C"),
        spaceAfter=6,
    )
    meta_style = ParagraphStyle(
        "BriefMeta",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#6D28D9"),
        spaceAfter=16,
    )
    heading_style = ParagraphStyle(
        "BriefHeading",
        parent=styles["Heading2"],
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#6D28D9"),
        spaceBefore=12,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "BriefBody",
        parent=styles["BodyText"],
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#160B2C"),
        spaceAfter=4,
    )

    story = [
        Paragraph(escape(project["project_name"]), title_style),
        Paragraph(
            escape(
                f"BriefReady Project Brief · Status: {project['project_status']} · Source: {brief['generated_by']}"
            ),
            meta_style,
        ),
    ]

    def add_text_section(title: str, text: str) -> None:
        story.append(Paragraph(escape(title), heading_style))
        story.append(Paragraph(escape(text or "Not specified yet."), body_style))

    def add_list_section(title: str, items: list[str]) -> None:
        story.append(Paragraph(escape(title), heading_style))
        if not items:
            story.append(Paragraph("None recorded.", body_style))
            return
        for item in items:
            story.append(Paragraph(f"• {escape(item)}", body_style))

    add_text_section("1. Project Overview", brief.get("project_overview", ""))
    add_text_section("2. Executive Summary", brief.get("executive_summary", ""))
    add_text_section("3. Problem Statement", brief.get("problem_statement", ""))
    add_list_section("4. Project Objectives", brief.get("project_objectives") or [])
    add_list_section("5. Target Users", brief.get("target_users") or [])
    add_list_section("6. Functional Requirements", brief.get("functional_requirements") or [])
    add_list_section("7. Non-Functional Requirements", brief.get("non_functional_requirements") or [])
    add_list_section("8. Project Scope", brief.get("scope") or [])
    add_list_section("9. Out-of-Scope / Deferred", brief.get("out_of_scope") or [])
    add_list_section("10. Assumptions", brief.get("assumptions") or [])
    add_list_section("11. Constraints", brief.get("constraints") or [])
    add_list_section("12. Dependencies", brief.get("dependencies") or [])
    add_list_section("13. Unresolved Questions", brief.get("unresolved_questions") or [])
    add_list_section("14. Risks & Recommendations", brief.get("risks_and_recommendations") or [])
    story.append(Spacer(1, 12))

    doc.build(story)
    return buffer.getvalue()
