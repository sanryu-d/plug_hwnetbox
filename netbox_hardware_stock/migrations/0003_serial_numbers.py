from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("netbox_hardware_stock", "0002_inventory_roles")]
    operations = [
        migrations.AddField("stockmovement", "serial_number", models.CharField(max_length=120, blank=True)),
        migrations.AlterField("stockmovement", "kind", models.CharField(max_length=20, choices=[
            ("identify", "Assegnazione seriale"), ("receive", "Carico"), ("issue", "Scarico"),
            ("transfer", "Trasferimento"), ("recover", "Recupero funzionante"),
            ("adjust_in", "Rettifica +"), ("adjust_out", "Rettifica -"),
        ])),
    ]
