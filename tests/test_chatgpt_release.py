import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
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

    def test_mac_update_picks_next_version_without_editing_sources(self):
        source_before = self.files()
        old = plugin.build()
        previous = old.read_bytes()
        with patch.object(release, "dialog", side_effect=["New version", self.notes, "Build ZIP"]):
            output = release.prepare()
        self.assertEqual(old.read_bytes(), previous)
        self.assertEqual(output.name, f"appkittie-chatgpt-{self.next}.zip")
        sha = hashlib.sha256(output.read_bytes()).hexdigest()
        self.assertEqual(output.with_suffix(".zip.sha256").read_text(), f"{sha}  {output.name}\n")
        with ZipFile(output) as archive:
            for name in plugin.ASSETS:
                self.assertEqual(archive.read(name), (self.source / name).read_bytes())
            source, config = plugin.manifests()
            packaged = json.loads(archive.read(".codex-plugin/plugin.json"))
            self.assertEqual(packaged["version"], self.next)
            self.assertEqual(packaged["extensions"]["com.openai"]["publication"]["release_notes"], self.notes)
            self.assertEqual(json.loads(archive.read(".mcp.json")), plugin.compatibility(source, config)[1])
        self.assertEqual({k: v for k, v in self.files().items() if k.parts[0] != "dist"}, source_before)

        before = self.files()
        with patch.object(release, "dialog", return_value="Current ZIP"):
            self.assertEqual(release.prepare(), output)
        self.assertEqual(self.files(), before)

    def test_cancel_at_any_dialog_writes_nothing(self):
        before = self.files()
        responses = ["New version", self.notes]
        for i in range(len(responses) + 1):
            with self.subTest(step=i), patch.object(release, "dialog", side_effect=responses[:i] + [""]):
                self.assertIsNone(release.prepare())
                self.assertEqual(self.files(), before)

    def test_invalid_release_input_leaves_sources_untouched(self):
        before = self.files()
        for version, notes in ((self.next, None), (None, "  "), (self.next, "  "),
                               (self.current, self.notes), ("patch", "YOUR_API_KEY")):
            with self.subTest(version=version, notes=notes), self.assertRaises(ValueError):
                plugin.build(version=version, notes=notes)
            self.assertEqual(self.files(), before)

    def test_changed_package_advances_once_and_unchanged_rebuilds_are_identical(self):
        original = plugin.build()
        self.assertEqual(original.name, f"appkittie-chatgpt-{self.current}.zip")
        previous = original.read_bytes()
        self.assertEqual(plugin.build(), original)
        skill = self.source / "skills/app-research/SKILL.md"
        skill.write_text(skill.read_text() + "\nReport the selected storefront.\n")
        update = plugin.build()
        self.assertEqual(update.name, f"appkittie-chatgpt-{self.next}.zip")
        self.assertEqual(original.read_bytes(), previous)
        with ZipFile(update) as archive:
            self.assertEqual(archive.read("skills/app-research/SKILL.md"), skill.read_bytes())
            manifest = json.loads(archive.read(".codex-plugin/plugin.json"))
            self.assertEqual(manifest["version"], self.next)
            self.assertIn("skills", manifest["extensions"]["com.openai"]["publication"]["release_notes"])
        before = self.files()
        self.assertEqual(plugin.build(), update)
        self.assertEqual(self.files(), before)

    def test_notes_alone_pick_a_patch_and_survive_a_plain_rebuild(self):
        output = plugin.build(notes=self.notes)
        self.assertEqual(output.name, f"appkittie-chatgpt-{self.next}.zip")
        before = self.files()
        self.assertEqual(plugin.build(notes=self.notes), output)
        self.assertEqual(plugin.build(), output)
        output.unlink()
        self.assertEqual(plugin.build(), output)
        self.assertEqual(self.files(), before)
        self.assertNotEqual(plugin.build(notes="Improve the review summary."), output)

    def test_new_source_release_notes_are_used_in_the_package(self):
        plugin.build()
        manifest, _ = plugin.manifests()
        manifest["extensions"]["com.openai"]["publication"]["release_notes"] = self.notes
        (self.source / "plugin.json").write_bytes(plugin.json_bytes(manifest))
        update = plugin.build()
        with ZipFile(update) as archive:
            data = json.loads(archive.read(".codex-plugin/plugin.json"))
            self.assertEqual(data["version"], self.next)
            self.assertEqual(data["extensions"]["com.openai"]["publication"]["release_notes"], self.notes)

    def test_old_archive_survives_a_broken_build_record(self):
        old = plugin.build()
        original = old.read_bytes()
        record = self.root / "dist" / plugin.HISTORY
        record.write_text("{")
        self.assertEqual(plugin.build(), old)
        self.assertEqual(old.read_bytes(), original)
        self.assertEqual(json.loads(record.read_text())["version"], self.current)

    def test_highest_numeric_version_wins_without_local_history(self):
        for ver in ("9.0.9", "9.0.10"):
            plugin.build(version=ver, notes=self.notes)
        (self.root / "dist" / plugin.HISTORY).unlink()
        (self.root / "dist" / "appkittie-chatgpt-99.0.0-copy.zip").touch()
        output = plugin.build(notes="More accurate comparisons.")
        self.assertEqual(output.name, "appkittie-chatgpt-9.0.11.zip")
        self.assertEqual(plugin.build(), output)
        self.assertEqual(plugin.build(version="minor", notes=self.notes).name, "appkittie-chatgpt-9.1.0.zip")

    def test_existing_different_release_cannot_be_overwritten(self):
        saved = self.root / "dist" / f"appkittie-chatgpt-{self.next}.zip"
        saved.parent.mkdir()
        saved.write_bytes(b"already prepared")
        before = self.files()
        with self.assertRaises(ValueError):
            plugin.build(version=self.next, notes=self.notes)
        with self.assertRaises(FileExistsError):
            plugin.build(output=saved)
        self.assertEqual(self.files(), before)

    @unittest.skipUnless(shutil.which("git"), "Requires Git")
    def test_git_add_ignores_builds_and_copied_archives(self):
        def git(*args):
            env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            return subprocess.check_output(["git", *args], cwd=self.root, env=env)

        shutil.copyfile(Path(__file__).resolve().parents[1] / ".gitignore", self.root / ".gitignore")
        git("init", "--quiet")
        git("add", "-A")
        before = git("write-tree")
        plugin.build()
        output = plugin.build(notes=self.notes)
        for artifact in (output, output.with_suffix(".zip.sha256")):
            shutil.copyfile(artifact, self.root / artifact.name)
            shutil.copyfile(artifact, self.root / artifact.name.replace(output.stem, "renamed"))
        git("add", "-A")
        self.assertEqual(git("write-tree"), before)
        self.assertEqual(git("ls-files", "dist", "*.zip", "*.zip.sha256"), b"")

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

    def test_late_write_failure_rolls_back_build_record_and_archive(self):
        plugin.build()
        before = self.files()
        replace = Path.replace

        def fail_on_history(path, destination):
            if destination == self.root / "dist" / plugin.HISTORY:
                raise OSError("simulated write failure")
            return replace(path, destination)

        with patch.object(Path, "replace", fail_on_history), self.assertRaisesRegex(OSError, "simulated"):
            plugin.build(version="patch", notes=self.notes)
        self.assertEqual(self.files(), before)
