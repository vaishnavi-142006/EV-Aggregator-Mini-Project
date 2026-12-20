import json
from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.assistant_service import get_suggested_questions, handle_assistant_message
from app.core.dependencies import get_current_user, require_roles
from app.database.connection import get_db
from app.models.ai_energy import ChatMessage, Conversation
from app.models.auth import User
from app.rag.vector_store import get_vector_store
from app.schemas.common import ApiResponse

router = APIRouter(prefix="/assistant", tags=["AI Assistant (LLM + RAG)"])


class AssistantChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    language: str = Field(default="en", pattern="^(en|kn|hi)$")
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    conversation_id: Optional[int] = None


@router.get("/suggestions", response_model=ApiResponse[dict])
def assistant_suggestions(current_user: User = Depends(get_current_user)):
    role = current_user.role.name if current_user.role else "ev_user"
    return ApiResponse(data={"role": role, "questions": get_suggested_questions(role)})


@router.get("/history", response_model=ApiResponse[dict])
def get_chat_history(
    conversation_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Conversation).filter(
        Conversation.user_id == current_user.id, Conversation.is_cleared.is_(False)
    )
    conv = (
        q.filter(Conversation.id == conversation_id).first()
        if conversation_id
        else q.order_by(Conversation.updated_at.desc()).first()
    )
    if not conv:
        return ApiResponse(data={"conversation_id": None, "messages": []})
    msgs = (
        db.query(ChatMessage)
        .filter(ChatMessage.conversation_id == conv.id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    return ApiResponse(
        data={
            "conversation_id": conv.id,
            "messages": [
                {
                    "id": m.id,
                    "sender": m.sender,
                    "content": m.content,
                    "mode_used": m.mode_used,
                    "sources": json.loads(m.sources_json) if m.sources_json else [],
                    "created_at": m.created_at.isoformat(),
                }
                for m in msgs
            ],
        }
    )


@router.post("/chat", response_model=ApiResponse[dict])
async def chat_with_assistant(
    payload: AssistantChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    res = await handle_assistant_message(
        db=db,
        user=current_user,
        message=payload.message,
        language=payload.language,
        lat=payload.lat,
        lon=payload.lon,
        conversation_id=payload.conversation_id,
    )
    return ApiResponse(data=res)


@router.delete("/history", response_model=ApiResponse[dict])
def clear_chat_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(Conversation).filter(Conversation.user_id == current_user.id).update({"is_cleared": True})
    db.commit()
    return ApiResponse(message="Conversation cleared", data={"cleared": True})


@router.post("/ingest", response_model=ApiResponse[dict])
def reindex_knowledge_base(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    count = get_vector_store().ingest_directory(db)
    return ApiResponse(message="Knowledge base indexed into ChromaDB", data={"chunks_indexed": count})
