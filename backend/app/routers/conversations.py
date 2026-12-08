import asyncio
import hashlib
from typing import Any
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from pymongo import DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import get_settings
from app.core.dependencies import get_owned_project
from app.core.permissions import Permission, require_permission
from app.database.connection import get_db
from app.database.models import (
    ConversationDocument,
    UploadedFileDocument,
    cascade_delete_conversation,
    clean_doc,
    insert_doc,
    next_id,
    utc_now,
)
from app.schemas.conversation import (
    ConversationCreate,
    ConversationResponse,
    ConversationUpdate,
    DocumentExtractionResponse,
)
from app.utils.helpers import extract_text_from_bytes, save_safe_upload
from app.utils.validators import sanitize_filename, validate_upload_file

router = APIRouter(tags=["Conversations"])


async def _get_owned_conversation(
    db: AsyncDatabase,
    conversation_id: int,
    current_user: dict[str, Any],
) -> dict[str, Any]:
    conv = clean_doc(
        await db["conversations"].find_one({"id": conversation_id})
    )
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    await get_owned_project(conv["project_id"], current_user, db)
    return conv


@router.get(
    "/projects/{project_id}/conversations",
    response_model=list[ConversationResponse],
)
async def list_conversations(
    project_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.CONVERSATION_READ)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db)
    docs = (
        await db["conversations"]
        .find({"project_id": project["id"]})
        .sort("created_at", DESCENDING)
        .to_list(length=None)
    )
    return [clean_doc(d) for d in docs]


@router.post(
    "/projects/{project_id}/conversations",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_conversation(
    project_id: int,
    payload: ConversationCreate,
    current_user: dict[str, Any] = Depends(require_permission(Permission.CONVERSATION_WRITE)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db)
    conv_doc = ConversationDocument(
        id=await next_id(db, "conversations"),
        project_id=project["id"],
        original_content=payload.original_content.strip(),
        input_type=payload.input_type,
        source_filename=payload.source_filename,
        created_at=utc_now(),
    )
    return await insert_doc(db, "conversations", conv_doc)


@router.post(
    "/projects/{project_id}/conversations/upload",
    response_model=DocumentExtractionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_conversation_document(
    project_id: int,
    file: UploadFile = File(...),
    save_immediately: bool = Form(default=False),
    current_user: dict[str, Any] = Depends(require_permission(Permission.CONVERSATION_WRITE)),
    db: AsyncDatabase = Depends(get_db),
):
    project = await get_owned_project(project_id, current_user, db)
    settings = get_settings()

    max_bytes = settings.MAX_UPLOAD_SIZE_BYTES
    chunks: list[bytes] = []
    total_size = 0
    while True:
        chunk = await file.read(65536)
        if not chunk:
            break
        total_size += len(chunk)
        if total_size > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File exceeds the {max_bytes / (1024 * 1024):.1f} MB size limit.",
            )
        chunks.append(chunk)
    raw_bytes = b"".join(chunks)

    try:
        ext = validate_upload_file(file.filename or "", len(raw_bytes), max_bytes)
        extracted_text = await asyncio.to_thread(extract_text_from_bytes, raw_bytes, ext)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    safe_base = sanitize_filename(file.filename or "upload.txt")
    safe_name = f"{project['id']}_{uuid.uuid4().hex[:10]}_{safe_base}"
    await asyncio.to_thread(save_safe_upload, settings.upload_path, safe_name, raw_bytes)

    now = utc_now()
    saved_conversation = None
    if save_immediately:
        conv_doc = ConversationDocument(
            id=await next_id(db, "conversations"),
            project_id=project["id"],
            original_content=extracted_text,
            input_type="document",
            source_filename=safe_base,
            created_at=now,
        )
        saved_conversation = await insert_doc(db, "conversations", conv_doc)

    checksum = hashlib.sha256(raw_bytes).hexdigest()
    uploaded_doc = UploadedFileDocument(
        id=await next_id(db, "uploaded_files"),
        project_id=project["id"],
        user_id=current_user["id"],
        conversation_id=saved_conversation["id"] if saved_conversation else None,
        original_filename=safe_base,
        stored_filename=safe_name,
        content_type=(file.content_type or "application/octet-stream")[:120],
        size_bytes=len(raw_bytes),
        sha256_checksum=checksum,
        created_at=now,
    )
    await insert_doc(db, "uploaded_files", uploaded_doc)

    return DocumentExtractionResponse(
        filename=safe_base,
        size_bytes=len(raw_bytes),
        extracted_text=extracted_text,
        conversation=ConversationResponse.model_validate(saved_conversation) if saved_conversation else None,
    )


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationResponse,
    summary="Retrieve a specific conversation",
)
async def get_conversation(
    conversation_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.CONVERSATION_READ)),
    db: AsyncDatabase = Depends(get_db),
):
    return await _get_owned_conversation(db, conversation_id, current_user)


@router.put(
    "/conversations/{conversation_id}",
    response_model=ConversationResponse,
    summary="Update a conversation record",
)
async def update_conversation(
    conversation_id: int,
    payload: ConversationUpdate,
    current_user: dict[str, Any] = Depends(require_permission(Permission.CONVERSATION_WRITE)),
    db: AsyncDatabase = Depends(get_db),
):
    conv = await _get_owned_conversation(db, conversation_id, current_user)
    updates = {
        field: value.strip() if isinstance(value, str) else value
        for field, value in payload.model_dump(exclude_unset=True).items()
    }
    if updates:
        await db["conversations"].update_one(
            {"id": conv["id"]},
            {"$set": updates},
        )
        refreshed = clean_doc(
            await db["conversations"].find_one({"id": conv["id"]})
        )
        return refreshed or conv
    return conv


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a conversation record",
)
async def delete_conversation(
    conversation_id: int,
    current_user: dict[str, Any] = Depends(require_permission(Permission.CONVERSATION_DELETE)),
    db: AsyncDatabase = Depends(get_db),
):
    conv = await _get_owned_conversation(db, conversation_id, current_user)
    await cascade_delete_conversation(db, conv["id"])
    return Response(status_code=status.HTTP_204_NO_CONTENT)
