from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("netbox_hardware_stock", "0004_lifecycle")]
    operations = [
        migrations.CreateModel(
            name="CatalogPhoto",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("slot", models.PositiveSmallIntegerField()),
                ("image", models.BinaryField()),
                ("thumbnail", models.BinaryField()),
                ("part", models.ForeignKey(to="netbox_hardware_stock.hardwarepart", on_delete=models.CASCADE,
                                          related_name="photos")),
            ],
            options={
                "ordering": ["slot"],
                "constraints": [
                    models.UniqueConstraint(fields=["part", "slot"], name="hwstock_photo_slot"),
                    models.CheckConstraint(condition=models.Q(slot__in=[1, 2]), name="hwstock_photo_range"),
                ],
            },
        ),
    ]
