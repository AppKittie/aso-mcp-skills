---
name: get-started
description: Use when the user asks to set up AppKittie, connect their team, verify access, or reconnect after expiry. For app and market research, use app-research.
---

# Get started with AppKittie

Help the user verify their connection without using research credits.

1. If the user wants a public check, call `get_supported_countries` and name
   a few supported storefronts from the result. Explain that this checks
   server availability only.
2. To verify account access, offer to list up to five apps saved by the
   connected team's owner. Explain that this displays private saved apps
   and folder names in the conversation. Wait for the user to agree unless
   they already requested their saved apps.
3. Call `list_favorite_apps` with `limit: 5`. If prompted to connect, use
   the host's account linking flow. An owner or admin signs in on AppKittie,
   selects an eligible team and approves access. Never ask for a password,
   API key, authorization link or token in the chat.
4. Report whether the request succeeded. An empty list confirms access.
   If access was denied or canceled, stop. For a different team, explain
   how to revoke the connection under AppKittie Settings → API keys and
   connect again.

## Next steps

Offer a research example, such as comparing three apps or checking keyword
difficulty. Explain that research uses the team's API credits. Wait for the
user to choose a task before using a paid tool.

## Related skills

Use `app-research` for the user's chosen research task.
