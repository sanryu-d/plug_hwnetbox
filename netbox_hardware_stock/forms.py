from django import forms
from .models import HardwareCategory, HardwarePart, Supplier, StorageLocation, StockTarget, StockMovement
from .rules import validate_movement

class StyledForm:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-select" if isinstance(field.widget, forms.Select) else "form-control"

class CategoryForm(StyledForm, forms.ModelForm):
    class Meta:
        model = HardwareCategory
        fields = ["name"]

class PartForm(StyledForm, forms.ModelForm):
    class Meta:
        model = HardwarePart
        fields = ["name","category","manufacturer","part_number","description","compatibility"]

class SupplierForm(StyledForm, forms.ModelForm):
    class Meta:
        model = Supplier
        fields = ["name","description"]

class LocationForm(StyledForm, forms.ModelForm):
    class Meta:
        model = StorageLocation
        fields = ["site","name","description"]

class TargetForm(StyledForm, forms.ModelForm):
    class Meta:
        model = StockTarget
        fields = ["part","site","minimum"]

class MovementForm(StyledForm, forms.ModelForm):
    class Meta:
        model = StockMovement
        fields = ["kind","part","quantity","source","destination","supplier","device","reference","description"]
        labels = {"kind":"Operazione","part":"Hardware","quantity":"Quantità","source":"Origine",
                  "destination":"Destinazione","supplier":"Fornitore","device":"Server (facoltativo)",
                  "reference":"Riferimento ordine / ticket","description":"Descrizione"}
    def clean(self):
        data = super().clean()
        if self.errors:
            return data
        try:
            validate_movement(data["kind"], data["quantity"], getattr(data["source"],"pk",None),
                              getattr(data["destination"],"pk",None), getattr(data["supplier"],"pk",None))
        except ValueError as exc:
            raise forms.ValidationError(str(exc)) from exc
        return data
