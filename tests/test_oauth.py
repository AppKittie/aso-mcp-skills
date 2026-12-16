import json
import types
import unittest
from unittest.mock import AsyncMock, Mock, patch
from urllib.parse import parse_qs

from test_chatgpt import request, response
from appkittie_mcp import api, oauth
from appkittie_mcp.constants import API_BASE
import worker


TOOL = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "search_apps"}}
ENV = {"MCP_OAUTH_WORKER_SECRET": "test-secret"}
ACCESS = "ak_oauth_access_test"
CREDENTIAL = "ak_mcp_read_test"
RESOURCE = "https://mcp.appkittie.com/mcp"


class Headers(dict):
    new = classmethod(lambda cls: cls())
    set = dict.__setitem__


def reply(data, status=200):
    return types.SimpleNamespace(status=status, text=AsyncMock(return_value=json.dumps(data)))


class OAuthTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        for target in (worker, oauth):
            self.enterContext(patch.object(target, "json_response", side_effect=response))
        self.enterContext(patch.object(oauth, "Headers", Headers))
        self.enterContext(patch.object(oauth.js, "Object", types.SimpleNamespace(fromEntries=None), create=True))
        self.console = self.enterContext(patch.object(oauth.js, "console", Mock(), create=True))
        self.fetch = self.enterContext(patch.object(oauth, "fetch", new_callable=AsyncMock))

    async def test_discovery_uses_the_canonical_issuer_and_exact_resource(self):
        init = {"id": 1, "method": "initialize"}
        for body in (init, TOOL, [init, TOOL]):
            res = await worker.on_fetch(request(body, path="/mcp"), ENV)
            self.assertEqual(res["status"], 401)
            self.assertIn('resource_metadata="https://mcp.appkittie.com/.well-known/oauth-protected-resource/mcp"',
                          res["headers"]["WWW-Authenticate"])
        for path in ("", "/mcp", "/chatgpt/mcp"):
            req = request({}, path=oauth.METADATA + path)
            req.method = "GET"
            res = await worker.on_fetch(req, ENV)
            self.assertEqual(res["status"], 200)
            self.assertEqual(res["body"]["resource"], oauth.MCP_ORIGIN + (path or "/mcp"))
            self.assertEqual(res["body"]["authorization_servers"], [API_BASE])
        self.fetch.assert_not_awaited()

    async def test_retired_shim_cannot_redirect_or_return_keys(self):
        for path, method in (("/authorize?redirect_uri=https://example.test", "GET"),
                             ("/authorize", "POST"), ("/token", "GET")):
            req = request({"client_secret": "appkittie_private"}, path=path)
            req.method = method
            res = await worker.on_fetch(req, ENV)
            self.assertEqual(res["status"], 410)
            self.assertNotIn("Location", res["headers"])
            self.assertNotIn("appkittie_private", json.dumps(res))
        self.fetch.assert_not_awaited()

    async def test_old_refresh_requests_require_consent_and_do_not_forward_a_key(self):
        req = request({"grant_type": "refresh_token", "refresh_token": "appkittie_old"}, path="/token")
        res = await worker.on_fetch(req, ENV)
        self.assertEqual(res["status"], 400)
        self.assertEqual(res["body"]["error"], "invalid_grant")
        self.assertEqual(res["headers"]["Cache-Control"], "no-store")
        self.assertNotIn("Location", res["headers"])
        self.assertNotIn("appkittie_old", json.dumps(res))
        req.text.assert_not_awaited()
        self.fetch.assert_not_awaited()

    async def test_credential_exchange_checks_all_claims_before_dispatch(self):
        valid = {"scope": "appkittie:read", "resource": RESOURCE, "issuer": API_BASE, "credential": CREDENTIAL}
        with patch.object(worker, "handle_rpc", new=AsyncMock(return_value={"ok": True})) as dispatch:
            for changes in ({"scope": "write"}, {"resource": oauth.MCP_ORIGIN + oauth.CHATGPT_PATH},
                            {"issuer": "https://other.test"}, {"credential": ACCESS}, {"credential": None}):
                self.fetch.return_value = reply({**valid, **changes})
                result = await worker.on_fetch(request([TOOL, TOOL], ACCESS, "/mcp"), ENV)
                self.assertEqual(result["status"], 401)
                dispatch.assert_not_awaited()
            self.fetch.return_value = reply(valid)
            result = await worker.on_fetch(request(TOOL, ACCESS, "/mcp"), ENV)
            dispatch.assert_awaited_once_with(TOOL, CREDENTIAL, ENV, False)
            url, options = self.fetch.await_args.args
            self.assertEqual(url, API_BASE + "/api/mcp/oauth/session")
            self.assertEqual(options["redirect"], "manual")
            self.assertEqual(options["method"], "POST")
            self.assertEqual(parse_qs(options["body"]), {"token": [ACCESS], "resource": [RESOURCE]})
            self.assertEqual(options["headers"]["Authorization"], "Bearer " + ENV["MCP_OAUTH_WORKER_SECRET"])
            self.assertNotIn(CREDENTIAL, json.dumps(result))
            self.console.error.assert_not_called()

    async def test_invalid_token_is_distinct_from_issuer_outage(self):
        with patch.object(worker, "handle_rpc", new_callable=AsyncMock) as dispatch:
            self.fetch.return_value = reply({"active": False}, 401)
            self.assertEqual((await worker.on_fetch(request(TOOL, ACCESS, "/mcp"), ENV))["status"], 401)
            self.console.error.assert_not_called()
            for code, reason in ((403, "worker_auth_rejected"), (302, "issuer_http_error"), (500, "issuer_http_error")):
                self.console.error.reset_mock()
                self.fetch.return_value = reply({"private": CREDENTIAL}, code)
                result = await worker.on_fetch(request(TOOL, ACCESS, "/mcp"), ENV)
                self.assertEqual(result["status"], 503)
                self.assertEqual(result["body"], {"error": "Authorization service unavailable"})
                self.console.error.assert_called_once_with({
                    "message": "mcp_oauth_exchange_failed", "resource": "/mcp",
                    "reason": reason, "issuer_status": code,
                })
                self.fetch.return_value.text.assert_not_awaited()
            dispatch.assert_not_awaited()

    async def test_exchange_log_never_includes_input_or_exception_text(self):
        private = f"{ACCESS} {CREDENTIAL} {ENV['MCP_OAUTH_WORKER_SECRET']}"
        req = request(TOOL, ACCESS, "/chatgpt/mcp?private=query")
        for reason, env in (("missing_worker_secret", {}), ("exchange_error", ENV), ("invalid_issuer_json", ENV)):
            self.console.error.reset_mock()
            self.fetch.side_effect = RuntimeError(private) if reason == "exchange_error" else None
            self.fetch.return_value = reply({})
            self.fetch.return_value.text.return_value = private
            result = await worker.on_fetch(req, env)
            self.assertEqual(result["status"], 503)
            self.assertEqual(result["body"], {"error": "Authorization service unavailable"})
            event = {"message": "mcp_oauth_exchange_failed", "resource": "/chatgpt/mcp", "reason": reason}
            if reason == "invalid_issuer_json":
                event["issuer_status"] = 200
            self.console.error.assert_called_once_with(event)
            if not env:
                self.fetch.assert_not_awaited()

    async def test_revocation_between_exchange_and_api_call_challenges_client(self):
        favorites = {**TOOL, "params": {"name": "list_favorite_apps"}}
        self.fetch.return_value = reply({
            "scope": "appkittie:read", "resource": RESOURCE, "issuer": API_BASE, "credential": CREDENTIAL,
        })
        with patch.object(api, "Headers", Headers), patch.object(api, "fetch", new_callable=AsyncMock) as fetch:
            fetch.return_value = reply({"error": "revoked"}, 401)
            result = await worker.on_fetch(request(favorites, ACCESS, "/mcp"), ENV)
            self.assertEqual(result["status"], 401)
            self.assertIn('error="invalid_token"', result["headers"]["WWW-Authenticate"])
            self.assertEqual(fetch.await_args.args[1]["redirect"], "manual")
            self.assertNotIn(CREDENTIAL, json.dumps(result))

            # A completed call in a batch must not be automatically repeated.
            fetch.side_effect = [reply({"data": []}), reply({"error": "revoked"}, 401)]
            batch = await worker.on_fetch(request([favorites, {**favorites, "id": 2}], ACCESS, "/mcp"), ENV)
            self.assertEqual(batch["status"], 200)
            self.assertNotIn("isError", batch["body"][0]["result"])
            self.assertTrue(batch["body"][1]["result"]["isError"])

    async def test_internal_errors_cannot_echo_credentials(self):
        with patch.dict(worker.TOOL_HANDLERS, {"search_apps": AsyncMock(side_effect=RuntimeError(CREDENTIAL))}):
            self.fetch.return_value = reply({
                "scope": "appkittie:read", "resource": RESOURCE, "issuer": API_BASE, "credential": CREDENTIAL,
            })
            result = await worker.on_fetch(request(TOOL, ACCESS, "/mcp"), ENV)
            self.assertTrue(result["body"]["result"]["isError"])
            self.assertNotIn(CREDENTIAL, json.dumps(result))

    async def test_legacy_keys_and_public_tools_remain_available(self):
        for path in ("/", "/mcp"):
            for name in ("Authorization", "X-AppKittie-API-Key", "X-API-Key", "Api-Key"):
                req = request(TOOL, path=path)
                req.headers[name] = ("Bearer " if name == "Authorization" else "") + "appkittie_test"
                with patch.object(worker, "handle_rpc", new=AsyncMock(return_value={"ok": True})) as dispatch:
                    self.assertEqual((await worker.on_fetch(req, {}))["status"], 200)
                    dispatch.assert_awaited_once_with(TOOL, "appkittie_test", {}, False)
            public = {**TOOL, "params": {"name": "get_supported_countries"}}
            self.assertEqual((await worker.on_fetch(request(public, path=path), {}))["status"], 200)
        self.fetch.assert_not_awaited()

    async def test_only_bearer_access_tokens_can_reach_exchange(self):
        for path, header, token in (("/mcp", "X-API-Key", ACCESS), ("/", "Authorization", "Bearer " + ACCESS),
                                    ("/mcp", "Authorization", "Bearer ak_oauth_refresh_test"),
                                    ("/mcp", "Authorization", "Bearer " + CREDENTIAL)):
            req = request(TOOL, path=path)
            req.headers[header] = token
            self.assertEqual((await worker.on_fetch(req, ENV))["status"], 401)
        self.fetch.assert_not_awaited()
