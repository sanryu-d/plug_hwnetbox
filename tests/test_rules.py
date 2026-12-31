import importlib.util
import pathlib
import unittest

spec = importlib.util.spec_from_file_location("stock_rules", pathlib.Path(__file__).parents[1] / "netbox_hardware_stock/rules.py")
rules = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rules)

class StockRulesTest(unittest.TestCase):
    def test_receive(self):
        rules.validate_movement("receive",20,None,1,1)
        self.assertEqual(rules.next_balance(0,20),20)
    def test_issue(self):
        rules.validate_movement("issue",2,1,None,None)
        self.assertEqual(rules.next_balance(20,-2),18)
    def test_transfer(self):
        rules.validate_movement("transfer",4,1,2,None)
        self.assertEqual(rules.next_balance(18,-4)+rules.next_balance(0,4),18)
    def test_recover(self):
        rules.validate_movement("recover",1,None,1,None)
    def test_adjustment(self):
        rules.validate_movement("adjust_in",1,None,1,None)
        rules.validate_movement("adjust_out",1,1,None,None)
    def test_invalid_movements(self):
        for args in [("receive",0,None,1,1),("receive",1,None,1,None),
                     ("issue",1,None,None,None),("transfer",1,1,1,None),
                     ("transfer",1,1,None,None),("issue",1,1,2,None),
                     ("recover",1,None,1,1),("bad",1,1,2,None)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                rules.validate_movement(*args)
    def test_negative_balance(self):
        with self.assertRaises(ValueError): rules.next_balance(4,-5)
    def test_overflow(self):
        with self.assertRaises(ValueError): rules.next_balance(2147483647,1)
    def test_status(self):
        for qty, minimum, expected in [(0,2,"Out of Stock"),(0,0,"Out of Stock"),(1,2,"Low Stock"),(2,2,"Available")]:
            self.assertEqual(rules.stock_status(qty,minimum),expected)

    def test_serial_normalization(self):
        for value in ("N/A", "unknown", "00000", "To Be Filled By O.E.M.", "not specified"):
            self.assertEqual(rules.normalize_serial(value), "")
        self.assertEqual(rules.normalize_serial(" 01-SN-A "), "01-SN-A")
