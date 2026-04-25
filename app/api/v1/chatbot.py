from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_optional_current_user
from app.models.user import User
from app.schemas.chatbot import ChatbotMessageRequest, ChatbotMessageResponse
from app.services.chatbot import create_chatbot_reply

router = APIRouter(prefix="/chatbot", tags=["chatbot"])


@router.post("/message", response_model=ChatbotMessageResponse)
async def send_chatbot_message(
    payload: ChatbotMessageRequest,
    session: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_optional_current_user),
) -> ChatbotMessageResponse:
    return await create_chatbot_reply(
        session=session,
        message=payload.message,
        conversation=payload.conversation,
        max_results=payload.max_results,
        current_user=current_user,
    )
