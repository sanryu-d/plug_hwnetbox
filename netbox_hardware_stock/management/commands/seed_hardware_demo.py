"""Create or upgrade sample records without posting the same receipt twice."""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from dcim.models import Site, ModuleType, ModuleTypeProfile, Manufacturer

from ...models import HardwarePart, StorageLocation, StockLevel, HardwareAsset, Supplier, StockTarget, StockMovement
from ...alerts import refresh_alert
from ...services import record_movement, identify_unit


DEMO_BRANDS = ("Intel", "Seagate", "Kingston", "Dell", "Dell", "Dell", "Intel", "Intel")


EXAMPLES = {
    "DEMO-HW-001": ("Hard disk", {"size": 1920, "type": "SSD"}),
    "DEMO-HW-002": ("Hard disk", {"size": 12000, "type": "HD"}),
    "DEMO-HW-003": ("Memory", {"size": 32, "class": "DDR4", "ecc": True}),
    "DEMO-HW-004": ("Transceiver", {"form_factor": "SFP+", "data_rate": "10G", "phy": "10GBASE-SR"}),
    "DEMO-HW-005": ("Power supply", {"wattage": 750, "hot_swappable": True, "input_current": "AC", "input_voltage": 230}),
    "DEMO-HW-006": ("Transceiver", {"media": "DAC", "reach": 3, "data_rate": "10G"}),
    "DEMO-HW-007": ("Hard disk", {"size": 3840, "type": "NVME"}),
    "DEMO-HW-008": ("Expansion card", {}),
}


EXAMPLES["DEMO-HW-009"] = ("CPU", {})
EXAMPLES["DEMO-HW-010"] = ("Expansion card", {})
def demo_metadata():
    brands = {}
    for name in sorted(set(DEMO_BRANDS)):
        brands[name], _ = Manufacturer.objects.get_or_create(
            name__iexact=name, defaults={"name": name, "slug": name.lower()})
    return brands


class Command(BaseCommand):
    help = "Load or upgrade the hardware demo without duplicating receipts."

    @transaction.atomic
    def handle(self, *args, **options):
        brands = demo_metadata()
        if StockMovement.objects.filter(reference="DEMO-001", actor="demo").exists():
            a, b, c = [StorageLocation.objects.get(site__slug=site, name=f"Scaffale {bin_name}")
                       for site, bin_name in [("demo-milano","A"), ("demo-milano","B"), ("demo-roma","C")]]
            supplier = Supplier.objects.get(name="DEMO Forniture IT")
        else:
            milano, _ = Site.objects.get_or_create(name="DEMO Milano", slug="demo-milano")
            roma, _ = Site.objects.get_or_create(name="DEMO Roma", slug="demo-roma")
            a = StorageLocation.objects.create(site=milano, name="Scaffale A")
            b = StorageLocation.objects.create(site=milano, name="Scaffale B")
            c = StorageLocation.objects.create(site=roma, name="Scaffale C")
            supplier = Supplier.objects.create(name="DEMO Forniture IT")
        items = [
            ("Storage", "SSD SATA 1,92 TB", a, 20, 8),
            ("Storage", "HDD SAS 12 TB", a, 2, 4),
            ("RAM", "RAM ECC DDR4 32 GB", b, 12, 4),
            ("Network", "SFP+ 10G SR", b, 8, 3),
            ("PSU", "PSU hot-swap 750 W", c, 2, 2),
            ("Network", "DAC 10G 3 m", c, 6, 2),
            ("Storage", "NVMe U.2 3,84 TB", c, 1, 3),
            ("Network", "Scheda dual port 25GbE", a, 3, 2),
        ]
        items.extend([("CPU", "Intel Xeon CPU", b, 1, 2), ("RAID", "Dell PERC RAID", c, 1, 1)])
        brands_by_index = DEMO_BRANDS + ("Intel", "Dell")
        parts = []
        for i, (_, name, location, quantity, minimum) in enumerate(items, 1):
            code = f"DEMO-HW-{i:03d}"
            brand = brands[brands_by_index[i-1]]
            profile_name, attributes = EXAMPLES[code]
            profile, _ = ModuleTypeProfile.objects.get_or_create(name=profile_name)
            model = f"DEMO {name}"
            native, _ = ModuleType.objects.get_or_create(manufacturer=brand, model=model,
                defaults={"profile": profile, "attribute_data": attributes, "part_number": code})
            native.full_clean()
            part, created = HardwarePart.objects.get_or_create(name=model,
                defaults={"manufacturer": brand, "part_number": code, "serialized": i > 8})
            if part.part_number != code or part.manufacturer != brand:
                raise CommandError(f"Demo data conflict for {model}")
            if not part.module_type_id:
                part.module_type, part.category = native, profile_name
                part.full_clean()
                part.save()
            parts.append(part)
            if created:
                StockTarget.objects.create(part=part, site=location.site, minimum=minimum)
                record_movement(actor="demo", kind="receive", part=part, quantity=quantity,
                    supplier=supplier, destination=location, reference=f"DEMO-PO-{i:03d}" if i > 8 else f"DEMO-{i:03d}",
                    serial_number=f"DEMO-SN-{i:03d}" if i > 8 else "")
        if not StockMovement.objects.filter(reference="DEMO-009", actor="demo").exists():
            record_movement(actor="demo", kind="issue", part=parts[0], quantity=2, source=a, reference="DEMO-009")
            record_movement(actor="demo", kind="transfer", part=parts[0], quantity=5, source=a, destination=c, reference="DEMO-010")
            record_movement(actor="demo", kind="issue", part=parts[4], quantity=2, source=c, reference="DEMO-011")
            record_movement(actor="demo", kind="recover", part=parts[2], quantity=1, destination=b, reference="DEMO-012")
        for idx, location in [(1, a), (3, b)]:
            serial = f"DEMO-SN-{idx:03d}"
            if not HardwareAsset.objects.filter(serial_number=serial).exists():
                level = StockLevel.objects.get(part=parts[idx-1], location=location)
                identify_unit(actor="demo", level=level, supplier=supplier, serial_number=serial,
                              reference=f"DEMO-{idx:03d}")
        for target in StockTarget.objects.filter(part__in=parts).select_related("part", "site"):
            refresh_alert(target.part, target.site)
        self.stdout.write("Demo ready.")
