import asyncio
import json
import os

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from app.deployment_config import get_mcp_url

MCP_URL = get_mcp_url()


def _build_mcp_headers(access_token: str) -> dict[str, str]:
    headers = {"Authorization": f"Bearer {access_token}"}
    bypass_secret = os.getenv("VERCEL_AUTOMATION_BYPASS_SECRET", "").strip()
    if bypass_secret:
        headers["x-vercel-protection-bypass"] = bypass_secret
    return headers


def _decode_tool_result(result, tool_name: str = "unknown"):
    if getattr(result, "isError", False):
        error_text = "\n".join(
            getattr(item, "text", str(item))
            for item in getattr(result, "content", []) or []
        )
        raise RuntimeError(error_text or f"MCP tool '{tool_name}' failed")

    structured = getattr(result, "structuredContent", None)
    if isinstance(structured, dict) and "result" in structured:
        text_result = structured["result"]
        if isinstance(text_result, str):
            try:
                return json.loads(text_result)
            except json.JSONDecodeError:
                return text_result
    if structured:
        return structured

    content = []
    for item in getattr(result, "content", []) or []:
        text = getattr(item, "text", None)
        if text is not None:
            try:
                content.append(json.loads(text))
            except json.JSONDecodeError:
                content.append(text)
        else:
            content.append(str(item))

    if len(content) == 1:
        return content[0]
    return content


async def get_mcp_tools(access_token: str):
    async with streamablehttp_client(
        MCP_URL,
        headers=_build_mcp_headers(access_token)
    ) as (read_stream, write_stream, get_session_id):

        async with ClientSession(
            read_stream,
            write_stream
        ) as session:

            await session.initialize()

            tools = await session.list_tools()

            return [
                {
                    "name": tool.name,
                    "description": tool.description,
                    "input_schema": tool.inputSchema
                }
                for tool in tools.tools
            ]


async def call_mcp_tool(
    access_token: str,
    tool_name: str,
    arguments: dict
):
    async with streamablehttp_client(
        MCP_URL,
        headers=_build_mcp_headers(access_token)
    ) as (read_stream, write_stream, get_session_id):

        async with ClientSession(
            read_stream,
            write_stream
        ) as session:

            await session.initialize()

            result = await session.call_tool(
                tool_name,
                arguments=arguments
            )

            return _decode_tool_result(result, tool_name)