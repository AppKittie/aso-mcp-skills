import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from scripts import build_chatgpt_plugin as plugin


class DirectoryPackageTests(unittest.TestCase):
    def setUp(self):
        self.manifest, self.mcp = plugin.manifests()
        self.meta = self.manifest["extensions"]["com.openai"]

    def test_release_has_one_root_and_preserves_review_and_oauth(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "appkittie"
            shutil.copytree(plugin.PLUGIN, root)
            (root / "unused.txt").write_text("private fixture")
            with patch.object(plugin, "PLUGIN", root):
                first = plugin.build(Path(tmp) / "first.zip")
                second = plugin.build(Path(tmp) / "second.zip")
            self.assertEqual(first.read_bytes(), second.read_bytes())
            checksum = hashlib.sha256(first.read_bytes()).hexdigest()
            self.assertEqual(first.with_suffix(".zip.sha256").read_text(), f"{checksum}  first.zip\n")
            with ZipFile(first) as archive:
                self.assertEqual(set(archive.namelist()), {
                    ".codex-plugin/plugin.json", ".mcp.json", "assets/icon.png",
                    "skills/app-research/SKILL.md", "skills/get-started/SKILL.md",
                })
                manifest = json.loads(archive.read(".codex-plugin/plugin.json"))
                self.assertNotIn("$schema", manifest)
                self.assertEqual(manifest["interface"], self.meta["interface"])
                extension = manifest["extensions"]["com.openai"]
                for field in ("onboardingSkill", "review", "publication"):
                    self.assertEqual(extension[field], self.meta[field])
                self.assertIn(extension["onboardingSkill"].removeprefix("./"), archive.namelist())
                config = json.loads(archive.read(manifest["mcpServers"].removeprefix("./")))
                server = config["mcpServers"]["appkittie"]
                expected = self.mcp["mcpServers"]["appkittie"]
                self.assertEqual(server, {"url": expected["url"], "extensions": expected["extensions"]})

    def test_requires_exact_case_counts_and_tool_names(self):
        cases = self.meta["review"]["test_cases"]
        for kind in ("positive", "negative"):
            cases[kind].append(cases[kind][0])
            with self.assertRaisesRegex(ValueError, "exactly"):
                plugin.validate(self.manifest, self.mcp)
            cases[kind].pop()
        cases["positive"][0]["tools_triggered"] = ""
        with self.assertRaisesRegex(ValueError, "Incomplete positive"):
            plugin.validate(self.manifest, self.mcp)

    def test_rejects_directory_listing_errors(self):
        for field, value in (
            ("shortDescription", "x" * 31),
            ("displayName", "App\nKittie"),
            ("supportURL", ""),
            ("privacyPolicyURL", "http://example.org"),
            ("websiteURL", "https://person@example.org"),
            ("defaultPrompt", ["Find apps", "Find   apps"]),
        ):
            with self.subTest(field=field), patch.dict(self.meta["interface"], {field: value}):
                with self.assertRaises(ValueError):
                    plugin.validate(self.manifest, self.mcp)

    def test_private_review_details_and_client_secret_stay_out_of_zip(self):
        auth = self.mcp["mcpServers"]["appkittie"]["extensions"]["com.openai"]["auth"]
        for target, key in (
            (self.meta["review"], "test_credentials"),
            (self.meta["review"], "reviewer_instructions"),
            (auth["client"], "clientSecret"),
        ):
            with self.subTest(key=key), patch.dict(target, {key: "private fixture"}):
                with self.assertRaisesRegex(ValueError, "Private"):
                    plugin.validate(self.manifest, self.mcp)
