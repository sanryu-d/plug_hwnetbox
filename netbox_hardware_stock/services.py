"""Write boundary for all warehouse operations. Each public write runs in one transaction."""

from django.db import transaction
from . import dcim_adapter as dcim
from .alerts import refresh_alert
from .lots import available_lots
from .models import HardwareAsset, HardwarePart, StockLevel, StockMovement
from .rules import next_balance, normalize_serial, validate_movement

State = HardwareAsset.State
Kind = StockMovement.Kind
TRANSITIONS = {
    State.STOCK: (Kind.INSTALL, Kind.RESERVE, Kind.TRANSFER, Kind.SHIP, Kind.FAULT, Kind.RMA, Kind.RETIRE, Kind.ADJUST_OUT),
    State.RESERVED: (Kind.INSTALL, Kind.RETURN, Kind.SHIP, Kind.FAULT, Kind.RETIRE),
    State.TRANSIT: (Kind.RETURN, Kind.FAULT, Kind.RETIRE),
    State.INSTALLED: (Kind.RETURN, Kind.FAULT),
    State.FAULTY: (Kind.RMA, Kind.RETURN, Kind.RETIRE),
    State.RMA: (Kind.RETURN, Kind.RETIRE),
    State.RETIRED: (),
}
RESULT = {
    Kind.INSTALL: State.INSTALLED, Kind.RETURN: State.STOCK, Kind.TRANSFER: State.STOCK,
    Kind.SHIP: State.TRANSIT, Kind.FAULT: State.FAULTY, Kind.RMA: State.RMA,
    Kind.RESERVE: State.RESERVED, Kind.RETIRE: State.RETIRED, Kind.ADJUST_OUT: State.RETIRED,
}


def change_balance(part, source, destination, quantity):
    """Apply both legs before checking alerts to avoid false lows on same-site moves."""
    sites = {}
    for location, delta in ((source, -quantity), (destination, quantity)):
        if location:
            row, _ = StockLevel.objects.get_or_create(part=part, location=location)
            row.quantity = next_balance(row.quantity, delta)
            row.save(update_fields=["quantity"])
            sites[location.site_id] = location.site
    for site in sites.values():
        refresh_alert(part, site)


def create_asset(part, location, serial, tag, supplier, purchased, reference, description, notes, condition):
    """Create the permanent identity, even when a vendor omitted the serial number."""
    dcim.check_identity(serial, tag)
    asset = HardwareAsset(part=part, location=location, site=location.site,
        serial_number=serial, asset_tag=tag.strip(), supplier=supplier, purchased=purchased,
        order_reference=reference, description=description, notes=notes, condition=condition)
    asset.full_clean()
    asset.save()
    return asset


def bulk_for(part):
    return available_lots(StockMovement.objects.filter(part=part).order_by("pk").iterator())


@transaction.atomic
def record_movement(*, actor, kind, part, quantity, source=None, destination=None, supplier=None,
                    device=None, reference="", description="", serial_number="", asset_tag="",
                    track=False, purchased=None, notes="", condition="good", ticket=""):
    """Receive a tracked unit or post a bulk movement.

    Lock the catalog row first, including on the very first receipt when no
    balance exists yet. The same lock order is used by identify and transition.
    """
    validate_movement(kind, quantity, getattr(source, "pk", None),
                      getattr(destination, "pk", None), getattr(supplier, "pk", None))
    part = HardwarePart.objects.select_for_update().get(pk=part.pk)
    tracked = part.serialized or track or serial_number.strip() or asset_tag.strip()
    asset = None
    if not tracked and notes.strip():
        raise ValueError("Asset notes require a tracked unit. Use the movement description for bulk stock.")
    if tracked:
        if source or quantity != 1:
            raise ValueError("Receive one tracked unit at a time. Move existing assets from Hardware Assets.")
        asset = create_asset(part, destination, normalize_serial(serial_number), asset_tag, supplier,
                             purchased, reference, description, notes, condition)
    elif source:
        # A bin can hold both bulk and tracked units. A bulk issue may never
        # consume a tracked unit simply because the total looks sufficient.
        available = sum(n for (loc, _), n in bulk_for(part).items() if loc == source.pk)
        if quantity > available:
            raise ValueError("Insufficient bulk stock. Move tracked units from Hardware Assets.")
    change_balance(part, source, destination, quantity)
    return StockMovement.objects.create(actor=actor, kind=kind, part=part, asset=asset,
        serial_number=asset.serial_number if asset else "", quantity=quantity, source=source,
        destination=destination, supplier=supplier, device=device, reference=reference,
        description=description or StockMovement.Kind(kind).label,
        origin=str(source or supplier or "External"), endpoint=str(destination or device or "External"),
        ticket=ticket, purchased=purchased)


@transaction.atomic
def identify_unit(*, actor, level, supplier, serial_number="", asset_tag="", purchased=None,
                  reference="", description="", notes="", condition="good", ticket=""):
    """Reclassify one available bulk unit. Total available stock stays unchanged."""
    part = HardwarePart.objects.select_for_update().get(pk=level.part_id)
    if not bulk_for(part).get((level.location_id, getattr(supplier, "pk", None))):
        raise ValueError("No matching bulk unit remains.")
    asset = create_asset(part, level.location, normalize_serial(serial_number), asset_tag, supplier,
                         purchased, reference, description, notes, condition)
    StockMovement.objects.create(actor=actor, kind=Kind.IDENTIFY, part=part, asset=asset, quantity=1,
        source=level.location, destination=level.location, supplier=supplier, serial_number=asset.serial_number,
        reference=reference, description=description or "Converted bulk unit to tracked asset",
        origin=str(level.location), endpoint=str(level.location), ticket=ticket)
    return asset


def position(asset):
    if asset.module_id:
        return f"{asset.device} / {asset.module.module_bay.name}"
    return f"{asset.get_state_display()} · {asset.location or asset.site}"


@transaction.atomic
def transition(*, user, asset, kind, destination=None, device=None, module_bay=None,
               module_type=None, description="", ticket=""):
    """Validate the current locked state and post one asset transition.

    Only crossing the In Stock boundary changes the available balance. Native
    installation, warehouse changes and permission checks share this transaction.
    """
    part = HardwarePart.objects.select_for_update().get(pk=asset.part_id)
    asset = HardwareAsset.objects.select_for_update().get(pk=asset.pk)
    asset.part = part
    dcim.require(user, "netbox_hardware_stock.change_hardwareasset", asset)
    dcim.require(user, "netbox_hardware_stock.add_stockmovement")
    if kind not in TRANSITIONS[asset.state]:
        raise ValueError("Asset state changed. Reload the asset and select a valid action.")
    if not description.strip():
        raise ValueError("A reason is required.")
    source = asset.location
    old_device = asset.device
    origin = position(asset)
    previous = asset.state
    if kind in (Kind.RETURN, Kind.TRANSFER, Kind.SHIP) or (kind == Kind.FAULT and previous == State.INSTALLED):
        if not destination:
            raise ValueError("Select the destination bin.")
        if kind in (Kind.SHIP, Kind.TRANSFER) and destination == source:
            raise ValueError("Choose a different destination bin.")
    elif destination:
        raise ValueError("This action does not accept a destination bin.")
    if kind != Kind.INSTALL and (device or module_bay or module_type):
        raise ValueError("Only installations accept a device, slot or module type.")
    removing = dcim.uninstall(user, asset) if previous == State.INSTALLED else None
    if removing:
        asset.module = None
        asset.device = None
    if kind == Kind.INSTALL:
        dcim.install(user, asset, device, module_bay, module_type)
    elif destination:
        asset.site = destination.site
        asset.location = destination
    elif kind in (Kind.RMA, Kind.RETIRE, Kind.ADJUST_OUT):
        asset.location = None
    if kind == Kind.FAULT:
        asset.condition = "faulty"
    if kind == Kind.RETURN:
        if not removing:
            dcim.check_identity(asset.serial_number, asset.asset_tag)
        asset.condition = "good"
    asset.state = RESULT[kind]
    asset.full_clean()
    asset.save()
    dcim.require(user, "netbox_hardware_stock.change_hardwareasset", asset)
    if removing:
        removing.delete()
        # The asset FK used PROTECT until its state and identifiers were saved.
        # A later ledger or permission failure also rolls back the native delete.
    change_balance(part, source if previous == State.STOCK else None,
                   asset.location if asset.state == State.STOCK else None, 1)
    movement = StockMovement.objects.create(actor=user.get_username(), kind=kind, part=part, asset=asset,
        serial_number=asset.serial_number, quantity=1, source=source, destination=asset.location,
        device=asset.device or old_device, supplier=asset.supplier, ticket=ticket,
        description=description, origin=origin, endpoint=position(asset))
    dcim.require(user, "netbox_hardware_stock.add_stockmovement", movement)
    return movement
