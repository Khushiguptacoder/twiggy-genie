from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from app.dependencies import get_current_user
from app.models.user import User
from app.ai_agent import generate_response

router = APIRouter(prefix="/api/chat", tags=["AI Chat"])


class ChatRequest(BaseModel):
    message: str


@router.post("/")
async def chat(
    request: ChatRequest,
    current_user: User = Depends(get_current_user)
):
    try:
        # Create JWT token for MCP authentication
        from app.auth import create_access_token

        access_token = create_access_token({
            "sub": str(current_user.id)
        })

        response = await generate_response(
            user_message=request.message,
            access_token=access_token
        )

        return {
            "response": response,
            "status": "success"
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error)
        )