from netbox.plugins import PluginMenu, PluginMenuItem
menu = PluginMenu(label="Hardware Stock", groups=(
    ("Magazzino", (
        PluginMenuItem(link="plugins:netbox_hardware_stock:dashboard", link_text="Magazzino"),
        PluginMenuItem(link="plugins:netbox_hardware_stock:movement", link_text="Nuovo movimento"),
        PluginMenuItem(link="plugins:netbox_hardware_stock:history", link_text="Storico movimenti"),
    )),
), icon_class="mdi mdi-warehouse")
