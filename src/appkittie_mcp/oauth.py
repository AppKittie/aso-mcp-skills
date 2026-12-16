"""MCP resource discovery and private token exchange with AppKittie's issuer."""

import json
from urllib.parse import urlencode, urlsplit

import js
from js import Headers, fetch
from pyodide.ffi import to_js

from .constants import API_BASE
from .http import json_response
from .rpc import rpc_success, tool_result

MCP_ORIGIN = "https://mcp.appkittie.com"
MCP_PATH = "/mcp"
CHATGPT_PATH = "/chatgpt/mcp"
METADATA = "/.well-known/oauth-protected-resource"
OAUTH_SCOPE = "appkittie:read"
PUBLIC_TOOLS = {"get_supported_countries"}


class ExchangeFailure(RuntimeError):
    def __init__(self, reason, status=None):
        super().__init__(reason)
        self.reason = reason
        self.status = status


def log_exchange_failure(path, error):
    # Never log exception text, URLs, request headers, or the issuer response body.
    event = {"message": "mcp_oauth_exchange_failed", "resource": path, "reason": "exchange_error"}
    if isinstance(error, ExchangeFailure):
        event["reason"] = error.reason
        if error.status is not None:
            event["issuer_status"] = error.status
    js.console.error(to_js(event, dict_converter=js.Object.fromEntries))


def env_get(env, name):
    if isinstance(env, dict):
        return env.get(name)
    return getattr(env, name, None)


def request_path(request):
    return urlsplit(str(request.url)).path or "/"


def resource_metadata(path):
    return {
        "resource": MCP_ORIGIN + path,
        "authorization_servers": [API_BASE],
        "bearer_methods_supported": ["header"],
        "scopes_supported": [OAUTH_SCOPE],
        "resource_documentation": API_BASE + "/mcp",
        "resource_policy_uri": API_BASE + "/privacy",
        "resource_tos_uri": API_BASE + "/terms",
    }


def auth_challenge(path, invalid=False, *, tool_id=None):
    description = "Connect your AppKittie account"
    challenge = (
        f'Bearer resource_metadata="{MCP_ORIGIN}{METADATA}{path}", '
        f'scope="{OAUTH_SCOPE}"'
    )
    chatgpt_tool = path == CHATGPT_PATH and tool_id is not None
    if invalid or chatgpt_tool:
        error = "invalid_token" if invalid else "insufficient_scope"
        challenge += f', error="{error}", error_description="{description}"'

    headers = {"Cache-Control": "no-store"}
    body = {"error": "invalid_token", "error_description": description}
    if chatgpt_tool:
        # A mixed-auth ChatGPT connection starts anonymously. Its first
        # protected tool must prompt for linking inside the MCP tool result.
        result = tool_result(description, is_error=True)
        result["_meta"] = {"mcp/www_authenticate": [challenge]}
        body = rpc_success(tool_id, result)
        if not invalid:
            return json_response(body, extra_headers=headers)

    # Invalid credentials still need an HTTP challenge for token refresh.
    headers["WWW-Authenticate"] = challenge
    return json_response(body, status=401, extra_headers=headers)


async def research_credential(token, path, env):
    """Exchange the MCP token for a separate short-lived REST credential."""
    if not token or not token.startswith("ak_oauth_access_") or len(token) > 128:
        return None
    worker_secret = env_get(env, "MCP_OAUTH_WORKER_SECRET")
    if not worker_secret:
        raise ExchangeFailure("missing_worker_secret")
    resource = MCP_ORIGIN + path
    headers = Headers.new()
    # Keep credentials out of query strings and custom request headers.
    headers.set("Authorization", f"Bearer {worker_secret}")
    headers.set("Content-Type", "application/x-www-form-urlencoded")
    response = await fetch(
        API_BASE + "/api/mcp/oauth/session",
        to_js(
            {
                "method": "POST", "headers": headers, "redirect": "manual",
                "body": urlencode({"token": token, "resource": resource}),
            },
            dict_converter=js.Object.fromEntries,
        ),
    )
    if response.status == 401:
        return None
    if response.status != 200:
        reason = "worker_auth_rejected" if response.status == 403 else "issuer_http_error"
        raise ExchangeFailure(reason, response.status)
    try:
        data = json.loads(await response.text())
    except ValueError:
        raise ExchangeFailure("invalid_issuer_json", response.status) from None
    if not isinstance(data, dict):
        return None
    credential = data.get("credential")
    if (
        data.get("scope") != OAUTH_SCOPE
        or data.get("resource") != resource
        or data.get("issuer") != API_BASE
        or not isinstance(credential, str)
        or not credential.startswith("ak_mcp_read_")
    ):
        return None
    return credential


def calls_protected_tool(messages, tool_handlers):
    return any(
        message["method"] == "tools/call"
        and message["params"]["name"] in tool_handlers
        and message["params"]["name"] not in PUBLIC_TOOLS
        for message in messages
    )
