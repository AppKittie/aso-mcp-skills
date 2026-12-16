"""
AppKittie MCP Server - Cloudflare Workers (Python)

This file is intentionally small: it owns the Cloudflare Worker entrypoint and
MCP JSON-RPC routing. Tool definitions and handlers live in appkittie_mcp/tools.
"""

import json

from appkittie_mcp import chatgpt, oauth
from appkittie_mcp.api import DelegatedAccessExpired
from appkittie_mcp.constants import PROTOCOL_VERSION, SERVER_NAME, SERVER_VERSION
from appkittie_mcp.http import empty_response, json_response, redirect_response, text_response
from appkittie_mcp.instructions import INSTRUCTIONS
from appkittie_mcp.prompts import PROMPTS, render_prompt
from appkittie_mcp.rpc import rpc_error, rpc_success, tool_result
from appkittie_mcp.tools import TOOLS, TOOL_HANDLERS


def extract_api_key(request):
    auth = request.headers.get("Authorization") or ""
    if auth[:7].lower() == "bearer ":
        return auth[7:].strip()

    for header in ("X-AppKittie-API-Key", "X-API-Key", "Api-Key"):
        value = request.headers.get(header) or ""
        if value:
            return value.strip()

    return None


def handle_initialize(req_id):
    return rpc_success(req_id, {
        "protocolVersion": PROTOCOL_VERSION,
        "capabilities": {"tools": {}, "prompts": {}},
        "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        "instructions": INSTRUCTIONS,
    })


def handle_tools_list(req_id, for_chatgpt=False):
    return rpc_success(req_id, {"tools": chatgpt.tool_definitions(TOOLS) if for_chatgpt else TOOLS})


def handle_prompts_list(req_id):
    return rpc_success(req_id, {"prompts": PROMPTS})


def handle_prompts_get(req_id, params):
    name = params.get("name", "")
    arguments = params.get("arguments", {})
    prompt = next((item for item in PROMPTS if item["name"] == name), None)
    if not prompt:
        return rpc_error(req_id, -32602, f"Unknown prompt: {name}")
    return rpc_success(req_id, {"messages": render_prompt(name, arguments)})


async def handle_tool_call(req_id, params, api_key):
    tool_name = params.get("name", "")
    arguments = params.get("arguments", {})
    handler = TOOL_HANDLERS.get(tool_name)

    if not handler:
        return rpc_error(req_id, -32602, f"Unknown tool: {tool_name}")

    if not api_key:
        if tool_name == "get_supported_countries":
            return await _call_tool(req_id, handler, arguments, "")

        return rpc_success(
            req_id,
            tool_result(
                "Authentication required. Pass your AppKittie API key as a "
                "Bearer token in the Authorization header.",
                is_error=True,
            ),
        )

    return await _call_tool(req_id, handler, arguments, api_key)


async def _call_tool(req_id, handler, arguments, api_key):
    try:
        result = await handler(arguments, api_key)
        return rpc_success(req_id, result)
    except DelegatedAccessExpired:
        raise
    except Exception:
        return rpc_success(
            req_id,
            tool_result("AppKittie could not complete this tool call. Please try again.", is_error=True),
        )


async def handle_rpc(rpc, api_key, env, for_chatgpt=False):
    """Process a single JSON-RPC message."""
    method = rpc.get("method", "")
    req_id = rpc.get("id")
    params = rpc.get("params", {})
    is_notification = req_id is None

    if method == "initialize":
        return handle_initialize(req_id)

    if method == "notifications/initialized":
        return None

    if method == "ping":
        return rpc_success(req_id, {})

    if method == "tools/list":
        return handle_tools_list(req_id, for_chatgpt)

    if method == "prompts/list":
        return handle_prompts_list(req_id)

    if method == "prompts/get":
        return handle_prompts_get(req_id, params)

    if method == "tools/call":
        return await handle_tool_call(req_id, params, api_key)

    if is_notification:
        return None

    return rpc_error(req_id, -32601, f"Method not found: {method}")


async def on_fetch(request, env):
    path = oauth.request_path(request)

    if request.method == "OPTIONS":
        return empty_response(204)

    if request.method == "GET" and path == "/.well-known/openai-apps-challenge":
        challenge = oauth.env_get(env, "OPENAI_APPS_CHALLENGE")
        return text_response(challenge or "Not configured", status=200 if challenge else 404)

    if request.method == "GET":
        if path in (oauth.METADATA, oauth.METADATA + oauth.MCP_PATH):
            return json_response(oauth.resource_metadata(oauth.MCP_PATH))
        if path == oauth.METADATA + oauth.CHATGPT_PATH:
            return json_response(oauth.resource_metadata(oauth.CHATGPT_PATH))
        if path == "/.well-known/oauth-authorization-server":
            return redirect_response(oauth.API_BASE + path)

    # The issuer is on www. Retire the API-key handoff completely, including
    # cached legacy clients. Never redirect a POST containing an old secret.
    if path == "/token" and request.method == "POST":
        # Cached clients may send the original API key as a refresh token.
        # Prompt a new sign-in through discovery. Never read or forward it.
        return json_response(
            {"error": "invalid_grant", "error_description": "Reconnect to AppKittie to approve access."},
            status=400, extra_headers={"Cache-Control": "no-store", "Pragma": "no-cache"},
        )
    if path in ("/authorize", "/token"):
        return json_response(
            {"error": "invalid_request", "error_description": "Reconnect using AppKittie OAuth"},
            status=410, extra_headers={"Cache-Control": "no-store"},
        )
    if path not in ("/", oauth.MCP_PATH, oauth.CHATGPT_PATH):
        return json_response({"error": "Not found"}, status=404)

    if request.method == "GET":
        # MCP Streamable HTTP: clients open a listening SSE stream via GET.
        # We don't support server-initiated streams, so return 405 per spec —
        # a 200 here puts the client in a tight reconnect loop.
        accept = request.headers.get("Accept") or ""
        if "text/event-stream" in accept or path in (oauth.MCP_PATH, oauth.CHATGPT_PATH):
            return empty_response(405)

    if request.method == "GET":
        return json_response({
            "name": SERVER_NAME,
            "version": SERVER_VERSION,
            "protocol": "MCP",
            "description": (
                "AppKittie MCP Server - discover App Store and Google Play apps, "
                "research ASO keywords, and access download/revenue intelligence."
            ),
            "tools": len(TOOLS),
            "docs": "https://appkittie.com/docs",
        })

    if request.method == "DELETE":
        return empty_response(200)

    if request.method != "POST":
        return json_response(
            {"error": "Method not allowed. Use POST for MCP messages."},
            status=405,
        )

    try:
        body_text = await request.text()
        rpc = json.loads(body_text)
    except Exception:
        return json_response(rpc_error(None, -32700, "Parse error: invalid JSON"))

    api_key = extract_api_key(request)

    # Invalid envelopes must not reach dispatch or bypass the protected-tool check.
    messages = rpc if isinstance(rpc, list) else [rpc]
    if not messages or any(
        not isinstance(message, dict)
        or not isinstance(message.get("method"), str)
        or not isinstance(message.get("params", {}), dict)
        or (message["method"] == "tools/call"
            and not isinstance(message.get("params", {}).get("name"), str))
        for message in messages
    ):
        return json_response(rpc_error(None, -32600, "Invalid Request"))

    for_chatgpt = path == oauth.CHATGPT_PATH
    resource_path = oauth.CHATGPT_PATH if for_chatgpt else oauth.MCP_PATH
    protected = oauth.calls_protected_tool(messages, TOOL_HANDLERS)
    tool_id = rpc.get("id") if for_chatgpt and protected and isinstance(rpc, dict) else None
    # Challenge during setup so Claude discovers sign-in before the first
    # billable call. The root API-key endpoint and mixed ChatGPT stay public
    # for initialization and public tools.
    initializing = path == oauth.MCP_PATH and any(m["method"] == "initialize" for m in messages)
    if not api_key and (protected or initializing):
        return oauth.auth_challenge(resource_path, tool_id=tool_id)

    if api_key and (for_chatgpt or not api_key.startswith("appkittie_")):
        # Legacy API-key headers must never be treated as OAuth credentials.
        auth = request.headers.get("Authorization") or ""
        if path == "/" or auth[:7].lower() != "bearer ":
            return oauth.auth_challenge(resource_path, invalid=True, tool_id=tool_id)
        try:
            api_key = await oauth.research_credential(api_key, resource_path, env)
        except Exception as error:
            oauth.log_exchange_failure(resource_path, error)
            return json_response({"error": "Authorization service unavailable"}, status=503)
        if not api_key:
            return oauth.auth_challenge(resource_path, invalid=True, tool_id=tool_id)

    results = []
    for message in messages:
        try:
            result = await handle_rpc(message, api_key, env, for_chatgpt)
        except DelegatedAccessExpired:
            if not results:
                return oauth.auth_challenge(resource_path, invalid=True, tool_id=tool_id)
            # A 401 would make clients replay already completed, billable calls.
            result = rpc_success(
                message.get("id"), tool_result("Reconnect your AppKittie account.", is_error=True),
            )
        if result is not None:
            results.append(result)

    if not results:
        return empty_response()
    return json_response(results if isinstance(rpc, list) else results[0])
