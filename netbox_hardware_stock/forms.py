"""Validate input and limit selectable objects to the current user's scope."""

from django import forms
from dcim.models import Device, Manufacturer, ModuleBay, ModuleType, Site
from .access import allowed
from .photos import CatalogImageField
from .models import HardwareAsset, HardwarePart, StorageLocation, StockMovement, StockTarget, Supplier
from .services import TRANSITIONS


class Styled:
    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if user and isinstance(field, forms.ModelChoiceField):
                field.queryset = allowed(field.queryset, user)
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs["class"] = "form-check-input"
            else:
                widget.attrs["class"] = "form-select" if isinstance(widget, forms.Select) else "form-control"
            if isinstance(widget, forms.Textarea):
                widget.attrs["rows"] = 2


class PartForm(Styled, forms.ModelForm):
    photo_1 = CatalogImageField(label="Model photo 1")
    remove_1 = forms.BooleanField(label="Remove photo 1", required=False)
    photo_2 = CatalogImageField(label="Model photo 2")
    remove_2 = forms.BooleanField(label="Remove photo 2", required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        slots = set(self.instance.photos.values_list("slot", flat=True)) if self.instance.pk else set()
        for slot in (1, 2):
            if slot not in slots:
                del self.fields[f"remove_{slot}"]

    def clean(self):
        data = super().clean()
        for slot in (1, 2):
            if data.get(f"photo_{slot}") and data.get(f"remove_{slot}"):
                self.add_error(f"photo_{slot}", "Choose either replacement or removal.")
        return data

    def save_photos(self):
        """Apply explicit edits only, in the same transaction as the catalog item."""
        for slot in (1, 2):
            image = self.cleaned_data.get(f"photo_{slot}")
            if image:
                self.instance.photos.update_or_create(slot=slot, defaults=image)
            elif self.cleaned_data.get(f"remove_{slot}"):
                self.instance.photos.filter(slot=slot).delete()

    class Meta:
        model = HardwarePart
        fields = ["name", "category", "manufacturer", "part_number", "module_type", "serialized",
                  "description", "compatibility"]
        help_texts = {"serialized": "Require an individual asset for each new receipt.",
                      "module_type": "Optional. Use the same manufacturer and part number as in DCIM."}


class SupplierForm(Styled, forms.ModelForm):
    class Meta:
        model = Supplier
        fields = ["name", "description"]


class LocationForm(Styled, forms.ModelForm):
    class Meta:
        model = StorageLocation
        fields = ["site", "location", "name", "description"]
        labels = {"location": "NetBox location", "name": "Bin / shelf / drawer"}


class TargetForm(Styled, forms.ModelForm):
    class Meta:
        model = StockTarget
        fields = ["part", "site", "minimum", "notify"]


class IdentityFields(forms.Form):
    serial_number = forms.CharField(max_length=50, required=False, help_text="A serial or asset tag creates one tracked unit.")
    asset_tag = forms.CharField(max_length=50, required=False)
    purchased = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    reference = forms.CharField(label="Order reference", max_length=200, required=False)
    condition = forms.ChoiceField(choices=[("good", "Good"), ("new", "New"), ("used", "Used")], initial="good")
    notes = forms.CharField(widget=forms.Textarea, required=False)
    description = forms.CharField(label="Reason / description", widget=forms.Textarea, required=False)
    ticket = forms.CharField(max_length=200, required=False)


class IdentifyForm(Styled, IdentityFields):
    pass


class MovementForm(Styled, IdentityFields):
    kind = forms.ChoiceField(choices=[(k.value, k.label) for k in StockMovement.Kind
        if k.value in {"receive", "issue", "transfer", "recover", "adjust_in", "adjust_out"}],
        help_text="For receipts select a supplier and destination. Use the asset page to move tracked units.")
    part = forms.ModelChoiceField(HardwarePart.objects.all())
    quantity = forms.IntegerField(min_value=1, max_value=2147483647, initial=1)
    source = forms.ModelChoiceField(StorageLocation.objects.all(), required=False)
    destination = forms.ModelChoiceField(StorageLocation.objects.all(), required=False)
    supplier = forms.ModelChoiceField(Supplier.objects.all(), label="Purchased from", required=False)
    track = forms.BooleanField(label="Track as an individual asset even without a serial", required=False)
    field_order = ["kind", "part", "quantity", "source", "destination", "supplier", "reference",
                   "purchased", "track", "serial_number", "asset_tag", "condition", "notes", "description", "ticket"]


class TransitionForm(Styled, forms.Form):
    kind = forms.ChoiceField()
    destination = forms.ModelChoiceField(StorageLocation.objects.all(), required=False)
    device = forms.ModelChoiceField(Device.objects.all(), required=False)
    module_bay = forms.ModelChoiceField(ModuleBay.objects.filter(
        enabled=True, installed_module__isnull=True).select_related("device"), required=False)
    module_type = forms.ModelChoiceField(ModuleType.objects.all(), required=False)
    description = forms.CharField(label="Reason", widget=forms.Textarea)
    ticket = forms.CharField(max_length=200, required=False)

    def __init__(self, *args, asset, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["kind"].choices = [(k.value, k.label) for k in TRANSITIONS[asset.state]]
        self.fields["destination"].help_text = "Required for transfers, transit, returns and removing a faulty module."
        self.fields["module_bay"].help_text = "Choose a free slot on the selected device for installation only."
        self.fields["module_bay"].label_from_instance = lambda b: f"{b.device} / {b.name}"
        if asset.part.module_type_id:
            del self.fields["module_type"]
        if StockMovement.Kind.INSTALL not in TRANSITIONS[asset.state]:
            for field in ("device", "module_bay", "module_type"):
                self.fields.pop(field, None)


class StockFilter(Styled, forms.Form):
    name = forms.CharField(required=False)
    manufacturer = forms.ModelChoiceField(Manufacturer.objects.all(), required=False, empty_label="All")
    category = forms.ChoiceField(required=False)
    part_number = forms.CharField(required=False)
    serial = forms.CharField(label="Serial number", required=False)
    supplier = forms.ModelChoiceField(Supplier.objects.all(), label="Purchased from", required=False, empty_label="All")
    site = forms.ModelChoiceField(Site.objects.all(), required=False, empty_label="All")
    status = forms.ChoiceField(required=False, choices=[("", "All"), ("zero", "Out of Stock"),
                                                       ("low", "Low Stock"), ("ok", "Available")])

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, user=user, **kwargs)
        names = allowed(HardwarePart.objects.all(), user).order_by("category").values_list("category", flat=True).distinct()
        self.fields["category"].choices = [("", "All")] + [(x, x) for x in names if x]
