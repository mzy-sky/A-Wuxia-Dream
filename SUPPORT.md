# Support

*A Wuxia Dream* is a community-maintained, volunteer-run open-source game. Support is provided on a best-effort basis. The game has no accounts, cloud saves, or official online servers; LAN play (同袍论剑) runs directly between players.

## Documentation

Start with these resources:

- [README](README.md) — overview, gameplay, builds, and source instructions (Chinese, with an English summary)
- [Mobile guide](docs/MOBILE.md) — Android build, signing, and verification notes
- [QA report](docs/QA_REPORT.md) — test coverage, reproduction commands, and known boundaries
- [v2.0.0 release notes](docs/RELEASE_NOTES_v2.0.0.md) — latest release contents and limitations
- [v2.0.0 LAN changes](docs/V2.0_NOTES.md) — triple-dice first turn, carried loadouts and level limit
- [Public audit](docs/PUBLIC_AUDIT.md) — sanitation and repository hygiene record
- [Card Battle Framework repository](https://github.com/mzy-sky/A-Wuxia-Dream-An-Open-Source-Turn-Based-Card-Battle-Game-Development-Framework) — the generic battle framework behind the game

## Reporting bugs and requesting features

- Search [existing issues](https://github.com/mzy-sky/A-Wuxia-Dream/issues) first.
- Report reproducible bugs with the [bug report form](https://github.com/mzy-sky/A-Wuxia-Dream/issues/new?template=bug_report.yml).
- Request features or content with the [feature request form](https://github.com/mzy-sky/A-Wuxia-Dream/issues/new?template=feature_request.yml).
- For general questions or feedback that do not fit a template, open a blank issue.
- Framework questions belong in the [framework issue tracker](https://github.com/mzy-sky/A-Wuxia-Dream-An-Open-Source-Turn-Based-Card-Battle-Game-Development-Framework/issues).

Please include:

- The game version (release tag or commit) and where you got it (Windows release, Android APK, or source).
- Your operating system and hardware; for Android, include the device model and Android version.
- The Godot version (`godot --version`) if you are running from source.
- Exact steps to reproduce the problem, with the smallest relevant scenario.
- Any error output, screenshots, or logs. Remove personal paths, usernames, and tokens first.

## Security

Do not report security vulnerabilities through public issues, discussions, or pull requests. Report them privately as described in [SECURITY.md](SECURITY.md).

## Out of scope

- Bugs in Godot Engine itself; report them at https://github.com/godotengine/godot/security/policy.
- Issues in the Card Battle Framework; use its repository instead.
- Support for Godot versions other than the version declared in `project.godot` (currently Godot 4.8).
- Requests to share release signing keys or keystores; these are intentionally not public.
- Help recovering deleted save data or bypassing platform restrictions.

## Response expectations

This project is maintained by volunteers. We aim to respond to issues and pull requests as time permits, but we cannot guarantee a response time. For security reports, see the timelines in [SECURITY.md](SECURITY.md).

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
