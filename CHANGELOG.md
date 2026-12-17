# Changelog

All notable changes to this project will be documented in this file.

## [0.1.0] — 2026-12-17

### Added
- Initial public release.
- SQLite-backed price history and product management.
- Wildberries public API support.
- Generic HTML parsing (JSON-LD, microdata, Open Graph / product meta, title patterns).
- Optional browser fallback for sites that block server requests.
- CLI with `add`, `list`, `check` (JSON / chat modes), `history`, `set`, `watch`, `rename`, `remove`, `report`, `export`, `status`.
- Offline parser tests.
- PolyForm Noncommercial License 1.0.0.
- Bilingual documentation (English + Russian).

### Notes
- Ozon and Yandex Market are treated as unsupported for automatic checks due to strong anti-bot and region restrictions. Manual price entry remains available.
