from sqlalchemy import Column, Integer, ForeignKey, String, Float, DateTime
from datetime import datetime
from app.database import Base


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    restaurant_id = Column(String, nullable=False)
    items = Column(String, default="[]")
    total_price = Column(Float, nullable=False)
    status = Column(String, default="PREVIEW")
    confirmation_id = Column(String, unique=True, nullable=True)
    expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)