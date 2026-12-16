# AppKittie ChatGPT plugin

The plugin combines AppKittie research tools with two skills for setup and
mobile app research. The MCP server runs on Cloudflare. The upload ZIP
contains public connection settings, listing metadata, the skills and the
AppKittie icon.

## Maintain the published plugin

The publisher manages updates in [OpenAI Platform → Plugins](https://platform.openai.com/plugins).
Customers who installed AppKittie from the directory do not upload ZIPs.

| What changed | How to ship it |
| --- | --- |
| Backend fixes or fresh data with the same tool contract | Deploy the affected service. Requests use the updated service directly. |
| Hosted MCP tools, schemas, descriptions or annotations | Deploy the Worker. After first publication, OpenAI scans daily and rolls out eligible changes after checks. To check now, use **AppKittie → MCPs → appkittie → Issues → Rescan**. Keep the approved contract working during review. |
| Listing text, icon, bundled skills or other package contents | Prepare a complete new ZIP, upload it to the existing AppKittie listing and submit that version for review. |
| Both tools and packaged skills | Deploy compatible tools first. Confirm the new definitions are available before publishing skills that depend on them. |

For a connection added manually by URL, use **Refresh** on the custom
connection in [ChatGPT Plugins](https://chatgpt.com/plugins) and start a new
chat. The [custom connection](https://developers.openai.com/plugins/deploy/connect-chatgpt#refresh-metadata)
has a separate tool list from the directory listing.

### Prepare a package update on macOS

1. Make the listing, skill or asset changes in this repository. Open
   **Prepare ChatGPT Release.command** in Finder. It uses Python 3.9 or later
   and the Mac's built-in dialog tools.
2. Select **New version**. Check the proposed patch version against the
   current version in the portal. Enter a higher version for a larger update.
   Use **Current ZIP** to rebuild the local version when correcting a draft.
3. Enter public release notes that describe what changed. Check the version
   and notes before choosing **Build ZIP**. Finder selects the validated ZIP
   in `dist/`. The SHA-256 file stays alongside it.
4. Include the changed `appkittie/plugin.json`, generated manifests and
   edited assets or skills in the release PR. Keep the ZIP, reviewer
   credentials and private recording links out of Git.
5. In **OpenAI Platform → Plugins**, open **AppKittie → Upload plugin to make
   changes**. Upload the ZIP intact. Check the selected version in **Metadata
   & Skills**, resolve findings, verify reviewer access and submit the update.
   Keep the previous version published until approval. **Publish plugin**
   replaces it with the approved version.

The launcher only prepares local files. The source version records what
was built. The portal shows what is published. See [OpenAI's package update
instructions](https://developers.openai.com/plugins/deploy/submission#update-your-published-plugin)
and [continuous tool review](https://developers.openai.com/plugins/deploy/app-review#continuous-review-and-tool-updates).

## Build and verify

From the MCP repository:

```bash
npm run plugin:build
npm test
```

For a new version on any platform, pass `--version` and `--notes` together.
Choose `patch`, `minor`, `major` or an explicit higher version such as `0.2.0`.
The version lives in the plugin manifest, independently of `package.json`.

```bash
npm run plugin:build -- --version patch --notes "Explain keyword difficulty in the selected storefront."
```

The build writes `dist/appkittie-chatgpt-<version>.zip` and a SHA-256 checksum.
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

In the frontend repository, run:

```bash
pnpm test:mcp-oauth
npm run typecheck
```

The route tests exercise sign-in redirects, consent, code exchange, API identity
resolution, permission changes, and revocation with mocked account/database/Redis
services. They do not substitute for testing the deployed connection in ChatGPT.

## Authentication and existing API keys

Users sign in through the existing AppKittie login, choose a team, and explicitly
approve access. Only team owners and admins can authorize a connection. The
consent screen explains saved-app access, API credits, and subscription limits.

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
Existing subscription, credit, and rate-limit checks still run. Deleting or
revoking the connection in **Settings → API keys** invalidates its tokens;
removing or demoting its authorizing team member also removes access.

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

Open [OpenAI Platform → Plugins](https://platform.openai.com/plugins) under
the organization and project that own the integration. Select **Upload new or
existing plugin**, choose the verified publishing identity and upload the ZIP.
The package already includes a remote MCP. Select **MCPs → appkittie → Connect**.
Check that the server uses mixed public and OAuth access with the provided
client ID. The authorization endpoint is
`https://www.appkittie.com/api/mcp/oauth/authorize`, and the token endpoint is
`https://www.appkittie.com/api/mcp/oauth/token`. Leave the client secret empty.

For domain verification select `mcp.appkittie.com` as the challenge host. Set
the production `aso-mcp-skills` Worker's `OPENAI_APPS_CHALLENGE` text variable
to the exact challenge token shown by the portal. Deploy the variable change,
then verify the Worker serves the value as plain text at
`https://mcp.appkittie.com/.well-known/openai-apps-challenge`. This is a public
verification value, not a credential. No token is included in the source package.

Before submitting for public review:

- Confirm the listing's privacy and terms URLs are accessible and accurately
  describe the integration's data handling.
- In **Metadata & Skills → Review information → Review details**, enter the
  dedicated test login, password, sign-in URL and sample team instructions.
  Verify the login works in a clean browser without magic links, codes or MFA.
  Use a team with API access, credits and sample favorites. Keep credentials,
  private instructions and customer information out of the package and GitHub.
- Run all five positive and three negative scenarios from the manifest.
  Record a walkthrough that excludes credentials, sign-in links and sensitive
  data. Enter its reviewer-accessible URL in the portal. For a ZIP-managed
  field, set `extensions.com.openai.review.demo_recording_url` in a private
  build and re-upload. The packaged scenarios describe expected behavior.
- Resolve the portal's metadata, authentication, skill, and tool findings; submit
  for review. Publish only after approval.

The local ZIP validator checks package structure and configuration. OpenAI's
portal is authoritative for submission acceptance and review eligibility.

Official references: [package format](https://developers.openai.com/plugins/build/plugins),
[authentication](https://developers.openai.com/plugins/build/auth),
[testing](https://developers.openai.com/plugins/deploy/connect-chatgpt), and
[submission](https://developers.openai.com/plugins/deploy/submission).
