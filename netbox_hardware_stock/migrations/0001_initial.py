from django.db import migrations, models
import django.db.models.deletion as deletion

def id_field():
    return ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID"))
def fk(target, **kw):
    return models.ForeignKey(to=target, on_delete=deletion.PROTECT, **kw)
def text(max_length, **kw):
    return models.CharField(max_length=max_length, **kw)
def description():
    return models.TextField(blank=True)

class Migration(migrations.Migration):
    initial = True
    dependencies = [("dcim", "0001_initial")]
    operations = [
        migrations.CreateModel(name="HardwareCategory",fields=[id_field(),("name",text(100,unique=True))],options={"ordering":["name"]}),
        migrations.CreateModel(name="HardwarePart",fields=[
            id_field(),("name",text(200,unique=True)),("part_number",text(120,blank=True)),
            ("description",description()),("compatibility",text(255,blank=True)),
            ("category",fk("netbox_hardware_stock.hardwarecategory")),
            ("manufacturer",fk("dcim.manufacturer",blank=True,null=True))],options={"ordering":["name"]}),
        migrations.CreateModel(name="Supplier",fields=[id_field(),("name",text(200,unique=True)),("description",description())],options={"ordering":["name"]}),
        migrations.CreateModel(name="StorageLocation",fields=[id_field(),("site",fk("dcim.site")),
            ("name",text(200)),("description",description())],options={"ordering":["site","name"],
            "constraints":[models.UniqueConstraint(fields=["site","name"],name="hwstock_unique_location")]}),
        migrations.CreateModel(name="StockLevel",fields=[id_field(),("part",fk("netbox_hardware_stock.hardwarepart")),
            ("location",fk("netbox_hardware_stock.storagelocation")),("quantity",models.PositiveIntegerField(default=0))],
            options={"constraints":[models.UniqueConstraint(fields=["part","location"],name="hwstock_unique_balance")]}),
        migrations.CreateModel(name="StockTarget",fields=[id_field(),("part",fk("netbox_hardware_stock.hardwarepart")),
            ("site",fk("dcim.site")),("minimum",models.PositiveIntegerField(default=1))],
            options={"constraints":[models.UniqueConstraint(fields=["part","site"],name="hwstock_unique_target")]}),
        migrations.CreateModel(name="StockMovement",fields=[id_field(),
            ("kind",text(20,choices=[("receive","Carico"),("issue","Scarico"),("transfer","Trasferimento"),("recover","Recupero funzionante"),("adjust_in","Rettifica +"),("adjust_out","Rettifica -")])),
            ("part",fk("netbox_hardware_stock.hardwarepart")),("quantity",models.PositiveIntegerField()),
            ("source",fk("netbox_hardware_stock.storagelocation",null=True,blank=True,related_name="movements_out")),
            ("destination",fk("netbox_hardware_stock.storagelocation",null=True,blank=True,related_name="movements_in")),
            ("supplier",fk("netbox_hardware_stock.supplier",null=True,blank=True)),
            ("device",fk("dcim.device",null=True,blank=True)),("reference",text(200,blank=True)),
            ("description",description()),("actor",text(200)),("created",models.DateTimeField(auto_now_add=True))],
            options={"ordering":["-created","-pk"],"constraints":[models.CheckConstraint(condition=models.Q(quantity__gt=0),name="hwstock_positive_movement")]}),
    ]
