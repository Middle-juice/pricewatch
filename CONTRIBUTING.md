# Contributing

Thank you for your interest in improving pricewatch.

## Principles

- Prefer the Python standard library. Optional dependencies are acceptable if they are clearly documented and not required for the core path.
- Keep the CLI stable and agent-friendly (`--json`, `--chat`, exit codes).
- New parsers or marketplace helpers should degrade gracefully when the site changes.
- Tests that do not require network are preferred.

## Development

```bash
python3 tests/test_parse.py
python3 pricewatch.py --help
```

## Pull requests

1. Fork the repository and create a feature branch.
2. Make focused changes with a clear description.
3. Update documentation (README.md / README.ru.md) when behaviour changes.
4. Open a pull request against `main`.

## Commercial use

This project is licensed under the PolyForm Noncommercial License 1.0.0.  
Commercial use requires a separate agreement with the copyright holder.
