import json
import sys
import types
import unittest
from unittest.mock import AsyncMock, patch


# Production uses the Pyodide bridge; contract tests need no network access.
js = types.ModuleType("js")
js.Headers = object
js.fetch = object
sys.modules.setdefault("js", js)
sys.modules.setdefault("pyodide", types.ModuleType("pyodide"))
ffi = types.ModuleType("pyodide.ffi")
ffi.to_js = lambda value, **_kwargs: value
sys.modules.setdefault("pyodide.ffi", ffi)

from appkittie_mcp.tools import TOOLS, TOOL_HANDLERS
from appkittie_mcp import identifiers
from appkittie_mcp.tools import app_scoped, get_app_countries, get_app_historicals, get_app_reviews, get_store_ranking_history
from appkittie_mcp.tools import get_ad_detail, get_app_detail, list_apple_ad_assets, search_ads


class ToolSchemaCompatibilityTests(unittest.IsolatedAsyncioTestCase):
    async def test_app_detail_preserves_transparency_and_unavailable_values(self):
        transparency = {
            "countries": [{"country": "DE", "reach": 1000}],
            "countries_by_code": {"DE": {"reach": 1000}},
            "summary": {
                "all_reach": 1000,
                "all_spend_usd": 20,
                "periods": {"last_30d": {"reach": 500, "spend_usd": 10}},
            },
        }
        for data in [
            {"tiktok_ads_transparency": transparency},
            {"meta_ads_transparency": transparency, "tiktok_ads_transparency": transparency},
            {"tiktok_ads_transparency": None},
            {},
        ]:
            response = {"data": {"app_slug": "google-play-example", **data}}
            with self.subTest(data=data), patch.object(
                get_app_detail, "api_get_app_resource",
                new=AsyncMock(return_value=(response, None)),
            ) as api:
                result = await get_app_detail.handle({"appId": "google-play-example"}, "test-key")
                api.assert_awaited_once_with("google-play-example", "", {}, "test-key")
                self.assertEqual(json.loads(result["content"][0]["text"]), response)

    async def test_app_countries_finds_the_app_by_slug_or_store_id(self):
        response = {
            "data": {
                "app_slug": "app-cal-ai-id6480417616",
                "store_id": 6480417616,
                "countries": [{"country": "US", "share": 58.31}],
            }
        }
        for args, path in [
            ({"appSlug": "app-cal-ai-id6480417616"}, "/api/v1/apps/app-cal-ai-id6480417616/countries"),
            ({"app_slug": "app-cal-ai-id6480417616"}, "/api/v1/apps/app-cal-ai-id6480417616/countries"),
            ({"storeId": "6480417616"}, "/api/v1/apps/6480417616/countries"),
            ({"store_id": 6480417616}, "/api/v1/apps/6480417616/countries"),
            ({"appStoreId": "6480417616"}, "/api/v1/apps/6480417616/countries"),
            ({"appId": "6480417616"}, "/api/v1/apps/6480417616/countries"),
            ({"storeId": "com.duolingo"}, "/api/v1/apps/google-play-comduolingo/countries"),
        ]:
            with self.subTest(args=args), patch.object(
                identifiers, "api_get", new=AsyncMock(return_value=(response, None))
            ) as api, patch.object(
                identifiers, "lookup_apple_app_slug", new_callable=AsyncMock
            ) as lookup:
                result = await TOOL_HANDLERS["get_app_countries"](args, "test-key")
                api.assert_awaited_once_with(path, {}, "test-key")
                lookup.assert_not_awaited()
                self.assertEqual(json.loads(result["content"][0]["text"]), response)

    async def test_store_id_only_falls_back_to_a_slug_after_the_id_misses(self):
        response = {"data": {"app_slug": "app-renamed-id123", "countries": []}}
        with patch.object(
            identifiers, "api_get",
            new=AsyncMock(side_effect=[(None, "App not found"), (response, None)]),
        ) as api, patch.object(
            identifiers, "lookup_apple_app_slug",
            new=AsyncMock(return_value="app-renamed-id123"),
        ):
            result = await TOOL_HANDLERS["get_app_countries"]({"storeId": "123"}, "test-key")
        self.assertEqual(
            [call.args[0] for call in api.await_args_list],
            ["/api/v1/apps/123/countries", "/api/v1/apps/app-renamed-id123/countries"],
        )
        self.assertEqual(json.loads(result["content"][0]["text"]), response)

    async def test_apple_ad_assets_preserve_media_and_pagination(self):
        response = {
            "ad_count": 8,
            "data": [{"type": "video", "src": "https://example.com/v.m3u8", "ad_count": 3}],
            "pagination": {"nextCursor": 2, "totalCount": 4},
        }
        params = {"mediaType": "video", "limit": 1, "cursor": 1}
        for key, value in [("appStoreId", "6505106046"), ("appSlug", "app-example-id123")]:
            with self.subTest(key=key), patch.object(
                identifiers, "api_get", new=AsyncMock(return_value=(response, None))
            ) as api:
                result = await TOOL_HANDLERS["list_apple_ad_assets"]({key: value, **params}, "test-key")
                api.assert_awaited_once_with(f"/api/v1/apps/{value}/apple-ads", params, "test-key")
                self.assertEqual(json.loads(result["content"][0]["text"]), response)

    async def test_days_running_filters_reach_api(self):
        properties = search_ads.TOOL["inputSchema"]["properties"]
        for key in ("minDaysRunning", "maxDaysRunning"):
            self.assertEqual(properties[key]["type"], "integer")
            self.assertEqual(properties[key]["minimum"], 1)
        args = {"minDaysRunning": 1, "maxDaysRunning": 3}
        with patch.object(
            search_ads, "api_get", new=AsyncMock(return_value=({"data": []}, None))
        ) as api:
            await search_ads.handle(args, "test-key")
        api.assert_awaited_once_with("/api/v1/ads", {**args, "view": "compact"}, "test-key")

    async def test_tiktok_ads_filter_reaches_api_and_preserves_response(self):
        self.assertIn("tiktok", search_ads.TOOL["inputSchema"]["properties"]["adSource"]["enum"])
        response = {"data": [{"ad_doc_id": "tiktok_ad_123", "ad_source": "tiktok"}]}
        for view in ("compact", "full"):
            args = {"adSource": "tiktok", "appSlug": "google-play-example"}
            if view == "full":
                args["view"] = view
            with self.subTest(view=view), patch.object(
                search_ads, "api_get", new=AsyncMock(return_value=(response, None))
            ) as api:
                result = await search_ads.handle(args, "test-key")
                api.assert_awaited_once_with("/api/v1/ads", {**args, "view": view}, "test-key")
                self.assertIn('"ad_source": "tiktok"', result["content"][0]["text"])

    async def test_tiktok_media_type_filter_reaches_api(self):
        self.assertEqual(
            search_ads.TOOL["inputSchema"]["properties"]["mediaType"]["enum"],
            ["all", "image", "video"],
        )
        for media_type in ("image", "video"):
            args = {"adSource": "tiktok", "mediaType": media_type}
            with self.subTest(media_type=media_type), patch.object(
                search_ads, "api_get", new=AsyncMock(return_value=({"data": []}, None))
            ) as api:
                await search_ads.handle(args, "test-key")
                api.assert_awaited_once_with("/api/v1/ads", {**args, "view": "compact"}, "test-key")

    async def test_google_creative_search_supplies_the_id_for_detail(self):
        self.assertIn("google", search_ads.TOOL["inputSchema"]["properties"]["adSource"]["enum"])
        for media_type in ("image", "video"):
            args = {"adSource": "google", "mediaType": media_type, "appSlug": "fitness-app", "limit": 5}
            ad = {"ad_doc_id": "google_ad_123", "ad_source": "google", "type": media_type}
            detail = {"data": {**ad, "src": "https://example.com/creative"}}
            with self.subTest(media_type=media_type), patch.object(
                search_ads, "api_get", new=AsyncMock(return_value=({"data": [ad]}, None))
            ) as search_api, patch.object(
                get_ad_detail, "api_get", new=AsyncMock(return_value=(detail, None))
            ) as detail_api:
                result = await TOOL_HANDLERS["search_ads"](args, "test-key")
                search_api.assert_awaited_once_with("/api/v1/ads", {**args, "view": "compact"}, "test-key")
                hit, = json.loads(result["content"][0]["text"])["data"]
                self.assertEqual(hit, ad)
                result = await TOOL_HANDLERS["get_ad_detail"]({"adId": hit["ad_doc_id"]}, "test-key")
                detail_api.assert_awaited_once_with("/api/v1/ads/google_ad_123", {}, "test-key")
                self.assertEqual(json.loads(result["content"][0]["text"]), detail)

    def test_all_advertised_tools_have_client_compatible_root_schemas(self):
        # Claude rejects the entire request if any tool has a root combinator.
        for tool in TOOLS:
            with self.subTest(tool=tool["name"]):
                schema = tool["inputSchema"]
                self.assertEqual(schema.get("type"), "object")
                self.assertTrue({"oneOf", "allOf", "anyOf"}.isdisjoint(schema))
                self.assertIn("properties", schema)

    async def test_missing_scope_is_rejected_before_api_calls(self):
        cases = [
            ("get_app_historicals", get_app_historicals, "api_get_app_resource", {}),
            ("get_app_countries", get_app_countries, "api_get_app_resource", {}),
            ("list_apple_ad_assets", list_apple_ad_assets, "api_get_app_resource", {}),
            ("get_app_reviews", get_app_reviews, "api_post", {}),
            ("get_store_ranking_history", get_store_ranking_history, "api_get", {"category": "BUSINESS"}),
            ("list_creators", app_scoped, "api_get", {}),
        ]
        for name, module, api_function, args in cases:
            with self.subTest(tool=name):
                with patch.object(module, api_function, new_callable=AsyncMock) as api:
                    result = await TOOL_HANDLERS[name](args, "test-key")
                self.assertTrue(result.get("isError"))
                api.assert_not_awaited()

    async def test_creators_still_accept_category_or_identifier_aliases(self):
        for key in ("category", "appSlug", "app_slug", "appId", "appStoreId", "appStoreUrl"):
            with self.subTest(key=key):
                with patch.object(app_scoped, "api_get", new=AsyncMock(return_value=({}, None))) as api:
                    result = await TOOL_HANDLERS["list_creators"]({key: "example"}, "test-key")
                self.assertFalse(result.get("isError", False))
                api.assert_awaited_once_with("/api/v1/creators", {key: "example"}, "test-key")
