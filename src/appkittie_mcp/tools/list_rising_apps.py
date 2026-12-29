import json

from ..api import api_get
from ..constants import STORE_SOURCES
from ..rpc import tool_result


TOOL = {
    "name": "list_rising_apps",
    "description": (
        "List the recently launched apps rising fastest in one country, highest estimated "
        "monthly revenue first. Revenue and downloads are the app's totals, not that "
        "country's share. Costs 1 credit per app returned. Use list_store_rankings for a "
        "store's own charts."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "country": {
                "type": "string",
                "description": "Two-letter country code, such as KR, JP, or DE.",
            },
            "period": {
                "type": "string",
                "enum": ["14d", "30d", "90d"],
                "description": "Window the growth is measured over. Default: 14d.",
            },
            "launchWindow": {
                "type": "string",
                "enum": ["3m", "6m", "1y"],
                "description": "How recently the app launched. Default: 3m.",
            },
            "source": {
                "type": "string",
                "enum": STORE_SOURCES,
                "description": "Store source. Omit for both stores, each filling half the list.",
            },
            "categories": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Only these store categories, such as Productivity.",
            },
            "excludedCategories": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Leave out these store categories. Pass Games for apps only.",
            },
            "countries": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Only apps in these languages, as representative country codes (KR for Korean).",
            },
            "excludedCountries": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Leave out apps in these languages, as representative country codes.",
            },
            "limit": {
                "type": "integer",
                "minimum": 1,
                "maximum": 200,
                "description": "Apps to return. Default: 50.",
            },
        },
        "required": ["country"],
    },
    "annotations": {"readOnlyHint": True, "openWorldHint": True},
}


async def handle(args, api_key):
    if not args.get("country"):
        return tool_result("country is required", is_error=True)
    params = {key: args[key] for key in TOOL["inputSchema"]["properties"] if key in args}
    data, err = await api_get("/api/v1/rising", params, api_key)
    if err:
        return tool_result(err, is_error=True)
    return tool_result(json.dumps(data, indent=2))
