# Repository hygiene scanner

`tools/check_public_repo.py` is a dependency-free Python 3 (standard library only) hygiene and secret scanner for the public *A Wuxia Dream* source repository. It complements the `CI` workflow and the repository security/community files.

## Usage

Run from the repository root:

```sh
python3 tools/check_public_repo.py
```

On Windows, use `python` if `python3` is not on your PATH. The script locates the repository from its own path, so an explicit path from another directory also works, but CI and the documented workflow run it from the root.

Exit codes:

| Code | Meaning |
| --- | --- |
| 0 | Clean: every check passed and no findings were reported. |
| 1 | Findings were reported: missing files, forbidden sensitive files, non-blank keystore settings, or text content matches. |

The report lists each check as `[PASS]` or `[FAIL]` and ends with a concise PASS/FAIL summary. Matched secret values are withheld from the report.

## What it checks

- Required public files exist: community and security docs, issue/PR templates, CI/codeql/scorecard workflows, Dependabot config, `project.godot`, `export_presets.cfg`, the audit doc, this README, and the scanner itself.
- Forbidden sensitive files do not exist: `*.keystore`, `*.jks`, `*.p12`, `*.pfx`, `*.pem`, `*.key`, `*.env`, `.env`, `.env.*`, and any `release_signing/` directory.
- `export_presets.cfg` keystore path, user, and password fields are blank (all six debug/release fields are checked); text elsewhere must not contain a non-empty `keystore/...` setting.
- Text content does not contain: private key blocks; GitHub tokens (`ghp_*`, `github_pat_*`, and related GitHub prefixes); AWS, Google, and Slack token formats; personal email addresses; Windows user-profile paths; legacy local paths; or non-empty keystore settings.

The scanner walks the repository but skips `.git/`, `.godot/`, `__pycache__/`, `build/`, and `release/`, and it does not content-scan binary formats (PNG, fonts, audio, archives, and so on). It excludes `tools/check_public_repo.py` itself from content scanning because the file contains the detection patterns; the file is still required to exist. `release_signing/` is detected even though it is skipped for content scanning.

## Allowlist

- Email addresses inside the upstream font licence texts under `assets/fonts/licenses/` are allowlisted for the email rule only. They are legitimate copyright-holder contact notices that must be preserved.
- Prose mentions of `keystore` or `release_signing/` in documentation do not fail the scan. Only actual forbidden files, a `release_signing/` directory, or non-empty keystore settings do.

## What it does not cover

- Git history, GitHub release assets, workflow logs, or embedded metadata in binary media.
- Entropy-based detection, encoded secrets, or token formats not listed above.
- Correctness of build/release signing. Always review `git diff` and staged files before committing, and never commit real credentials even when the scanner reports PASS.

The `CI` workflow runs this scan before the Godot import and the headless test suites.
