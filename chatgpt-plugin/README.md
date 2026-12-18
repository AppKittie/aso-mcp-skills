# AppKittie ChatGPT plugin

The plugin combines AppKittie research tools with two skills for setup and
mobile app research. The MCP server runs on Cloudflare. The upload ZIP
contains public connection settings, listing metadata, the skills and the
AppKittie icon.

## Maintain the published plugin

Use the [release guide](RELEASING.md) for a first submission or an update.
On a Mac, double-click **Prepare ChatGPT Release.command** in Finder to
[build a package](RELEASING.md#build-the-zip). For a hosted tool change,
[deploy and check the scan](RELEASING.md#update-hosted-tools).

## Build and verify

Build and test from the root of `aso-mcp-skills`. The shortcut `npm run zip`
uses the existing `npm run plugin:build` packager.

```bash
npm run zip
npm test
```

The builder starts from the highest version in `appkittie/plugin.json`, the
local build record and existing `dist/appkittie-chatgpt-<version>.zip` files.
It reuses the same version for an identical package and advances one patch
when the contents change. It can summarize the changed components or use
public release notes you supply.

```bash
npm run zip -- --notes "Explain keyword difficulty in the selected storefront."
```

For an explicit override, add `--version` with `patch`, `minor`, `major` or a
higher version such as `0.2.0` alongside `--notes`. Version selection is local.
On a new machine, copy the latest release ZIP into `dist/` or specify a version
above the one shown in the publisher portal. The optional `--output` flag
creates an isolated export from source, independent of local release history.

The build writes `dist/appkittie-chatgpt-<version>.zip` and a SHA-256 checksum.
The ignored `dist/.appkittie-chatgpt-build.json` stores the last version,
input hashes and public release notes so repeat builds can reuse them.
The builder generates manifests in memory and leaves the working tree clean.
It uses an explicit file allowlist, fixed ZIP timestamps, and no source code,
environment files, credentials, or local marketplace configuration.
List new skills and their required public files in `ASSETS` in
`scripts/build_chatgpt_plugin.py` and update the package contents test.
The launcher and packager work with Python 3.9+. Run the full repository test
suite with Python 3.11+.

Edit `appkittie/plugin.json`, `appkittie/mcp.json` and the skills as source.
The build generates the [OpenAI directory's Codex format](https://developers.openai.com/plugins/deploy/submission#codex-format)
for the shared ChatGPT and Codex directory. The archive has a single manifest
at `.codex-plugin/plugin.json` and a server definition at `.mcp.json`.
Keep the OpenAI OAuth extension on the server entry. The root interface holds
the public listing, while the OpenAI extension holds onboarding, review cases
and release notes. Do not zip the source folder by hand.

For OAuth changes, run these checks in the frontend repository.

```bash
pnpm test:mcp-oauth
npm run typecheck
```

The route tests exercise sign-in redirects, consent, code exchange, API identity
resolution, permission changes, and revocation with mocked account/database/Redis
services. They do not substitute for testing the deployed connection in ChatGPT.

## Authentication and existing API keys

Users sign in through the existing AppKittie login, choose a team, and explicitly
approve access. Any member of a paid team can authorize a connection. The
connector reads that member’s own saved apps and uses the selected team’s credits.

Successful code exchange creates a `ChatGPT connection` row in the existing `api_key` table.
The row supplies the existing team identity, billing context, request-log foreign
key, and revocation controls. Its random hash has no issued API-key equivalent.
Existing API keys cannot be recovered from their hashes and are never fetched or
copied into the connection.

OAuth access and refresh tokens are opaque, stored by hash in Redis, and mapped
to that grant. Access lasts one hour; refresh tokens rotate and the grant expires
after 30 days. Reusing a refresh token revokes the grant. A lost Redis record
requires reconnection. No database migration or new runtime dependency is needed.
Configure Redis persistence and retention to keep connections available.

The worker exchanges the access token with the issuer for a 60-second API credential.
The issuer checks the audience, expiry, scope, grant and current team permissions.
The API repeats the grant and membership checks on every use. Only an explicit set of research
endpoints accepts the read scope, including the review/keyword POST endpoints.
Existing subscription, credit, and rate-limit checks still run. Members can
revoke their own connection in **Settings → API keys**. Removing a member or
transferring team ownership invalidates the connection. Switching between
admin and member keeps it active.

Claude sign-in and existing API keys use `https://mcp.appkittie.com/mcp`.
The plugin uses the separate OAuth endpoint
`https://mcp.appkittie.com/chatgpt/mcp`. It advertises per-tool security schemes,
validates tokens before protected calls, and returns OAuth challenges for invalid
connections. Supported-country discovery remains public. Claude and ChatGPT tokens are bound to different resources.

## Deploy and connect

1. Deploy the frontend changes, including the OAuth routes, API authentication
   adapter, and environment schema. The canonical production issuer is
   `https://www.appkittie.com`; the existing `DATABASE_URL`, `REDIS_URL`, and
   sign-in configuration are required. Set the same random `MCP_OAUTH_WORKER_SECRET`
   on the frontend and in Cloudflare Workers secrets before deploying the worker.
   Generate it with `openssl rand -hex 32`. Keep it out of all client settings.
2. In ChatGPT, add a custom MCP server at `https://mcp.appkittie.com/chatgpt/mcp`.
   Choose the predefined OAuth client `appkittie-chatgpt`, public-client
   authentication (`none`), and scope `appkittie:read`. Leave the secret blank.
   The plugin manifest provides these settings. For custom connections,
   AppKittie also accepts ChatGPT client metadata or automatic registration
   for an exact, configured callback.
3. Copy the exact HTTPS callback URL displayed by ChatGPT. Set frontend
   `MCP_OAUTH_REDIRECT_URIS` to that value. When the submission portal displays
   another callback, add it to the same comma-separated list. Apply the setting
   through the frontend's normal deployment process. An empty value disables
   ChatGPT connections only. Claude uses its own fixed callback. The issuer
   returns `iss` on OAuth responses and supports ChatGPT’s stable callback
   `https://chatgpt.com/connector_platform_oauth_redirect`.
4. Deploy the MCP worker with the repository's normal `npm run deploy` command.
   Confirm the production hostname routes to this worker.
5. If the stable callback is configured, run `node scripts/check-mcp-oauth.mjs --chatgpt`.
   Before signing in, check that `get_supported_countries` works and
   `list_favorite_apps` prompts for account linking. Protected tool errors
   carry `_meta["mcp/www_authenticate"]` for ChatGPT’s sign-in UI.
   Sign in on AppKittie, select a team with API access and credits, and approve.
   Run all five positive and three negative scenarios in
   `appkittie/plugin.json`. Verify a protected tool requires reconnection after
   revoking the connection in AppKittie settings.

Building the ZIP does not deploy the frontend or Cloudflare Worker. For a
listing-only update, check the existing deployments and authentication before
releasing.

## Upload and review

Follow the [portal walkthrough](RELEASING.md#upload-the-package) and
[release checklist](RELEASING.md#review-and-publish). The guide includes
the OAuth fields, domain verification and Dokploy callback settings.
The local validator checks package structure and configuration. OpenAI
determines submission eligibility in the portal.

If the portal manages the walkthrough URL through the ZIP, set
`extensions.com.openai.review.demo_recording_url` in a private build and
re-upload it. Keep private review materials out of Git and enter reviewer
credentials only in the portal.

See OpenAI's [package format](https://developers.openai.com/plugins/build/plugins),
[authentication](https://developers.openai.com/plugins/build/auth),
[testing](https://developers.openai.com/plugins/deploy/connect-chatgpt) and
[submission](https://developers.openai.com/plugins/deploy/submission) guides.
