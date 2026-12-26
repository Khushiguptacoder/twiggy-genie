import asyncio
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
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

    headers = {
        "Authorization": f"Bearer {get_test_token()}"
    }

    async with streamablehttp_client(
        "http://127.0.0.1:8001/mcp",
        headers=headers
    ) as (read_stream, write_stream, get_session_id):

        async with ClientSession(
            read_stream,
            write_stream
        ) as session:

            await session.initialize()

            print("Authentication successful!")

            tools = await session.list_tools()
            print("\nAvailable MCP Tools:")

            for tool in tools.tools:
                print(tool.name)
            #search restaurants

            result = await session.call_tool(
                "search_restaurants",
                arguments={
                    "city": "Delhi"
                }

            )
            print("\nRestaurant search Result:")
            print(result)


asyncio.run(main())