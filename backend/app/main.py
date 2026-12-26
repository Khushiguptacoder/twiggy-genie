from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import engine, Base
from app.deployment_config import (
    get_cors_allowed_origins,
    is_production_environment,
)
from app.mcp_server import mcp, mcp_asgi_app

# Import models
from app.models.user import User
from app.models.cart import Cart
from app.models.order import Order
from app.models.order_consent import OrderConsent

# Import routes
from app.routes import auth_routes
from app.routes import cart_routes
from app.routes import eval_routes
from app.routes import menu_routes
from app.routes import order_routes
from app.routes import restaurant_routes
from app.routes import chat_routes


if not is_production_environment():
    Base.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp.session_manager.run():
        yield


# Initialize FastAPI
app = FastAPI(
    title="Twiggy Genie API",
    description="AI Powered Food Ordering Assistant",
    version="1.0.0",
    lifespan=lifespan,
)


# Enable CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Register API routes
app.include_router(auth_routes.router)
app.include_router(cart_routes.router)
app.include_router(eval_routes.router)
app.include_router(menu_routes.router)
app.include_router(order_routes.router)
app.include_router(restaurant_routes.router)
app.include_router(chat_routes.router)


# Root endpoint
@app.get("/")
def home():
    return {
        "message": "Welcome to Twiggy Genie API!",
        "status": "Running Successfully"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


app.mount("/", mcp_asgi_app)