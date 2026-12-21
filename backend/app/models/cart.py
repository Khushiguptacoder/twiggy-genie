from sqlalchemy import Column, Integer, ForeignKey, String
from app.database import Base


class Cart(Base):
    __tablename__ = "carts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    restaurant_id = Column(String, nullable=False)
    items = Column(String, default="[]")
    status = Column(String, default="active")