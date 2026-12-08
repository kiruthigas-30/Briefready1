from typing import Any, Optional

from fastapi import APIRouter, Depends, Query
from pymongo import DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import get_current_user, get_owned_project
from app.core.permissions import Permission, get_accessible_project_filter
from app.database.connection import get_db
from app.database.models import clean_doc
from app.schemas.workspace import (
    ActivityLogResponse,
    WorkspaceAnalysisSummary,
    WorkspaceBriefSummary,
    WorkspaceDashboardResponse,
)

router = APIRouter(tags=["Workspace"])


@router.get(
    "/workspace/dashboard",
    response_model=WorkspaceDashboardResponse,
    summary="Return real workspace statistics, recent briefs, analysis runs, and activity logs",
)
async def get_workspace_dashboard(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    access_filter = await get_accessible_project_filter(db, current_user["id"])
    projects = [
        clean_doc(d)
        for d in await db["projects"]
        .find(access_filter)
        .sort("updated_at", DESCENDING)
        .to_list(length=None)
    ]
    project_ids = [p["id"] for p in projects if p]
    project_name_map = {p["id"]: p["project_name"] for p in projects if p}

    total_projects = len(projects)
    active_projects = sum(1 for p in projects if p.get("project_status") != "archived")
    completed_projects = sum(1 for p in projects if p.get("project_status") == "brief_ready")
    archived_projects = sum(1 for p in projects if p.get("project_status") == "archived")

    if project_ids:
        reqs = await db["requirements"].find(
            {"project_id": {"$in": project_ids}},
            {"status": 1},
        ).to_list(length=None)
        open_ambiguities = await db["ambiguities"].count_documents(
            {"project_id": {"$in": project_ids}, "resolution_status": "open"}
        )
        open_conflicts = await db["conflicts"].count_documents(
            {"project_id": {"$in": project_ids}, "resolution_status": "open"}
        )
        pending_clarifications = await db["clarification_questions"].count_documents(
            {"project_id": {"$in": project_ids}, "status": "pending"}
        )
        brief_docs = [
            clean_doc(d)
            for d in await db["project_briefs"]
            .find({"project_id": {"$in": project_ids}})
            .sort("updated_at", DESCENDING)
            .limit(8)
            .to_list(length=8)
        ]
        run_docs = [
            clean_doc(d)
            for d in await db["analysis_runs"]
            .find({"project_id": {"$in": project_ids}})
            .sort("created_at", DESCENDING)
            .limit(8)
            .to_list(length=8)
        ]
        activity_docs = [
            clean_doc(d)
            for d in await db["activity_logs"]
            .find(
                {
                    "$or": [
                        {"project_id": {"$in": project_ids}},
                        {"user_id": current_user["id"]},
                    ]
                }
            )
            .sort("created_at", DESCENDING)
            .limit(20)
            .to_list(length=20)
        ]
    else:
        reqs = []
        open_ambiguities = 0
        open_conflicts = 0
        pending_clarifications = 0
        brief_docs = []
        run_docs = []
        activity_docs = [
            clean_doc(d)
            for d in await db["activity_logs"]
            .find({"user_id": current_user["id"]})
            .sort("created_at", DESCENDING)
            .limit(20)
            .to_list(length=20)
        ]

    total_requirements = len(reqs)
    confirmed_requirements = sum(
        1 for r in reqs if r.get("status") in {"confirmed", "validated"}
    )
    unresolved_requirements = sum(
        1 for r in reqs if r.get("status") in {"unclear", "missing", "pending_review"}
    )

    requirements_by_status: dict[str, int] = {}
    for r in reqs:
        st = str(r.get("status") or "confirmed")
        requirements_by_status[st] = requirements_by_status.get(st, 0) + 1

    recent_briefs = [
        WorkspaceBriefSummary(
            id=b["id"],
            project_id=b["project_id"],
            project_name=project_name_map.get(b["project_id"], f"Project #{b['project_id']}"),
            version=int(b.get("version") or 1),
            approval_status=b.get("approval_status", "draft"),
            updated_at=b["updated_at"],
        )
        for b in brief_docs
        if b
    ]
    recent_analyses = [
        WorkspaceAnalysisSummary(
            id=r["id"],
            project_id=r["project_id"],
            project_name=project_name_map.get(r["project_id"], f"Project #{r['project_id']}"),
            provider=r["provider"],
            is_fallback=bool(r.get("is_fallback", False)),
            mode=r.get("mode", "safe_merge"),
            version_number=int(r.get("version_number") or 1),
            summary=str(r.get("summary") or ""),
            created_at=r["created_at"],
        )
        for r in run_docs
        if r
    ]

    return WorkspaceDashboardResponse(
        total_projects=total_projects,
        active_projects=active_projects,
        completed_projects=completed_projects,
        archived_projects=archived_projects,
        total_requirements=total_requirements,
        confirmed_requirements=confirmed_requirements,
        unresolved_requirements=unresolved_requirements,
        requirements_by_status=requirements_by_status,
        pending_clarifications=pending_clarifications,
        open_ambiguities=open_ambiguities,
        open_conflicts=open_conflicts,
        recent_briefs=recent_briefs,
        recent_analyses=recent_analyses,
        recent_activity=[ActivityLogResponse(**a) for a in activity_docs if a],
    )


@router.get(
    "/projects/{project_id}/activity",
    response_model=list[ActivityLogResponse],
    summary="List recent audit activity entries for a project",
)
async def get_project_activity(
    project_id: int,
    limit: int = Query(default=30, ge=1, le=100),
    action: Optional[str] = Query(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db, Permission.PROJECT_READ)
    query: dict[str, Any] = {"project_id": project["id"]}
    if action and action != "all":
        query["action"] = action
    docs = (
        await db["activity_logs"]
        .find(query)
        .sort("created_at", DESCENDING)
        .limit(limit)
        .to_list(length=limit)
    )
    return [clean_doc(d) for d in docs]
