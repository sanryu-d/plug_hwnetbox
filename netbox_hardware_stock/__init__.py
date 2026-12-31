from netbox.plugins import PluginConfig

class HardwareStockConfig(PluginConfig):
    name = "netbox_hardware_stock"
    verbose_name = "Hardware Stock"
    description = "Datacenter spare parts and stock movements"
    version = "0.1.0"
    base_url = "hardware-stock"
    default_auto_field = "django.db.models.BigAutoField"
    min_version = "4.7.0"
    max_version = "4.7.99"

config = HardwareStockConfig
