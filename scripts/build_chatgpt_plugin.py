#!/usr/bin/env python3
"""Validate and package only the explicitly listed ChatGPT plugin files."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import unicodedata
from urllib.parse import urlsplit
import zipfile


REPO = Path(__file__).resolve().parents[1]
PLUGIN = REPO / "chatgpt-plugin" / "appkittie"
ASSETS = (
    "assets/icon.png",
    "skills/app-research/SKILL.md", "skills/get-started/SKILL.md",
)
FILES = (".codex-plugin/plugin.json", ".mcp.json", *ASSETS)


def manifests():
    manifest = json.loads((PLUGIN / "plugin.json").read_text())
    mcp = json.loads((PLUGIN / "mcp.json").read_text())
    return manifest, mcp


def compatibility(manifest, mcp):
    """Render the OpenAI directory's Codex format with complete review and OAuth fields."""
    metadata = manifest["extensions"]["com.openai"]
    package = {k: v for k, v in manifest.items() if k not in ("$schema", "extensions")}
    package.update({
        "skills": "./skills/", "mcpServers": "./.mcp.json",
        "interface": metadata["interface"],
        "extensions": {"com.openai": {k: v for k, v in metadata.items() if k != "interface"}},
    })
    servers = {
        name: {"url": server["url"], "extensions": server["extensions"]}
        for name, server in mcp["mcpServers"].items()
    }
    return package, {"mcpServers": servers}


def validate_listing(metadata):
    """Apply final directory limits even when uploading an initial draft."""
    listing = metadata["interface"]
    for field, limit in (
        ("displayName", 30), ("shortDescription", 30), ("longDescription", 4000),
        ("developerName", 80),
    ):
        value = listing.get(field)
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ValueError(f"Invalid listing field: {field}")
        if field != "longDescription" and value.splitlines() != [value]:
            raise ValueError(f"Expected a single line: {field}")
    if not listing.get("category", "").strip():
        raise ValueError("Missing directory category")
    for field in ("websiteURL", "supportURL", "termsOfServiceURL", "privacyPolicyURL"):
        value = listing.get(field, "")
        url = urlsplit(value)
        if (url.scheme != "https" or not url.hostname or url.username is not None
                or len(value) > 1024 or any(c.isspace() for c in value)):
            raise ValueError(f"Invalid public URL: {field}")
    prompts = listing["defaultPrompt"]
    if not isinstance(prompts, list) or len(prompts) > 3:
        raise ValueError("Expected up to three starter prompts")
    seen = set()
    for prompt in prompts:
        if not isinstance(prompt, str) or len(prompt) > 128 or "@" in prompt or prompt.splitlines() != [prompt]:
            raise ValueError("Invalid starter prompt")
        key = " ".join(unicodedata.normalize("NFKC", prompt).casefold().split())
        if not key or key in seen:
            raise ValueError("Missing or repeated starter prompt")
        seen.add(key)
    if metadata.get("onboardingSkill") != "./skills/get-started/SKILL.md":
        raise ValueError("Invalid onboarding skill path")
    if not metadata["publication"]["release_notes"].strip():
        raise ValueError("Release notes are missing")
    cases = metadata["review"]["test_cases"]
    for kind, count in (("positive", 5), ("negative", 3)):
        if len(cases[kind]) != count:
            raise ValueError(f"Expected exactly {count} {kind} review cases")
        fields = ["description", "prompt"]
        if kind == "positive":
            fields += ["tools_triggered", "expected_behavior"]
        for case in cases[kind]:
            if any(not isinstance(case.get(k), str) or not case[k].strip() for k in fields):
                raise ValueError(f"Incomplete {kind} review case")


def check_public_content(value):
    if isinstance(value, dict):
        for key, child in value.items():
            if key in {"clientSecret", "headers", "env", "apps", "hooks",
                       "test_credentials", "reviewer_instructions", "reviewer_credentials"}:
                raise ValueError(f"Private or unsupported submission field: {key}")
            check_public_content(child)
    elif isinstance(value, list):
        for child in value:
            check_public_content(child)
    elif isinstance(value, str) and any(marker in value for marker in ("[TODO:", "YOUR_API_KEY", "ak_oauth_")):
        raise ValueError("Placeholder or credential in package")


def validate(manifest, mcp):
    check_public_content(manifest)
    check_public_content(mcp)
    if manifest["name"] != PLUGIN.name or not re.fullmatch(r"\d+\.\d+\.\d+", manifest["version"]):
        raise ValueError("Invalid plugin identity/version")
    servers = mcp["mcpServers"]
    if set(servers) != {"appkittie"}:
        raise ValueError("Expected exactly the AppKittie MCP server")
    server = servers["appkittie"]
    if server["type"] != "streamable-http" or server["url"] != "https://mcp.appkittie.com/chatgpt/mcp":
        raise ValueError("Unexpected MCP endpoint")
    auth = server["extensions"]["com.openai"]["auth"]
    if auth["type"] != "mixed" or auth["client"] != {
        "mode": "provided", "clientId": "appkittie-chatgpt", "tokenEndpointAuthMethod": "none",
    } or auth["baseScopes"] != ["appkittie:read"]:
        raise ValueError("Unexpected OAuth configuration")
    for field, endpoint in (("authorizationUrl", "authorize"), ("tokenUrl", "token")):
        if auth[field] != "https://www.appkittie.com/api/mcp/oauth/" + endpoint:
            raise ValueError("Unexpected OAuth endpoint")
    metadata = manifest["extensions"]["com.openai"]
    validate_listing(metadata)
    for field in ("composerIcon", "logo"):
        if metadata["interface"][field] != "./assets/icon.png":
            raise ValueError("Unpackaged icon reference")
    for name in ("plugin.json", "mcp.json", *ASSETS):
        path = PLUGIN / name
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(PLUGIN.resolve()):
            raise ValueError(f"Unsafe or missing package file: {name}")
        if path.name == "SKILL.md":
            skill = path.read_text()
            check_public_content(skill)
            if not skill.startswith(f"---\nname: {path.parent.name}\ndescription:"):
                raise ValueError(f"Invalid skill frontmatter: {name}")
    icon = (PLUGIN / "assets/icon.png").read_bytes()
    if not icon.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR") or len(icon) < 24:
        raise ValueError("Invalid PNG icon")
    width, height = struct.unpack_from(">II", icon, 16)
    if width != height or not 48 <= width <= 4096 or len(icon) > 5 * 1024 * 1024:
        raise ValueError("Invalid directory icon dimensions or size")


def build(output=None):
    manifest, mcp = manifests()
    validate(manifest, mcp)
    package, config = compatibility(manifest, mcp)
    (PLUGIN / ".codex-plugin").mkdir(exist_ok=True)
    for name, value in ((".codex-plugin/plugin.json", package), (".mcp.json", config)):
        path = PLUGIN / name
        if path.is_symlink() or path.parent.is_symlink():
            raise ValueError(f"Unsafe manifest destination: {name}")
        path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
    output = output or REPO / "dist" / f"appkittie-chatgpt-{manifest['version']}.zip"
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(FILES):
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, (PLUGIN / name).read_bytes())
    with zipfile.ZipFile(output) as archive:
        if archive.testzip() or set(archive.namelist()) != set(FILES):
            raise ValueError("Archive integrity check failed")
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    output.with_suffix(".zip.sha256").write_text(f"{digest}  {output.name}\n")
    print(f"Built {output} ({output.stat().st_size} bytes; {len(FILES)} files)")
    print(f"SHA256 {digest}")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    build(args.output)
