import asyncio
from app.mcp_client import get_mcp_tools

TOKEN = "PASTE_YOUR_JWT_TOKEN_HERE"


async def main():

    tools = await get_mcp_tools(TOKEN)

    print("\nTwiggy Genie MCP Tools:\n")

    for tool in tools:
        print(tool["name"])
        print(tool["description"])
        print("-" * 40)


asyncio.run(main())