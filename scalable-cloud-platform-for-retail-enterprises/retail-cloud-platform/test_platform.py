import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor

from database import Database, NotFound, OutOfStock


class TestPlatform(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.db = Database(os.path.join(self.dir.name, "t.db"))
        self.store = self.db.create_store("A")["id"]
        self.item = self.db.add_product(self.store, "Pen", 2.5, 10)["id"]

    def tearDown(self):
        self.dir.cleanup()

    def test_order_updates_report(self):
        self.db.place_order(self.store, self.item, 4)
        self.assertEqual(self.db.report(self.store)["revenue"], 10.0)

    def test_no_overselling(self):
        def buy(_):
            try:
                self.db.place_order(self.store, self.item, 1)
                return 1
            except OutOfStock:
                return 0
        with ThreadPoolExecutor(8) as pool:
            self.assertEqual(sum(pool.map(buy, range(30))), 10)

    def test_stores_are_isolated(self):
        other = self.db.create_store("B")["id"]
        with self.assertRaises(NotFound):
            self.db.place_order(other, self.item, 1)
        self.assertEqual(self.db.products(self.store)[0]["stock"], 10)


if __name__ == "__main__":
    unittest.main()
