from django.db import migrations, models
from django.utils.text import slugify


def migrate_roles(apps, schema_editor):
    Role = apps.get_model("dcim", "InventoryItemRole")
    Category = apps.get_model("netbox_hardware_stock", "HardwareCategory")
    Part = apps.get_model("netbox_hardware_stock", "HardwarePart")
    demo = {"DEMO Memoria": "RAM", "DEMO Storage": "Storage",
            "DEMO Alimentazione": "PSU", "DEMO Rete": "Rete"}
    for category in Category.objects.all():
        name = demo.get(category.name, category.name)
        role = Role.objects.filter(name__iexact=name).first()
        if not role:
            base = slugify(name)[:90] or "hardware"
            slug = base
            index = 1
            while Role.objects.filter(slug=slug).exists():
                index += 1
                slug = f"{base}-{index}"
            role = Role.objects.create(name=name, slug=slug)
        Part.objects.filter(category=category).update(role=role)
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")


def restore_categories(apps, schema_editor):
    Category = apps.get_model("netbox_hardware_stock", "HardwareCategory")
    Part = apps.get_model("netbox_hardware_stock", "HardwarePart")
    for part in Part.objects.select_related("role"):
        part.category, _ = Category.objects.get_or_create(name=part.role.name)
        part.save(update_fields=["category"])
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")


class Migration(migrations.Migration):
    dependencies = [
        ("netbox_hardware_stock", "0001_initial"),
        ("dcim", "0224_add_comments_to_organizationalmodel"),
    ]
    operations = [
        migrations.AddField("hardwarepart", "role", models.ForeignKey(
            to="dcim.inventoryitemrole", on_delete=models.PROTECT, null=True)),
        migrations.AlterField("hardwarepart", "category", models.ForeignKey(
            to="netbox_hardware_stock.hardwarecategory", on_delete=models.PROTECT, null=True)),
        migrations.RunPython(migrate_roles, restore_categories),
        migrations.AlterField("hardwarepart", "role", models.ForeignKey(
            to="dcim.inventoryitemrole", on_delete=models.PROTECT)),
        migrations.RemoveField("hardwarepart", "category"),
        migrations.DeleteModel("HardwareCategory"),
    ]
