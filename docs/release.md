# Release checklist

Steps to cut a release (e.g. `v1.1.0`):

1. Pick the next version (semver: breaking/feature/fix).
2. Bump `__version__` in `__init__.py` — the single declaration; `main.py`
   (`--version`) and the public API both read it from there.
3. Add an entry to `CHANGELOG.md` (date + list of changes).
4. Run the suite: `python3 -m unittest discover -v` — must be green.
5. Run a real-world smoke check: `python3 main.py test_data/` and
   `python3 -m unittest tests.test_real_world` — must behave as documented.
6. Update the CI-tested version matrix if needed (`.github/workflows/ci.yml`).
7. Commit, tag (`git tag v<version> && git push origin v<version>`), and
   create a GitHub release from the tag with the changelog entry as notes.

`__init__.py` is the only place the version is declared, so a single bump is
always enough — there is no second copy to forget.
