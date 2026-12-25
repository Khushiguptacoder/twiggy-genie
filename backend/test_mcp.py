import asyncio
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIyIiwiZXhwIjoxNzk4Mjg2MDE4fQ._0q80bCkCq4bW487IMqNI68xF6WD0uXyHUAsh50A7uY"

async def main():

    headers = {
        "Authorization": f"Bearer {TOKEN}"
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