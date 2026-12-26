from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List, Literal


class UserRegister(BaseModel):
    name: str
    email: EmailStr
    password: str = Field(min_length=8)
    address: Optional[str] = None
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] = "veg"
    allergens: List[str] = []
    budget: float = 500


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: int
    name: str
    email: EmailStr
    address: Optional[str]
    diet: str
    allergens: List[str]
    budget: float

    class Config:
        from_attributes = True
        from typing import Optional, List, Literal

class EvalTokenRequest(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: List[str] = Field(default_factory=list)
    city: str
    budget: float = 500