from django.test import TestCase
from dcim.models import Site
from ..models import HardwareCategory, HardwarePart, StockLevel, StockTarget, StockMovement, StorageLocation, Supplier
from ..services import record_movement

class MovementIntegrationTest(TestCase):
    def setUp(self):
        self.site_a = Site.objects.create(name="Stock test A",slug="stock-test-a")
        self.site_b = Site.objects.create(name="Stock test B",slug="stock-test-b")
        self.a = StorageLocation.objects.create(site=self.site_a,name="Scaffale A")
        self.b = StorageLocation.objects.create(site=self.site_b,name="Scaffale B")
        category = HardwareCategory.objects.create(name="SSD")
        self.part = HardwarePart.objects.create(category=category,name="SSD test")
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
        self.assertEqual(StockMovement.objects.count(),4)
    def test_insufficient_transfer_rolls_back(self):
        self.move("receive",2,destination=self.a,supplier=self.supplier)
        with self.assertRaises(ValueError):
            self.move("transfer",3,source=self.a,destination=self.b)
        self.assertEqual(self.balance(self.a),2)
        self.assertFalse(StockLevel.objects.filter(location=self.b).exists())
        self.assertEqual(StockMovement.objects.count(),1)
    def test_recovery(self):
        self.move("recover",3,destination=self.a,description="Server dismesso")
        self.assertEqual(self.balance(self.a),3)
