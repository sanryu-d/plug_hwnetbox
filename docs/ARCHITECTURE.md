# How Hardware Stock works

## Ownership and identity

A HardwarePart is a catalog model. Its optional ModuleType link describes how a unit can be installed in DCIM. Supplier records describe sellers, independent of manufacturers. A StorageLocation is a warehouse bin attached to a NetBox Site and optionally a native Location.

A HardwareAsset represents one tracked physical unit. Its UUID survives a damaged label, an RMA and a server change. A Module describes an installation and can disappear when the unit returns. StockMovement keeps references to the asset and snapshots of the endpoints, so a deleted installation does not erase the history.

## Reads and writes

1. The routes in urls.py select a view. access.py checks model permissions and scopes querysets. forms.py limits the available choices and validates the input.
2. services.py owns warehouse writes. A transaction takes the part lock first, then the asset lock when needed. This serializes competing requests for the same part, including simultaneous first receipts.
3. For installation, dcim_adapter.py locks the bay, checks permissions and identity and runs native Module validation. NetBox checks bay compatibility. A failure rolls back the transaction. For returns the adapter refuses to discard dependent components or operational metadata. The service clears the protected asset link before deleting a safe module.
4. Only available stock changes the balance. Reserving one of five units makes four available. Installing the reserved unit keeps four available. Returning it restores five. Every successful transition records the actor, quantity, time and endpoints.
5. alerts.py checks a threshold after both sides of a transfer. The timestamp latches once per shortage. Optional email delivery runs after commit. Replenishing clears the latch.
6. On the dashboard, lots.py replays bulk movements in insertion order. StockLevel already includes available tracked units. Identifying one bulk unit changes its representation while preserving the total. Stock status is calculated against the entire site balance.

## Shared photos

A CatalogPhoto belongs to HardwarePart. A database range constraint limits the slot to 1 or 2 and a unique constraint prevents concurrent uploads from adding a third photo. The form commits replacements and removals with the catalog entry. An empty field leaves its slot unchanged.

photos.py restricts the decoder to JPEG and PNG and rejects oversized or animated input. It applies orientation, composites transparency on white and writes new JPEGs with maximum edges of 1600 and 240 pixels. The original upload, original filename and metadata are not retained. The item list prefetches photo identifiers. Images load on demand through the protected photo route. No user-uploaded file needs a public media URL.

## Maintenance

Read [COMPATIBILITY.md](../COMPATIBILITY.md) before upgrading. The squashed baseline supports clean installations and the old migration path preserves existing records. Migration 0005 adds the optional photo table. Restore PostgreSQL and the matching plugin version together for rollback.

The read-only hwstock_check command compares FIFO balances and in-stock assets with stored quantities in a consistent database snapshot. It also checks missing thresholds, inconsistent sites and mismatched native module identities. It reports differences without changing the ledger. It cannot infer unrecorded physical movements.
