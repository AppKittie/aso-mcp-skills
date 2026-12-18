import json

from ..identifiers import api_get_app_resource, resolve_app_path_identifier
from ..rpc import tool_result


TOOL = {
    "name": "get_app_detail",
    "description": (
        "Get detailed information about a specific mobile app by its ID. "
        "Returns metadata, screenshots, growth summary fields, "
        "optional meta_ads_transparency and tiktok_ads_transparency summaries "
        "(same schema: countries, countries_by_code, summary, and optional 7/30/90-day periods; "
        "TikTok reach fields count impressions), "
        "tiktok_ads_total_count when available (known ad count, not active ads or indexed creative count), in-app purchases "
        "(each with its billing period in duration and, on App Store apps, free_trial; has_free_trial is null when unknown), "
        "decision-makers, and social links. date_removed_timestamp (Unix seconds) is set when the store no "
        "longer lists the app in any tracked country and is null while it is listed. sdk.sdks lists the SDKs "
        "found in the app's scanned build (sdk is null until scanned). Use get_app_historicals for raw "
        "time-series metrics, list_creators/list_organic_content for creator "
        "data, list_apple_ad_assets for Apple Search Ads images and videos, and "
        "search_ads/get_ad_detail for other ad creatives. Costs 1 credit per request."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "appId": {
                "type": "string",
                "description": (
                    "AppKittie document ID, app slug, store ID, package name, "
                    "or App Store / Google Play URL."
                ),
            },
        },
        "required": ["appId"],
    },
    "annotations": {"readOnlyHint": True, "openWorldHint": True},
}


async def handle(args, api_key):
    app_identifier, err = await resolve_app_path_identifier(args, api_key)
    if err:
        return tool_result(err, is_error=True)

    data, err = await api_get_app_resource(app_identifier, "", {}, api_key)
    if err:
        return tool_result(err, is_error=True)
    return tool_result(json.dumps(data, indent=2))
