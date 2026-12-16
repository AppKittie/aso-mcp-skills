import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from scripts import build_chatgpt_plugin as plugin
from scripts import prepare_chatgpt_release as release


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "appkittie"
        shutil.copytree(plugin.PLUGIN, self.source)
        settings = patch.multiple(plugin, REPO=self.root, PLUGIN=self.source)
        settings.start()
        self.addCleanup(settings.stop)
        self.current = plugin.manifests()[0]["version"]
        self.next = plugin.new_version(self.current, "patch")
        self.notes = "Compare competitors’ keyword trends across storefronts."

    def files(self):
        return {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def test_numeric_version_order_and_shortcuts(self):
        for request, expected in (
            ("patch", "1.9.10"), ("minor", "1.10.0"), ("major", "2.0.0"), ("1.11.3", "1.11.3"),
        ):
            self.assertEqual(plugin.new_version("1.9.9", request), expected)
        for invalid in ("1.9.9", "1.9.8", "1.02.0", "latest", "v2.0.0", "2.1", "1.10.1/other"):
            with self.subTest(version=invalid), self.assertRaises(ValueError):
                plugin.new_version("1.9.9", invalid)

    def test_mac_update_matches_source_and_keeps_previous_zip(self):
        old = plugin.build()
        previous = old.read_bytes()
        with patch.object(release, "dialog", side_effect=["New version", self.next, self.notes, "Build ZIP"]):
            output = release.prepare()
        self.assertEqual(old.read_bytes(), previous)
        self.assertEqual(output.name, f"appkittie-chatgpt-{self.next}.zip")
        sha = hashlib.sha256(output.read_bytes()).hexdigest()
        self.assertEqual(output.with_suffix(".zip.sha256").read_text(), f"{sha}  {output.name}\n")
        with ZipFile(output) as archive:
            for name in plugin.FILES:
                self.assertEqual(archive.read(name), (self.source / name).read_bytes())
            source, config = plugin.manifests()
            packaged = json.loads(archive.read(".codex-plugin/plugin.json"))
            for data in (source, packaged):
                self.assertEqual(data["version"], self.next)
                self.assertEqual(data["extensions"]["com.openai"]["publication"]["release_notes"], self.notes)
            self.assertEqual(json.loads(archive.read(".mcp.json")), plugin.compatibility(source, config)[1])

        before = self.files()
        with patch.object(release, "dialog", return_value="Current ZIP"):
            self.assertEqual(release.prepare(), output)
        self.assertEqual(self.files(), before)

    def test_cancel_at_any_dialog_writes_nothing(self):
        before = self.files()
        responses = ["New version", self.next, self.notes]
        for i in range(len(responses) + 1):
            with self.subTest(step=i), patch.object(release, "dialog", side_effect=responses[:i] + [""]):
                self.assertIsNone(release.prepare())
                self.assertEqual(self.files(), before)

    def test_invalid_or_unpaired_release_input_leaves_sources_untouched(self):
        before = self.files()
        for version, notes in ((self.next, None), (None, self.notes), (self.next, "  "),
                               (self.current, self.notes), ("patch", "YOUR_API_KEY")):
            with self.subTest(version=version, notes=notes), self.assertRaises(ValueError):
                plugin.build(version=version, notes=notes)
            self.assertEqual(self.files(), before)

    def test_existing_different_release_cannot_be_overwritten(self):
        saved = self.root / "dist" / f"appkittie-chatgpt-{self.next}.zip"
        saved.parent.mkdir()
        saved.write_bytes(b"already prepared")
        before = self.files()
        with self.assertRaises(FileExistsError):
            plugin.build(version="patch", notes=self.notes)
        self.assertEqual(self.files(), before)

    def test_replacing_a_changed_draft_requires_confirmation_in_the_launcher(self):
        output = plugin.build()
        original = output.read_bytes()
        skill = self.source / "skills/app-research/SKILL.md"
        skill.write_text(skill.read_text() + "\nNew research instructions.\n")
        with patch.object(release, "dialog", side_effect=["Current ZIP", ""]):
            self.assertIsNone(release.prepare())
        self.assertEqual(output.read_bytes(), original)
        with patch.object(release, "dialog", side_effect=["Current ZIP", "Replace draft"]):
            self.assertEqual(release.prepare(), output)
        self.assertNotEqual(output.read_bytes(), original)
        self.assertEqual(plugin.manifests()[0]["version"], self.current)

    def test_new_skills_cannot_be_silently_left_out(self):
        extra = self.source / "skills/another-skill"
        extra.mkdir()
        (extra / "SKILL.md").write_text("New skill")
        before = self.files()
        with self.assertRaisesRegex(ValueError, "skills/another-skill"):
            plugin.build(version="patch", notes=self.notes)
        self.assertEqual(self.files(), before)

    def test_late_write_failure_rolls_back_generated_files_and_archive(self):
        plugin.build()
        before = self.files()
        replace = Path.replace

        def fail_on_source(path, destination):
            if destination == self.source / "plugin.json":
                raise OSError("simulated write failure")
            return replace(path, destination)

        with patch.object(Path, "replace", fail_on_source), self.assertRaisesRegex(OSError, "simulated"):
            plugin.build(version="patch", notes=self.notes)
        self.assertEqual(self.files(), before)
