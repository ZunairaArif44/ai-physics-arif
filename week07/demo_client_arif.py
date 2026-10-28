"""Optional command-line demo: Claude (Anthropic API) calling jpsi-gpd-server over MCP.

The main in-class demo uses Claude Desktop (see README). This script is the same idea without the app,
and is the seed of the Week 9 agent: it starts the server over stdio, gives Claude the server's tools,
and runs the tool calls Claude asks for until Claude answers.

Needs:  pip install -r requirements-demo.txt   and a file .env (never committed) containing
        ANTHROPIC_API_KEY=...        optional: CLAUDE_MODEL=claude-sonnet-5-5
Run:    python demo_client_arif.py "List the ZEUS tables and tell me which ones hold dsigma/dt."
"""
import asyncio
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from anthropic import Anthropic
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = Path(__file__).resolve().parent
MAX_STEPS = 12          # iteration cap: the agent may make at most this many model calls
SYSTEM = ("You are a physics research assistant. Use only the jpsi-gpd-server tools for numbers: never write "
          "a cross section, normalization or chi^2 from memory. Report the tool results and say which tool gave them.")


async def main(question: str) -> None:
    load_dotenv(HERE / ".env")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY not set: put it in week07/.env (this file is git-ignored).")
    model = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5")
    client = Anthropic()
    params = StdioServerParameters(command=sys.executable, args=[str(HERE / "mcp_server_arif.py")], env=dict(os.environ))
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = [{"name": t.name, "description": t.description or "", "input_schema": t.inputSchema}
                     for t in (await session.list_tools()).tools]
            messages = [{"role": "user", "content": question}]
            for step in range(MAX_STEPS):
                resp = client.messages.create(model=model, max_tokens=2000, system=SYSTEM,
                                              tools=tools, messages=messages)
                messages.append({"role": "assistant", "content": resp.content})
                if resp.stop_reason != "tool_use":
                    print("\n".join(b.text for b in resp.content if b.type == "text"))
                    return
                results = []
                for block in resp.content:
                    if block.type == "tool_use":
                        print(f"[step {step}] tool call: {block.name} {json.dumps(block.input)}", file=sys.stderr)
                        r = await session.call_tool(block.name, block.input)
                        text = json.dumps(r.structuredContent) if r.structuredContent else r.content[0].text
                        results.append({"type": "tool_result", "tool_use_id": block.id,
                                        "content": text[:20000], "is_error": bool(r.isError)})
                messages.append({"role": "user", "content": results})
            print(f"Stopped after {MAX_STEPS} model calls (iteration cap).")


if __name__ == "__main__":
    asyncio.run(main(" ".join(sys.argv[1:]) or "List the ZEUS J/psi tables and say which hold dsigma/dt."))
