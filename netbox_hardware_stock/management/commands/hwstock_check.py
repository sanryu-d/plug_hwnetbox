"""Read-only preflight for stock integrity before and after a NetBox upgrade."""
from collections import defaultdict
from itertools import groupby

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from ...lots import available_lots
from ...models import HardwareAsset, HardwarePart, StockLevel, StockMovement, StockTarget


class Command(BaseCommand):
    help = "Compare balances, bulk movements, tracked assets and native installations without changing data."

    @transaction.atomic
    def handle(self, *args, **options):
        # A concurrent stock write must not appear in just one side of the comparison.
        if not connection.savepoint_ids:
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        errors = []
        expected = defaultdict(int)
        observed = {}
        targets = set(StockTarget.objects.values_list("part_id", "site_id"))
        moves = StockMovement.objects.order_by("part_id", "pk").iterator()
        for part_id, group in groupby(moves, key=lambda move: move.part_id):
            try:
                for (location_id, _), count in available_lots(group).items():
                    expected[part_id, location_id] += count
            except ValueError as exc:
                errors.append(f"Part {part_id}: {exc}")
        for asset in HardwareAsset.objects.select_related("location", "module", "part").iterator():
            if asset.location_id and asset.location.site_id != asset.site_id:
                errors.append(f"Asset {asset.uid}: inconsistent site and bin")
            if asset.state == "stock":
                expected[asset.part_id, asset.location_id] += 1
            if asset.module_id:
                module = asset.module
                if (asset.device_id != module.device_id or asset.serial_number != module.serial
                        or asset.asset_tag != (module.asset_tag or "")
                        or asset.part.module_type_id and asset.part.module_type_id != module.module_type_id):
                    errors.append(f"Asset {asset.uid}: review linked module")
        for level in StockLevel.objects.select_related("location").iterator():
            observed[level.part_id, level.location_id] = level.quantity
            if (level.part_id, level.location.site_id) not in targets:
                errors.append(f"Balance {level.pk}: missing stock threshold")
        for key in expected.keys() | observed.keys():
            if expected[key] != observed.get(key, 0):
                errors.append(f"Part/bin {key}: ledger {expected[key]}, balance {observed.get(key, 0)}")
        for part in HardwarePart.objects.filter(module_type__isnull=False).select_related("module_type"):
            if (part.manufacturer_id != part.module_type.manufacturer_id or
                    part.part_number and part.module_type.part_number and part.part_number != part.module_type.part_number):
                errors.append(f"Part {part.pk}: manufacturer or part number changed in DCIM")
        if errors:
            raise CommandError("\n".join(errors))
        self.stdout.write(self.style.SUCCESS(
            f"OK: {sum(observed.values())} available, {HardwareAsset.objects.count()} assets, "
            f"{StockMovement.objects.count()} movements, {len(targets)} thresholds."))
