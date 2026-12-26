#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Karsten <https://github.com/karstenmueller>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Work out the next release from Conventional Commits.

The version lives only in Git tags (v<major>.<minor>.<patch>). This script
reads the commits since the newest such tag and decides the bump:

    BREAKING CHANGE footer or "type!:"   -> major
    feat                                 -> minor
    fix, perf, refactor, revert          -> patch
    anything else (docs, ci, test, ...)  -> no release

Without any tag the first release is INITIAL_VERSION.

Usage:
    tools/release.py [--notes FILE] [--github-output FILE]

Prints "version=<x.y.z>" and "release=true|false". With --notes the grouped
release notes are written to FILE (Markdown). With --github-output the two
key=value lines are also appended to FILE (for $GITHUB_OUTPUT).
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass

INITIAL_VERSION = (1, 0, 0)
TAG_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
SUBJECT_RE = re.compile(
    r"^(?P<type>[a-z]+)(?:\((?P<scope>[^)]*)\))?(?P<bang>!)?: (?P<desc>.+)$"
)
PATCH_TYPES = {"fix", "perf", "refactor", "revert"}
SECTIONS = [
    ("breaking", "Breaking changes"),
    ("feat", "Features"),
    ("fix", "Fixes"),
    ("perf", "Performance"),
    ("refactor", "Refactoring"),
    ("revert", "Reverts"),
    ("docs", "Documentation"),
    ("test", "Tests"),
    ("ci", "CI"),
    ("build", "Build"),
    ("other", "Other changes"),
]
SEP = "\x1e"  # record separator between commits
FS = "\x1f"   # field separator inside a commit


@dataclass
class Commit:
    sha: str
    subject: str
    body: str

    @property
    def parsed(self):
        return SUBJECT_RE.match(self.subject)

    @property
    def breaking(self) -> bool:
        m = self.parsed
        return bool(m and m["bang"]) or bool(
            re.search(r"^BREAKING[ -]CHANGE: ", self.body, re.M)
        )

    @property
    def kind(self) -> str:
        m = self.parsed
        return m["type"] if m else "other"


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], check=True, capture_output=True, text=True
    ).stdout


def latest_tag() -> tuple[str | None, tuple[int, int, int] | None]:
    tags = [t for t in git("tag", "--merged", "HEAD").split() if TAG_RE.match(t)]
    if not tags:
        return None, None
    best = max(tags, key=lambda t: tuple(int(x) for x in TAG_RE.match(t).groups()))
    return best, tuple(int(x) for x in TAG_RE.match(best).groups())


def commits_since(tag: str | None) -> list[Commit]:
    rng = f"{tag}..HEAD" if tag else "HEAD"
    raw = git("log", "--no-merges", f"--format=%H{FS}%s{FS}%b{SEP}", rng)
    out = []
    for rec in raw.split(SEP):
        rec = rec.strip("\n")
        if not rec:
            continue
        sha, subject, body = (rec.split(FS) + ["", ""])[:3]
        out.append(Commit(sha, subject.strip(), body.strip()))
    return out


def bump(last: tuple[int, int, int] | None, commits: list[Commit]):
    """Return the next version, or None when nothing warrants a release."""
    if last is None:
        return INITIAL_VERSION if commits else None
    major, minor, patch = last
    if any(c.breaking for c in commits):
        return (major + 1, 0, 0)
    if any(c.kind == "feat" for c in commits):
        return (major, minor + 1, 0)
    if any(c.kind in PATCH_TYPES for c in commits):
        return (major, minor, patch + 1)
    return None


def notes(version: str, last_tag: str | None, commits: list[Commit]) -> str:
    groups: dict[str, list[str]] = {key: [] for key, _ in SECTIONS}
    for c in commits:
        m = c.parsed
        if m:
            scope = f"**{m['scope']}:** " if m["scope"] else ""
            line = f"- {scope}{m['desc']} ({c.sha[:7]})"
        else:
            line = f"- {c.subject} ({c.sha[:7]})"
        if c.breaking:
            groups["breaking"].append(line)
        key = c.kind if c.kind in groups else "other"
        groups[key].append(line)
    parts = [f"## v{version}", ""]
    for key, title in SECTIONS:
        if groups[key]:
            parts += [f"### {title}", "", *groups[key], ""]
    parts.append("Flash: hold BOOTSEL, plug in USB, copy `foghorn.uf2` to the RPI-RP2 drive.")
    if last_tag:
        parts += ["", f"Changes since {last_tag}: `git log {last_tag}..v{version}`"]
    return "\n".join(parts) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--notes", help="write release notes (Markdown) to this file")
    ap.add_argument("--github-output", help="append key=value lines to this file")
    args = ap.parse_args()

    tag, last = latest_tag()
    commits = commits_since(tag)
    nxt = bump(last, commits)
    release = nxt is not None
    version = ".".join(map(str, nxt if release else (last or (0, 0, 0))))

    lines = [f"version={version}", f"release={'true' if release else 'false'}"]
    print("\n".join(lines))
    if args.github_output:
        with open(args.github_output, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    if args.notes and release:
        with open(args.notes, "w", encoding="utf-8") as fh:
            fh.write(notes(version, tag, commits))
    return 0


if __name__ == "__main__":
    sys.exit(main())
