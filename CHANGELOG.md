# Changelog

## 0.6.0

- Use a SHA-256-aware checkout action pinned to 7.0.1 and skip container-only steps if checkout fails.
- Store up to two model photos per catalog item and show them on the dashboard, catalog and individual asset pages.
- Validate JPEG and PNG uploads, keep sanitized renditions in PostgreSQL and authorize each photo request against its parent item.
- Add a bilingual README, Codex development credit, English implementation notes, repository update rules, documentation checks and dependency auditing.
- Keep publication and licensing decisions separate from deployment tests.

## 0.5.0

- Preserve catalog identifiers, balances, supplier receipts and movement history. Copy legacy role names before removing the obsolete relationship.
- Introduce UUID assets, optional native module types, native locations, guarded installation and return, reservations, transit, fault, RMA and retirement.
- Add an English dashboard, filters, asset history, reorder CSV, persistent threshold alerts and optional email.
- Add database migration checks, lifecycle tests, a Docker Compose sandbox and GitHub Actions.

## 0.2.0

- Add supplier purchase history, manufacturer display and a demo catalog.

## 0.1.0

- Introduce bulk inventory, supplier receipts, bin transfers and per-site thresholds.
