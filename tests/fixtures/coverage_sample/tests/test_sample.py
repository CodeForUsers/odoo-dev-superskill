from odoo.tests.common import TransactionCase


class TestCoverageSample(TransactionCase):
    def test_create(self):
        record = self.env["coverage.sample"].create({"name": "Sample"})
        self.assertTrue(record.exists())

    def test_read(self):
        record = self.env["coverage.sample"].create({"name": "Sample"})
        self.assertEqual(record.name, "Sample")

    def test_write(self):
        record = self.env["coverage.sample"].create({"name": "Sample"})
        record.write({"name": "Updated"})
        self.assertEqual(record.name, "Updated")
