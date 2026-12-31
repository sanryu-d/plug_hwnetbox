"""Keep native NetBox dependencies at this boundary. Fail closed on unsafe removal."""
from django.core.exceptions import PermissionDenied
from dcim.models import Module, ModuleBay, ModuleType


def require(user, permission, obj=None):
    if not user.has_perm(permission, obj):
        raise PermissionDenied


def check_identity(serial, tag):
    if serial and Module.objects.filter(serial__iexact=serial).exists():
        raise ValueError("This serial is already installed in NetBox.")
    if tag and Module.objects.filter(asset_tag__iexact=tag).exists():
        raise ValueError("This asset tag is already installed in NetBox.")


def install(user, asset, device, bay, module_type):
    require(user, "dcim.add_module")
    if not device or not bay:
        raise ValueError("Select the target device and a free module bay.")
    require(user, "dcim.view_device", device)
    require(user, "dcim.view_modulebay", bay)
    bay = ModuleBay.objects.select_for_update().get(pk=bay.pk)
    if not bay.enabled or bay.device_id != device.pk or Module.objects.filter(module_bay=bay).exists():
        raise ValueError("Select an enabled, empty bay on the selected device.")
    part = asset.part
    if part.module_type_id and module_type and module_type.pk != part.module_type_id:
        raise ValueError("Choose the module type linked to this part.")
    chosen = part.module_type or module_type
    if not chosen:
        raise ValueError("Select a module type.")
    require(user, "dcim.view_moduletype", chosen)
    chosen = ModuleType.objects.select_for_update().get(pk=chosen.pk)
    if part.manufacturer_id and chosen.manufacturer_id != part.manufacturer_id:
        raise ValueError("Manufacturer mismatch.")
    if part.part_number and chosen.part_number and part.part_number != chosen.part_number:
        raise ValueError("Part number mismatch.")
    check_identity(asset.serial_number, asset.asset_tag)
    module = Module(device=device, module_bay=bay, module_type=chosen,
                    serial=asset.serial_number, asset_tag=asset.asset_tag or None)
    module.full_clean()
    module.save()
    require(user, "dcim.add_module", module)
    asset.module = module
    asset.device = device
    asset.site = device.site
    asset.location = None


def uninstall(user, asset):
    """Lock and inspect the module. The caller clears the protected link before deletion."""
    module = Module.objects.select_for_update().get(pk=asset.module_id)
    require(user, "dcim.delete_module", module)
    if (module.device_id != asset.device_id or module.serial != asset.serial_number
            or (module.asset_tag or "") != asset.asset_tag):
        raise ValueError("The native module changed. Review the device and identifiers first.")
    # Do not let Django cascade into interfaces, ports, nested bays or future component models.
    for rel in module._meta.get_fields(include_hidden=True):
        if not rel.auto_created or not rel.is_relation or rel.concrete or not rel.related_model:
            continue
        if rel.related_model is type(asset):
            continue
        if rel.one_to_many or rel.one_to_one:
            if rel.related_model._base_manager.filter(**{rel.field.name: module}).exists():
                raise ValueError(f"Removal blocked by {rel.related_model._meta.verbose_name}. Review it in NetBox.")
    if (module.tags.exists() or module.custom_field_data or module.comments or module.description
            or getattr(module, "owner_id", None)):

        raise ValueError("Review module metadata before removing it.")
    # The asset protects its module until the transition has been validated.
    return module
