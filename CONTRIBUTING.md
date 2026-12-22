# Contributing to A Wuxia Dream

Thanks for your interest in *A Wuxia Dream* (《一个武侠梦》), an original 2D pixel-art wuxia deckbuilding game built with Godot 4.8. Contributions to the game, its content, docs, tests, and tooling are welcome.

By participating, you agree to follow the [Code of Conduct](CODE_OF_CONDUCT.md). For security issues, follow [SECURITY.md](SECURITY.md) instead of opening a public issue.

## This repository and the framework

This repository is the complete game: Godot 4 source, original art and audio, content data, tests, docs, and release notes. The reusable battle engine lives in the separate [A Wuxia Dream — Turn-Based Card Battle Framework](https://github.com/mzy-sky/A-Wuxia-Dream-An-Open-Source-Turn-Based-Card-Battle-Game-Development-Framework) repository.

- Game work belongs here: cards, heroes, enemies, balance, events, art, audio, UI, save data, LAN play, Windows/Android export, tests for those, and game docs.
- Framework work belongs in the framework repository: generic battle-model API, content schema, framework tests, and framework docs.

Please do not add the game's assets or content to the framework repository, and do not add generic framework work here unless the game needs it. If a shared rule changes here, consider whether the framework also needs the change and mention it in the issue or pull request.

## Before you start

1. Search [existing issues](https://github.com/mzy-sky/A-Wuxia-Dream/issues) and pull requests to avoid duplicate work.
2. **Open an issue first.** Use the bug report or feature request form to describe the problem, proposed change, and scope. For larger changes, wait for agreement on the approach before opening a pull request.
3. For a security vulnerability, do not open an issue. Use [GitHub's private vulnerability reporting](https://github.com/mzy-sky/A-Wuxia-Dream/security/advisories/new) as described in [SECURITY.md](SECURITY.md).
4. For changes that affect save data, LAN protocols, or shared content data, describe the compatibility impact in the issue.

## Development setup

Requirements:

- [Godot 4.8](https://godotengine.org/download) stable (standard build; .NET/Mono is not required).
- Git.
- Python 3 (standard library only) for `tools/check_public_repo.py`; no pip install is needed.

CI runs on Ubuntu 24.04 with the official Godot 4.8-stable Linux x86_64 build, verified against its SHA-512 checksum before use.

From the repository root, run:

```sh
godot --headless --path . --import
python3 tools/check_public_repo.py
godot --headless --path . --script res://tests/test_battle_model.gd
godot --headless --path . --script res://tests/test_expansion.gd
godot --headless --path . --script res://tests/test_expansion_battle.gd
```

- The import step must succeed before the tests run.
- Each test script prints its own PASS/FAIL counts and exits 0 when all assertions pass (1 otherwise). These three headless suites are the complete CI test set: battle model, expansion systems, and expansion battle rules.
- On Windows, use `python` if `python3` is not on your PATH.
- Tests may create ignored `.godot/`, cache, log, and `*_save.json` files. Do not commit them.

### Tests that are not run in CI

The UI and LAN checks need Windows and/or a desktop session. They are not part of the `CI` workflow:

- UI smoke, expansion, and real-mouse checks: `--qa=smoke`, `--qa=expansion`, `--qa=clicktest`.
- LAN protocol test: `tests/run_lan_test.ps1` (PowerShell, five process roles).
- LAN UI host/client checks: `--qa=lanhost`, `--qa=lanclient`.
- Exported-build and Android APK checks.

If your change affects those areas, run the relevant checks from [docs/QA_REPORT.md](docs/QA_REPORT.md) on a Windows machine and include the results in your pull request. Do not add these tests to `ci.yml`.

## Making changes

1. Fork the repository and create a topic branch from `main` (for example `fix/poison-tick` or `feat/new-event`).
2. Keep the pull request focused; separate unrelated refactors from behavior changes.
3. Add or update tests in `tests/` for every rule, data, save, or UI-behavior change, including edge cases.
4. Update docs when content, behavior, save formats, commands, or release steps change.
5. Run the hygiene scan, import, and the three headless suites listed above.
6. Fill in the pull request template and link the related issue.

### Coding and content guidelines

- GDScript in this project uses four spaces for indentation, `snake_case` for functions and variables, `PascalCase` for classes, and `UPPER_SNAKE_CASE` for constants. See the [GDScript style guide](https://docs.godotengine.org/en/stable/tutorials/scripting/gdscript/gdscript_styleguide.html).
- Prefer explicit types where they improve clarity; keep pure battle rules in `scripts/core/` independent of UI.
- Keep the game's player-facing text in Simplified Chinese, matching the existing UI and content. Write new issues, pull request descriptions, commit messages, and repository docs in English; existing game docs may remain in Chinese.
- Art and audio are original procedural assets. If you add assets, include the reproducible source or script where practical and update the relevant `docs/ART_*.md` or audio credits.
- Do not add third-party assets unless their license is compatible with MIT, the work is properly credited, and the attribution is recorded in `THIRD_PARTY_NOTICES.md`. Do not alter the existing third-party font license texts.
- Do not rely on new Godot add-ons, external services, or build dependencies without discussing it in an issue first.

## Keep secrets and release material out of Git

This is a public repository. The following are never accepted in issues, pull requests, commits, or history:

- Signing material: Android keystores (`*.keystore`, `*.jks`, `*.p12`, `*.pfx`), private keys (`*.pem`, `*.key`), passwords, and signing credentials.
- Tokens and credentials: GitHub tokens, cloud tokens, API keys, `.env` files, and passwords.
- Personal or machine data: personal email addresses, local workstation paths, usernames, hostnames, and non-public configuration.
- Build and release artifacts: `build/`, `release/`, `release_signing/`, `.exe`, `.apk`, `.aab`, `.pck`, archives, and exported binaries. Release assets are distributed through GitHub Releases only.
- Generated or local files: `.godot/`, `__pycache__/`, logs, test saves (`*_save.json`), and other files covered by `.gitignore`.

Rules for signing configuration:

- It is fine to commit `export_presets.cfg`, but its `keystore/` path, user, and password fields must stay blank. Never place real values in it.
- To export a signed build yourself, use your own keystore stored outside the repository (for example in the ignored `release_signing/` directory) and enter credentials only in your local editor/export settings. Do not reuse or request the project's signing material.
- Never put real credentials in docs or tests, even as "examples"; use obviously fake placeholders.
- If you accidentally expose a secret, report it privately as described in [SECURITY.md](SECURITY.md) and rotate it. Deleting only the latest commit is not enough because history is public.

Run the repository scanner before opening a pull request:

```sh
python3 tools/check_public_repo.py
```

It fails on sensitive file names, non-empty keystore settings, credential/personal-path/email patterns, and missing community files. It is a safety net, not a substitute for care, and it does not scan Git history, binaries, or release assets.

## Commit messages

Use clear, concise, imperative messages, for example `fix: clear block after poison tick`. [Conventional Commits](https://www.conventionalcommits.org/) are welcome but not required. Reference the related issue where practical.

## Pull requests and review

- Pull requests run the `CI` workflow: the repository hygiene scan, Godot import, and the three headless test scripts. The `test` job is the required check.
- A maintainer review is required before merging. Address review comments before merging.
- UI or visual changes should include screenshots. Remove personal paths, usernames, and other sensitive details from them.
- Do not force-push or rewrite history on shared branches once review has started; maintainers may squash-merge.
- By submitting a pull request, you agree that your contribution is licensed under the [MIT License](LICENSE). No CLA or DCO sign-off is required. Existing third-party fonts remain under their own licenses (see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)).

## Reporting bugs and requesting features

Use the issue templates. Include your game version, Godot version (if running from source), platform, and a minimal reproduction. For general help, see [SUPPORT.md](SUPPORT.md).

## License

By contributing, you agree that your contributions are licensed under the MIT License. See [LICENSE](LICENSE).
