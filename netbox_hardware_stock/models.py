from django.db import models

class HardwareCategory(models.Model):
    name = models.CharField(max_length=100, unique=True)
    def __str__(self): return self.name
    class Meta:
        ordering = ["name"]

class HardwarePart(models.Model):
    name = models.CharField(max_length=200, unique=True)
    category = models.ForeignKey(HardwareCategory, on_delete=models.PROTECT)
    manufacturer = models.ForeignKey("dcim.Manufacturer", blank=True, null=True, on_delete=models.PROTECT)
    part_number = models.CharField(max_length=120, blank=True)
    description = models.TextField(blank=True)
    compatibility = models.CharField(max_length=255, blank=True)
    def __str__(self): return self.name
    class Meta:
        ordering = ["name"]

class Supplier(models.Model):
    name = models.CharField(max_length=200, unique=True)
    description = models.TextField(blank=True)
    def __str__(self): return self.name
    class Meta:
        ordering = ["name"]

class StorageLocation(models.Model):
    site = models.ForeignKey("dcim.Site", on_delete=models.PROTECT)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    def __str__(self): return f"{self.site} / {self.name}"
    class Meta:
        ordering = ["site", "name"]
        constraints = [models.UniqueConstraint(fields=["site", "name"], name="hwstock_unique_location")]

class StockLevel(models.Model):
    part = models.ForeignKey(HardwarePart, on_delete=models.PROTECT)
    location = models.ForeignKey(StorageLocation, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(default=0)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["part", "location"], name="hwstock_unique_balance")]

class StockTarget(models.Model):
    part = models.ForeignKey(HardwarePart, on_delete=models.PROTECT)
    site = models.ForeignKey("dcim.Site", on_delete=models.PROTECT)
    minimum = models.PositiveIntegerField(default=1)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["part", "site"], name="hwstock_unique_target")]

class StockMovement(models.Model):
    class Kind(models.TextChoices):
        RECEIVE = "receive", "Carico"
        ISSUE = "issue", "Scarico"
        TRANSFER = "transfer", "Trasferimento"
        RECOVER = "recover", "Recupero funzionante"
        ADJUST_IN = "adjust_in", "Rettifica +"
        ADJUST_OUT = "adjust_out", "Rettifica -"
    kind = models.CharField(max_length=20, choices=Kind.choices)
    part = models.ForeignKey(HardwarePart, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField()
    source = models.ForeignKey(StorageLocation, on_delete=models.PROTECT, null=True, blank=True, related_name="movements_out")
    destination = models.ForeignKey(StorageLocation, on_delete=models.PROTECT, null=True, blank=True, related_name="movements_in")
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, null=True, blank=True)
    device = models.ForeignKey("dcim.Device", on_delete=models.PROTECT, null=True, blank=True)
    reference = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    actor = models.CharField(max_length=200)
    created = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-created", "-pk"]
        constraints = [models.CheckConstraint(condition=models.Q(quantity__gt=0), name="hwstock_positive_movement")]
