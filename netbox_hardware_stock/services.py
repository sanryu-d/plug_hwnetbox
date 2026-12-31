from django.db import transaction
from .models import HardwarePart, StockLevel, StockMovement, StockTarget
from .rules import validate_movement, next_balance

@transaction.atomic
def record_movement(*, actor, kind, part, quantity, source=None, destination=None,
                    supplier=None, device=None, reference="", description=""):
    validate_movement(kind, quantity, getattr(source, "pk", None),
                      getattr(destination, "pk", None), getattr(supplier, "pk", None))
    # Serialize every movement for this part, including first receipt and transfers.
    part = HardwarePart.objects.select_for_update().get(pk=part.pk)
    if source:
        row, _ = StockLevel.objects.get_or_create(part=part, location=source)
        row.quantity = next_balance(row.quantity, -quantity)
        row.save(update_fields=["quantity"])
        StockTarget.objects.get_or_create(part=part, site=source.site)
    if destination:
        row, _ = StockLevel.objects.get_or_create(part=part, location=destination)
        row.quantity = next_balance(row.quantity, quantity)
        row.save(update_fields=["quantity"])
        StockTarget.objects.get_or_create(part=part, site=destination.site)
    return StockMovement.objects.create(actor=actor, kind=kind, part=part,
        quantity=quantity, source=source, destination=destination, supplier=supplier,
        device=device, reference=reference, description=description)
