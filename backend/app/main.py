from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import engine, Base

# Import models
from app.models.user import User
from app.models.cart import Cart
from app.models.order import Order

# Import routes
from app.routes import auth_routes
from app.routes import cart_routes
from app.routes import eval_routes
from app.routes import menu_routes
from app.routes import order_routes
from app.routes import restaurant_routes
from app.routes import chat_routes


# Create database tables
Base.metadata.create_all(bind=engine)


# Initialize FastAPI
app = FastAPI(
    title="Twiggy Genie API",
    description="AI Powered Food Ordering Assistant",
    version="1.0.0"
)


# Enable CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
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