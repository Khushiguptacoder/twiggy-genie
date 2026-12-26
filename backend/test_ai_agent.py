import asyncio
from app.ai_agent import generate_response
from app.auth import create_access_token
from app.database import SessionLocal
from app.models.user import User


def get_test_token():
    db = SessionLocal()
    try:
        user = db.query(User).first()
        if user is None:
            raise RuntimeError("Create or preserve an existing user before running MCP tests")
        return create_access_token({"sub": str(user.id)})
    finally:
        db.close()


async def main():

    print("Welcome to Twiggy Genie! 🍔")

    message = "Find vegetarian restaurants in Delhi."

    print("\nUser:", message)

    response = await generate_response(
        user_message=message,
        access_token=get_test_token()
    )

    print("\nTwiggy Genie:", response)


asyncio.run(main())