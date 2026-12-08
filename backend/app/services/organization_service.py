from datetime import timedelta
import re
from typing import Any

from fastapi import HTTPException, status
from pymongo import ASCENDING, DESCENDING
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from app.core.security import generate_opaque_token, hash_opaque_token
from app.database.models import (
    OrganizationDocument,
    OrganizationInvitationDocument,
    OrganizationMemberDocument,
    ProjectMemberDocument,
    clean_doc,
    insert_doc,
    next_id,
    utc_now,
)
from app.services.activity_service import record_activity


def _slugify(name: str, org_id: int) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-") or "workspace"
    return f"{base[:48]}-{org_id}"


async def create_organization(
    db: AsyncDatabase,
    *,
    name: str,
    owner_user: dict[str, Any],
) -> dict[str, Any]:
    now = utc_now()
    org_id = await next_id(db, "organizations")
    org_doc = OrganizationDocument(
        id=org_id,
        name=name.strip(),
        slug=_slugify(name, org_id),
        owner_user_id=owner_user["id"],
        created_at=now,
        updated_at=now,
    )
    org = await insert_doc(db, "organizations", org_doc)
    member_doc = OrganizationMemberDocument(
        id=await next_id(db, "organization_members"),
        organization_id=org["id"],
        user_id=owner_user["id"],
        role="Project Manager",
        status="active",
        invited_by_user_id=owner_user["id"],
        joined_at=now,
        updated_at=now,
    )
    await insert_doc(db, "organization_members", member_doc)
    await record_activity(
        db,
        user_id=owner_user["id"],
        organization_id=org["id"],
        action="organization.create",
        entity_type="organization",
        entity_id=org["id"],
        summary=f"Created organization '{org['name']}'",
    )
    org["member_role"] = "Project Manager"
    org["member_count"] = 1
    return org


async def list_user_organizations(db: AsyncDatabase, user_id: int) -> list[dict[str, Any]]:
    memberships = await (
        db["organization_members"]
        .find({"user_id": user_id, "status": "active"})
        .to_list(length=100)
    )
    if not memberships:
        return []
    role_by_org = {m["organization_id"]: m["role"] for m in memberships}
    orgs = await (
        db["organizations"]
        .find({"id": {"$in": list(role_by_org.keys())}})
        .sort("created_at", DESCENDING)
        .to_list(length=100)
    )
    results: list[dict[str, Any]] = []
    for org in orgs:
        cleaned = clean_doc(org)
        if not cleaned:
            continue
        cleaned["member_role"] = role_by_org.get(cleaned["id"])
        cleaned["member_count"] = await db["organization_members"].count_documents(
            {"organization_id": cleaned["id"], "status": "active"}
        )
        results.append(cleaned)
    return results


async def _require_org_member(
    db: AsyncDatabase,
    org_id: int,
    user_id: int,
    *,
    require_manager: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]]:
    org = clean_doc(await db["organizations"].find_one({"id": org_id}))
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found.")
    member = clean_doc(
        await db["organization_members"].find_one(
            {"organization_id": org_id, "user_id": user_id, "status": "active"}
        )
    )
    if not member:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this organization.")
    if require_manager and org["owner_user_id"] != user_id and member.get("role") != "Project Manager":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only organization owners or Project Managers can manage members and invitations.",
        )
    return org, member


async def list_org_members(db: AsyncDatabase, org_id: int, actor_user_id: int) -> list[dict[str, Any]]:
    await _require_org_member(db, org_id, actor_user_id)
    members = await (
        db["organization_members"]
        .find({"organization_id": org_id, "status": "active"})
        .sort("id", ASCENDING)
        .to_list(length=200)
    )
    user_ids = [m["user_id"] for m in members]
    users = {
        u["id"]: u
        async for u in db["users"].find({"id": {"$in": user_ids}}, {"id": 1, "full_name": 1, "email": 1})
    }
    out: list[dict[str, Any]] = []
    for m in members:
        cleaned = clean_doc(m)
        if not cleaned:
            continue
        user_info = users.get(cleaned["user_id"], {})
        cleaned["full_name"] = user_info.get("full_name", "")
        cleaned["email"] = user_info.get("email", "")
        out.append(cleaned)
    return out


async def create_org_invitation(
    db: AsyncDatabase,
    *,
    org_id: int,
    actor_user: dict[str, Any],
    email: str,
    role: str,
    expires_hours: int = 72,
) -> dict[str, Any]:
    org, _ = await _require_org_member(db, org_id, actor_user["id"], require_manager=True)
    normalized_email = email.strip().lower()
    existing_user = clean_doc(await db["users"].find_one({"email": normalized_email}))
    if existing_user:
        active_member = await db["organization_members"].find_one(
            {"organization_id": org_id, "user_id": existing_user["id"], "status": "active"}
        )
        if active_member:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="User is already an active member of this organization.",
            )

    now = utc_now()
    await db["organization_invitations"].update_many(
        {"organization_id": org_id, "email": normalized_email, "status": "pending"},
        {"$set": {"status": "revoked", "revoked_at": now}},
    )
    raw_token = generate_opaque_token(32)
    doc = OrganizationInvitationDocument(
        id=await next_id(db, "organization_invitations"),
        organization_id=org_id,
        email=normalized_email,
        role=role,
        token_hash=hash_opaque_token(raw_token),
        status="pending",
        invited_by_user_id=actor_user["id"],
        expires_at=now + timedelta(hours=expires_hours),
        created_at=now,
    )
    created = await insert_doc(db, "organization_invitations", doc)
    created["invite_token"] = raw_token
    await record_activity(
        db,
        user_id=actor_user["id"],
        organization_id=org["id"],
        action="organization.invite",
        entity_type="invitation",
        entity_id=created["id"],
        summary=f"Invited {normalized_email} as {role}",
    )
    return created


async def accept_org_invitation(
    db: AsyncDatabase,
    *,
    raw_token: str,
    accepting_user: dict[str, Any],
) -> dict[str, Any]:
    now = utc_now()
    invite = clean_doc(
        await db["organization_invitations"].find_one({"token_hash": hash_opaque_token(raw_token)})
    )
    if not invite or invite.get("status") != "pending":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or inactive invitation token.")

    exp = invite["expires_at"]
    exp_utc = exp.replace(tzinfo=now.tzinfo) if exp.tzinfo is None else exp.astimezone(now.tzinfo)
    if exp_utc <= now:
        await db["organization_invitations"].update_one(
            {"id": invite["id"]}, {"$set": {"status": "expired"}}
        )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invitation token has expired.")

    if invite["email"].strip().lower() != accepting_user["email"].strip().lower():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This invitation belongs to a different email address.",
        )

    existing_member = clean_doc(
        await db["organization_members"].find_one(
            {"organization_id": invite["organization_id"], "user_id": accepting_user["id"]}
        )
    )
    if existing_member:
        await db["organization_members"].update_one(
            {"id": existing_member["id"]},
            {"$set": {"status": "active", "role": invite["role"], "updated_at": now}},
        )
        member = clean_doc(await db["organization_members"].find_one({"id": existing_member["id"]}))
    else:
        member_doc = OrganizationMemberDocument(
            id=await next_id(db, "organization_members"),
            organization_id=invite["organization_id"],
            user_id=accepting_user["id"],
            role=invite["role"],
            status="active",
            invited_by_user_id=invite["invited_by_user_id"],
            joined_at=now,
            updated_at=now,
        )
        try:
            member = await insert_doc(db, "organization_members", member_doc)
        except DuplicateKeyError:
            member = clean_doc(
                await db["organization_members"].find_one(
                    {"organization_id": invite["organization_id"], "user_id": accepting_user["id"]}
                )
            )

    await db["organization_invitations"].update_one(
        {"id": invite["id"]}, {"$set": {"status": "accepted", "accepted_at": now}}
    )
    await record_activity(
        db,
        user_id=accepting_user["id"],
        organization_id=invite["organization_id"],
        action="organization.invite_accepted",
        entity_type="organization_member",
        entity_id=member["id"],
        summary=f"{accepting_user['email']} joined organization as {invite['role']}",
    )
    member["full_name"] = accepting_user.get("full_name", "")
    member["email"] = accepting_user.get("email", "")
    return member


async def revoke_org_member(
    db: AsyncDatabase,
    *,
    org_id: int,
    target_user_id: int,
    actor_user_id: int,
) -> None:
    org, _ = await _require_org_member(db, org_id, actor_user_id, require_manager=True)
    if target_user_id == org["owner_user_id"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot revoke the organization owner's membership.",
        )
    res = await db["organization_members"].update_one(
        {"organization_id": org_id, "user_id": target_user_id, "status": "active"},
        {"$set": {"status": "revoked", "updated_at": utc_now()}},
    )
    if res.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active organization member not found.")
    await record_activity(
        db,
        user_id=actor_user_id,
        organization_id=org_id,
        action="organization.member_revoked",
        entity_type="organization_member",
        entity_id=target_user_id,
        summary=f"Revoked organization access for user #{target_user_id}",
    )


async def assign_project_member(
    db: AsyncDatabase,
    *,
    project: dict[str, Any],
    email: str,
    role: str,
    actor_user_id: int,
) -> dict[str, Any]:
    target = clean_doc(await db["users"].find_one({"email": email.strip().lower()}))
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registered user with that email not found.")
    if target["id"] == project["user_id"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Project owner already has full project access.")

    now = utc_now()
    existing = clean_doc(
        await db["project_members"].find_one({"project_id": project["id"], "user_id": target["id"]})
    )
    if existing:
        await db["project_members"].update_one(
            {"id": existing["id"]},
            {"$set": {"role": role, "status": "active", "added_by_user_id": actor_user_id, "updated_at": now}},
        )
        member = clean_doc(await db["project_members"].find_one({"id": existing["id"]}))
    else:
        doc = ProjectMemberDocument(
            id=await next_id(db, "project_members"),
            project_id=project["id"],
            user_id=target["id"],
            role=role,
            status="active",
            added_by_user_id=actor_user_id,
            created_at=now,
            updated_at=now,
        )
        member = await insert_doc(db, "project_members", doc)

    await record_activity(
        db,
        user_id=actor_user_id,
        project_id=project["id"],
        action="project.member_added",
        entity_type="project_member",
        entity_id=target["id"],
        summary=f"Shared project with {target['email']} as {role}",
    )
    member["full_name"] = target.get("full_name", "")
    member["email"] = target.get("email", "")
    return member


async def list_project_members(db: AsyncDatabase, project_id: int) -> list[dict[str, Any]]:
    rows = await (
        db["project_members"]
        .find({"project_id": project_id, "status": "active"})
        .sort("id", ASCENDING)
        .to_list(length=100)
    )
    user_ids = [r["user_id"] for r in rows]
    users = {
        u["id"]: u
        async for u in db["users"].find({"id": {"$in": user_ids}}, {"id": 1, "full_name": 1, "email": 1})
    }
    out: list[dict[str, Any]] = []
    for row in rows:
        cleaned = clean_doc(row)
        if not cleaned:
            continue
        user_info = users.get(cleaned["user_id"], {})
        cleaned["full_name"] = user_info.get("full_name", "")
        cleaned["email"] = user_info.get("email", "")
        out.append(cleaned)
    return out


async def revoke_project_member(
    db: AsyncDatabase,
    *,
    project_id: int,
    member_user_id: int,
    actor_user_id: int,
) -> None:
    res = await db["project_members"].update_one(
        {"project_id": project_id, "user_id": member_user_id, "status": "active"},
        {"$set": {"status": "revoked", "updated_at": utc_now()}},
    )
    if res.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Active project collaborator not found.")
    await record_activity(
        db,
        user_id=actor_user_id,
        project_id=project_id,
        action="project.member_revoked",
        entity_type="project_member",
        entity_id=member_user_id,
        summary=f"Revoked project access for user #{member_user_id}",
    )
