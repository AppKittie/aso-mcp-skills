import sys
import types
import unittest
from unittest.mock import AsyncMock, patch


# The MCP runs in Pyodide, where the `js` bridge is available. Contract tests
# only inspect static tool metadata, so lightweight stand-ins are sufficient.
js = types.ModuleType("js")
js.Headers = object
js.fetch = object
sys.modules.setdefault("js", js)
pyodide = types.ModuleType("pyodide")
pyodide_ffi = types.ModuleType("pyodide.ffi")
pyodide_ffi.to_js = lambda value, **_kwargs: value
sys.modules.setdefault("pyodide", pyodide)
sys.modules.setdefault("pyodide.ffi", pyodide_ffi)

from appkittie_mcp.api import _clean_params
from appkittie_mcp.constants import SDK_NAMES, SUBSCRIPTION_PERIODS
from appkittie_mcp.tools.search_apps import SEARCH_APPS_KEYS, TOOL, _pick, handle


class SearchAppsContractTests(unittest.TestCase):
    def test_forwarded_parameters_are_derived_from_tool_schema(self):
        schema_keys = tuple(TOOL["inputSchema"]["properties"])

        self.assertEqual(SEARCH_APPS_KEYS, schema_keys)
        self.assertEqual(
            _pick({key: key for key in schema_keys}, SEARCH_APPS_KEYS),
            {key: key for key in schema_keys},
        )

    def test_search_apps_exposes_current_api_filter_groups(self):
        properties = TOOL["inputSchema"]["properties"]
        expected = {
            "countries",
            "excludedCountries",
            "releasedBefore",
            "updatedBefore",
            "textSearchFields",
            "hasIpadSupport",
            "hasWebFunnel",
            "organicSources",
            "organicLanguages",
            "hasTikTokAds",
            "hasGoogleAds",
            "adsSource",
            "hasMetaAdSpend",
            "isRemoved",
            "removedAfter",
            "removedBefore",
            "hasInAppPurchases",
            "minInAppPurchaseCount",
            "minInAppPurchasePrice",
            "maxInAppPurchasePrice",
            "subscriptionPeriods",
            "hasFreeTrial",
            "minFreeTrialDays",
            "maxFreeTrialDays",
            "sdks",
            "excludedSdks",
        }

        self.assertLessEqual(expected, properties.keys())

    def test_sdk_filters_accept_only_known_sdk_names(self):
        properties = TOOL["inputSchema"]["properties"]

        for key in ("sdks", "excludedSdks"):
            self.assertEqual(properties[key]["items"]["enum"], SDK_NAMES)
        self.assertEqual(len(SDK_NAMES), len(set(SDK_NAMES)))
        # Lists reach the API comma-joined, so a comma would split a name.
        self.assertFalse([name for name in SDK_NAMES if "," in name])
        for name in ("Superwall", "RevenueCat", "AppLovin MAX", "AppLovin"):
            self.assertIn(name, SDK_NAMES)

    def test_downloads_and_revenue_growth_are_sortable(self):
        sort_by = TOOL["inputSchema"]["properties"]["sortBy"]

        for value in ("downloads_growth", "revenue_growth"):
            self.assertIn(value, sort_by["enum"])
            self.assertIn(value, sort_by["description"])


class SearchAppsWebFunnelTests(unittest.IsolatedAsyncioTestCase):
    async def test_ad_network_filters_are_forwarded_including_false(self):
        properties = TOOL["inputSchema"]["properties"]
        self.assertEqual(properties["hasGoogleAds"]["type"], "boolean")
        self.assertIn("google", properties["adsSource"]["enum"])
        for args, expected in [
            ({"hasMetaAds": True}, {"hasMetaAds": "true"}),
            ({"hasMetaAds": False}, {"hasMetaAds": "false"}),
            ({"adsSource": "meta"}, {"adsSource": "meta"}),
            ({"hasTikTokAds": True, "source": "google_mobile"}, {"hasTikTokAds": "true", "source": "google_mobile"}),
            ({"hasTikTokAds": False}, {"hasTikTokAds": "false"}),
            ({"adsSource": "tiktok"}, {"adsSource": "tiktok"}),
            ({"hasGoogleAds": True, "source": "apple_mobile"}, {"hasGoogleAds": "true", "source": "apple_mobile"}),
            ({"hasGoogleAds": True, "source": "google_mobile"}, {"hasGoogleAds": "true", "source": "google_mobile"}),
            ({"hasGoogleAds": False}, {"hasGoogleAds": "false"}),
            ({"hasGoogleAds": False, "source": "google_mobile"}, {"hasGoogleAds": "false", "source": "google_mobile"}),
            ({"adsSource": "google"}, {"adsSource": "google"}),
            ({"adsSource": "all"}, {"adsSource": "all"}),
            ({}, {}),
        ]:
            with self.subTest(args=args), patch(
                "appkittie_mcp.tools.search_apps.api_get",
                new_callable=AsyncMock,
                return_value=({"data": []}, None),
            ) as api_get:
                await handle(args, "test-key")
                api_get.assert_awaited_once_with("/api/v1/apps", args, "test-key")
                self.assertEqual(_clean_params(api_get.call_args.args[1]), expected)

    async def test_removed_filters_are_forwarded_including_false(self):
        self.assertEqual(
            TOOL["inputSchema"]["properties"]["isRemoved"]["type"], "boolean"
        )
        for args, expected in [
            ({"isRemoved": True}, {"isRemoved": "true"}),
            ({"isRemoved": False}, {"isRemoved": "false"}),
            (
                {"isRemoved": True, "removedAfter": 1793491200, "removedBefore": 1794096000},
                {"isRemoved": "true", "removedAfter": 1793491200, "removedBefore": 1794096000},
            ),
            ({}, {}),
        ]:
            with self.subTest(args=args), patch(
                "appkittie_mcp.tools.search_apps.api_get",
                new_callable=AsyncMock,
                return_value=({"data": []}, None),
            ) as api_get:
                await handle(args, "test-key")
                api_get.assert_awaited_once_with("/api/v1/apps", args, "test-key")
                self.assertEqual(_clean_params(api_get.call_args.args[1]), expected)

    async def test_sdk_filters_are_forwarded_as_comma_joined_names(self):
        for args, expected in [
            (
                {"sdks": ["Superwall", "Google Mobile Ads / AdMob"]},
                {"sdks": "Superwall,Google Mobile Ads / AdMob"},
            ),
            ({"excludedSdks": ["RevenueCat"]}, {"excludedSdks": "RevenueCat"}),
            ({}, {}),
        ]:
            with self.subTest(args=args), patch(
                "appkittie_mcp.tools.search_apps.api_get",
                new_callable=AsyncMock,
                return_value=({"data": []}, None),
            ) as api_get:
                await handle(args, "test-key")
                api_get.assert_awaited_once_with("/api/v1/apps", args, "test-key")
                self.assertEqual(_clean_params(api_get.call_args.args[1]), expected)

    async def test_organic_languages_are_forwarded_as_comma_joined_countries(self):
        args = {"organicLanguages": ["US", "JP"]}
        with patch(
            "appkittie_mcp.tools.search_apps.api_get",
            new_callable=AsyncMock,
            return_value=({"data": []}, None),
        ) as api_get:
            await handle(args, "test-key")
        api_get.assert_awaited_once_with("/api/v1/apps", args, "test-key")
        self.assertEqual(
            _clean_params(api_get.call_args.args[1]), {"organicLanguages": "US,JP"}
        )

    async def test_free_trial_and_billing_period_filters_are_forwarded_including_false(self):
        properties = TOOL["inputSchema"]["properties"]
        self.assertEqual(properties["hasFreeTrial"]["type"], "boolean")
        self.assertEqual(properties["subscriptionPeriods"]["items"]["enum"], SUBSCRIPTION_PERIODS)
        for args, expected in [
            (
                {"subscriptionPeriods": ["weekly", "annual"], "hasFreeTrial": True},
                {"subscriptionPeriods": "weekly,annual", "hasFreeTrial": "true"},
            ),
            # "No free trial" is its own answer, not the absence of a filter.
            ({"hasFreeTrial": False}, {"hasFreeTrial": "false"}),
            (
                {"minFreeTrialDays": 3, "maxFreeTrialDays": 7},
                {"minFreeTrialDays": 3, "maxFreeTrialDays": 7},
            ),
            (
                {
                    "subscriptionPeriods": ["weekly", "annual"],
                    "hasFreeTrial": True,
                    "minFreeTrialDays": 3,
                    "maxFreeTrialDays": 7,
                    "hasMetaAds": True,
                    "organicLanguages": ["US", "JP"],
                },
                {
                    "subscriptionPeriods": "weekly,annual",
                    "hasFreeTrial": "true",
                    "minFreeTrialDays": 3,
                    "maxFreeTrialDays": 7,
                    "hasMetaAds": "true",
                    "organicLanguages": "US,JP",
                },
            ),
            ({}, {}),
        ]:
            with self.subTest(args=args), patch(
                "appkittie_mcp.tools.search_apps.api_get",
                new_callable=AsyncMock,
                return_value=({"data": []}, None),
            ) as api_get:
                await handle(args, "test-key")
                api_get.assert_awaited_once_with("/api/v1/apps", args, "test-key")
                self.assertEqual(_clean_params(api_get.call_args.args[1]), expected)

    async def test_web_funnel_is_forwarded_and_serialized_without_dropping_false(self):
        self.assertEqual(
            TOOL["inputSchema"]["properties"]["hasWebFunnel"]["type"], "boolean"
        )
        for args, expected in [
            ({"hasWebFunnel": True}, {"hasWebFunnel": "true"}),
            ({"hasWebFunnel": False}, {"hasWebFunnel": "false"}),
            ({}, {}),
        ]:
            with self.subTest(args=args), patch(
                "appkittie_mcp.tools.search_apps.api_get",
                new_callable=AsyncMock,
                return_value=({"data": []}, None),
            ) as api_get:
                await handle(args, "test-key")
                api_get.assert_awaited_once_with("/api/v1/apps", args, "test-key")
                self.assertEqual(_clean_params(api_get.call_args.args[1]), expected)


if __name__ == "__main__":
    unittest.main()
