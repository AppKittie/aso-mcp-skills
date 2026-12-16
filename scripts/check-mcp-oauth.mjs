// Public deployment check. No account, cookies, credentials or paid tool calls.
// Do not follow the login redirect or print the registration or resume handle.
import { createHash, randomBytes } from "node:crypto";

const origin = "https://mcp.appkittie.com";
const chatgpt = process.argv.includes("--chatgpt");
const clientName = chatgpt ? "ChatGPT" : "Claude";
const path = chatgpt ? "/chatgpt/mcp" : "/mcp";
const resource = origin + path;
const metadata = origin + "/.well-known/oauth-protected-resource" + path;
const issuer = "https://www.appkittie.com";
const callback = chatgpt
  ? "https://chatgpt.com/connector_platform_oauth_redirect"
  : "https://claude.ai/api/mcp/auth_callback";
const clientMetadata = chatgpt
  ? "https://chatgpt.com/oauth/client.json"
  : "https://claude.ai/oauth/mcp-oauth-client-metadata";
const preset = chatgpt ? "appkittie-chatgpt" : "appkittie-claude";

function check(valid, message) {
  if (!valid) throw new Error(message);
}

async function request(url, status, body, headers = {}) {
  const response = await fetch(url, {
    method: body ? "POST" : "GET",
    headers: {
      Accept: "application/json, text/event-stream",
      ...(body && { "Content-Type": "application/json" }),
      ...headers,
    },
    body: body && JSON.stringify(body),
    redirect: "manual",
    signal: AbortSignal.timeout(10_000),
  });
  const path = new URL(url).pathname;
  if (response.status === 503 && url === resource && headers.Authorization) {
    throw new Error(
      path + " returned HTTP 503 during the Worker token exchange. " +
        "Check Cloudflare Observability for mcp_oauth_exchange_failed and verify the shared secret on both services.",
    );
  }
  check(
    response.status === status,
    path + " returned HTTP " + response.status + ", expected " + status,
  );
  return response;
}

const initialize = {
  jsonrpc: "2.0",
  id: 1,
  method: "initialize",
  params: {
    protocolVersion: "2025-03-26",
    capabilities: {},
    clientInfo: { name: "AppKittie deployment check", version: "1" },
  },
};
async function initialChallenge() {
  if (!chatgpt) {
    const response = await request(resource, 401, initialize);
    return response.headers.get("www-authenticate");
  }
  await request(resource, 200, initialize);
  const tool = (id, name) =>
    request(resource, 200, {
      jsonrpc: "2.0",
      id,
      method: "tools/call",
      params: { name, arguments: {} },
    });
  const countries = await (await tool(2, "get_supported_countries")).json();
  check(countries.result && !countries.result.isError, "Public tool failed");
  const favorites = await (await tool(3, "list_favorite_apps")).json();
  check(favorites.result?.isError, "Expected account linking for private data");
  return favorites.result._meta?.["mcp/www_authenticate"]?.[0];
}
const challenge = await initialChallenge();
check(
  challenge?.includes('resource_metadata="' + metadata + '"'),
  "Wrong resource metadata in challenge",
);
check(challenge.includes('scope="appkittie:read"'), "Missing read scope");
const protectedResource = await (await request(metadata, 200)).json();
check(protectedResource.resource === resource, "Wrong MCP resource");
check(
  protectedResource.authorization_servers?.[0] === issuer,
  "Wrong AppKittie issuer",
);

const discovery = await (
  await request(issuer + "/.well-known/oauth-authorization-server", 200)
).json();
check(discovery.issuer === issuer, "Wrong issuer in discovery");
for (const [field, path] of Object.entries({
  authorization_endpoint: "authorize",
  registration_endpoint: "register",
  token_endpoint: "token",
  revocation_endpoint: "revoke",
})) {
  check(
    discovery[field] === issuer + "/api/mcp/oauth/" + path,
    "Unexpected " + field,
  );
}
check(
  discovery.client_id_metadata_document_supported === true,
  "Missing CIMD support",
);
check(
  discovery.token_endpoint_auth_methods_supported?.includes("none"),
  "Missing public client support",
);
check(
  discovery.code_challenge_methods_supported?.includes("S256"),
  "Missing S256 support",
);
check(
  discovery.scopes_supported?.includes("offline_access"),
  "Missing offline access",
);
console.log("MCP challenge and OAuth discovery passed.");

// Exercise the private exchange without a real token. Missing or mismatched
// Worker credentials produce 503, while a healthy issuer rejects this with 401.
const probe = await request(resource, 401, initialize, {
  Authorization:
    "Bearer ak_oauth_access_" + randomBytes(32).toString("base64url"),
});
check(
  probe.headers.get("www-authenticate")?.includes('error="invalid_token"'),
  "Expected rejection of an unknown token. Check the Worker and issuer configuration.",
);
console.log("Worker reached the issuer and rejected a synthetic token.");

const registration = await request(discovery.registration_endpoint, 201, {
  redirect_uris: [callback],
  token_endpoint_auth_method: "none",
  grant_types: ["authorization_code", "refresh_token"],
  response_types: ["code"],
});
const client = await registration.json();
check(
  client.client_id && !client.client_secret,
  "Expected a public registration",
);
check(
  client.redirect_uris?.length === 1 && client.redirect_uris[0] === callback,
  "Unexpected callback",
);
for (const id of [clientMetadata, client.client_id, preset]) {
  const authorize = new URL(discovery.authorization_endpoint);
  const verifier = randomBytes(32).toString("base64url");
  authorize.search = new URLSearchParams({
    client_id: id,
    redirect_uri: callback,
    resource,
    response_type: "code",
    scope: chatgpt ? "appkittie:read" : "appkittie:read offline_access",
    code_challenge_method: "S256",
    code_challenge: createHash("sha256").update(verifier).digest("base64url"),
    state: randomBytes(32).toString("base64url"),
  });
  const login = await request(authorize, 303);
  const location = new URL(login.headers.get("location") ?? "/", issuer);
  check(
    location.origin === issuer && location.pathname === "/sign-in",
    "Expected AppKittie sign-in",
  );
  check(
    /^\/api\/mcp\/oauth\/authorize\?resume=[\w-]{43}$/.test(
      location.searchParams.get("callbackUrl"),
    ),
    "Missing private sign-in return path",
  );
}
console.log(
  clientName +
    " metadata, dynamic registration and preset client reached sign-in. Finish the live account check in " +
    clientName +
    ".",
);
