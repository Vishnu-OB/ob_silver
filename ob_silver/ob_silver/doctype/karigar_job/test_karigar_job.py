# Copyright (c) 2026, vishnu and contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import flt, nowdate, nowtime

IGNORE_TEST_RECORD_DEPENDENCIES = [
	"Supplier",
	"Metal Type",
	"Jewellery Design",
	"Item",
	"Work Order",
	"Warehouse",
	"Stock Entry",
	"Purchase Invoice",
	"Jewellery Tag",
]


class TestKarigarJob(IntegrationTestCase):
	"""End-to-end lifecycle tests for Karigar Job."""

	def setUp(self):
		if not frappe.db.exists("Metal Type", "Silver"):
			frappe.get_doc({"doctype": "Metal Type", "metal_name": "Silver"}).insert(ignore_permissions=True)

		supp_group = "Karigar" if frappe.db.exists("Supplier Group", "Karigar") else (
			frappe.db.get_value("Supplier Group", {"is_group": 0}, "name") or "All Supplier Groups"
		)
		if not frappe.db.exists("Supplier", "_Test Karigar Goldsmith"):
			frappe.get_doc({
				"doctype": "Supplier",
				"supplier_name": "_Test Karigar Goldsmith",
				"supplier_group": supp_group,
				"is_karigar": 1,
			}).insert(ignore_permissions=True)
		self.karigar = "_Test Karigar Goldsmith"

		if not frappe.db.exists("Jewellery Design", "_TEST-DESIGN-SLV-01"):
			frappe.get_doc({
				"doctype": "Jewellery Design",
				"design_code": "_TEST-DESIGN-SLV-01",
				"design_name": "_Test Silver Anklet Design",
				"metal_type": "Silver",
				"default_touch": 92.5,
				"target_gross_weight": 50.0,
				"stone_weight": 2.0,
				"loss_tolerance_pct": 2.0,
				"karigar_instructions": "Smooth filigree clasp",
			}).insert(ignore_permissions=True)
		self.design = "_TEST-DESIGN-SLV-01"

		if not frappe.db.exists("Item", "_TEST-SLV-ANKLET"):
			frappe.get_doc({
				"doctype": "Item",
				"item_code": "_TEST-SLV-ANKLET",
				"item_name": "_Test Silver Anklet",
				"item_group": "Silver Jewellery" if frappe.db.exists("Item Group", "Silver Jewellery") else "All Item Groups",
				"stock_uom": "Nos" if frappe.db.exists("UOM", "Nos") else "Unit",
				"is_stock_item": 1,
				"is_jewellery_item": 1,
				"metal_type": "Silver",
				"jewellery_design": self.design,
			}).insert(ignore_permissions=True)
		self.finished_item = "_TEST-SLV-ANKLET"

		company = frappe.defaults.get_global_default("company")
		abbr = frappe.db.get_value("Company", company, "abbr") or "OB"
		self.issue_wh = f"Raw Metal & Stones - {abbr}"
		raw_item = frappe.db.get_value(
			"Item",
			{"item_group": "Bullion & Raw Metal", "metal_type": "Silver", "is_stock_item": 1, "disabled": 0},
			"name",
		) or "RAW-SILVER-999"

		# Ensure sufficient raw metal stock exists in Raw Metal & Stones
		if (frappe.db.get_value("Bin", {"item_code": raw_item, "warehouse": self.issue_wh}, "actual_qty") or 0) < 200.0:
			receipt = frappe.get_doc({
				"doctype": "Stock Entry",
				"stock_entry_type": "Material Receipt",
				"purpose": "Material Receipt",
				"company": company,
				"posting_date": nowdate(),
				"posting_time": "09:00:00",
				"set_posting_time": 1,
				"items": [{
					"item_code": raw_item,
					"qty": 500.0,
					"t_warehouse": self.issue_wh,
					"basic_rate": 0,
					"allow_zero_valuation_rate": 1,
				}],
			})
			receipt.flags.ignore_permissions = True
			receipt.flags.ignore_mandatory = True
			receipt.insert()
			receipt.submit()

	def _make_karigar_job(self, **kwargs):
		doc = frappe.get_doc({
			"doctype": "Karigar Job",
			"karigar": self.karigar,
			"metal_type": "Silver",
			"job_type": "New Making",
			"item_code": self.finished_item,
			"issued_gross_weight": 100.0,
			"loss_tolerance_pct": 2.0,
			**kwargs,
		})
		doc.insert(ignore_permissions=True)
		return doc

	def test_design_autofill_and_full_lifecycle(self):
		"""End-to-end: design link auto-fills touch/target net weight -> issue -> receive -> close."""
		design_doc = frappe.get_doc("Jewellery Design", self.design)
		self.assertEqual(flt(design_doc.target_net_weight, 3), 48.0)

		job = self._make_karigar_job(labour_charge=1250.0)
		self.assertEqual(job.jewellery_design, self.design)
		self.assertEqual(flt(job.issued_touch, 2), 92.5)
		self.assertEqual(flt(job.issued_fine_weight, 3), 92.5)
		self.assertEqual(job.status, "Draft")

		# 1. Issue metal
		job.issue_metal()
		job.reload()
		self.assertEqual(job.status, "Issued")
		self.assertTrue(job.issue_stock_entry)
		self.assertEqual(
			frappe.db.count("Metal Ledger Entry", {"voucher_type": "Karigar Job", "voucher_no": job.name, "direction": "Out"}),
			1,
		)

		# 2. Receive finished piece + scrap
		job.returned_piece_weight = 96.0
		job.returned_touch = 92.5
		job.scrap_dust_weight = 3.0
		job.scrap_touch = 80.0
		job.save(ignore_permissions=True)

		job.receive_piece()
		job.reload()
		self.assertEqual(job.status, "Received")
		self.assertTrue(job.receive_stock_entry)
		self.assertTrue(job.jewellery_tag)
		self.assertTrue(job.labour_purchase_invoice)

		tag = frappe.get_doc("Jewellery Tag", job.jewellery_tag)
		self.assertEqual(tag.tag_status, "QC Hold")
		self.assertEqual(tag.source_doctype, "Karigar Job")
		self.assertEqual(tag.source_docname, job.name)
		self.assertEqual(
			frappe.db.count("Metal Ledger Entry", {"voucher_type": "Karigar Job", "voucher_no": job.name, "direction": "In"}),
			1,
		)

		# 3. Close job
		job.close_job()
		job.reload()
		self.assertEqual(job.status, "Closed")

	def test_cancel_reverses_stock_and_mle(self):
		"""cancel_job() cancels stock entries, deletes MLEs, and scraps tag."""
		job = self._make_karigar_job()
		job.issue_metal()
		job.reload()
		job.returned_piece_weight = 96.0
		job.returned_touch = 92.5
		job.scrap_dust_weight = 3.0
		job.scrap_touch = 80.0
		job.save(ignore_permissions=True)
		job.receive_piece()
		job.reload()

		job.cancel_job()
		job.reload()
		self.assertEqual(job.status, "Cancelled")
		self.assertEqual(frappe.db.get_value("Stock Entry", job.issue_stock_entry, "docstatus"), 2)
		self.assertEqual(frappe.db.get_value("Stock Entry", job.receive_stock_entry, "docstatus"), 2)
		self.assertEqual(frappe.db.get_value("Jewellery Tag", job.jewellery_tag, "tag_status"), "Scrap")
		self.assertEqual(
			frappe.db.count("Metal Ledger Entry", {"voucher_type": "Karigar Job", "voucher_no": job.name}),
			0,
		)

	def test_variance_tolerance_guard(self):
		"""validate() throws when fine variance exceeds tolerance without supervisor approval."""
		job = self._make_karigar_job(issued_gross_weight=100.0, loss_tolerance_pct=1.0)
		job.db_set("status", "Received")
		job.reload()

		job.returned_piece_weight = 1.0
		job.returned_touch = 92.5
		job.scrap_dust_weight = 0.0
		job.scrap_touch = 0.0

		with self.assertRaises(frappe.ValidationError):
			job.save(ignore_permissions=True)
