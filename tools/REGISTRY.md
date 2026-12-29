# Tool Registry

Tools and integrations that AppKittie skills can use for real-time App Store data.

## AppKittie — Primary Integration

[AppKittie](https://appkittie.com) provides Apple App Store and Google Play intelligence via REST API and MCP Server.

### Connection Methods

| Method | Best For | Setup |
|--------|----------|-------|
| **MCP Server** | Cursor, Claude Code, AI agents | Add to MCP config (see README) |
| **REST API** | Scripts, dashboards, custom tools | HTTP requests with API key |

### API Endpoints

| Endpoint | Method | Purpose | Cost |
|----------|--------|---------|------|
| `/api/v1/apps` | GET | Search and filter apps | 1 credit/hit |
| `/api/v1/favorites/apps` | GET | List the team owner's saved app favorites | Free |
| `/api/v1/apps/:appId` | GET | Get app detail | 1 credit |
| `/api/v1/apps/:appId/historicals` | GET | Historical metric time series | 1 credit |
| `/api/v1/apps/:appId/countries` | GET | Estimated split of users by country | 1 credit (free if no data) |
| `/api/v1/developers` | GET | Search developer profiles | 1 credit/developer |
| `/api/v1/developers/:name` | GET | Portfolio summary and compact apps | 1 credit |
| `/api/v1/ads` | GET | Search and filter ad creatives | 1 credit/hit |
| `/api/v1/ads/:adId` | GET | Get ad detail | 1 credit |
| `/api/v1/creators` | GET | Creator discovery (per app or per category) | 1 credit/creator |
| `/api/v1/organic` | GET | Organic creator videos (per app or per category) | 1 credit/item |
| `/api/v1/keywords/difficulty` | GET | Single keyword analysis | 10 credits |
| `/api/v1/keywords/difficulty` | POST | Batch keyword analysis (up to 10) | 10 credits/keyword |
| `/api/v1/reviews` | GET / POST | Fetch current app reviews in real time | 1 credit/review |
| `/api/v1/onboarding/screens` | GET | Browse onboarding screens; filter by flow screen count and sort by more/fewer screens | 1 credit/app |

App-scoped endpoints accept any identifier form: app slug, AppKittie app ID, numeric App Store ID, Google Play package name, or store URL.

### MCP Tool ↔ API Mapping

| MCP Tool | API Endpoint | Method |
|----------|-------------|--------|
| `search_apps` | `/api/v1/apps` | GET |
| `list_favorite_apps` | `/api/v1/favorites/apps` | GET |
| `get_app_detail` | `/api/v1/apps/:appId` | GET |
| `get_app_historicals` | `/api/v1/apps/:appId/historicals` | GET |
| `get_app_countries` | `/api/v1/apps/:appId/countries` | GET |
| `search_developers` | `/api/v1/developers` | GET |
| `get_developer_detail` | `/api/v1/developers/:name` | GET |
| `list_store_rankings` | `/api/v1/trending` | GET |
| `get_store_ranking_history` | `/api/v1/trending/:appSlug/history` | GET |
| `list_rising_apps` | `/api/v1/rising` | GET |
| `search_ads` | `/api/v1/ads` | GET |
| `list_apple_ad_assets` | `/api/v1/apps/:appId/apple-ads` | GET |
| `get_ad_detail` | `/api/v1/ads/:adId` | GET |
| `list_creators` | `/api/v1/creators` | GET |
| `list_organic_content` | `/api/v1/organic` | GET |
| `get_keyword_difficulty` | `/api/v1/keywords/difficulty` | GET |
| `batch_keyword_difficulty` | `/api/v1/keywords/difficulty` | POST |
| `get_app_reviews` | `/api/v1/reviews` | POST |
| `get_supported_countries` | (local, no API call) | — |
| `search_onboarding_screens` | `/api/v1/onboarding/screens` | GET |

### Skill → Tool Mapping

| Skill | Primary Tools Used |
|-------|-------------------|
| `app-discovery` | `search_apps`, `get_app_detail`, `list_apple_ad_assets` |
| `keyword-research` | `batch_keyword_difficulty`, `get_keyword_difficulty`, `search_apps` |
| `metadata-optimization` | `batch_keyword_difficulty`, `get_keyword_difficulty` |
| `competitor-analysis` | `search_apps`, `get_app_detail`, `search_ads`, `list_apple_ad_assets`, `get_ad_detail`, `batch_keyword_difficulty` |
| `growth-analysis` | `list_rising_apps`, `search_apps`, `get_app_detail`, `search_ads` |
| `ad-intelligence` | `search_apps`, `search_ads`, `list_apple_ad_assets`, `get_ad_detail`, `get_app_detail` |
| `creator-discovery` | `list_creators`, `list_organic_content`, `search_apps` |
| `revenue-analysis` | `search_apps`, `get_app_detail` |
| `review-analysis` | `get_app_reviews`, `get_app_detail`, `search_apps` |
| `app-marketing-context` | `get_app_detail`, `search_apps`, `search_ads` |
| `onboarding-analysis` | `search_onboarding_screens` |

### App Data Fields

**List response** (from `search_apps`):
`app_slug`, `source`, `icon`, `title`, `developer`, `primary_genre`, `score`, `reviews`, `url`, `downloads`, `revenue`, `app_released_date_timestamp`, `app_updated_date_timestamp`, `date_updated_timestamp`, `date_removed_timestamp`, `sdk`, `historical_counts.reviews_growth_7d`, `historical_counts.downloads_growth_30d`, `historical_counts.revenue_growth_30d`

**Detail response** (from `get_app_detail`):
All list fields plus: `description`, `genres`, `languages`, `size`, `version`, `released`, `updated`, `release_notes`, `price`, `currency`, `free`, `developer_url`, `historical_counts`, `historical_data`, `screenshots`, `in_app_purchases`, `decision_makers`, `socials`, `hiring`, `emails`, `websites`, `topyappers_creators`

App list/detail responses also include optional nullable `tiktok_ads_total_count` when available: known TikTok ads, not active ads or the indexed creative count.

`date_removed_timestamp` (number | null) is the Unix time in seconds when AppKittie first saw the store stop listing the app in every country it tracks. It is null or missing while the app is listed and returns to null if the store lists it again. An app missing from one country only is not marked removed. `search_apps` still returns removed apps with their last known metrics. Filter on it with `isRemoved`, `removedAfter`, and `removedBefore`.

`sdk` (object | null) holds the SDK scan of the app's build: `sdks` (SDK names) and `scanned_at_timestamp` (Unix seconds). It is null or missing until the app has been scanned, so a missing SDK means unknown, not absent. An empty `sdks` list means the scan found none of the tracked SDKs. Filter on it with `sdks` and `excludedSdks`.

`in_app_purchases` (from `get_app_detail`) lists what the store shows for the app. Each item has `iap_id`, `name`, `price` and `duration` (ISO 8601 billing period such as `P7D`, `P1M`, `P1Y`; null for a one-time purchase). Items read from the App Store's own list also have `product_id` and `free_trial` (ISO 8601, e.g. `P3D`; null when there is none). A Google Play app has a single item whose `price` is the listing's price range. Three fields summarise an App Store list: `in_app_purchase_period_days` (billing periods in days), `in_app_purchase_free_trial_days` (trial lengths in days, empty when there is none) and `has_free_trial` (boolean). All three are null or missing when the app's App Store list has not been read, as on every Google Play app. Filter on them with `subscriptionPeriods`, `minFreeTrialDays` / `maxFreeTrialDays` and `hasFreeTrial`.

`get_app_detail` also returns optional nullable `meta_ads_transparency` and `tiktok_ads_transparency`. Both contain `countries`, `countries_by_code`, and `summary`, with lifetime reach/spend and demographic breakdowns. `summary.periods` and each country's optional `periods` contain `last_7d`, `last_30d`, and `last_90d` estimates (`reach`, `spend_usd`, and demographic breakdowns). TikTok's `reach` fields count impressions. Missing fields mean unavailable data, not zero spend. Transparency objects are not included in `search_apps` results.

Fetch Apple Search Ads images and videos with `list_apple_ad_assets`. Use `search_ads` and `get_ad_detail` for Google, Meta, and TikTok creatives.

Each creative identifies its network in `ad_source` (`meta`, `tiktok`, or `google`), independently of the app store.

### Developer Data and Filters

`search_developers` returns `developer`, `developer_slug`, `app_count`,
`appstore_app_count`, `googleplay_app_count`, `categories`, `websites`,
`total_downloads`, `total_mrr`, `latest_released_timestamp`, and `top_apps`
(`app_slug`, `title`, `icon`). Internal Google Play join slugs are not returned.

| Filter | Type | Description |
|--------|------|-------------|
| `search` | string | Developer search, at most 200 characters |
| `stores` | enum | `all` (default), `both`, `apple`, `google`; apple/google include both-store developers |
| `categories` / `excludedCategories` | string[] | Include/exclude portfolio app categories |
| `minApps` / `maxApps` | integer | Portfolio app count bounds |
| `minMrr` / `maxMrr` | number | Estimated monthly portfolio revenue in USD |
| `minDownloads` / `maxDownloads` | number | Estimated monthly portfolio downloads |
| `hasWebsite` | boolean | Known website presence; omit for either |
| `latestReleasedAfter` / `latestReleasedBefore` | integer | Bounds on the most recent app launch, Unix seconds |
| `sortBy` | enum | `total_mrr` (default), `total_downloads`, `app_count`, `latest_released` |
| `sortOrder` | enum | `desc` (default), `asc` |
| `limit` | integer | 1–100, default 50; capped by remaining credits |
| `cursor` | integer | Nonnegative pagination offset, default 0 |

`get_developer_detail` requires the exact `name` from the `developer` field,
not the slug. It returns `data.developer`, `data.summary`, and `data.apps`,
including matched Google Play apps. Apps are compact rows, highest revenue
first, capped at 1,000. Summary revenue/download totals and breakdowns cover
those rows; portfolio and store app counts can exceed the cap. List aggregates
can differ because profiles refresh separately. Get individual app metadata
with `get_app_detail`; ads and creators remain separate tool calls.

### Ad Data Fields

**List response** (from `search_ads`):
`ad_doc_id`, `ad_source`, `ad_network`, `page_name`, `type`, `src`, `poster`, `preview_url`, `title`, `body`, `caption`, `description`, `label`, `cta_text`, `cta_type`, `link_url`, `is_active`, `publisher_platform`, `countries`, `surfaces`, `start_date`, `end_date`, `creative_text`, `app_slug`, `app_title`, `app_url`, `app_icon`, `category`, `ad_language`, `app_downloads`, `app_revenue`, `developer`

**Detail response** (from `get_ad_detail`):
All ad list fields plus deeper delivery/transparency fields such as `transparency_by_location`, `region_stats`, `content`, and compact `app` summary when available.

### Search Filters

| Filter | Type | Description |
|--------|------|-------------|
| `search` | string | Full-text search |
| `source` | enum | `apple_mobile` or `google_mobile` |
| `excludedSource` | enum | `apple_mobile` or `google_mobile` |
| `categories` | string[] | App Store categories |
| `sortBy` | enum | growth, downloads_growth, revenue_growth, rating, reviews, downloads, revenue, trending, newest, updated, released, app_updated |
| `sortOrder` | enum | asc, desc |
| `growthMetric` | enum | reviews (for `sortBy=growth`) |
| `growthPeriod` | enum | 7d, 14d, 30d, 60d, 90d (for `sortBy=growth`; downloads/revenue growth is always 30d) |
| `priceType` | enum | all, free, paid |
| `minPrice` / `maxPrice` | number | Price range (USD) |
| `minRating` / `maxRating` | number | Star rating (0–5) |
| `minReviews` / `maxReviews` | integer | Review count |
| `minDownloads` / `maxDownloads` | integer | Est. monthly downloads |
| `minRevenue` / `maxRevenue` | integer | Est. monthly revenue (USD) |
| `minLifetimeDownloads` / `maxLifetimeDownloads` | integer | Est. total downloads |
| `minLifetimeRevenue` / `maxLifetimeRevenue` | integer | Est. total revenue (USD) |
| `contentRating` | enum | all, 4+, 9+, 12+, 17+ |
| `languages` | string[] | Supported languages |
| `developer` | string | Developer name |
| `hasWebsite` | boolean | Has developer website |
| `hasCreators` | boolean | Has creator partnerships |
| `organicLanguages` | string[] | Apps with organic creator videos in these languages, as representative country codes like `countries` (`US`, `JP`) |
| `hasMetaAds` | boolean | True: `meta_ads_total_count > 0`. False: zero, missing, or null count. Omit for no restriction. Fetch creatives with `search_ads`. |
| `hasTikTokAds` | boolean | True: `tiktok_ads_total_count > 0` in either store. False: zero, missing, or null. Omit for no restriction. |
| `hasGoogleAds` | boolean | True: `google_ads_total_count > 0` in either store. False: zero, missing, or null count. Omit for no restriction. |
| `adsSource` | enum | `meta`: Apple apps with `meta_ads_total_count > 0`; `tiktok`: either store with `tiktok_ads_total_count > 0`; `google`: either store with `google_ads_total_count > 0`; `all`: any network. Omit to include apps without ads. Other filters are AND-combined. |
| `hasAppleAds` | boolean | Recorded Apple Search Ads. Fetch images and videos with `list_apple_ad_assets`. |
| `hasEmails` | boolean | Has contact emails |
| `isRemoved` | boolean | True: only apps the store no longer lists (`date_removed_timestamp` set). False: only apps still listed. Omit for both. |
| `removedAfter` / `removedBefore` | integer | Removal date range (Unix seconds). Matches removed apps only. |
| `sdks` | string[] | Apps whose scanned build contains any of these SDKs (`SDK_NAMES` enum, up to 50). Unscanned apps never match. |
| `excludedSdks` | string[] | Scanned apps whose build contains none of these SDKs (`SDK_NAMES` enum, up to 50). |
| `hasInAppPurchases` | boolean | Has listed in-app purchases |
| `minInAppPurchaseCount` | integer | Minimum number of listed in-app purchases (1–5) |
| `minInAppPurchasePrice` / `maxInAppPurchasePrice` | number | In-app purchase price range (USD) |
| `subscriptionPeriods` | string[] | Apps selling a subscription that renews on any of these periods: weekly, monthly, bimonthly, quarterly, semiannual, annual. Google Play apps never match. |
| `hasFreeTrial` | boolean | True: a listed purchase starts with a free trial. False: the App Store purchase list has none. Apps with unknown trials (all of Google Play) match neither. |
| `minFreeTrialDays` / `maxFreeTrialDays` | number | Free trial length in days (week = 7, month = 30). With both set, one trial has to fall inside the range. |
| `limit` | integer | Results per page (1–100) |
| `cursor` | integer | Pagination offset |

### Ad Search Filters

| Filter | Type | Description |
|--------|------|-------------|
| `search` | string | Full-text search across creative text and app metadata |
| `textSearchFields` | string[] | Search fields such as `creative_text`, `title`, `body`, `cta_text`, `page_name`, `developer`, `app_title`, `category` |
| `adSource` | enum | `meta`, `tiktok`, or `google` for one creative network. The default `all` includes every network. |
| `mediaType` | enum | `all` (no media filter), `image`, `video` — matches each creative's `type` on any network, including TikTok |
| `status` | enum | `all`, `active`, `inactive` |
| `appSlug` / `appId` / `appStoreId` / `appStoreUrl` | string | Ads for one app (any identifier form) |
| `view` | enum | `full`, `compact` — compact returns identity, status, key copy, and app metrics only |
| `categories` / `excludedCategories` | string[] | Advertised app categories |
| `adLanguages` / `excludedAdLanguages` | string[] | Representative country codes mapped to ad language |
| `countries` / `excludedCountries` | string[] | Countries where ads were observed |
| `surfaces` / `excludedSurfaces` | string[] | Ad surfaces or placements |
| `developer` | string | Advertised app developer |
| `startedAfter` / `startedBefore` | integer | Ad start date Unix timestamp bounds |
| `endedAfter` / `endedBefore` | integer | Ad end date Unix timestamp bounds |
| `minDaysRunning` / `maxDaysRunning` | integer | Running ads only, by inclusive UTC days since the ad started (min 1) |
| `minAppDownloads` / `maxAppDownloads` | integer | Advertised app estimated monthly downloads |
| `minAppRevenue` / `maxAppRevenue` | integer | Advertised app estimated monthly revenue |
| `sortBy` | enum | `start_date`, `end_date`, `app_downloads`, `app_revenue`, `app_meta_ads_estimated_spend_{7d,30d,90d}_usd`, `app_meta_ads_estimated_reach_{7d,30d,90d}`, `app_released_timestamp`, `app_updated_timestamp` |
| `sortOrder` | enum | `asc`, `desc` |
| `limit` | integer | Results per page (1–100) |
| `cursor` | integer | Pagination offset |

### Creator Search Filters

| Filter | Type | Description |
|--------|------|-------------|
| any app identifier | string | Scope to one app (`app_slug`, `appId`, `appStoreId`, or `appStoreUrl`) |
| `category` | string | Cross-app discovery across the category's top apps |
| `platform` | string | `tiktok`, `instagram`, or `youtube` |
| `country` | string | Creator country code |
| `minFollowers` / `maxFollowers` | integer | Follower range |
| `sortBy` | enum | `relevance`, `followers` |
| `sortOrder` | enum | `asc`, `desc` |
| `count` / `limit` | integer | Results per page (1–100) |
| `cursor` | integer | Pagination offset |

`list_organic_content` can search globally or by app/category. It supports
full-text search, content platform and language include/exclude lists, post
date (`createdAfter` / `createdBefore`) and format (`hasCarousel`), creator
handle and follower filters, content view, like, comment, share and save
ranges, the app's store (`appSource`), release date (`appReleasedAfter`) and
downloads/revenue ranges, and organic metric sorting.
