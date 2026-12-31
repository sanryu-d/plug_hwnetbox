"""Only expose menu entries for which the user has the primary permission."""

from netbox.plugins import PluginMenu, PluginMenuItem

def link(name, text, action):
    return PluginMenuItem(link=f"plugins:netbox_hardware_stock:{name}", link_text=text,
                          permissions=[f"netbox_hardware_stock.{action}"])

menu = PluginMenu(label="Hardware Stock", groups=(
    ("Inventory", (
        link("dashboard", "Dashboard", "view_stocklevel"),
        link("stock", "Stock", "view_stocklevel"),
        link("parts", "Hardware Catalog", "view_hardwarepart"),
        link("assets", "Hardware Assets", "view_hardwareasset"),
        link("low", "Low Stock", "view_stocktarget"),
        link("history", "Movements", "view_stockmovement"),
        link("suppliers", "Suppliers", "view_supplier"),
        link("locations", "Storage Locations", "view_storagelocation"),
    )),
), icon_class="mdi mdi-warehouse")
