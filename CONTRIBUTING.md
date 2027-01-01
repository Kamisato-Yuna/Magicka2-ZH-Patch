# Contributing

Thank you for helping improve Magicka 2's Chinese localization. Keep changes narrowly scoped and reproducible.

- Open an issue with the game build, platform, and a description of the error. Redact account data, IDs and local paths; include only a minimal excerpt if necessary.
- Run `python -m unittest discover -s tests -v` before a PR.
- Translation changes should preserve game placeholders, timing markers, tags and joke intent. See [translation guide](docs/TRANSLATING.md).
- Do not commit original game resources or scripts, existing third-party translations with unverified rights, binary game patches, save files, fonts, private logs or credentials.
- Keep public localization noncommercial. Original code contributions are under MIT; translation contributions, when accepted, are governed by their separate content notice.
- Unsupported builds should be added only with exact source hashes and a documented local test. Never disable the input hash guard.
