from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError, PermissionDenied
from django.test import RequestFactory
from unittest.mock import patch
from ..services import transition, identify_unit
from ..models import HardwareAsset, HardwarePart
from django.test import TestCase
from dcim.models import Site, ModuleType, Manufacturer
from ..models import StockLevel, StockTarget, StockMovement, StorageLocation, Supplier
from ..services import record_movement

class MovementIntegrationTest(TestCase):
    def setUp(self):
        self.site_a = Site.objects.create(name="Stock test A",slug="stock-test-a")
        self.site_b = Site.objects.create(name="Stock test B",slug="stock-test-b")
        self.a = StorageLocation.objects.create(site=self.site_a,name="Scaffale A")
        self.b = StorageLocation.objects.create(site=self.site_b,name="Scaffale B")
        self.brand = Manufacturer.objects.create(name="Test Brand", slug="test-brand")
        self.native = ModuleType.objects.create(manufacturer=self.brand, model="Test SSD")
        self.part = HardwarePart.objects.create(category="SSD", manufacturer=self.brand, name="SSD test",
                                               module_type=self.native, part_number="PN-900")
        self.user = get_user_model().objects.create_superuser(username="test-hw-superuser", password=None)
        self.supplier = Supplier.objects.create(name="Supplier test")
    def move(self,kind,qty,**kw):
        return record_movement(actor="test",kind=kind,part=self.part,quantity=qty,**kw)
    def balance(self,location):
        return StockLevel.objects.get(part=self.part,location=location).quantity
    def test_receipt_issue_transfer_and_zero(self):
        self.move("receive",20,destination=self.a,supplier=self.supplier)
        self.move("issue",2,source=self.a)
        self.move("transfer",5,source=self.a,destination=self.b)
        self.assertEqual((self.balance(self.a),self.balance(self.b)),(13,5))
        self.move("issue",13,source=self.a)
        self.assertEqual(self.balance(self.a),0)
        self.assertTrue(StockTarget.objects.filter(site=self.site_a,part=self.part).exists())
        self.assertEqual(StockMovement.objects.filter(part=self.part).count(),4)
    def test_insufficient_transfer_rolls_back(self):
        self.move("receive",2,destination=self.a,supplier=self.supplier)
        with self.assertRaises(ValueError):
            self.move("transfer",3,source=self.a,destination=self.b)
        self.assertEqual(self.balance(self.a),2)
        self.assertFalse(StockLevel.objects.filter(location=self.b).exists())
        self.assertEqual(StockMovement.objects.filter(part=self.part).count(),1)
    def test_recovery(self):
        self.move("recover",3,destination=self.a,description="Server dismesso")
        self.assertEqual(self.balance(self.a),3)

    def receive(self, serial="S1"):
        return self.move("receive", 1, destination=self.a, supplier=self.supplier,
                         serial_number=serial, track=True).asset

    def change(self, asset, kind, **kwargs):
        return transition(user=self.user, asset=asset, kind=kind, description="Test", **kwargs)

    def test_identity_filters(self):
        from ..views import dashboard
        self.move("receive", 3, destination=self.a, supplier=self.supplier)
        other = Supplier.objects.create(name="Other test")
        self.move("receive", 4, destination=self.a, supplier=other)
        self.move("transfer", 4, source=self.a, destination=self.b)
        level = StockLevel.objects.get(part=self.part, location=self.b)
        identify_unit(actor="test", level=level, supplier=other, serial_number="XYZ")
        self.assertEqual(self.balance(self.b), 4)
        with self.assertRaises(ValueError):
            identify_unit(actor="test", level=level, supplier=other, serial_number="XYZ2")
        filters = {"name":"ssd", "part_number":"900", "manufacturer":self.brand.pk,
                   "category":"SSD", "supplier":other.pk, "serial":"xy", "site":self.site_b.pk}
        def fetch():
            request = RequestFactory().get("/", filters)
            request.user = self.user
            with patch("netbox_hardware_stock.views.render", side_effect=lambda r,t,ctx: ctx):
                return dashboard(request)["total"]
        self.assertEqual(fetch(), 1)
        filters["supplier"] = self.supplier.pk
        self.assertEqual(fetch(), 0)
        del filters["serial"]
        self.assertEqual(fetch(), 3)

    def test_serial_and_unavailable(self):
        asset = self.receive()
        with self.assertRaises(ValidationError):
            self.receive("s1")
        with self.assertRaises(ValueError):
            self.move("issue", 1, source=self.a)
        self.change(asset, "reserve")
        self.assertEqual(self.balance(self.a), 0)
        with self.assertRaises(ValueError):
            self.change(asset, "reserve")
        self.change(asset, "ship", destination=self.b)
        self.change(asset, "return", destination=self.b)
        self.assertEqual(self.balance(self.b), 1)
        self.change(asset, "fault")
        self.change(asset, "rma")
        self.change(asset, "retire")
        self.assertEqual(self.balance(self.b), 0)
        self.assertEqual(self.receive("N/A").serial_number, "")
        self.assertEqual(self.receive("N/A").serial_number, "")

    def test_alert_dedup(self):
        asset = self.receive()
        self.change(asset, "reserve")
        target = StockTarget.objects.get(part=self.part, site=self.site_a)
        first = target.alert_since
        self.assertIsNotNone(first)
        self.change(asset, "fault")
        target.refresh_from_db()
        self.assertEqual(target.alert_since, first)
        self.change(asset, "return", destination=self.a)
        target.refresh_from_db()
        self.assertIsNone(target.alert_since)

    def test_permission_denied(self):
        asset = self.receive()
        user = get_user_model().objects.create_user(username="denied-test")
        with self.assertRaises(PermissionDenied):
            transition(user=user, asset=asset, kind="reserve", description="Test")
        self.assertEqual(self.balance(self.a), 1)

    def test_native_lifecycle(self):
        from dcim.models import Device, DeviceType, DeviceRole, ModuleBay, Module, Interface
        chassis = DeviceType.objects.create(manufacturer=self.brand, model="Test chassis", slug="hw-test")
        role = DeviceRole.objects.create(name="HW test role", slug="hw-test-role")
        server = Device.objects.create(name="HW-test", device_type=chassis, role=role, site=self.site_a)
        bay = ModuleBay.objects.create(device=server, name="Disk 1")
        asset, other = self.receive("D1"), self.receive("D2")
        uid = asset.uid
        self.change(asset, "install", device=server, module_bay=bay)
        module = Module.objects.get(module_bay=bay)
        self.assertEqual((module.serial, module.module_type), ("D1", self.native))
        with self.assertRaises((ValueError, ValidationError)):
            self.change(other, "install", device=server, module_bay=bay)
        self.assertEqual(self.balance(self.a), 1)
        interface = Interface.objects.create(device=server, module=module, name="test0", type="1000base-t")
        with self.assertRaises(ValueError):
            self.change(asset, "return", destination=self.a)
        self.assertTrue(Interface.objects.filter(pk=interface.pk).exists())
        interface.delete()
        self.change(asset, "return", destination=self.a)
        asset.refresh_from_db()
        self.assertEqual(asset.uid, uid)
        self.assertIsNone(asset.module)
        self.assertEqual(self.balance(self.a), 2)
        self.assertFalse(Module.objects.filter(pk=module.pk).exists())
        self.change(asset, "install", device=server, module_bay=bay)
        self.assertEqual(asset.stockmovement_set.count(), 4)

    def test_asset_forms(self):
        from ..forms import TransitionForm, MovementForm
        asset = self.receive()
        form = TransitionForm({"kind":"reserve", "description":"Job 1"}, asset=asset, user=self.user)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertNotIn("module_type", form.fields)
        form = MovementForm({"kind":"receive","part":self.part.pk,"quantity":1,"destination":self.a.pk,
                             "supplier":self.supplier.pk,"condition":"good"}, user=self.user)
        self.assertTrue(form.is_valid(), form.errors)

    def test_incompatible_bay(self):
        from dcim.models import Device, DeviceType, DeviceRole, ModuleBay, ModuleBayType
        chassis = DeviceType.objects.create(manufacturer=self.brand, model="Test chassis", slug="hw-test")
        role = DeviceRole.objects.create(name="HW test role", slug="hw-test-role")
        server = Device.objects.create(name="HW-test", device_type=chassis, role=role, site=self.site_a)
        bay = ModuleBay.objects.create(device=server, name="Bay A")
        bay.module_bay_types.add(ModuleBayType.objects.create(name="Test DIMM", slug="test-dimm"))
        self.native.module_bay_types.add(ModuleBayType.objects.create(name="Test PCIe", slug="test-pcie"))
        asset = self.receive()
        with self.assertRaises(ValidationError):
            self.change(asset, "install", device=server, module_bay=bay)
        self.assertEqual(self.balance(self.a), 1)
