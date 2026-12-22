#!/usr/bin/env python3
"""Public repository hygiene and secret scanner for A Wuxia Dream.

Usage (from the repository root):

    python3 tools/check_public_repo.py

The scanner is dependency-free (Python 3 standard library only). It exits 0
when the working tree is clean and 1 when findings are reported.

It inspects the current working tree only. It does not inspect Git history,
release assets, ignored build directories, or binary metadata.
"""

from __future__ import annotations

import fnmatch
import os
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# Generated / local directories that are not part of the public source tree.
# build/ and release/ are distributed as GitHub Release assets, not in Git.
PRUNED_DIRS = {".git", ".godot", "__pycache__", "build", "release"}
SIGNING_DIR = "release_signing"

# File names that must never be published.
FORBIDDEN_FILE_PATTERNS = (
    "*.keystore",
    "*.jks",
    "*.p12",
    "*.pfx",
    "*.pem",
    "*.key",
    "*.env",
    ".env",
    ".env.*",
)

# Binary media/files are not text-scanned.
BINARY_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".bmp", ".tga",
    ".ttf", ".otf", ".woff", ".woff2",
    ".wav", ".ogg", ".mp3", ".flac",
    ".zip", ".7z", ".gz", ".tar",
    ".exe", ".dll", ".so", ".dylib", ".apk", ".aab", ".pck", ".pdf",
    ".mp4", ".webm", ".mov", ".pyc", ".pyo", ".blend",
}

# Public repository and community files that must be present.
REQUIRED_FILES = (
    ".editorconfig",
    ".gitattributes",
    ".gitignore",
    ".github/CODEOWNERS",
    ".github/ISSUE_TEMPLATE/bug_report.yml",
    ".github/ISSUE_TEMPLATE/config.yml",
    ".github/ISSUE_TEMPLATE/feature_request.yml",
    ".github/dependabot.yml",
    ".github/pull_request_template.md",
    ".github/workflows/ci.yml",
    ".github/workflows/codeql.yml",
    ".github/workflows/scorecard.yml",
    "CODE_OF_CONDUCT.md",
    "CONTRIBUTING.md",
    "LICENSE",
    "README.md",
    "SECURITY.md",
    "SUPPORT.md",
    "docs/PUBLIC_AUDIT.md",
    "export_presets.cfg",
    "project.godot",
    "tools/README.md",
    "tools/check_public_repo.py",
)

# Credential / key formats. Matched values are never echoed in the report.
TEXT_RULES = (
    ("private key block", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{8,}|github_pat_[A-Za-z0-9_]{8,})\b")),
    ("AWS access key ID", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("AWS secret access key", re.compile(r"aws_secret_access_key\s*[=:]\s*['\"]?[A-Za-z0-9/+=]{40}")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b")),
    ("Google OAuth access token", re.compile(r"\bya29\.[0-9A-Za-z._-]{20,}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("Slack webhook URL", re.compile(r"https://hooks\.slack\.com/services/[A-Za-z0-9/_-]{20,}")),
)

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
EMAIL_ALLOWLIST_PREFIXES = ("assets/fonts/licenses/",)

# Windows user-profile paths (e.g. a drive letter followed by Users) and the
# legacy local development-root paths seen in earlier private copies.
WINDOWS_USER_PATH_RE = re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+[^\s\"'<>|,;]+", re.IGNORECASE)
LEGACY_LOCAL_ROOT_RE = re.compile(r"[A-Za-z]:[\\/]+steam(?![A-Za-z0-9_])", re.IGNORECASE)

# "keystore/..." settings (paths, users, passwords). export_presets.cfg is
# checked separately for all keystore fields; other text is checked for any
# non-empty keystore setting.
KEYSTORE_SETTING_RE = re.compile(r"keystore/[A-Za-z0-9_./-]+\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s#]+)")
KEYSTORE_LINE_RE = re.compile(
    r"^[ \t]*(keystore/[A-Za-z0-9_./-]+)[ \t]*=[ \t]*([^\r\n]*?)[ \t]*\r?$",
    re.MULTILINE,
)

SCANNER_SELF = "tools/check_public_repo.py"


def _rel(path: Path) -> str:
    try:
        return path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _line(text: str, position: int) -> int:
    return text.count("\n", 0, position) + 1


def _is_blank(value: str) -> bool:
    """Return True for an empty or whitespace-only (quoted) setting value."""
    value = value.strip()
    if not value:
        return True
    return bool(re.fullmatch(r"([\"'])\s*\1", value))


def main() -> int:
    required_missing = [
        rel for rel in REQUIRED_FILES if not (REPO_ROOT / rel).is_file()
    ]

    forbidden: list[str] = []
    content: list[str] = []
    preset_findings: list[str] = []
    allowlisted_email_hits = 0
    text_files = 0
    files_walked = 0
    keystore_fields = 0

    for dirpath, dirnames, filenames in os.walk(REPO_ROOT):
        current = Path(dirpath)

        kept: list[str] = []
        for name in sorted(dirnames):
            if name == SIGNING_DIR:
                signing_path = current / name
                count = sum(len(files) for _root, _dirs, files in os.walk(signing_path))
                forbidden.append(
                    "forbidden directory present: %s/ (%d file(s)); "
                    "keep signing material outside the repository"
                    % (_rel(signing_path), count)
                )
            elif name in PRUNED_DIRS:
                continue
            else:
                kept.append(name)
        dirnames[:] = kept

        for name in sorted(filenames):
            path = current / name
            rel = _rel(path)
            files_walked += 1

            if name == SIGNING_DIR:
                forbidden.append("forbidden signing path present: %s" % rel)
                continue

            if any(
                fnmatch.fnmatchcase(name.lower(), pattern)
                for pattern in FORBIDDEN_FILE_PATTERNS
            ):
                forbidden.append("forbidden sensitive file present: %s" % rel)
                continue

            if rel == SCANNER_SELF:
                continue
            if path.suffix.lower() in BINARY_EXTENSIONS:
                continue
            try:
                data = path.read_bytes()
            except OSError as exc:
                content.append("%s: could not read file (%s)" % (rel, exc))
                continue
            if b"\x00" in data[:4096]:
                continue
            text = data.decode("utf-8", errors="replace")
            text_files += 1

            for label, pattern in TEXT_RULES:
                for match in pattern.finditer(text):
                    content.append(
                        "%s:%d: %s (value withheld)"
                        % (rel, _line(text, match.start()), label)
                    )

            if rel.startswith(EMAIL_ALLOWLIST_PREFIXES):
                allowlisted_email_hits += len(EMAIL_RE.findall(text))
            else:
                for match in EMAIL_RE.finditer(text):
                    content.append(
                        "%s:%d: personal email address (value withheld)"
                        % (rel, _line(text, match.start()))
                    )

            for match in WINDOWS_USER_PATH_RE.finditer(text):
                content.append(
                    "%s:%d: Windows user-profile path (value withheld)"
                    % (rel, _line(text, match.start()))
                )
            for match in LEGACY_LOCAL_ROOT_RE.finditer(text):
                content.append(
                    "%s:%d: legacy local path (value withheld)"
                    % (rel, _line(text, match.start()))
                )

            if rel != "export_presets.cfg":
                for match in KEYSTORE_SETTING_RE.finditer(text):
                    if not _is_blank(match.group(1)):
                        content.append(
                            "%s:%d: non-empty keystore setting (value withheld)"
                            % (rel, _line(text, match.start()))
                        )

    # export_presets.cfg: every keystore path/user/password field must be blank.
    preset_path = REPO_ROOT / "export_presets.cfg"
    if preset_path.is_file():
        try:
            preset_text = preset_path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            preset_findings.append("export_presets.cfg: could not read file (%s)" % exc)
            preset_text = ""
        for match in KEYSTORE_LINE_RE.finditer(preset_text):
            keystore_fields += 1
            key = match.group(1)
            value = match.group(2)
            if not _is_blank(value):
                preset_findings.append(
                    "export_presets.cfg:%d: non-empty keystore setting %s (value withheld)"
                    % (_line(preset_text, match.start()), key)
                )

    print("Public repository hygiene scan - A Wuxia Dream")
    print("Scope: current working tree only (no Git history, release assets, or binary metadata).")
    print()

    if required_missing:
        print("[FAIL] Required files: %d missing" % len(required_missing))
        for rel in required_missing:
            print("  - missing required file: %s" % rel)
    else:
        print("[PASS] Required files: %d/%d present" % (len(REQUIRED_FILES), len(REQUIRED_FILES)))

    if forbidden:
        print("[FAIL] Forbidden sensitive files and signing directory: %d finding(s)" % len(forbidden))
        for item in forbidden:
            print("  - " + item)
    else:
        print("[PASS] Forbidden sensitive files and signing directory: none found")

    if preset_findings:
        print("[FAIL] export_presets.cfg keystore settings: %d finding(s)" % len(preset_findings))
        for item in preset_findings:
            print("  - " + item)
    else:
        print("[PASS] export_presets.cfg keystore settings: all %d present and blank" % keystore_fields)

    if content:
        print("[FAIL] Text content scan: %d text files checked, %d finding(s)" % (text_files, len(content)))
        for item in content:
            print("  - " + item)
    else:
        print("[PASS] Text content scan: %d text files checked, no findings" % text_files)

    if allowlisted_email_hits:
        print("  note: %d email match(es) in assets/fonts/licenses/ are allowlisted upstream font copyright notices" % allowlisted_email_hits)
    print()
    total = len(required_missing) + len(forbidden) + len(preset_findings) + len(content)
    if total:
        print("FAIL: %d finding(s) need attention (exit 1)." % total)
        return 1
    print("PASS: public repository hygiene check passed (exit 0).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
