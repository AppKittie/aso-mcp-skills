import asyncio
import sys
import types
import unittest
from unittest.mock import AsyncMock, patch


# The production MCP runs in Pyodide. These tests only exercise Python request
# construction, so lightweight bridge stand-ins are sufficient.
js = types.ModuleType("js")
js.Headers = object
js.fetch = object
sys.modules.setdefault("js", js)
pyodide = types.ModuleType("pyodide")
pyodide_ffi = types.ModuleType("pyodide.ffi")
pyodide_ffi.to_js = lambda value, **_kwargs: value
sys.modules.setdefault("pyodide", pyodide)
sys.modules.setdefault("pyodide.ffi", pyodide_ffi)

from appkittie_mcp.tools import TOOL_HANDLERS, list_rising_apps


class RisingAppsContractTests(unittest.TestCase):
    def test_forwards_filters_and_drops_unknown_arguments(self):
        args = {
            "country": "KR",
            "period": "90d",
            "launchWindow": "1y",
            "source": "apple_mobile",
            "excludedCategories": ["Games"],
            "limit": 5,
        }
        api_get = AsyncMock(return_value=({"data": []}, None))

        with patch.object(list_rising_apps, "api_get", api_get):
            asyncio.run(TOOL_HANDLERS["list_rising_apps"]({**args, "sortBy": "x"}, "test-key"))

        api_get.assert_awaited_once_with("/api/v1/rising", args, "test-key")

    def test_requires_a_country(self):
        api_get = AsyncMock()

        with patch.object(list_rising_apps, "api_get", api_get):
            result = asyncio.run(list_rising_apps.handle({}, "test-key"))

        self.assertTrue(result["isError"])
        api_get.assert_not_awaited()

    def test_never_says_how_the_ranking_is_made(self):
        self.assertNotIn("review", str(list_rising_apps.TOOL).lower())


if __name__ == "__main__":
    unittest.main()
