import json

from ..constants import AD_MEDIA_TYPES
from ..identifiers import api_get_app_resource, resolve_app_path_identifier
from ..rpc import tool_result
from .app_scoped import APP_PATH_PROPERTIES


TOOL = {
    "name": "list_apple_ad_assets",
    "description": (
        "Fetch unique Apple Search Ads images and videos for one iOS app, most used first. "
        "Pass an App Store ID, URL, app ID, or appSlug from search_apps(hasAppleAds=true). "
        "Each asset includes its media URL (src), ad_count, countries, placements, languages "
        "and available dates. Video URLs may be HLS streams with a poster. Icon-only ads "
        "have no assets. Costs 1 credit per asset returned."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            **APP_PATH_PROPERTIES,
            "mediaType": {
                "type": "string",
                "enum": AD_MEDIA_TYPES,
                "description": "Choose image or video, or omit to include both.",
            },
            "limit": {
                "type": "integer",
                "minimum": 1,
                "maximum": 100,
                "description": "Assets to return per page. Defaults to 10.",
            },
            "cursor": {
                "type": "integer",
                "minimum": 0,
                "description": "Use pagination.nextCursor from the previous page with the same filters.",
            },
        },
    },
    "annotations": {"readOnlyHint": True, "openWorldHint": True},
}


async def handle(args, api_key):
    app_identifier, err = await resolve_app_path_identifier(args, api_key)
    if err:
        return tool_result(err, is_error=True)

    params = {key: args[key] for key in ("mediaType", "limit", "cursor") if key in args}
    data, err = await api_get_app_resource(app_identifier, "/apple-ads", params, api_key)
    if err:
        return tool_result(err, is_error=True)
    return tool_result(json.dumps(data, indent=2))
