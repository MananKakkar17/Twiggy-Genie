import asyncio
from contextlib import asynccontextmanager

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.shared._httpx_utils import create_mcp_http_client


@asynccontextmanager
async def connect(url: str, token: str):
    http = create_mcp_http_client(headers={"Authorization": f"Bearer {token}"})
    async with http, Client(streamable_http_client(url, http_client=http)) as client:
        yield client


def run(coro):
    return asyncio.run(coro)


def call(url: str, token: str, name: str, arguments: dict | None = None):
    async def go():
        async with connect(url, token) as client:
            return await client.call_tool(name, arguments or {})

    return run(go())


def calls(url: str, token: str, steps: list[tuple[str, dict]]):
    async def go():
        results = []
        async with connect(url, token) as client:
            for name, arguments in steps:
                results.append(await client.call_tool(name, arguments))
        return results

    return run(go())


def rpc(url: str, token: str | None, method: str, params: dict | None = None, rid: int = 1):
    headers = {
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = {"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}}
    return httpx2.post(url, json=body, headers=headers, timeout=30)
