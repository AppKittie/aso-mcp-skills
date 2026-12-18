# AppKittie API Integration

## Authentication

All API requests require a Bearer token:

```
Authorization: Bearer appkittie_your_key_here
```

API keys are generated from the AppKittie dashboard at [appkittie.com/settings](https://appkittie.com/settings).

## Base URL

```
https://appkittie.com/api/v1
```

## Endpoints

### GET /apps

Search and filter Apple App Store and Google Play apps. `hasMetaAds=true` requires `meta_ads_total_count > 0`, `hasTikTokAds=true` requires `tiktok_ads_total_count > 0`, and `hasGoogleAds=true` requires `google_ads_total_count > 0`. For each signal, false includes zero, missing, or null counts; omission leaves the network unrestricted. Google and TikTok cover either store. Fetch creatives separately with `GET /ads?appSlug=...&adSource=google`; counts can differ from indexed creatives.

`adsSource` selects Apple apps with `meta_ads_total_count > 0` (`meta`), apps with `tiktok_ads_total_count > 0` (`tiktok`), or apps with `google_ads_total_count > 0` (`google`). TikTok and Google cover either store. Use `all` to require any of these signals, or omit it to include apps without ads. Other filters are AND-combined.

App list/detail responses include optional nullable `tiktok_ads_total_count` when available. This known ad count is not an active-ad count and can differ from indexed creatives. Fetch TikTok creatives separately using `GET /ads?appSlug=...&adSource=tiktok`.

App list/detail responses include `date_removed_timestamp`: Unix seconds when AppKittie first saw the store stop listing the app in every country it tracks, or null while it is listed. Results still include removed apps, so check this field before treating an app as live. `isRemoved=false` returns only listed apps; `isRemoved=true` returns only removed ones, and `removedAfter` / `removedBefore` (Unix seconds) bound the removal date.

App list/detail responses include `sdk` once AppKittie has scanned the app's build: `sdk.sdks` lists the SDKs found and `sdk.scanned_at_timestamp` is the scan time (Unix seconds), or null while the app is not scanned. `sdks` (comma-separated SDK names) returns apps whose build contains any of them; `excludedSdks` returns scanned apps without them. Names must match the SDK enum exactly.

`subscriptionPeriods` (comma-separated: `weekly`, `monthly`, `bimonthly`, `quarterly`, `semiannual`, `annual`) returns apps selling a subscription that renews on any of them. `hasFreeTrial=true` returns apps with a free trial on a listed purchase and `hasFreeTrial=false` apps whose App Store purchase list has none; `minFreeTrialDays` / `maxFreeTrialDays` bound the trial length in days. Billing periods and free trials are known for App Store apps only, so Google Play apps match neither `hasFreeTrial` value and never match `subscriptionPeriods`.

**Query Parameters:** See [REGISTRY.md](../REGISTRY.md) for the full filter list.

**Response:**
```json
{
  "data": [
    {
      "app_slug": "headspace-meditation-sleep",
      "source": "apple_mobile",
      "title": "Headspace: Meditation & Sleep",
      "icon": "https://...",
      "developer": "Headspace Health Inc.",
      "primary_genre": "Health & Fitness",
      "score": 4.9,
      "reviews": 750000,
      "downloads": 500000,
      "revenue": 2500000
    }
  ],
  "pagination": {
    "nextCursor": 50,
    "totalCount": 1234
  }
}
```

**Headers:**
- `X-Credits-Used` — credits consumed
- `X-Credits-Remaining` — remaining balance
- `X-RateLimit-Limit` / `X-RateLimit-Remaining` / `X-RateLimit-Reset`

## App Identifiers

App-scoped endpoints accept any of these identifier forms and resolve them automatically: AppKittie app slug, numeric App Store ID, Google Play package name, or store URL. Pass the identifier as `app_slug`/`appSlug`, `appId`, `appStoreId`, or `appStoreUrl`.

### GET /apps/:appId

Get detailed data for a single app. The path segment accepts any identifier form (app slug recommended).

The response includes optional nullable `meta_ads_transparency` and `tiktok_ads_transparency` with the same schema:

| Field | Meaning |
|-------|---------|
| `countries` | Country records with `country`, `reach`, `spend` (`cpm_usd`, `spend_usd`), `is_estimated`, and demographic breakdowns |
| `countries_by_code` | The same country metrics keyed by country code |
| `summary` | Aggregate ad counts, reach, spend, and demographic breakdowns; use `all_spend_usd` and `all_reach` for lifetime totals |
| `summary.periods`, `countries[].periods`, `countries_by_code[code].periods` | Optional `last_7d`, `last_30d`, and `last_90d` estimates, each with `reach`, `spend_usd`, `gender_breakdown`, `age_breakdown`, and `age_gender_breakdown` |

TikTok's reach fields count impressions, not unique people. Period demographic breakdowns include both reach and spend; lifetime demographic breakdowns contain reach only. Missing transparency or periods mean unavailable data, not zero spend. App list responses omit these objects.

**Response:**
```json
{
  "data": {
    "title": "Headspace: Meditation & Sleep",
    "description": "...",
    "in_app_purchases": [{ "name": "Annual", "price": "$69.99", "duration": "P1Y", "free_trial": "P7D" }],
    "has_free_trial": true,
    "historical_data": [{ "date": "2026-01-01", "downloads": 15000 }],
    ...
  }
}
```

Fetch Google, Meta, and TikTok creatives separately with `/ads` and `/ads/:adId`.

### GET /apps/:appId/apple-ads

Find iOS apps with `GET /apps?source=apple_mobile&hasAppleAds=true`. Pass an app slug or App Store ID to `GET /apps/6505106046/apple-ads?mediaType=video&limit=1` or call `list_apple_ad_assets` in MCP.

Omit `mediaType` to get unique images and videos together. Each result includes a media URL in `src`, a distinct ad count, countries, placements, and languages. Videos may have a `poster`. Use `pagination.nextCursor` as `cursor` for the next page. Each asset costs one credit.

### GET /apps/:appId/historicals

Historical metric time series (reviews, score, downloads, revenue, MAU, DAU, size, price) for a single app. Query with `period` (`30d`, `90d`, `300d`, `all`) and an optional comma-separated `metrics` list.

### GET /apps/:appId/countries

Estimated split of one app's users by country, largest first. `:appId` takes an app slug or store ID (numeric App Store ID or Google Play package name). Shares are percentages across the countries AppKittie tracks, not worldwide. An app without country data returns an empty list for free.

**Response:**
```json
{
  "data": {
    "app_slug": "app-cal-ai-calorie-tracker-id6480417616",
    "store_id": 6480417616,
    "app_id": "com.example.calai",
    "source": "apple_mobile",
    "title": "Cal AI - Calorie Tracker",
    "countries": [
      { "country": "US", "share": 58.31 },
      { "country": "GB", "share": 9.42 }
    ]
  }
}
```

### GET /developers

Search developer profiles across both stores. Costs **1 credit per developer
returned**; empty pages are free, and low balances reduce the requested page
size. Requires at least one credit to search.

MCP equivalent: `search_developers`.

```bash
curl --get "https://appkittie.com/api/v1/developers" \
  -H "Authorization: Bearer YOUR_API_KEY" \
  --data-urlencode "stores=both" \
  --data-urlencode "minMrr=10000" \
  --data-urlencode "limit=5"
```

Use `search`, `stores` (`all`, `both`, `apple`, `google`), category include/exclude
lists, app-count/revenue/download ranges, `hasWebsite`, and latest-launch Unix
timestamp bounds. REST category lists are comma-separated; MCP takes arrays.
See [REGISTRY.md](../REGISTRY.md#developer-data-and-filters) for every filter.

The response contains `data` profiles and `pagination.nextCursor` / `totalCount`.
Each profile has `developer`, `developer_slug`, app counts by store, categories,
websites, monthly `total_mrr` (USD) and `total_downloads`, latest release time,
and compact `top_apps`. Sort by `total_mrr` (default), `total_downloads`,
`app_count`, or `latest_released`. Use the returned next cursor even when a
low credit balance reduces the page size.

### GET /developers/:name

Get a cross-store portfolio by its **exact developer name**, not
`developer_slug`. URL-encode the entire name, including slashes and plus signs.
Requires 1–1,024 characters after trimming. Costs **1 credit per successful
request**. Unknown developers return 404 without a charge.

MCP equivalent: `get_developer_detail` with `{"name": "Example Games"}`.

```python
from urllib.parse import quote
import requests

name = "Example Games"
response = requests.get(
    f"https://appkittie.com/api/v1/developers/{quote(name, safe='')}",
    headers={"Authorization": "Bearer YOUR_API_KEY"},
)
response.raise_for_status()
portfolio = response.json()["data"]
```

The response is `{"data": {"developer": "...", "summary": {...}, "apps": [...]}}`.
`summary` includes `appCount`, `appleAppCount`, `googleAppCount`, `totalRevenue`
(estimated monthly USD), `totalDownloads` (estimated monthly), `categories`,
`websites`, `topEarners`, `otherRevenue`, `otherAppCount`, `storeRevenue`, and
`latestLaunchTimestamp`. Revenue shares are fractions from 0 to 1.

Apps include matched Google Play apps whose account name differs. Compact rows
are ordered by revenue and capped at 1,000; totals and breakdowns cover those
rows, while portfolio/store app counts can exceed the cap. No pagination is
provided. Profile-list aggregates refresh separately and may differ. Fetch
full app metadata with `/apps/:appId`; ad creatives and creators have separate
endpoints.

Both developer endpoints use the API key's team, require an active subscription,
and default to 120 requests per minute per team per endpoint. Credit and
rate-limit headers follow the existing API conventions.

### GET /ads

Search Google, Meta, and TikTok ad creatives. Set `adSource` to `google`, `meta`, or `tiktok`, or use the default `all` to include every network. The returned `ad_source` identifies the network independently of the app store.

Use `mediaType=image` or `mediaType=video` on any network. For example, `GET /ads?adSource=google&mediaType=video&limit=5` returns up to five Google video ads. Pass a returned `ad_doc_id` to `GET /ads/:adId` for its hosted media.

**Query Parameters:** See [REGISTRY.md](../REGISTRY.md) for the full ad filter list. Use `view=compact` for trimmed payloads (identity, status, key copy, and app metrics only) in automated workflows.

**Response:**
```json
{
  "data": [
    {
      "ad_doc_id": "meta_ad_123",
      "ad_source": "meta",
      "type": "video",
      "src": "https://...",
      "poster": "https://...",
      "title": "Sleep better tonight",
      "body": "Try guided meditations for deep sleep.",
      "cta_text": "Install Now",
      "is_active": true,
      "start_date": 1751328000,
      "app_slug": "headspace-meditation-sleep",
      "app_title": "Headspace: Meditation & Sleep",
      "developer": "Headspace Health Inc."
    }
  ],
  "pagination": {
    "nextCursor": 20,
    "totalCount": 250
  }
}
```

### GET /ads/:adId

Get detailed data for a single ad creative.

**Response:**
```json
{
  "data": {
    "ad_doc_id": "meta_ad_123",
    "ad_source": "meta",
    "type": "video",
    "src": "https://...",
    "poster": "https://...",
    "title": "Sleep better tonight",
    "body": "Try guided meditations for deep sleep.",
    "app_slug": "headspace-meditation-sleep",
    "app": {
      "app_slug": "headspace-meditation-sleep",
      "title": "Headspace: Meditation & Sleep",
      "developer": "Headspace Health Inc."
    }
  }
}
```

### GET /creators

Creator profiles for one app or across a category.

**Query Parameters:**
- any app identifier, or `category` for cross-app discovery
- `platform`, `country`, `minFollowers` / `maxFollowers` — creator filters
- `sortBy` (`relevance` | `followers`), `sortOrder`, `count`, `cursor`

**Response:** each creator includes `user_id`, `handle`, `source`, `country`, `followers`, `avatar_url`, plus `app_slug` and `app_title`.

### GET /organic

Organic creator videos with hosted media for one app or across a category. Supports the same scope parameters plus `platform`, `count`, and `cursor`.

Filters: `createdAfter` / `createdBefore` (post date, Unix seconds), `hasCarousel` (`true` for slideshows, `false` for single videos), `minComments` / `minShares` / `minSaves` with `max` forms, `appSource` (`apple_mobile` | `google_mobile`), and `appReleasedAfter` (Unix seconds). A post matches a comment, share or save range only where its platform reports the count.

### GET /keywords/difficulty

Single keyword analysis.

**Query Parameters:**
- `keyword` (required) — keyword to analyze
- `country` (optional) — App Store country code (default: US)
- `source` (optional) — `apple_mobile` or `google_mobile` (default: `apple_mobile`)
- `topAppsLimit` (optional) — number of top-ranking apps to include, 0–50 (default: 50)
- `includeTopApps` (optional) — set `false` for a metrics-only response

**Response:**
```json
{
  "data": {
    "keyword": "meditation",
    "country": "US",
    "source": "apple_mobile",
    "popularity": 65,
    "difficulty": 78,
    "appsCount": 1200,
    "trafficScore": 42,
    "topApps": [
      {
        "appStoreId": "1573759751",
        "source": "apple_mobile",
        "title": "Headspace: Meditation & Sleep",
        "icon": "https://...",
        "developer": "Headspace Health Inc.",
        "reviews": 750000,
        "score": 4.9,
        "rank": 1
      }
    ]
  }
}
```

### POST /keywords/difficulty

Batch keyword analysis (up to 10 keywords).

**Body:**
```json
{
  "keywords": ["meditation", "mindfulness", "sleep sounds"],
  "country": "US",
  "source": "apple_mobile"
}
```

**Response:**
```json
{
  "data": [
    {
      "keyword": "sleep sounds",
      "country": "US",
      "source": "apple_mobile",
      "popularity": 55,
      "difficulty": 45,
      "appsCount": 800,
      "trafficScore": 38
    }
  ]
}
```

Results are sorted by opportunity (best first). Only successfully analyzed keywords are returned.

### POST /reviews

Fetch current user reviews in real time directly from the Apple App Store or
Google Play. Each request retrieves current store data; it does not read from
or write to AppKittie's review-monitor database. Also available as `GET /reviews`
with the same fields as query parameters.

**Body:**
```json
{
  "appId": "284882215",
  "source": "apple_mobile",
  "country": "US",
  "maxReviews": 100,
  "offset": 0
}
```

**Body Parameters:**
- `appId` (required) — any app identifier: numeric App Store ID, Google Play package name, AppKittie app slug, or store URL (`appSlug` and `appStoreUrl` accepted as aliases)
- `source` (optional) — `apple_mobile` or `google_mobile`; inferred from the identifier if omitted
- `country` (optional) — App Store country code (default: US)
- `maxReviews` (optional) — max reviews to return, 1–300 (default: 100)
- `offset` (optional) — pagination offset (default: 0)

**Response:**
```json
{
  "data": {
    "appId": 284882215,
    "source": "apple_mobile",
    "country": "us",
    "retrievalMode": "realtime",
    "fetchedAt": "2026-07-18T10:30:00.000Z",
    "reviews": [
      {
        "id": "10458723456",
        "rating": 5,
        "title": "Great app!",
        "body": "Love the new features.",
        "reviewerNickname": "AppFan2024",
        "date": "2025-12-15T10:30:00Z",
        "country": "us"
      }
    ],
    "nextOffset": 100,
    "totalFetched": 100
  }
}
```

Paginate by passing the `nextOffset` value as `offset` in the next request. When `nextOffset` is `null`, there are no more reviews.

## Error Codes

| Status | Meaning |
|--------|---------|
| 400 | Invalid parameters |
| 401 | Invalid or missing API key |
| 402 | Insufficient credits |
| 404 | App not found |
| 429 | Rate limit exceeded |
| 503 | Search service unavailable |

## Credit Costs

| Operation | Cost |
|-----------|------|
| Search apps (per hit returned) | 1 credit |
| App detail | 1 credit |
| App historicals | 1 credit |
| App countries (free if no data) | 1 credit |
| Search ads (per ad returned) | 1 credit |
| Ad detail | 1 credit |
| Creators (per creator returned) | 1 credit |
| Organic content (per item returned) | 1 credit |
| Keyword difficulty (single) | 10 credits |
| Keyword difficulty (batch, per keyword) | 10 credits |
| App reviews (per review returned) | 1 credit |
