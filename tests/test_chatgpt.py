import copy
import json
import sys
import types
import unittest
from unittest.mock import AsyncMock, patch


js = sys.modules.setdefault("js", types.ModuleType("js"))
js.Headers = getattr(js, "Headers", object)
js.Response = getattr(js, "Response", object)
js.fetch = getattr(js, "fetch", object)
sys.modules.setdefault("pyodide", types.ModuleType("pyodide"))
ffi = sys.modules.setdefault("pyodide.ffi", types.ModuleType("pyodide.ffi"))
ffi.to_js = lambda value, **_kwargs: value

from appkittie_mcp import chatgpt, oauth
from appkittie_mcp.tools import TOOLS
import worker


def response(body, status=200, extra_headers=None):
    return {"body": body, "status": status, "headers": extra_headers or {}}


def request(body, token=None, path=oauth.CHATGPT_PATH):
    return types.SimpleNamespace(
        url="https://mcp.appkittie.com" + path,
        method="POST",
        headers={"Authorization": f"Bearer {token}"} if token else {},
        text=AsyncMock(return_value=json.dumps(body)),
    )


class ChatGPTTests(unittest.IsolatedAsyncioTestCase):
    def test_oauth_metadata_and_public_tool_are_explicit(self):
        original = copy.deepcopy(TOOLS)
        for tool in chatgpt.tool_definitions(TOOLS):
            expected = [{"type": "noauth"}] if tool["name"] == "get_supported_countries" else [{"type": "oauth2", "scopes": ["appkittie:read"]}]
            self.assertEqual(tool["securitySchemes"], expected)
            self.assertEqual(tool["_meta"]["securitySchemes"], expected)
        self.assertEqual(TOOLS, original)
        self.assertEqual(oauth.resource_metadata(oauth.CHATGPT_PATH)["resource"], oauth.MCP_ORIGIN + oauth.CHATGPT_PATH)

    async def test_signed_out_protected_call_prompts_for_chatgpt_linking(self):
        body = {"jsonrpc": "2.0", "id": 0, "method": "tools/call", "params": {"name": "list_favorite_apps"}}
        with patch.object(oauth, "json_response", side_effect=response), patch.object(worker, "handle_rpc", new_callable=AsyncMock) as dispatch:
            result = await worker.on_fetch(request(body), {})
            self.assertEqual(result["status"], 200)
            self.assertEqual(result["headers"]["Cache-Control"], "no-store")
            self.assertEqual(result["body"]["id"], 0)
            tool = result["body"]["result"]
            self.assertTrue(tool["isError"])
            challenge, = tool["_meta"]["mcp/www_authenticate"]
            self.assertIn('resource_metadata="https://mcp.appkittie.com/.well-known/oauth-protected-resource/chatgpt/mcp"', challenge)
            self.assertIn('scope="appkittie:read"', challenge)
            self.assertIn('error="insufficient_scope"', challenge)
            self.assertIn('error_description="Connect your AppKittie account"', challenge)
            self.assertEqual((await worker.on_fetch(request(body, path="/mcp"), {}))["status"], 401)
            dispatch.assert_not_awaited()

    async def test_expired_chatgpt_token_keeps_http_refresh_challenge(self):
        body = {"id": "call", "method": "tools/call", "params": {"name": "list_favorite_apps"}}
        with patch.object(oauth, "json_response", side_effect=response), patch.object(oauth, "research_credential", new=AsyncMock(return_value=None)):
            result = await worker.on_fetch(request(body, "ak_oauth_access_expired"), {})
            self.assertEqual(result["status"], 401)
            challenge = result["headers"]["WWW-Authenticate"]
            self.assertIn('error="invalid_token"', challenge)
            self.assertEqual(result["body"]["result"]["_meta"]["mcp/www_authenticate"], [challenge])
            self.assertNotIn("ak_oauth_access_expired", json.dumps(result))

    async def test_protected_tool_never_dispatches_without_valid_oauth(self):
        body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "search_apps", "arguments": {}}}
        with patch.object(oauth, "json_response", side_effect=response), patch.object(worker, "handle_rpc", new_callable=AsyncMock) as dispatch:
            result = await worker.on_fetch(request(body, "appkittie_old_key"), {})
            self.assertEqual(result["status"], 401)
            self.assertIn(oauth.METADATA + oauth.CHATGPT_PATH, result["headers"]["WWW-Authenticate"])
            dispatch.assert_not_awaited()

    async def test_public_discovery_and_countries_need_no_account(self):
        for method, params in (("initialize", {}), ("tools/list", {}), ("tools/call", {"name": "get_supported_countries", "arguments": {}})):
            with patch.object(oauth, "research_credential", new_callable=AsyncMock) as validate, patch.object(worker, "json_response", side_effect=response):
                result = await worker.on_fetch(request({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}), {})
                self.assertEqual(result["status"], 200)
                validate.assert_not_awaited()
                if method == "tools/list":
                    self.assertIn("securitySchemes", result["body"]["result"]["tools"][0])

    async def test_batch_auth_prevents_partial_execution(self):
        body = [{"id": 1, "method": "tools/call", "params": {"name": "get_supported_countries"}}, {"id": 2, "method": "tools/call", "params": {"name": "search_apps"}}]
        with patch.object(oauth, "json_response", side_effect=response), patch.object(worker, "handle_rpc", new_callable=AsyncMock) as dispatch:
            self.assertEqual((await worker.on_fetch(request(body), {}))["status"], 401)
            dispatch.assert_not_awaited()

    async def test_valid_oauth_dispatch_and_legacy_key_are_supported(self):
        body = {"id": 1, "method": "tools/call", "params": {"name": "search_apps"}}
        for path, token in ((oauth.CHATGPT_PATH, "ak_oauth_access_test"), ("/mcp", "appkittie_existing_key")):
            with patch.object(oauth, "research_credential", new=AsyncMock(return_value="ak_mcp_read_test")) as validate, patch.object(worker, "handle_rpc", new=AsyncMock(return_value={"ok": True})) as dispatch, patch.object(worker, "json_response", side_effect=response):
                self.assertEqual((await worker.on_fetch(request(body, token, path), {}))["status"], 200)
                dispatch.assert_awaited_once_with(body, "ak_mcp_read_test" if path == oauth.CHATGPT_PATH else token, {}, path == oauth.CHATGPT_PATH)
                self.assertEqual(validate.await_count, int(path == oauth.CHATGPT_PATH))

    async def test_malformed_envelopes_are_rejected(self):
        for body in (None, [], "string", {"method": "tools/call", "params": []}, [False]):
            with patch.object(worker, "json_response", side_effect=response):
                result = await worker.on_fetch(request(body), {})
                self.assertEqual(result["body"]["error"]["code"], -32600)

    async def test_domain_verification_is_plain_text_and_requires_configuration(self):
        req = request({}, path="/.well-known/openai-apps-challenge")
        req.method = "GET"
        with patch.object(worker, "text_response", side_effect=lambda body, status: (body, status)):
            self.assertEqual(await worker.on_fetch(req, {}), ("Not configured", 404))
            self.assertEqual(await worker.on_fetch(req, {"OPENAI_APPS_CHALLENGE": "challenge-value"}), ("challenge-value", 200))
