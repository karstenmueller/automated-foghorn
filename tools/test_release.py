#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Karsten <https://github.com/karstenmueller>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for tools/release.py against throw-away Git repositories."""

import os
import subprocess
import sys
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "release.py")


class Repo:
    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = self.tmp.name
        self.n = 0
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.com")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.path, check=True,
                              capture_output=True, text=True).stdout

    def commit(self, message):
        self.n += 1
        with open(os.path.join(self.path, f"f{self.n}"), "w") as fh:
            fh.write(str(self.n))
        self.git("add", ".")
        self.git("commit", "-q", "-m", message)

    def tag(self, name):
        self.git("tag", name)

    def run(self):
        notes = os.path.join(self.path, "notes.md")
        out = subprocess.run([sys.executable, SCRIPT, "--notes", notes],
                             cwd=self.path, check=True, capture_output=True,
                             text=True).stdout
        kv = dict(line.split("=", 1) for line in out.split())
        text = open(notes).read() if os.path.exists(notes) else None
        return kv["version"], kv["release"] == "true", text


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        self.r = Repo()

    def tearDown(self):
        self.r.tmp.cleanup()

    def test_first_release_is_initial_version(self):
        self.r.commit("docs: readme")
        self.assertEqual(self.r.run()[:2], ("1.0.0", True))

    def test_only_docs_and_ci_means_no_release(self):
        self.r.commit("feat: start")
        self.r.tag("v1.0.0")
        self.r.commit("docs: typo")
        self.r.commit("ci: cache")
        self.r.commit("test: more cases")
        self.assertEqual(self.r.run(), ("1.0.0", False, None))

    def test_fix_bumps_patch(self):
        self.r.commit("feat: start")
        self.r.tag("v1.0.0")
        self.r.commit("fix(firmware): LED frame")
        self.assertEqual(self.r.run()[:2], ("1.0.1", True))

    def test_refactor_and_perf_bump_patch(self):
        self.r.commit("feat: start")
        self.r.tag("v1.2.3")
        self.r.commit("perf: faster tick")
        self.assertEqual(self.r.run()[:2], ("1.2.4", True))

    def test_feat_bumps_minor_and_resets_patch(self):
        self.r.commit("feat: start")
        self.r.tag("v1.2.3")
        self.r.commit("fix: a")
        self.r.commit("feat(sequencer): new mode")
        self.assertEqual(self.r.run()[:2], ("1.3.0", True))

    def test_bang_bumps_major(self):
        self.r.commit("feat: start")
        self.r.tag("v1.2.3")
        self.r.commit("feat!: new switch wiring")
        self.assertEqual(self.r.run()[:2], ("2.0.0", True))

    def test_breaking_footer_bumps_major(self):
        self.r.commit("feat: start")
        self.r.tag("v1.2.3")
        self.r.commit("fix: pins\n\nBREAKING CHANGE: GP14 is now sense input")
        self.assertEqual(self.r.run()[:2], ("2.0.0", True))

    def test_highest_tag_wins_not_newest(self):
        self.r.commit("feat: start")
        self.r.tag("v1.10.0")
        self.r.tag("v1.9.0")
        self.r.commit("fix: x")
        self.assertEqual(self.r.run()[0], "1.10.1")

    def test_non_version_tags_are_ignored(self):
        self.r.commit("feat: start")
        self.r.tag("v1.0.0")
        self.r.tag("test-build")
        self.r.commit("fix: x")
        self.assertEqual(self.r.run()[0], "1.0.1")

    def test_merge_commits_are_skipped(self):
        self.r.commit("feat: start")
        self.r.tag("v1.0.0")
        self.r.git("checkout", "-q", "-b", "development")
        self.r.commit("fix: inside branch")
        self.r.git("checkout", "-q", "main")
        self.r.git("merge", "-q", "--no-ff", "-m",
                   "Merge pull request #2 from x/development", "development")
        version, release, text = self.r.run()
        self.assertEqual((version, release), ("1.0.1", True))
        self.assertNotIn("Merge pull request", text)

    def test_notes_are_grouped(self):
        self.r.commit("feat: start")
        self.r.tag("v1.0.0")
        self.r.commit("fix(firmware): LED frame 5 s")
        self.r.commit("feat: test mode")
        self.r.commit("docs: wiring")
        self.r.commit("tidy up")
        _, _, text = self.r.run()
        self.assertTrue(text.startswith("## v1.1.0\n"))
        order = [text.index(h) for h in
                 ("### Features", "### Fixes", "### Documentation", "### Other changes")]
        self.assertEqual(order, sorted(order))
        self.assertIn("- **firmware:** LED frame 5 s (", text)
        self.assertIn("- tidy up (", text)
        self.assertIn("git log v1.0.0..v1.1.0", text)

    def test_breaking_listed_twice(self):
        self.r.commit("feat: start")
        self.r.tag("v1.0.0")
        self.r.commit("feat!: new pins")
        _, _, text = self.r.run()
        self.assertIn("### Breaking changes\n\n- new pins", text)
        self.assertIn("### Features\n\n- new pins", text)


if __name__ == "__main__":
    unittest.main()
