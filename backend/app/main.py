
from fastapi import FastAPI

from app.database import Base, engine
from app.models.user import User
from app.routes.auth_routes import router as auth_router
from app.routes.eval_routes import router as eval_router
from app.routes.restaurant_routes import router as restaurant_router
from app.routes.menu_routes import router as menu_router
from app.models.cart import Cart
from app.models.order import Order
from app.routes.cart_routes import router as cart_router
from app.routes.order_routes import router as order_router
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food ordering platform",
    version="1.0.0"
)

app.include_router(auth_router)
app.include_router(eval_router)
app.include_router(restaurant_router)
app.include_router(menu_router)
app.include_router(cart_router)
app.include_router(order_router)

@app.get("/")
def home():
    return {
        "message": "Welcome to Twiggy Genie API!",
        "status": "Running successfully"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}