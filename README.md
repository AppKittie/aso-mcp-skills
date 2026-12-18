# AppKittie — mobile app intelligence for AI agents

**Full API documentation:** [www.appkittie.com/docs](https://www.appkittie.com/docs)

![AppKittie — Mobile App Intelligence branding](appkittie_promo.jpeg)

Turn **Cursor**, **Claude Code**, **Manus**, or any Agent Skills–compatible assistant into a research partner for the App Store and Google Play: discovery, ASO, competitors, growth, revenue, and ads—backed by live data from the [AppKittie API](https://appkittie.com) (**2M+ mobile apps**, estimates, growth windows, and ad signals).

---

## Install the skills

Today’s coding agents load **Agent Skills** from disk: each skill is a folder with a `SKILL.md` (and optional files), placed where your tool looks—commonly `.cursor/skills/`, `.claude/skills/`, `.agents/skills/`, or `.codex/skills/`. You either **copy** those folders, **subscribe** to a remote rule (Cursor), or use a **CLI** that fetches from GitHub (Claude Code).

**Claude Code** — official installer; downloads this repo and registers the skills:

```bash
npx skills add appkittie/mcp
```

Install only specific skills:

```bash
npx skills add appkittie/mcp --skill keyword-research competitor-analysis
```

If you already cloned the repo: `cp -r mcp/skills/* .claude/skills/`

**Cursor** — **Settings** (⌘⇧J) → **Rules** → **Add Rule** → **Remote Rule (GitHub)** → `https://github.com/appkittie/mcp`, *or* copy skills locally:

| Where | Command |
|-------|---------|
| Project | `cp -r mcp/skills/* .cursor/skills/` |
| User (all projects) | `cp -r mcp/skills/* ~/.cursor/skills/` |

**Manus** — **Skills** → **Create / Import** → **Import from public GitHub repository** → `https://github.com/appkittie/mcp`.

Manus expects a `SKILL.md` at the repository root, so this repo includes a root `SKILL.md` wrapper that routes to the focused workflow docs under `skills/`.

**Any other agent** — clone and point `skills/` at the path your client documents:

```bash
git clone https://github.com/appkittie/mcp.git
cp -r mcp/skills/* .cursor/skills/   # or .claude/skills/, .agents/skills/, .codex/skills/
```

---

## Install the MCP server

### ChatGPT

Use `https://mcp.appkittie.com/chatgpt/mcp` with OAuth in a workspace that allows custom apps. If prompted for a client ID, use `appkittie-chatgpt` and leave the secret blank. Ask ChatGPT to list your saved apps. Sign in to AppKittie, choose a paid team you belong to, and approve access.

**Maintainers** · Run `npm run zip` from the repository root. It picks the version automatically, writes the ZIP and checksum to Git-ignored `dist/` and leaves tracked files untouched. See the [release guide](chatgpt-plugin/RELEASING.md#build-the-zip) or [deployment and OAuth setup](chatgpt-plugin/README.md#deploy-and-connect).

### Claude Web and Desktop

1. Open **Connectors** in Claude and add a custom web connector named **AppKittie**.
2. Enter `https://mcp.appkittie.com/mcp`. Choose **OAuth**, then **Claude’s OAuth client (CIMD)** or **Automatic registration (DCR)**.
3. Sign in to AppKittie with your account on a paid team. Select the team and choose **Allow access**.
4. Ask Claude to list your saved apps. This checks account access without spending credits.

If Claude asks for your own OAuth client, enter `appkittie-claude` and leave **Client secret** blank. The registered callback is exactly `https://claude.ai/api/mcp/auth_callback`. Never enter your API key as an OAuth secret.

If you previously saved an API key as the client secret for `appkittie-claude`, your current bearer key keeps working. When Claude next needs to renew access, sign in and approve the team that owns the key. Revoking that key will also disable the linked connection. To switch to independent OAuth access, clear the saved secret and reconnect. Verify the connection before retiring any key.

If Claude keeps using the old login settings, remove and add your personal connector again. Check with the organization owner before changing a shared connector.

Research uses the selected team’s credits. You can revoke the connection under [Settings → API Keys](https://www.appkittie.com/settings/api-keys). Choose the team and click **Revoke** under **MCP connections**. Reconnect after 30 days.

Maintainers should set `MCP_OAUTH_WORKER_SECRET` with `npx wrangler secret put MCP_OAUTH_WORKER_SECRET` using the value configured on the frontend. Wrangler can remove plain-text dashboard variables on deploy. Check that `npx wrangler secret list` shows the binding as `secret_text`.

Run `npm run check:oauth` after deployment to check discovery, the Worker-to-issuer connection and all three sign-in paths for Claude and ChatGPT. Both checks stop before login and require no account.

If sign-in succeeds but the connector returns HTTP 503, open the Worker's [Observability logs](https://developers.cloudflare.com/workers/observability/logs/workers-logs/) and filter for `mcp_oauth_exchange_failed`. For `missing_worker_secret`, check the production secret binding. For `worker_auth_rejected` (403), check that the Worker and frontend have the same `MCP_OAUTH_WORKER_SECRET` and that the issuer accepts the Worker's requests. Redeploy after editing runtime settings. Keep secrets and tokens out of support messages.

### API-key clients

Create an API key in [Settings → API Keys](https://www.appkittie.com/settings/api-keys). Copy the key when you create it.

**Claude Code** — register the hosted server (HTTP transport + bearer auth):

```bash
claude mcp add appkittie --transport http https://mcp.appkittie.com/mcp --header "Authorization: Bearer YOUR_API_KEY"
```

Substitute your real key for `YOUR_API_KEY`.

**Cursor and other MCP clients** — use the same URL and `Authorization: Bearer …` header in your app’s MCP configuration. Example JSON: [Wire up the MCP server](#wire-up-the-mcp-server) below.

---

## UPDATE

MCP server updates and skill updates are separate:

### MCP server

If you use the hosted MCP server at `https://mcp.appkittie.com`, there is nothing to reinstall. Existing API keys continue to work at both `/` and `/mcp`. Keep your current `Authorization: Bearer`, `X-AppKittie-API-Key`, `X-API-Key` or `Api-Key` header. For a legacy Claude OAuth connector, see the renewal steps above.

If new tools or prompts do not appear immediately, restart your agent or reconnect the AppKittie MCP server so the client refreshes its tool list.

### Skills

If you installed with the skills CLI, update the local skill files:

```bash
npx skills update
```

If you copied the folders manually, pull the latest repo and copy them again:

```bash
git pull
cp -r mcp/skills/* .claude/skills/   # or .cursor/skills/, .agents/skills/, .codex/skills/
```

Cursor remote GitHub rules and Manus GitHub imports are managed by those clients. If an update does not appear, refresh/re-import the GitHub rule or restart the client.

---

## What you get

| Piece | Role |
|--------|------|
| **Skills** | Opinionated playbooks under `skills/`—how to ask questions, structure answers, and chain workflows |
| **MCP server** | Hosted proxy (`mcp.appkittie.com`) so MCP clients can call AppKittie without wiring HTTP yourself |
| **REST API** | Direct `GET`/`POST` to `https://appkittie.com/api/v1` for scripts, backends, or custom tools |

Skills compose: e.g. **competitor-analysis** may point you to **keyword-research**, then **metadata-optimization** for execution.

---

## Wire up the MCP server

The worker on **Cloudflare** forwards requests to AppKittie. **Claude Code** users can register via [`claude mcp add` above](#install-the-mcp-server); everyone else (e.g. **Cursor**) typically pastes config like this:

1. Create a key: [appkittie.com/settings/api-keys](https://appkittie.com/settings/api-keys) (shown once—copy immediately).
2. Register the server:

```json
{
  "mcpServers": {
    "appkittie": {
      "url": "https://mcp.appkittie.com/mcp",
      "headers": {
        "Authorization": "Bearer YOUR_API_KEY"
      }
    }
  }
}
```

### MCP tools

| Tool | Purpose | Credits |
|------|---------|---------|
| `search_apps` | Filter App Store and Google Play apps (30+ parameters) | 1 × rows returned |
| `list_favorite_apps` | List your saved apps and folders with OAuth, or the team owner's with a direct API key | Free |
| `get_app_detail` | Metadata, revenue, IAPs, contacts, growth summaries | 1 / call |
| `get_app_historicals` | Raw historical metric series for one app | 1 / call |
| `get_app_countries` | Estimated split of one app's users by country | 1 / call, free if no data |
| `search_developers` | Discover developers by portfolio revenue, downloads, size, stores, categories, and websites | 1 × rows returned |
| `get_developer_detail` | Cross-store portfolio summary and up to 1,000 compact app rows | 1 / call |
| `list_store_rankings` | Current store chart by collection, country, and category | 1 × rows returned |
| `get_store_ranking_history` | Daily chart positions for one app and chart | 10 / call |
| `search_ads` | Search Google, Meta, and TikTok creatives by app and media type. Use `view='full'` for media URLs. | 1 × rows returned |
| `list_apple_ad_assets` | Fetch unique Apple Search Ads images and videos for one iOS app, with media URLs, usage counts, and countries | 1 × assets returned |
| `get_ad_detail` | Full detail for one ad creative | 1 / call |
| `list_creators` | Creator discovery for one app or across a category; filter by platform, country, and followers | 1 × rows returned |
| `list_organic_content` | Search organic creator content globally or filter by app, category, language, post date, format, reach, views, engagement, and app performance | 1 × rows returned |
| `get_keyword_difficulty` | One keyword: popularity, difficulty, traffic, top apps (`topAppsLimit`, default 10) | 10 / call |
| `batch_keyword_difficulty` | Up to 10 keywords, ranked by opportunity | 10 × keyword |
| `get_app_reviews` | Real-time store reviews for one app | 1 × rows returned |
| `get_supported_countries` | Valid storefront codes | Free |

**App identifiers:** every app-scoped tool (`get_app_detail`, `get_app_historicals`, `get_app_countries`, `search_ads`, `list_apple_ad_assets`, `list_creators`, `list_organic_content`, `get_app_reviews`) accepts an app slug, AppKittie app ID, numeric App Store ID, Google Play package name, or store URL. Resolution happens automatically — pass whichever identifier you have.

**Influencer discovery:** `list_creators` supports `category` for cross-app discovery, `platform` / `country` / `minFollowers` / `maxFollowers` filters, and `sortBy='followers'`. To confirm a creator actually posted about an app, cross-reference their handle against `list_organic_content` for that app.

### Find Google Ads with MCP

Try asking **“Show me five Google video ads for fitness apps. Open one and give me the app name, the video link, and any available ad copy.”**

1. Call `search_ads` with `{"adSource":"google","mediaType":"video","categories":["Health & Fitness"],"sortBy":"start_date","sortOrder":"desc","limit":5}`.
2. Pass one result's `ad_doc_id` to `get_ad_detail` as `adId`. The response includes the hosted media URL in `src` and the available creative metadata.

To start with apps, use `search_apps` with `{"hasGoogleAds":true,"limit":3}`. Pass a returned `app_slug` as `appSlug` to narrow the creative search. In clients that support MCP prompts, choose `ad_intelligence` with `category_or_search="fitness"` and `ad_platform="google"` for the guided workflow.

### Fetch Apple Search Ads images and videos

Try asking **“Show me the Apple Search Ads images and videos for ChatGPT. Include each file once and tell me where it appeared.”**

1. Call `search_apps` with `{"source":"apple_mobile","hasAppleAds":true,"search":"ChatGPT","limit":3}`.
2. Pass the selected `app_slug` to `list_apple_ad_assets` as `appSlug`. With a known App Store ID you can go straight to `list_apple_ad_assets`, for example with `{"appStoreId":"6505106046","mediaType":"video","limit":1}`.
3. Read the media URL from `src`. Video streams can use HLS (`.m3u8`) and include a `poster`. Pass `pagination.nextCursor` as `cursor` to fetch more results.

Omit `mediaType` for both formats. Results group repeated files across EU countries and ads. Each asset's `ad_count` counts the distinct ads that used it. Apps with only icon ads can return no assets. Use `ad_platform="apple"` for this workflow in the `ad_intelligence` prompt.

### Developer portfolios

Use `search_developers` to discover studios, then pass the exact `developer`
name to `get_developer_detail` as `name`. The `developer_slug` is not a lookup
identifier. Portfolios include matched Google Play apps even when their store
account name differs from the Apple account name.

```json
{"stores": "both", "categories": ["Games"], "minMrr": 10000, "sortBy": "total_mrr", "limit": 5}
```

Search supports `search`, `stores` (`all`, `both`, `apple`, `google`), category
include/exclude arrays, `minApps`/`maxApps`, `minMrr`/`maxMrr`,
`minDownloads`/`maxDownloads`, `hasWebsite`, latest-release timestamp bounds,
and `limit`/`cursor`. Follow `pagination.nextCursor`. `apple` and `google`
include developers present on both stores. Set `hasWebsite=false` for developers
without a known website; omit it for either.

Sort by `total_mrr` (default), `total_downloads`, `app_count`, or
`latest_released`; `sortOrder` defaults to `desc`. Revenue is estimated monthly
USD and downloads are estimated monthly totals across the developer's apps.

Detail example: `get_developer_detail` with `{"name": "Example Games"}`.
It returns `data.developer`, `data.summary`, and `data.apps`, ordered by revenue.
The portfolio reader returns at most 1,000 apps. Revenue/download totals and
breakdowns cover those apps; `summary.appCount` and store counts describe the
matching portfolio and may be larger. List profiles are refreshed separately,
so their aggregates can differ from detail. Use `get_app_detail` for full app
metadata and the ad/creator tools for separate content.

Both developer tools require the connected team's active subscription and API
credits. Search costs one credit per returned developer; empty pages are free
and low balances cap page size. Detail costs one credit; unknown developers
return an error without a charge.

### MCP prompts

| Prompt | Use case |
|--------|----------|
| `discover_niche` | Walk through profitable niches inside a category |
| `competitor_analysis` | Structured competitive intel |
| `keyword_research` | Prioritize and document a keyword set |
| `app_growth_report` | Gainers, losers, trend read |
| `ad_intelligence` | Category or niche ad landscape |
| `review_analysis` | Mine app reviews for sentiment, complaints, and feature requests |

---

## Skill catalog

### Intelligence & positioning

| Skill | Link | Summary |
|-------|------|---------|
| App discovery | [app-discovery](skills/app-discovery) | Slice the catalog by category, money, traction, ratings, ads, and more |
| Keyword research | [keyword-research](skills/keyword-research) | Popularity, difficulty, traffic score, leaders—turn into a ranked plan |
| Metadata | [metadata-optimization](skills/metadata-optimization) | Title, subtitle, keyword field, description with variants and limits |
| Competitors | [competitor-analysis](skills/competitor-analysis) | Gaps, revenue contrast, ad teardown, positioning |

### Growth, money, ads

| Skill | Link | Summary |
|-------|------|---------|
| Growth | [growth-analysis](skills/growth-analysis) | Fast movers, drivers, emerging patterns |
| Revenue | [revenue-analysis](skills/revenue-analysis) | Benchmarks, monetization, IAP shape, pricing |
| Ads | [ad-intelligence](skills/ad-intelligence) | Google, Meta, TikTok, and Apple Search Ads creatives |
| Creators | [creator-discovery](skills/creator-discovery) | Influencer discovery per app or category — follower tiers, platforms, outreach lists |

### Shared context

| Skill | Link | Summary |
|-------|------|---------|
| Marketing context | [app-marketing-context](skills/app-marketing-context) | One doc: app, audience, rivals, goals—feeds the other skills |
| Reviews | [review-analysis](skills/review-analysis) | Turn app reviews into sentiment, complaints, requests, and product moves |

---

## Example prompts & commands

Natural language (after skills are installed):

- “Surface the highest-earning Health & Fitness apps.”
- “US keyword set for a meditation app—prioritize by opportunity.”
- “Competitive read for app id `1234567890`.”
- “Who’s buying Meta ads in productivity lately?”
- “Find TikTok micro-influencers associated with calorie-tracking apps.”
- “What’s climbing fastest this week?”
- “Rewrite title + subtitle for these keywords, three options each.”
- “Capture my marketing context so follow-ups stay consistent.”
- “Rough revenue band for education—who owns the top?”

Slash-style entry points in clients that install the focused folders directly: `/app-discovery`, `/keyword-research`, `/metadata-optimization`, `/competitor-analysis`, `/growth-analysis`, `/ad-intelligence`, `/creator-discovery`, `/revenue-analysis`, `/review-analysis`.

In clients that import the GitHub repo as one skill, such as Manus, use `/appkittie` and describe the workflow you want.

---

## How an agent typically runs

1. Loads the relevant `SKILL.md` (templates, guardrails, output shape).
2. Calls AppKittie—via MCP tools or HTTP—e.g. `search_apps` with category + `sortBy: revenue`, or `batch_keyword_difficulty` for a seed list, then `get_keyword_difficulty` on shortlist items.
3. Synthesizes: tables, takeaways, and next actions instead of raw JSON dumps.

---

## REST API quick reference

**Base:** `https://appkittie.com/api/v1`  
**Auth:** `Authorization: Bearer <key>` — same keys as the dashboard.

```bash
curl -sS "https://appkittie.com/api/v1/apps?search=fitness&limit=5" \
  -H "Authorization: Bearer YOUR_API_KEY"
```

### Routes & billing

| Route | Verb | Role | Credits |
|-------|------|------|---------|
| `/api/v1/apps` | GET | Search / filter apps | 1 per app in the payload |
| `/api/v1/apps/:appId` | GET | Full detail for one app | 1 per request |
| `/api/v1/apps/:appId/historicals` | GET | Historical metric time series | 1 per request |
| `/api/v1/apps/:appId/countries` | GET | Estimated split of users by country | 1 per request, free if no data |
| `/api/v1/ads` | GET | Search / filter ad creatives (`view=compact` for trimmed payloads) | 1 per ad in the payload |
| `/api/v1/ads/:adId` | GET | Full detail for one ad creative | 1 per request |
| `/api/v1/creators` | GET | Creator discovery for one app or a category, with filters and match quality | 1 per creator in the payload |
| `/api/v1/organic` | GET | Organic creator videos for one app or a category | 1 per item in the payload |
| `/api/v1/keywords/difficulty` | GET | Single keyword (`topAppsLimit` / `includeTopApps=false` for compact payloads) | 10 per request |
| `/api/v1/keywords/difficulty` | POST | Batch (≤10 keywords) | 10 per keyword with data |
| `/api/v1/reviews` | GET / POST | Real-time store reviews (any identifier form) | 1 per review in the payload |

### Payload shape

Success bodies use a top-level `data`. Lists add cursor pagination:

```json
{
  "data": [{ "title": "Calm", "score": 4.8, "downloads": 85000 }],
  "pagination": { "nextCursor": 50, "totalCount": 12450 }
}
```

Request the next page with `cursor=<nextCursor>`. `null` means end of results.

App-scoped routes accept any identifier form — `app_slug`/`appSlug`, `appId`, `appStoreId` (numeric App Store ID or Google Play package name), or `appStoreUrl` — and resolve it server-side.

### `GET /api/v1/apps` filters (AND-combined)

| Group | Parameters |
|-------|------------|
| Text | `search` — title, developer, description |
| Categories | `categories`, `excludedCategories` (comma-separated names) |
| Store | `source`, `excludedSource` (`apple_mobile` \| `google_mobile`) |
| Metrics | `minDownloads` / `maxDownloads`, `minRevenue` / `maxRevenue`, `minRating` / `maxRating`, `minReviews` / `maxReviews`, lifetime download/revenue min/max |
| Price | `priceType` (`all` \| `free` \| `paid`), `minPrice`, `maxPrice` |
| Growth sort | Review growth: `sortBy=growth`, `growthMetric=reviews`, `growthPeriod` (`7d`, `14d`, `30d`, `60d`, `90d`). Downloads/revenue growth over 30 days: `sortBy=downloads_growth` / `sortBy=revenue_growth`. Growth direction/range filters are temporarily unavailable |
| Signals | `hasMetaAds`, `hasTikTokAds`, `hasGoogleAds`, `hasAppleAds`, `hasCreators`, `hasEmails`, `hasWebsite` |
| Organic | `organicSources` (`tiktok`, `instagram`, `youtube`), `organicLanguages` (representative country codes, e.g. `US`, `JP`) |
| Content | `contentRating`, `languages`, `developer` |
| Time | `releasedAfter`, `updatedAfter` (Unix seconds) |
| Removed apps | `isRemoved` (`true` \| `false`), `removedAfter`, `removedBefore` (Unix seconds) |
| SDKs | `sdks`, `excludedSdks` (exact SDK names, e.g. `Superwall`, `RevenueCat`) |
| In-app purchases | `hasInAppPurchases`, `minInAppPurchaseCount`, `minInAppPurchasePrice` / `maxInAppPurchasePrice`, `subscriptionPeriods` (`weekly`, `monthly`, `bimonthly`, `quarterly`, `semiannual`, `annual`), `hasFreeTrial`, `minFreeTrialDays` / `maxFreeTrialDays` |
| Order | `sortBy` (`growth`, `downloads_growth`, `revenue_growth`, `rating`, `reviews`, `updated`, `released`, `app_updated`, `downloads`, `revenue`, `trending`, `newest`), `sortOrder` (`asc` \| `desc`) |

`hasMetaAds=true` requires `meta_ads_total_count > 0`; `false` includes zero, missing, or null counts. Omit to leave Meta ad presence unrestricted. Fetch creatives separately with `search_ads(adSource="meta", appSlug=...)`; counts can differ from indexed creatives.

`hasTikTokAds=true` requires `tiktok_ads_total_count > 0`; `false` includes zero, missing, or null counts. App list/detail responses include optional `tiktok_ads_total_count` when available. Fetch creatives separately with `search_ads(adSource="tiktok", appSlug=...)`; counts can differ from indexed creatives.

App list/detail responses include `date_removed_timestamp`: Unix seconds when the store stopped listing the app in every country AppKittie tracks, or null while it is listed. Removed apps still appear in results, so check this field before treating an app as live. Pass `isRemoved=false` to leave them out, or `isRemoved=true` with `removedAfter` / `removedBefore` to list apps removed in a date range.

App list/detail responses include `sdk` once AppKittie has scanned the app's build: `sdk.sdks` lists the SDKs found and `sdk.scanned_at_timestamp` is the scan time (Unix seconds). It is null for apps not scanned yet. `sdks` matches apps whose build contains any of the listed SDKs; `excludedSdks` keeps only scanned apps without them. The accepted names are the `SDK_NAMES` enum in [`constants.py`](src/appkittie_mcp/constants.py).

`subscriptionPeriods` matches apps selling a subscription that renews on any of the listed periods. `hasFreeTrial=true` requires a free trial on a listed purchase and `hasFreeTrial=false` an App Store purchase list with none; `minFreeTrialDays` / `maxFreeTrialDays` bound the trial length in days. Billing periods and free trials are known for App Store apps only, so Google Play apps match neither `hasFreeTrial` value and never match `subscriptionPeriods`. App detail responses carry each purchase's `duration` and `free_trial` (ISO 8601, e.g. `P1Y`, `P3D`) plus `has_free_trial`, `in_app_purchase_free_trial_days` and `in_app_purchase_period_days`.

`hasGoogleAds=true` requires `google_ads_total_count > 0` in either store. False includes zero, missing, or null counts. Omit to leave Google ad presence unrestricted. Fetch creatives separately with `search_ads(adSource="google")`; counts can differ from indexed creatives.

`adsSource` selects Apple apps with `meta_ads_total_count > 0` (`meta`), apps with `tiktok_ads_total_count > 0` (`tiktok`), or apps with `google_ads_total_count > 0` (`google`). TikTok and Google cover either store. Use `all` to require any of these signals, or omit it to include apps without ads. Other filters are AND-combined.

Full parameter matrix: [tools/REGISTRY.md](tools/REGISTRY.md).

### `GET /api/v1/ads` filters

| Group | Parameters |
|-------|------------|
| Text | `search`, `textSearchFields` |
| Creative | `adSource` (`all` \| `meta` \| `tiktok` \| `google`), `mediaType` (`all` \| `image` \| `video`), `status` (`all` \| `active` \| `inactive`) |
| App | `app_slug`/`appSlug`/`appId`/`appStoreId`/`appStoreUrl` (any identifier form), `categories`, `excludedCategories`, `developer`, app download/revenue min/max |
| Delivery | `countries`, `excludedCountries`, `surfaces`, `excludedSurfaces`, start/end timestamp bounds, `minDaysRunning`/`maxDaysRunning` (running ads by days since start) |
| Shape | `view` (`full` \| `compact`) |
| Order | `sortBy` (`start_date`, `end_date`, `app_downloads`, `app_revenue`, app Meta Ads estimated spend/reach fields for `7d`, `30d`, or `90d`, `app_released_timestamp`, `app_updated_timestamp`), `sortOrder` (`asc` \| `desc`) |

`adSource=all` includes all creative networks. Each creative reports its network in `ad_source` and its format in `type`. Combine `adSource=google` with `mediaType=image` or `video` to select Google images or videos across app stores.

### `GET /api/v1/creators` filters

| Group | Parameters |
|-------|------------|
| Scope | any app identifier, or `category` for cross-app discovery |
| Creator | `platform` (`tiktok` \| `instagram` \| `youtube`), `country`, `minFollowers` / `maxFollowers` |
| Order | `sortBy` (`relevance` \| `followers`), `sortOrder` (`asc` \| `desc`) |

`GET /api/v1/organic` supports the same scope parameters plus `platform`, and these filters:

| Group | Parameters |
|-------|------------|
| Post | `createdAfter` / `createdBefore` (Unix seconds), `hasCarousel` (`true` slideshows, `false` single videos), `contentLanguages` |
| Reach and engagement | `minFollowers`, `minViews`, `minLikes`, `minComments`, `minShares`, `minSaves`, each with a `max` form |
| App | `appSource` (`apple_mobile` \| `google_mobile`), `appReleasedAfter` (Unix seconds), `minAppDownloads` / `minAppRevenue` with `max` forms |

### cURL samples

High-revenue fitness slice:

```bash
curl -sS "https://appkittie.com/api/v1/apps?search=fitness&categories=Health+%26+Fitness&minRevenue=10000&sortBy=revenue&sortOrder=desc&limit=10" \
  -H "Authorization: Bearer YOUR_API_KEY"
```

Batch keywords (US storefront):

```bash
curl -sS -X POST "https://appkittie.com/api/v1/keywords/difficulty" \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"keywords":["meditation","sleep tracker","mindfulness","breathing exercises","yoga"],"country":"US","source":"apple_mobile"}'
```

### Credits & headers

- **App list:** 1 credit per returned row; if your balance is below `limit`, the API trims the page.
- **App detail:** 1 credit per call.
- **App historicals:** 1 credit per call.
- **App countries:** 1 credit per call; an app without country data returns an empty list for free.
- **Ads list:** 1 credit per returned ad; if your balance is below `limit`, the API trims the page.
- **Ad detail:** 1 credit per call.
- **Creators list:** 1 credit per returned creator.
- **Organic content list:** 1 credit per returned item.
- **Keyword (single):** 10 credits per call.
- **Keyword (batch):** 10 credits per keyword that returns data; duplicates removed before charge.
- **Reviews:** 1 credit per returned review.

Every response can include `X-Credits-Used` and `X-Credits-Remaining`. Balance also appears on the [API Keys](https://appkittie.com/settings/api-keys) page.

### Rate limits

Per key, **60s sliding window**. Useful headers:

| Header | Meaning |
|--------|---------|
| `X-RateLimit-Limit` | Ceiling for the window |
| `X-RateLimit-Remaining` | Calls left |
| `X-RateLimit-Reset` | Unix time when the window rolls |

`429` includes reset timing—back off or wait.

### Errors

JSON body includes `error`; validation issues add `details` per field.

| HTTP | Situation |
|------|-----------|
| 400 | Bad input — inspect `details` |
| 401 | Missing or invalid key |
| 402 | Out of credits |
| 404 | Unknown app |
| 429 | Rate limited |
| 500 | Server fault |
| 503 | Search backend unavailable |

### Fields you can expect

- **List rows:** Title, icon, developer, category, rating, reviews, review growth, download/revenue estimates (e.g. trailing 30d revenue), release/update timestamps.
- **Detail:** Everything above plus description, screenshots, versions, IAP catalog, contact hints, socials, hiring flags, and growth summary fields.
- **Historicals:** Raw daily series for reviews, score, downloads, revenue, MAU/DAU, size, and price.
- **Ads:** Creative assets, copy, status, dates, surfaces, countries, delivery metadata, advertised app fields, and compact app summaries.
- **Creators / organic content:** Creator profiles (follower counts, platform, country) and hosted organic creator videos, per app or per category, each annotated with `app_slug`/`app_title`.
- **Keywords:** Popularity and difficulty (0–100), competing app count, traffic score (0–100), leaderboard snippets (title, icon, reviews, score, rank).
- **Reviews:** Rating, title, body, reviewer nickname, date, country, and pagination offsets.

## License

MIT
