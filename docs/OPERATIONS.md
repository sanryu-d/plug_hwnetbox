# Operations guide for Hardware Stock 0.6.0

A NetBox 4.7.8 plugin for bulk stock and individually tracked hardware. See [Compatibility](../COMPATIBILITY.md) and [Changelog](../CHANGELOG.md). Review [Modeling Servers](https://netbox.readthedocs.io/en/stable/best-practices/modeling-servers/) before defining module types and bays.

## How to use it

1. Create a Site and optionally a Location in NetBox. Create storage bins under **Storage Locations**. No warehouse device is needed.
2. Create a supplier and a catalog part. A part stores the category, manufacturer, part number, description, compatibility and optional link to a native Module Type. For server components use a Module Type Profile and compatible bay types in DCIM. Accessories can stay in the local catalog.
3. Use **New movement → Supplier receipt**. Choose a destination and supplier. Enter a purchase date, order reference and ticket if known. Bulk receipts accept multiple units. For an individual unit use quantity 1 and set a serial, asset tag or tracking checkbox. A serialized catalog part always requires individual receipts.
4. To identify an existing unit, select **Stock → Track one unit**. This changes tracking and leaves the available count intact. Placeholder serials are normalized to an empty value. Nonempty serials and tags are unique case-insensitively. Each tracked asset has a permanent UUID.
5. Open **Hardware Assets** and select an asset. Choose **Install on Device**, the device and a free module bay. Select a module type if the catalog entry has none. Provide the reason and optionally a ticket. The service validates native compatibility, saves the module and updates the ledger in one transaction. Define compatible bay types in NetBox to enforce physical restrictions.
6. **Return to Stock** requires a destination. The module must be free of dependent components, tags, custom data and operational metadata. Resolve dependencies explicitly in NetBox before returning the asset. A protected module cannot be removed directly while linked. Returning removes the temporary module and keeps the asset and history. Report faults on an installed asset only after physically removing it and choosing a quarantine bin.
7. Only **In Stock** units are available. Reserved, Installed, In Transit, Faulty, RMA and Decommissioned units remain in history. Receiving a shipment, releasing a reservation or accepting a repaired part uses Return to Stock. An inventory write-off retires a tracked unit.
8. **Thresholds** defines the minimum for a part at a site. **Low Stock** includes zero balances and exports a purchase CSV. Filtering by serial or supplier narrows the stock display. Reorder calculations always use the full site balance.

## Data ownership

The plugin adds one permanent asset table to its existing catalog, supplier, storage location, balance, threshold and movement tables. No fields are added to core models. The catalog is independent of the installed module. Purchasing data stays with assets and receipts. Supplier attribution for bulk stock is an estimate based on FIFO within a bin. Unknown origins remain blank. StockLevel is the available balance, including tracked units. Do not sum it with the asset count. Stock writes lock the part before the asset and bin updates. Changes made outside the plugin do not reconcile automatically.

## Catalog photography

Choose **Hardware Catalog → Edit**. Model photo 1 and Model photo 2 can be replaced independently. Select the corresponding removal checkbox to delete an image. An empty field leaves it unchanged. The form rejects a simultaneous removal and replacement in the same slot. For a physical asset, edit its parent catalog entry to update all copies.

PostgreSQL stores the two renditions per photo. Include the database in backups and monitor its size. Keep separate source images if you need their original resolution or EXIF metadata. The web server must accept the multipart request size for two 8 MiB uploads plus form overhead.

## Native installation

Back up PostgreSQL and the plugin source before upgrading. Keep source outside the NetBox checkout. Build a wheel or put the absolute source directory in NetBox's local_requirements.txt so that rebuilding the virtual environment reinstalls the plugin. Add netbox_hardware_stock to PLUGINS in configuration.py. Preserve other plugins and settings.

```sh
cd /opt/netbox
venv/bin/python -m pip install --no-deps /opt/plug_hwnetbox
venv/bin/python netbox/manage.py check
venv/bin/python netbox/manage.py migrate --plan
venv/bin/python netbox/manage.py migrate netbox_hardware_stock --no-input
venv/bin/python netbox/manage.py migrate --check
venv/bin/python netbox/manage.py hwstock_check
venv/bin/python netbox/manage.py collectstatic --no-input
systemctl restart netbox netbox-rq
```

Use the application's database identity for management commands. For a first installation migrate the core NetBox database first. Legacy upgrades copy categories and preserve the original catalog. The optional demo command links only the designated examples to module types. Do not run it on a live business catalog. The 0004 category conversion is forward-only. Restore the backup and previous code together for rollback.

## Permissions and notifications

Use NetBox object permissions. Dashboard readers need view on hardware part, stock level and stock target. Grant view on assets, storage locations, suppliers, sites and related DCIM types as appropriate. Catalog editing requires add/change on the corresponding model. Posting movements requires add on stock movement. Creating or identifying a tracked unit also requires add on hardware asset. Transitions require view/change on the asset and add on stock movement. Installers need view on the device, bay and module type plus add on DCIM module. Returns require delete on DCIM module. Test scoped permissions with a representative account before granting access.

Enable alerts per threshold. The active alert timestamp stays fixed until stock recovers or notifications are disabled. Configure Django email delivery and set PLUGINS_CONFIG["netbox_hardware_stock"]["alert_recipients"] to a list of email addresses to enable mail after commit. Default recipients are empty. Delivery failures are logged and do not roll back stock. No external automation integrations are enabled.

## Development

Use an isolated Docker Compose project with local PostgreSQL and Redis. The web port binds only to localhost. Run the environment initializer once. It refuses to overwrite an existing .env file.

```sh
sh dev/init-env.sh
docker compose up --build --wait --wait-timeout 1200
docker compose exec netbox python manage.py createsuperuser
docker compose exec netbox python manage.py seed_hardware_demo
python3 -m unittest discover -s tests -v
docker compose exec netbox python manage.py test netbox_hardware_stock.tests --noinput
```

Open http://127.0.0.1:8080/plugins/hardware-stock/ and sign in. The demo has two sites, three bins, ten parts, four tracked assets and 53 available units. CPU, memory, disks, RAID, network cards, power supplies and optics use sample specifications. No server is created. For installation tests use a real test device with a compatible empty bay.

The CI workflow runs pure rules, database checks, idempotent demo loading and integration tests. Use the workflow input NETBOX_IMAGE (named image in the Actions UI) to exercise a candidate release. Keep tests and demo data isolated from production.
