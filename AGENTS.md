# Hardware Stock maintenance rules

Apply these rules to every update and push.

- Keep code, comments, UI, tests and technical documentation in English. Explain design decisions and data invariants at their implementation sites.
- Update README.md in English first and Italian second, plus CHANGELOG.md. Preserve the development credit to OpenAI Codex and distinguish it from the maintainer's requirements and testing.
- Increment the semantic version in pyproject.toml and the plugin config when plugin code changes. Update COMPATIBILITY.md and SECURITY.md with verified versions and current findings.
- Avoid NetBox source patches. Keep DCIM behavior in dcim_adapter.py. Test both a fresh plugin installation and a restored upgrade before changing the declared NetBox range or schema.
- Run the pure and integration tests, migration checks and hwstock_check. Verify that backups cover new data. Test photo authorization and stock invariants after related changes.
- Before pushing, audit installed public dependencies with pip-audit, review the official NetBox and dependency advisories, inspect the staged diff for secrets and document the impact. Repeat the security check at the end of the update. Never silently suppress advisories.
- Keep environment details and credentials out of Git. Do not publish a release, select a license, upload to PyPI or change repository visibility without explicit authorization.
- Enable the local guard with `git config core.hooksPath .githooks`. CI repeats the documentation check. A successful smoke test on one patch does not imply support for future releases.
