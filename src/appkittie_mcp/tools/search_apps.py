import json

from ..api import api_get
from ..constants import (
    AD_SOURCE_OPTIONS,
    CONTENT_RATINGS,
    GROWTH_METRICS,
    GROWTH_PERIODS,
    PRICE_TYPES,
    SDK_NAMES,
    SORT_BY_OPTIONS,
    SORT_ORDERS,
    STORE_SOURCES,
    SUBSCRIPTION_PERIODS,
)
from ..rpc import tool_result


TOOL = {
    "name": "search_apps",
    "description": (
        "Search and filter mobile apps from the Apple App Store and Google Play. "
        "Discover apps by category, revenue, downloads, traction, ratings, "
        "and more. Supports full-text search, advanced filtering, sorting, "
        "and cursor-based pagination. Returns app metadata including title, "
        "icon, developer, genre, rating, reviews, downloads, revenue, and "
        "tiktok_ads_total_count when available (known ad count, not active ads or indexed creative count). "
        "Results include apps the store no longer lists: date_removed_timestamp holds the removal time "
        "(Unix seconds) and is null while the app is listed. Pass isRemoved=false to leave removed apps out, "
        "or isRemoved=true with removedAfter/removedBefore to find apps removed in a date range. "
        "Scanned apps carry sdk: sdk.sdks lists the SDKs found in the app's build "
        "(sdk is null until scanned); filter on them with sdks/excludedSdks. "
        "Filter on what apps sell with hasInAppPurchases, subscriptionPeriods (weekly, annual, ...), "
        "hasFreeTrial and minFreeTrialDays/maxFreeTrialDays; billing periods and free trials are known for "
        "App Store apps only. "
        "Costs 1 credit per app returned."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "search": {
                "type": "string",
                "description": "Full-text search query (e.g. 'fitness tracker', 'meditation app')",
            },
            "categories": {
                "type": "array",
                "items": {"type": "string"},
                "description": "App Store categories to filter by (e.g. ['games', 'productivity'])",
            },
            "excludedCategories": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Categories to exclude from results",
            },
            "source": {
                "type": "string",
                "enum": STORE_SOURCES,
                "description": "Store source to include: apple_mobile or google_mobile",
            },
            "excludedSource": {
                "type": "string",
                "enum": STORE_SOURCES,
                "description": "Store source to exclude: apple_mobile or google_mobile",
            },
            "countries": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Representative country codes whose primary app languages should be included",
            },
            "excludedCountries": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Representative country codes whose primary app languages should be excluded",
            },
            "sortBy": {
                "type": "string",
                "enum": SORT_BY_OPTIONS,
                "description": (
                    "Sort results by growth (review growth over growthPeriod), "
                    "downloads_growth or revenue_growth (percentage change in "
                    "estimated monthly downloads or revenue over the last 30 "
                    "days), rating, reviews, updated, released, app_updated, "
                    "downloads, revenue, trending, or newest."
                ),
            },
            "sortOrder": {
                "type": "string",
                "enum": SORT_ORDERS,
                "description": "Sort direction (default: desc)",
            },
            "priceType": {
                "type": "string",
                "enum": PRICE_TYPES,
                "description": "Filter by pricing: all, free, or paid (default: all)",
            },
            "minPrice": {"type": "number", "description": "Minimum app price in USD"},
            "maxPrice": {"type": "number", "description": "Maximum app price in USD"},
            "minRating": {"type": "number", "description": "Minimum star rating (0-5)"},
            "maxRating": {"type": "number", "description": "Maximum star rating (0-5)"},
            "minReviews": {"type": "integer", "description": "Minimum number of reviews"},
            "maxReviews": {"type": "integer", "description": "Maximum number of reviews"},
            "minDownloads": {"type": "integer", "description": "Minimum estimated monthly downloads"},
            "maxDownloads": {"type": "integer", "description": "Maximum estimated monthly downloads"},
            "minRevenue": {"type": "integer", "description": "Minimum estimated monthly revenue (USD)"},
            "maxRevenue": {"type": "integer", "description": "Maximum estimated monthly revenue (USD)"},
            "minLifetimeDownloads": {"type": "integer", "description": "Minimum estimated lifetime downloads"},
            "maxLifetimeDownloads": {"type": "integer", "description": "Maximum estimated lifetime downloads"},
            "minLifetimeRevenue": {"type": "integer", "description": "Minimum estimated lifetime revenue (USD)"},
            "maxLifetimeRevenue": {"type": "integer", "description": "Maximum estimated lifetime revenue (USD)"},
            "growthMetric": {
                "type": "string",
                "enum": GROWTH_METRICS,
                "description": (
                    "Metric for sortBy=growth: reviews (default: reviews). "
                    "For downloads or revenue growth, use sortBy=downloads_growth "
                    "or sortBy=revenue_growth instead."
                ),
            },
            "growthPeriod": {
                "type": "string",
                "enum": GROWTH_PERIODS,
                "description": (
                    "Review growth window for sortBy=growth: 7d, 14d, 30d, 60d, "
                    "90d. downloads_growth and revenue_growth always use 30d."
                ),
            },
            "contentRating": {
                "type": "string",
                "enum": CONTENT_RATINGS,
                "description": "Content rating filter: all, 4+, 9+, 12+, 17+",
            },
            "languages": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Filter by supported languages",
            },
            "developer": {"type": "string", "description": "Filter by developer name"},
            "releasedAfter": {"type": "integer", "description": "Only apps released after this Unix timestamp"},
            "releasedBefore": {"type": "integer", "description": "Only apps released before this Unix timestamp"},
            "updatedAfter": {"type": "integer", "description": "Only apps updated after this Unix timestamp"},
            "updatedBefore": {"type": "integer", "description": "Only apps updated before this Unix timestamp"},
            "isRemoved": {
                "type": "boolean",
                "description": "Filter by whether the store still lists the app: true returns only removed apps (date_removed_timestamp is set); false returns only apps still listed. Omit to include both.",
            },
            "removedAfter": {
                "type": "integer",
                "description": "Only apps the store removed on or after this Unix timestamp. Matches removed apps only.",
            },
            "removedBefore": {
                "type": "integer",
                "description": "Only apps the store removed on or before this Unix timestamp. Matches removed apps only.",
            },
            "textSearchFields": {
                "type": "array",
                "items": {
                    "type": "string",
                    "enum": ["title", "developer", "description"],
                },
                "minItems": 1,
                "description": "Document fields used by full-text search",
            },
            "hasWebsite": {"type": "boolean", "description": "Only apps with a developer website"},
            "hasWebFunnel": {
                "type": "boolean",
                "description": "Filter by known web funnel presence: true requires a non-empty funnel name; false includes missing, null, or empty funnel names. Omit to include all apps.",
            },
            "hasIpadSupport": {"type": "boolean", "description": "Only apps with iPad support"},
            "hasCreators": {"type": "boolean", "description": "Only apps with known creator/influencer partnerships"},
            "organicSources": {
                "type": "array",
                "items": {
                    "type": "string",
                    "enum": ["tiktok", "instagram", "youtube"],
                },
                "description": "Only apps with organic content on the selected platforms",
            },
            "organicLanguages": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Only apps with organic creator videos in these languages, given as representative country codes like `countries` (US for English, JP for Japanese).",
            },
            "hasMetaAds": {
                "type": "boolean",
                "description": "Filter Meta ad presence: true requires meta_ads_total_count > 0; false includes zero, missing, or null counts. Omit for no restriction. Fetch creatives separately with search_ads(adSource='meta'); the count can differ from indexed creatives.",
            },
            "hasTikTokAds": {
                "type": "boolean",
                "description": "Filter paid TikTok ad presence in either store: true requires tiktok_ads_total_count > 0; false includes zero, missing, or null counts. Omit for no restriction. Fetch creatives with search_ads(adSource='tiktok'); organicSources is a separate filter.",
            },
            "hasGoogleAds": {
                "type": "boolean",
                "description": "Filter Google ad presence in either store: true requires google_ads_total_count > 0; false includes zero, missing, or null counts. Omit for no restriction. Fetch creatives separately with search_ads(adSource='google'); counts can differ from indexed creatives.",
            },
            "adsSource": {
                "type": "string",
                "enum": AD_SOURCE_OPTIONS,
                "description": "Meta selects Apple apps with meta_ads_total_count > 0; TikTok selects either store with tiktok_ads_total_count > 0; Google selects either store with google_ads_total_count > 0. All matches any of these signals. Omit to include apps without ads. Other filters are AND-combined.",
            },
            "hasMetaAdSpend": {
                "type": "boolean",
                "description": "Filter by estimated Meta Ads spend over the last 30 days: true requires meta_ads_estimated_spend_30d_usd > 0; false includes zero, missing, or null estimates. Omit for no restriction.",
            },
            "hasAppleAds": {
                "type": "boolean",
                "description": "Find apps with recorded Apple Search Ads. Pass app_slug to list_apple_ad_assets for unique images and videos. Icon-only ads can yield an empty list.",
            },
            "hasEmails": {"type": "boolean", "description": "Only apps with contact emails available"},
            "hasInAppPurchases": {"type": "boolean", "description": "Filter by whether apps offer in-app purchases"},
            "minInAppPurchaseCount": {
                "type": "integer",
                "minimum": 1,
                "maximum": 5,
                "description": "Minimum number of in-app purchases",
            },
            "minInAppPurchasePrice": {
                "type": "number",
                "minimum": 0,
                "description": "Minimum in-app purchase price in USD",
            },
            "maxInAppPurchasePrice": {
                "type": "number",
                "minimum": 0,
                "description": "Maximum in-app purchase price in USD",
            },
            "subscriptionPeriods": {
                "type": "array",
                "items": {"type": "string", "enum": SUBSCRIPTION_PERIODS},
                "description": (
                    "Only apps selling a subscription that renews on any of these periods: weekly, monthly, "
                    "bimonthly (every 2 months), quarterly, semiannual (every 6 months), annual. "
                    "Read from the App Store's own purchase list, so Google Play apps never match."
                ),
            },
            "hasFreeTrial": {
                "type": "boolean",
                "description": (
                    "Filter by free trial on a listed in-app purchase: true requires one; false requires an "
                    "App Store purchase list with none. Apps whose trials are unknown, every Google Play app "
                    "among them, match neither. Omit for no restriction."
                ),
            },
            "minFreeTrialDays": {
                "type": "number",
                "minimum": 1,
                "description": "Minimum free trial length in days (a week is 7, a month 30)",
            },
            "maxFreeTrialDays": {
                "type": "number",
                "minimum": 1,
                "description": (
                    "Maximum free trial length in days. With minFreeTrialDays, one trial has to fall inside "
                    "the range: 7 and 7 finds one-week trials."
                ),
            },
            "sdks": {
                "type": "array",
                "items": {"type": "string", "enum": SDK_NAMES},
                "maxItems": 50,
                "description": (
                    "Only apps whose scanned build contains any of these SDKs. Unscanned apps never match. "
                    "Google Play names three SDKs differently, so pass both names to cover both stores: "
                    "AppLovin MAX + AppLovin, Firebase Firestore + Cloud Firestore, Unity Engine + Unity."
                ),
            },
            "excludedSdks": {
                "type": "array",
                "items": {"type": "string", "enum": SDK_NAMES},
                "maxItems": 50,
                "description": (
                    "Only scanned apps whose build contains none of these SDKs. "
                    "Unscanned apps are left out because their SDKs are unknown."
                ),
            },
            "limit": {
                "type": "integer",
                "description": "Results per page (1-100, default: 50)",
                "default": 50,
            },
            "cursor": {
                "type": "integer",
                "description": "Pagination cursor (offset). Use nextCursor from previous response.",
            },
        },
    },
    "annotations": {"readOnlyHint": True, "openWorldHint": True},
}


SEARCH_APPS_KEYS = tuple(TOOL["inputSchema"]["properties"])


def _pick(args, keys):
    return {key: args[key] for key in keys if key in args}


async def handle(args, api_key):
    params = _pick(args, SEARCH_APPS_KEYS)
    data, err = await api_get("/api/v1/apps", params, api_key)
    if err:
        return tool_result(err, is_error=True)
    return tool_result(json.dumps(data, indent=2))
