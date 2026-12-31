"""Persistent catalog, tracked units, available balances and append-only movement history."""

import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower


class Named(models.Model):
    name = models.CharField(max_length=200, unique=True)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name

    class Meta:
        abstract = True
        ordering = ["name"]


class HardwarePart(Named):
    """One stock keeping unit. A DCIM type is optional for consumables."""
    category = models.CharField(max_length=100, blank=True)
    manufacturer = models.ForeignKey("dcim.Manufacturer", blank=True, null=True, on_delete=models.PROTECT)
    part_number = models.CharField(max_length=120, blank=True)
    compatibility = models.CharField(max_length=255, blank=True)
    module_type = models.OneToOneField("dcim.ModuleType", on_delete=models.PROTECT, null=True, blank=True)
    serialized = models.BooleanField(default=False)

    def clean(self):
        if self.module_type_id:
            if self.manufacturer_id != self.module_type.manufacturer_id:
                raise ValidationError("Manufacturer must match the linked module type.")
            if self.part_number and self.module_type.part_number and self.part_number != self.module_type.part_number:
                raise ValidationError("Part number must match the linked module type.")


class Supplier(Named):
    pass


class StorageLocation(models.Model):
    site = models.ForeignKey("dcim.Site", on_delete=models.PROTECT)
    location = models.ForeignKey("dcim.Location", null=True, blank=True, on_delete=models.PROTECT)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)

    def clean(self):
        if self.location_id and self.location.site_id != self.site_id:
            raise ValidationError("Location must belong to this site.")

    def __str__(self):
        return " / ".join(str(x) for x in (self.site, self.location, self.name) if x)

    class Meta:
        ordering = ["site", "name"]
        constraints = [models.UniqueConstraint(fields=["site", "name"], name="hwstock_unique_location")]


class StockLevel(models.Model):
    """Available count including tracked units. Never add asset counts again."""
    part = models.ForeignKey(HardwarePart, on_delete=models.PROTECT)
    location = models.ForeignKey(StorageLocation, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["part", "location"], name="hwstock_unique_balance")]


class StockTarget(models.Model):
    part = models.ForeignKey(HardwarePart, on_delete=models.PROTECT)
    site = models.ForeignKey("dcim.Site", on_delete=models.PROTECT)
    minimum = models.PositiveIntegerField(default=1)
    notify = models.BooleanField(default=True)
    alert_since = models.DateTimeField(null=True, editable=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["part", "site"], name="hwstock_unique_target")]


class HardwareAsset(models.Model):
    """Stable UUID across reservations, module creation, return and retirement."""
    class State(models.TextChoices):
        STOCK = "stock", "In Stock"
        INSTALLED = "installed", "Installed"
        RESERVED = "reserved", "Reserved"
        TRANSIT = "transit", "In Transit"
        FAULTY = "faulty", "Faulty"
        RMA = "rma", "RMA"
        RETIRED = "retired", "Decommissioned"

    class Condition(models.TextChoices):
        NEW = "new", "New"
        GOOD = "good", "Good"
        USED = "used", "Used"
        FAULTY = "faulty", "Faulty"

    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    part = models.ForeignKey(HardwarePart, on_delete=models.PROTECT)
    serial_number = models.CharField(max_length=50, blank=True)
    asset_tag = models.CharField(max_length=50, blank=True)
    supplier = models.ForeignKey(Supplier, null=True, blank=True, on_delete=models.PROTECT)
    purchased = models.DateField(null=True, blank=True)
    order_reference = models.CharField(max_length=200, blank=True)
    site = models.ForeignKey("dcim.Site", on_delete=models.PROTECT)
    location = models.ForeignKey(StorageLocation, on_delete=models.PROTECT, null=True, blank=True)
    condition = models.CharField(max_length=15, choices=Condition.choices, default=Condition.GOOD)
    state = models.CharField(max_length=15, choices=State.choices, default=State.STOCK)
    description = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    device = models.ForeignKey("dcim.Device", null=True, blank=True, on_delete=models.PROTECT)
    module = models.OneToOneField("dcim.Module", null=True, blank=True, on_delete=models.PROTECT)

    def __str__(self):
        return f"{self.part} · {self.serial_number or self.asset_tag or self.uid}"

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("serial_number"), condition=~models.Q(serial_number=""), name="hwstock_serial"),
            models.UniqueConstraint(Lower("asset_tag"), condition=~models.Q(asset_tag=""), name="hwstock_tag"),
            models.CheckConstraint(condition=(
                models.Q(state="installed", module__isnull=False, device__isnull=False, location__isnull=True)
                | (~models.Q(state="installed") & models.Q(module__isnull=True, device__isnull=True))
            ), name="hwstock_installed_links"),
            models.CheckConstraint(condition=~models.Q(state="stock") | models.Q(location__isnull=False) & ~models.Q(condition="faulty"),
                                   name="hwstock_available_location"),
        ]


class StockMovement(models.Model):
    """Location snapshots keep the original route readable after DCIM changes."""
    class Kind(models.TextChoices):
        IDENTIFY = "identify", "Identify unit"
        RECEIVE = "receive", "Supplier receipt"
        ISSUE = "issue", "Issue"
        TRANSFER = "transfer", "Transfer"
        RECOVER = "recover", "Recovery"
        ADJUST_IN = "adjust_in", "Adjustment +"
        ADJUST_OUT = "adjust_out", "Adjustment −"
        INSTALL = "install", "Install on Device"
        RETURN = "return", "Return to Stock"
        RESERVE = "reserve", "Reserve"
        SHIP = "ship", "Send in transit"
        FAULT = "fault", "Report fault"
        RMA = "rma", "Return to supplier"
        RETIRE = "retire", "Decommission"

    kind = models.CharField(max_length=20, choices=Kind.choices)
    part = models.ForeignKey(HardwarePart, on_delete=models.PROTECT)
    asset = models.ForeignKey(HardwareAsset, null=True, blank=True, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField()
    source = models.ForeignKey(StorageLocation, on_delete=models.PROTECT, null=True, blank=True, related_name="movements_out")
    destination = models.ForeignKey(StorageLocation, on_delete=models.PROTECT, null=True, blank=True, related_name="movements_in")
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, null=True, blank=True)
    device = models.ForeignKey("dcim.Device", on_delete=models.SET_NULL, null=True, blank=True)
    origin = models.CharField(max_length=800, blank=True)
    endpoint = models.CharField(max_length=800, blank=True)
    serial_number = models.CharField(max_length=120, blank=True)
    ticket = models.CharField(max_length=200, blank=True)
    purchased = models.DateField(null=True, blank=True)
    reference = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    actor = models.CharField(max_length=200)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created", "-pk"]
        constraints = [models.CheckConstraint(condition=models.Q(quantity__gt=0), name="hwstock_positive_movement")]


class CatalogPhoto(models.Model):
    """Two optional views of a part, shared across every asset and bin.

    Keep image bytes out of HardwarePart queries. PostgreSQL transactions and
    backups cover both renditions, including removal and replacement.
    """

    part = models.ForeignKey(HardwarePart, on_delete=models.CASCADE, related_name="photos")
    slot = models.PositiveSmallIntegerField()
    image = models.BinaryField()
    thumbnail = models.BinaryField()

    class Meta:
        ordering = ["slot"]
        constraints = [
            models.UniqueConstraint(fields=["part", "slot"], name="hwstock_photo_slot"),
            models.CheckConstraint(condition=models.Q(slot__in=[1, 2]), name="hwstock_photo_range"),
        ]
