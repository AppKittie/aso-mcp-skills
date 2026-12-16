#!/usr/bin/env python3
"""Validate and package only the explicitly listed ChatGPT plugin files."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import tempfile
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
    manifest = json.loads((PLUGIN / "plugin.json").read_text(encoding="utf-8"))
    mcp = json.loads((PLUGIN / "mcp.json").read_text(encoding="utf-8"))
    return manifest, mcp


def version_parts(version):
    if not isinstance(version, str) or len(version) > 64 or not re.fullmatch(
        r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", version
    ):
        raise ValueError("Use a three-part version such as 0.1.2")
    return tuple(map(int, version.split(".")))


def new_version(current, requested):
    major, minor, patch = version_parts(current)
    target = {
        "patch": f"{major}.{minor}.{patch + 1}",
        "minor": f"{major}.{minor + 1}.0",
        "major": f"{major + 1}.0.0",
    }.get(requested, requested)
    if version_parts(target) <= (major, minor, patch):
        raise ValueError(f"Choose a version newer than {current}")
    return target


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
    version_parts(manifest["version"])
    if manifest["name"] != PLUGIN.name:
        raise ValueError("Invalid plugin identity")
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
    skills = {path.relative_to(PLUGIN).as_posix() for path in (PLUGIN / "skills").glob("*/SKILL.md")}
    unlisted = sorted(skills.difference(ASSETS))
    if unlisted:
        raise ValueError(f"Review new skills and list them in ASSETS before packaging: {', '.join(unlisted)}")
    for name in ("plugin.json", "mcp.json", *ASSETS):
        path = PLUGIN / name
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(PLUGIN.resolve()):
            raise ValueError(f"Unsafe or missing package file: {name}")
        if path.name == "SKILL.md":
            skill = path.read_text(encoding="utf-8")
            check_public_content(skill)
            if not skill.startswith(f"---\nname: {path.parent.name}\ndescription:"):
                raise ValueError(f"Invalid skill frontmatter: {name}")
    icon = (PLUGIN / "assets/icon.png").read_bytes()
    if not icon.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR") or len(icon) < 24:
        raise ValueError("Invalid PNG icon")
    width, height = struct.unpack_from(">II", icon, 16)
    if width != height or not 48 <= width <= 4096 or len(icon) > 5 * 1024 * 1024:
        raise ValueError("Invalid directory icon dimensions or size")


def json_bytes(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def zip_bytes(files):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for name in sorted(FILES):
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, files[name])
    with zipfile.ZipFile(data) as archive:
        if archive.testzip() or set(archive.namelist()) != set(FILES):
            raise ValueError("Archive integrity check failed")
    return data.getvalue()


def save_files(files):
    """Stage complete files alongside their destinations before replacing anything."""
    staged, previous, written = {}, {}, []
    try:
        for path, content in files.items():
            if path.is_symlink() or path.parent.is_symlink():
                raise ValueError(f"Unsafe release destination: {path.name}")
            previous[path] = path.read_bytes() if path.exists() else None
            if content == previous[path]:
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
                staged[path] = Path(tmp.name)
                tmp.write(content)
        for path, tmp in staged.items():
            tmp.chmod(path.stat().st_mode & 0o777 if path.exists() else 0o644)
            tmp.replace(path)
            written.append(path)
    except (OSError, KeyboardInterrupt):
        for path in reversed(written):
            if previous[path] is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(previous[path])
        raise
    finally:
        for tmp in staged.values():
            tmp.unlink(missing_ok=True)


def build(output=None, *, version=None, notes=None, replace_draft=True):
    manifest, mcp = manifests()
    if version is not None or notes is not None:
        if not version or not notes or not notes.strip():
            raise ValueError("A new version and release notes are both required")
        manifest["version"] = new_version(manifest["version"], version)
        manifest["extensions"]["com.openai"]["publication"]["release_notes"] = notes.strip()
    validate(manifest, mcp)
    package, config = compatibility(manifest, mcp)
    generated = {
        ".codex-plugin/plugin.json": json_bytes(package),
        ".mcp.json": json_bytes(config),
    }
    data = zip_bytes({**generated, **{name: (PLUGIN / name).read_bytes() for name in ASSETS}})
    digest = hashlib.sha256(data).hexdigest()
    output = output or REPO / "dist" / f"appkittie-chatgpt-{manifest['version']}.zip"
    if output.resolve().is_relative_to(PLUGIN.resolve()):
        raise ValueError("Write the ZIP outside the plugin source folder")
    if output.is_symlink():
        raise ValueError(f"Unsafe release destination: {output.name}")
    if (version is not None or not replace_draft) and output.exists() and output.read_bytes() != data:
        raise FileExistsError(f"A different {output.name} exists. Choose a newer version.")
    updates = {PLUGIN / name: content for name, content in generated.items()}
    updates[output] = data
    updates[output.with_suffix(".zip.sha256")] = f"{digest}  {output.name}\n".encode()
    if version is not None:
        updates[PLUGIN / "plugin.json"] = json_bytes(manifest)
    save_files(updates)
    print(f"Built {output} ({output.stat().st_size} bytes; {len(FILES)} files)")
    print(f"SHA256 {digest}")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--version", help="patch, minor, major or an explicit higher version")
    parser.add_argument("--notes", help="Public release notes for the new version")
    args = parser.parse_args()
    try:
        build(args.output, version=args.version, notes=args.notes)
    except (ValueError, KeyError, OSError) as exc:
        parser.exit(1, f"Could not prepare the plugin. {exc}\n")
