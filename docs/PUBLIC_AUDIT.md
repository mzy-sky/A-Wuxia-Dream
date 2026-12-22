# Public Release Sanitation Audit

**Audit date:** 2026-12-23  
**Repository:** [mzy-sky/A-Wuxia-Dream](https://github.com/mzy-sky/A-Wuxia-Dream) (game source)  
**Framework repository:** [mzy-sky/A-Wuxia-Dream-An-Open-Source-Turn-Based-Card-Battle-Game-Development-Framework](https://github.com/mzy-sky/A-Wuxia-Dream-An-Open-Source-Turn-Based-Card-Battle-Game-Development-Framework)  
**Scope:** initial public source snapshot for the v1.1.0 game release, before the first public push.

This document records the sanitation review of the game repository before it was made public. It covers the source tree, its documentation, and the repository security/community configuration. It is not a third-party security audit or a legal review.

## Summary

The publication candidate contains the sanitized Godot 4.8 project (scripts, scenes, original assets, tests, docs, tools) plus repository hygiene, security, and community files. Release signing material, local workstation paths, personal email addresses, and build/release binaries were removed or excluded from the source tree. The exporter's signing fields are blank. A dependency-free scanner was added and run; it passes on the audited tree.

| Area | Result |
| --- | --- |
| Release signing key material and passwords | Removed from the source tree; not committed |
| `export_presets.cfg` exporter signing fields | All six keystore fields blank |
| Local workstation paths and usernames | Removed from project-authored text |
| Personal email addresses | Removed from project-authored text (upstream font licence contact data intentionally retained) |
| Build / release binaries | Not committed; distributed as GitHub Release assets only |
| Repository scanner | Added; PASS on the audited tree (exit 0) |
| CI, CodeQL, Scorecard, Dependabot | Added; YAML parsed and shape-checked locally |

## Removed or excluded before publication

### Release signing material

- The Android release keystore, private keys, signing passwords, and other release signing credentials were removed from the copied source and are not present in this repository.
- The local `release_signing/` working directory is not part of the repository. Its name is listed in `.gitignore`, and its presence in a working tree is a scanner failure.
- All six keystore fields in `export_presets.cfg` — debug and release path, user, and password — are empty strings. The preset remains in the repository because it defines the game's build targets; it contains no signing credentials.
- No signing credential or secret is provided to contributors. Maintainers keep release signing material outside the public repository and outside Git.
- Public Android signing certificate details in the docs (distinguished name and certificate SHA-256) are intentionally retained: a signing certificate is embedded in every APK and is not a secret.

### Local paths and personal data

- Absolute local workstation paths and a legacy local-account marker were removed from scripts, documentation, and QA records. Commands in the README, mobile guide, and QA report now use generic relative commands or clearly generic placeholders.
- Personal email addresses were removed from project-authored text. The only email-shaped matches that remain are legitimate upstream copyright contact details inside third-party font licence texts under `assets/fonts/licenses/`; these are allowlisted for the email rule because the licence requires attribution to be preserved.
- A temporary scratch script used while generating audio was removed from `audio_src/`.
- Public attribution for third-party fonts and upstream projects is preserved in [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md) and the licence files.

### Build and release binaries

- `build/`, `release/`, `release_signing/`, archives, and compiled binaries are not committed to the source repository. They are covered by [.gitignore](../.gitignore).
- The v1.1.0 Windows executable, Android APK, and dual-platform release archive are distributed only as [GitHub Release](https://github.com/mzy-sky/A-Wuxia-Dream/releases) assets; the source tree contains scripts, source assets, tests, and documentation, not the built artifacts.
- Windows art/audio generation tools and source materials remain in the repository because they are original source, not release output.

### Documentation sanitation

- The README, mobile guide, QA reports, and release notes were reviewed and updated to remove signing secrets, local paths, and personal data and to use generic build/export commands.
- The public documentation still describes the Android signing setup, certificate fingerprint, and the fact that releases are signed. Those are public facts about the shipped APK, not credentials.
- The README and design docs are primarily Chinese (the game's player-facing language). This audit, the security/community docs, and repository automation are in English.

## Repository controls added

- [.gitignore](../.gitignore) ignores Godot/import caches, local build and release output, signing key material, environment files, logs, test saves, Python caches, editor state, and OS junk. It does not ignore source, `.uid` files, `docs/`, or `screenshots/`.
- [.gitattributes](../.gitattributes) and [.editorconfig](../.editorconfig) normalize text to LF, keep Windows launchers as CRLF, mark binary media, and describe the project's four-space GDScript style.
- [SECURITY.md](../SECURITY.md) states supported versions and directs reports to GitHub private vulnerability reporting; it defines scope, safe harbor, and expectations.
- [CONTRIBUTING.md](../CONTRIBUTING.md), [CODE_OF_CONDUCT.md](../CODE_OF_CONDUCT.md) (Contributor Covenant 2.1), and [SUPPORT.md](../SUPPORT.md) cover contributions, conduct, and support; the Code of Conduct uses private GitHub channels and contains no personal email address.
- [.github/CODEOWNERS](../.github/CODEOWNERS), [.github/pull_request_template.md](../.github/pull_request_template.md), and the [issue templates](../.github/ISSUE_TEMPLATE) provide review routing, preflight checks, and links to the security policy and private advisory form.
- [.github/workflows/ci.yml](../.github/workflows/ci.yml) defines `CI` / job `test` on `ubuntu-24.04` with a 20-minute timeout, read-only `contents`, `persist-credentials: false`, a SHA-512-verified official Godot 4.8 Linux install, the repository scanner, `--import`, and the three headless suites (`test_battle_model.gd`, `test_expansion.gd`, `test_expansion_battle.gd`). UI smoke, clicktest, LAN PowerShell, and export checks are not in CI because they need Windows and/or a desktop session.
- [.github/workflows/codeql.yml](../.github/workflows/codeql.yml) runs CodeQL for the `actions` language with pinned action SHAs; CodeQL does not analyze GDScript.
- [.github/workflows/scorecard.yml](../.github/workflows/scorecard.yml) runs OpenSSF Scorecard with least-privilege job permissions, `id-token: write`, and top-level `cache-mode: none`.
- [.github/dependabot.yml](../.github/dependabot.yml) enables weekly GitHub Actions updates only; the Python tooling is standard-library-only, so there is no pip manifest.
- [tools/check_public_repo.py](../tools/check_public_repo.py) and [tools/README.md](../tools/README.md) add and document the hygiene scanner. It is dependency-free, runs in CI before the Godot steps, prints a PASS/FAIL report, and exits 1 on findings.

## Verification

On 2026-12-23 the scanner was run from the repository root with CPython 3.14.7 on Windows:

```sh
python tools/check_public_repo.py
```

CI and the documented Linux command use `python3 tools/check_public_repo.py`. On this Windows host the `python3` name resolved to a Microsoft Store stub that exits without running Python, so the same interpreter was invoked through the `python` launcher.

Result (exit code 0):

```text
Public repository hygiene scan - A Wuxia Dream
Scope: current working tree only (no Git history, release assets, or binary metadata).

[PASS] Required files: 23/23 present
[PASS] Forbidden sensitive files and signing directory: none found
[PASS] export_presets.cfg keystore settings: all 6 present and blank
[PASS] Text content scan: 385 text files checked, no findings
  note: 1 email match(es) in assets/fonts/licenses/ are allowlisted upstream font copyright notices

PASS: public repository hygiene check passed (exit 0).
```

The one allowlisted email match is the upstream font copyright notice described above. The scan reports no credential, personal-path, legacy-path, or non-empty keystore findings, and `export_presets.cfg` has all six keystore fields present and blank.

All YAML files under `.github/` were also parsed with PyYAML 6.0.3 on Python 3.14.7 and checked for their expected keys: the `CI` workflow name and `test` job, CodeQL's `actions` language, Scorecard's `cache-mode: none` and permissions, Dependabot's weekly `github-actions` update, and the issue-form structure.

Scanner failure paths were exercised against a throwaway copy with synthetic fixtures: a non-empty keystore password in `export_presets.cfg`, a forbidden `*.key` file, a GitHub-token-shaped string, an email address, a Windows user-profile path, and a legacy local path. Each case produced exit code 1 with a clear finding while the clean tree exited 0, and matched values were withheld from the report. The fixtures were not added to the repository.

## Remaining limitations

- **Working tree only.** The scanner inspects the current working tree and skips `.git/`. This audit does not rewrite or inspect Git history, other clones, forks, caches, CI artifacts, or backups. At audit time this was a newly initialized repository with no commits; confirm the remote history and any mirrors before publishing. If any signing secret, password, or personal data was ever exposed outside this tree, treat it as compromised and rotate or remove it.
- **Pattern-based detection.** The scanner covers the documented classes of secrets and paths but does not use entropy or semantic analysis; encoded or obfuscated data, rare token formats, and secrets inside binary files will not be found by it. It is a safety net, not proof of absence.
- **Binary media and release assets.** PNG, WAV, TTF, archives, and other binary files are skipped by the content scan. Their embedded metadata was not exhaustively reviewed, and release assets (the Windows executable, Android APK, and release archive) are outside the source tree and were not scanned by this tool. Release binaries should be verified separately (hashes, signature checks) and rebuilt from sanitized source.
- **Non-user-specific local tool paths remain in production tooling.** Some original art-generation scripts still reference optional local tool installations (for example, an Inkscape executable location) or Windows system font files; test usage comments include a generic example path. These are not personal, account-identifying, or historical workstation paths; they were left untouched to avoid modifying source/tools outside the scope of this audit. They do not match the scanner's user-path or legacy-path rules.
- **Allowlisted upstream contact data.** The email allowlist covers only the font licence directory. Review the allowlist if third-party licence files change.
- **Repository settings are outside version control.** GitHub features such as private vulnerability reporting, branch protection requiring the CI check, secret scanning and push protection, Dependabot alerts, and CodeQL/Scorecard result publishing must be enabled in repository settings and cannot be guaranteed by these files. GitHub Actions, CodeQL, and Scorecard had not run on GitHub at the time of this audit; the workflow YAML was validated locally.
- **Signing key revocation.** Removing signing material from the repository does not revoke copies that may have existed elsewhere. If there is any doubt that the Android release key or its passwords were exposed, rotate the key before the next signed release and record the new certificate fingerprint in the release documentation.
- **No independent review.** This review was performed by the project maintainers as part of release preparation. It is not a third-party security assessment or legal review.

## Re-running the audit

Run from the repository root:

```sh
python3 tools/check_public_repo.py
```

Re-run before every release, after adding assets or docs, and whenever repository automation changes. Review `git status` and the staged diff before committing; the scanner is a last line of defence, not a replacement for review.

## Post-publication verification (2026-12-23, after the first push)

- Repository created and populated from this audited source tree; first source commit **e693d74**; all initial workflows finished **success** on that commit.
- Branch protection added to `main`: required status check `test` (strict), pull request required (0 required approvals for the solo maintainer), linear history, conversation resolution, administrators enforced, force pushes and deletions blocked.
- Secret scanning and push protection are enabled; Dependabot alerts, automated security updates, private vulnerability reporting and dependency graph security features are enabled. Dependabot monitors GitHub Actions only.
- Actions policy: SHA-pinning is required for every action, default workflow token permissions are read-only and Actions may not approve pull requests. CodeQL default setup is left unconfigured; the repository's pinned CodeQL (actions language) workflow is the code-scanning owner.
- Non-provider secret scanning patterns and validity checks remain disabled for this personal public repository (the repository API returns them as disabled; the UI may expose them depending on account features).
- Release **v1.1.0** published with four assets: Windows exe, Android APK, dual-platform zip and `SHA256SUMS.txt`, all uploaded (HTTP 200 from their release download URLs as of this verification).
- The two repositories are linked both ways: game README/docs → framework repo, and framework README (via PR #1, merged commit d7cdba7) → this game repo; the framework repo home page points here. See [docs/FRAMEWORK.md](FRAMEWORK.md).

## v2.0.0 publication update (2026-12-23)

- v2.0.0 adds LAN triple-dice first turn, per-side loadouts (level, battle bonuses, pill bag) and the level-spread limit. It adds no new signing material, personal data or local paths.
- `python3 tools/check_public_repo.py` re-run on the v2.0.0 tree: PASS (no findings). The v2.0.0 release notes, README, contracts and QA report were updated and reviewed before the release.
- The signed export was built from the sanitized source using the maintainer's existing release key outside version control. The uncommitted `release_signing/` directory was removed after export; `export_presets.cfg` is again credential-free in the committed tree.
- v2.0.0 is published as a GitHub Release with the Windows exe, Android arm64 APK, dual-platform zip and `SHA256SUMS.txt` assets. Repository settings, branch protection, secret scanning and push protection remain enabled from the initial publication.
