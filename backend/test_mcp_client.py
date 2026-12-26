import asyncio
from app.mcp_client import get_mcp_tools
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

    tools = await get_mcp_tools(get_test_token())

    print("\nTwiggy Genie MCP Tools:\n")

    for tool in tools:
        print(tool["name"])
        print(tool["description"])
        print("-" * 40)


asyncio.run(main())