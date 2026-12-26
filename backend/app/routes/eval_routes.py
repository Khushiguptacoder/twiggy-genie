import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.schemas import EvalTokenRequest
from app.auth import create_access_token
from app.deployment_config import is_eval_token_endpoint_enabled

router = APIRouter(prefix="/api/eval", tags=["Evaluation"])


@router.post("/token")
def create_eval_token(
    data: EvalTokenRequest,
    db: Session = Depends(get_db)
):
    if not is_eval_token_endpoint_enabled():
        raise HTTPException(status_code=404, detail="Not found")

    new_user = User(
        name="Evaluation User",
        email=f"eval_{uuid.uuid4().hex}@twiggygenie.com",
        hashed_password="evaluation_user_no_login",
        address=data.city,
        diet=data.diet,
        allergens=data.allergens,
        budget=data.budget
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    token = create_access_token({"sub": str(new_user.id)})

    return {
        "token": token
    }