# Compatibility

| Plugin | NetBox | Status |
| --- | --- | --- |
| 0.6.0 | 4.7.8 | Tested on Debian 13, Python 3.13 and PostgreSQL 17 |
| 0.6.0 | 4.7.9 through 4.7.99 | Allowed patch range, test each candidate before upgrading |
| 0.6.0 | 4.8 and 5.x | Outside the declared range, validation and a new release required |

## Release gate

1. Preserve the running plugin wheel or source, NetBox release, configuration, media and a PostgreSQL backup.
2. Run the workflow against the exact candidate image. Check NetBox release notes for changes to Module, ModuleBay, ModuleType, Site, Location, permissions, model validation and templates.
3. Save the output of `python manage.py hwstock_check` before and after the upgrade. This read-only command exits with an error on inconsistencies. On an isolated restore of the running database and media, use separate Redis databases. Block outbound mail and webhooks. Install the candidate plugin and compare the migration plan, thresholds, balances, asset UUIDs and history.
4. Verify a fresh install and an upgrade. Exercise an occupied bay, an incompatible bay, a module with children, a denied operation and an install/return/reinstall cycle. Confirm the identifier and stock counts.
5. Roll out with writes paused. Run the checks in the README. Roll back the plugin and database together if checks fail.

The new baseline replaces migrations 0001 through 0004 for clean installations. Existing partial installations finish the historical chain. Inventory item roles are read only by that old chain. Before dropping the legacy migrations in a future release, confirm all supported installations have recorded the squashed migration. Recheck DCIM migration dependencies when changing major releases. Never force a migration with --fake to pass this gate.

The plugin uses Django model operations and NetBox validation. Native module handling is isolated in dcim_adapter.py. Its integration tests are essential because DCIM model internals and reverse relations can change across releases.
