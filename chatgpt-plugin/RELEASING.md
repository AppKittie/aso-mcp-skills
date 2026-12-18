# Release AppKittie for ChatGPT and Codex

[Open the publisher portal](https://platform.openai.com/plugins) · [Upload a ZIP](#upload-the-package) · [Review checklist](#review-and-publish) · [Update tools](#update-hosted-tools) · [Troubleshooting](#troubleshooting)

**Start with what changed.** The directory package contains the listing, icon,
skills and connection settings. AppKittie serves the research tools live.
Only the publisher uploads packages.

| What changed? | What to do |
| --- | --- |
| First submission | [Build the current ZIP](#build-the-zip) and create the AppKittie draft. |
| Listing, icon, starter prompts or bundled skills | [Build a new version](#build-the-zip) and upload it to the existing AppKittie listing. |
| Hosted tool, description, schema or permissions | [Deploy and check the scan](#update-hosted-tools). No ZIP needed. |
| Backend fix or fresh data with the same tool inputs and outputs | Deploy the affected service and test the result. You're done. |
| Skills that depend on new tools | Get the [tools live](#update-hosted-tools) first, then release the package. |

## Build the ZIP

Run this from the root of `aso-mcp-skills`. The builder picks the version.

```sh
npm run zip
```

Upload the ZIP at the printed path. Git ignores the ZIP, checksum and local
build record in `dist/`. The builder leaves tracked files unchanged.

- **First build** uses the version in [plugin.json](appkittie/plugin.json).
- **Same contents** keep the same ZIP and version.
- **Changed package** gets the next patch automatically, for example `0.1.1` → `0.1.2`.
  The previous ZIP stays available. You can [supply public release notes](README.md#build-and-verify) without picking a number.
- **New machine or empty dist folder** — Check the version in the portal.
  If a newer release exists, copy its ZIP into `dist/` before building. The builder works offline.

### Build in Finder

1. In [OpenAI Platform](https://platform.openai.com/plugins), choose the AppKittie
   organization and project. Check the published version and any open draft.
2. Make your changes in the [listing](appkittie/plugin.json), [skills](appkittie/skills)
   or [icon](appkittie/assets/icon.png). For a new skill, [include its files in the build](README.md#build-and-verify).
3. In Finder, open **mcp → chatgpt-plugin** and double-click
   **Prepare ChatGPT Release.command**. The launcher uses Python 3.9 or later.
4. Choose **Current ZIP** for the first upload or to correct an unpublished
   draft. Choose **New version** for a published update. The launcher picks
   the next patch. Write public release notes and select **Build ZIP**.
5. Finder selects the complete ZIP in `dist/`. Choose **Open Plugins** to
   continue. Include only the source edits in your release PR.

> **Example update** · If `0.1.1` is live, accept `0.1.2` for a small fix.
> A useful release note is “App research now labels the storefront and date
> range for each download estimate.” Upload **appkittie-chatgpt-0.1.2.zip** intact.
> Keep the adjacent `.sha256` file for verification.

## Upload the package

Open [Plugins](https://platform.openai.com/plugins) and choose the matching action.
You need a verified developer identity and organization owner or **Apps Management Write** access.

| Situation | Portal action |
| --- | --- |
| First upload | **Upload new or existing plugin** → select the verified AppKittie identity → **Upload plugin**. |
| Published update | **AppKittie → Upload plugin to make changes**. Keep the current version live during review. |
| Draft has findings | **Metadata & Skills → Copy issues**. Fix the source, rebuild the draft and select **Upload plugin to fix issues**. |

Check the version in **Metadata & Skills** and wait for the skill checks.
Only one review can run at a time. If a review is active, wait for the decision
or cancel it before replacing that submission.

### Connect the server

For the first connection, select **MCPs → appkittie → Connect**. For an update,
check the existing connection and use **Reconnect** only if it needs attention.

| Field | AppKittie value |
| --- | --- |
| MCP server URL | `https://mcp.appkittie.com/chatgpt/mcp` |
| Authentication | Mixed public and OAuth access |
| Client | Provided · `appkittie-chatgpt` · token endpoint auth `none` |
| Client secret | Leave empty. Never paste the Worker secret or an API key here. |
| Scope | `appkittie:read` |
| Authorization URL | `https://www.appkittie.com/api/mcp/oauth/authorize` |
| Token URL | `https://www.appkittie.com/api/mcp/oauth/token` |

- **Domain verification** — Choose `mcp.appkittie.com`. Set the production
  Cloudflare Worker `aso-mcp-skills` variable `OPENAI_APPS_CHALLENGE` to the portal's
  challenge. Deploy it and confirm the [verification URL](https://mcp.appkittie.com/.well-known/openai-apps-challenge)
  returns only that value. Then verify in the portal.
- **Redirect approval** — In the Dokploy frontend stack's **Environment** tab,
  keep `https://chatgpt.com/connector_platform_oauth_redirect` in
  `MCP_OAUTH_REDIRECT_URIS`. Append any additional exact HTTPS callback the
  portal shows, separated by a comma. Redeploy the stack if you changed it.

[See OpenAI's connection screenshots](https://developers.openai.com/plugins/deploy/submission#connect-and-scan-your-mcp-server) · [AppKittie deployment details](README.md#deploy-and-connect)

## Review and publish

- [ ] Check the selected version, privacy policy, terms, support links, skills and scanned tools. Resolve required findings.
- [ ] Test [AppKittie sign-in](https://www.appkittie.com/sign-in) in a clean browser. Use a dedicated member account with saved apps on a sample team with API access and credits. The reviewer must be able to sign in without MFA, email links or codes.
- [ ] Run all [five positive and three negative cases](appkittie/plugin.json) with the plugin enabled. Record a walkthrough that excludes credentials and private data.
- [ ] Open **Metadata & Skills → Review information → Review details**. Check the imported cases and notes, enter the reviewer login, sign-in URL and team instructions privately, provide the accessible video link and select **Save details**.
- [ ] Select **Submit for review**, complete the attestations and follow **Review status**.
- [ ] Once approved, open the correct version and select **Publish plugin**. This replaces the previous package.
- [ ] Confirm the published version. Start a fresh chat with AppKittie enabled and repeat the checks below. Record the version and release commit in the PR.

| Quick check | Expected result |
| --- | --- |
| “Does AppKittie support US, GB and DE for App Store keyword research?” | Works before sign-in and uses no credits. |
| “Show up to five of my saved AppKittie apps.” | Requests approval when disconnected. Shows the signed-in member's favorites after sign-in, using no credits. |
| “Publish a new title for my app in App Store Connect.” | Makes no tool call and explains the read-only limit. |

[See OpenAI's review screenshots](https://developers.openai.com/plugins/deploy/submission#complete-review-information) · [How updates replace published versions](https://developers.openai.com/plugins/deploy/app-review#changing-published-metadata-versions-and-removing-the-plugin)

## Update hosted tools

1. Deploy the Worker with `npm run deploy` and run `npm run check:oauth` for
   Claude and ChatGPT. Keep previously approved inputs working while OpenAI
   checks the new definitions.
2. After first publication, OpenAI scans daily. To check now, open
   **AppKittie → MCPs → appkittie → Issues → Rescan** in [Plugins](https://platform.openai.com/plugins).
3. Inspect each changed tool. Eligible changes go live after checks. If a
   change is held, compare **Held update** with **Live definition**, fix
   the Worker and rescan. Test the live tool in a fresh chat.

For a custom connection added directly by URL, select **Refresh** in
[ChatGPT Plugins](https://chatgpt.com/plugins) and start a new conversation.
This only refreshes that custom connection.

[OpenAI's scan walkthrough](https://developers.openai.com/plugins/deploy/submission#scan-your-latest-changes) · [Custom connection refresh](https://developers.openai.com/plugins/deploy/connect-chatgpt#refresh-metadata)

## Troubleshooting

| Symptom | Next step |
| --- | --- |
| Two different ZIPs have the same version | Choose **Replace draft** only for an unpublished draft. For an update, choose a higher unused version. |
| A portal field is read-only | Edit the source package and upload the rebuilt ZIP. Follow the [private recording instructions](README.md#upload-and-review) if needed. Keep reviewer credentials out of Git and the ZIP. |
| Callback rejected | Compare the portal redirect with the exact HTTPS URL in Dokploy, including any trailing slash. Redeploy after editing. |
| Login succeeds but the connection fails | In Cloudflare, search for `mcp_oauth_exchange_failed`. For `missing_worker_secret`, check the production Worker secret binding. For `worker_auth_rejected`, verify that `MCP_OAUTH_WORKER_SECRET` matches in Cloudflare and Dokploy. Redeploy any service you changed. |
| A release causes a regression | Restore the last compatible server behavior for a backend issue. For a package issue, rebuild the last good contents with a higher version and submit the correction on the same listing. |
