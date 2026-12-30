# Contributing

- Python 3.8+ syntax, **standard library only** (no runtime dependencies).
- Run the tests: `python -m unittest discover -s tests -v`
- Byte-compile check: `python -m compileall -q src`
- Tests use synthetic Steam trees in temporary directories (`tests/fakesteam.py`). Never point tests at a real Steam library.
- Generate a fake tree for manual tests: `python tests/fakesteam.py /tmp/fake` and run `PYTHONPATH=src python -m steam_library_cleaner scan --steam-root /tmp/fake/Steam`.
- Safety rules are non-negotiable: no permanent deletion, no purge command, no network, never read `config.vdf`, `loginusers.vdf`, `ssfn*` or `userdata/`. Any new mutating code path must go through `safety.validate_target`.
- Messages must exist in both English and Spanish (`i18n.py`).
- Do not commit secrets or personal paths.
- The CI workflow template lives in `ci/github-workflows/`; the repository owner copies it to `.github/workflows/`.
- Smoke test on a generated fake tree: `python scripts/smoke_test.py`
