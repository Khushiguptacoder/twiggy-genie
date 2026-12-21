from sqlalchemy import Column, Integer, String, Float, JSON
from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    address = Column(String, nullable=True)
    diet = Column(String, default="veg")
    allergens = Column(JSON, default=list)
    budget = Column(Float, default=500.0)