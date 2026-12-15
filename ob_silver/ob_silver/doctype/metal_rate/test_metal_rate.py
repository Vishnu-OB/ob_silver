# Copyright (c) 2026, vishnu and contributors
# For license information, please see license.txt

from types import SimpleNamespace

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import flt, now_datetime, nowdate

from ob_silver.jewellery_logic import validate_jewellery_document

IGNORE_TEST_RECORD_DEPENDENCIES = [
	"Customer",
	"Supplier",
	"Metal Type",
	"Metal Rate",
	"Item",
	"Sales Order",
	"Delivery Note",
	"Sales Invoice",
	"POS Invoice",
	"POS Closing Entry",
	"Jewellery Tag",
	"Old Metal Intake",
	"Metal Rate Fixing",
	"Retail Settlement",
]


class TestJewelleryBRDFixes(IntegrationTestCase):
	"""Verification tests for BRD permissions, lifecycle hooks, rate fixing, and settlement fixes."""

	def setUp(self):
		if not frappe.db.exists("Metal Type", "Gold"):
			frappe.get_doc({"doctype": "Metal Type", "metal_name": "Gold"}).insert(ignore_permissions=True)

		cust_group = frappe.db.get_value("Customer Group", {"is_group": 0}, "name") or "All Customer Groups"
		territory = frappe.db.get_value("Territory", {"is_group": 0}, "name") or "All Territories"
		if frappe.db.exists("Customer", "_Test BRD Customer"):
			self.customer = frappe.db.get_value("Customer", "_Test BRD Customer", "name")
		else:
			self.customer = frappe.get_doc({
				"doctype": "Customer",
				"customer_name": "_Test BRD Customer",
				"customer_group": cust_group,
				"territory": territory,
			}).insert(ignore_permissions=True).name

		if not frappe.db.exists("Item", "_TEST-BRD-RING"):
			frappe.get_doc({
				"doctype": "Item",
				"item_code": "_TEST-BRD-RING",
				"item_name": "_Test BRD Gold Ring",
				"item_group": "Gold Jewellery" if frappe.db.exists("Item Group", "Gold Jewellery") else "All Item Groups",
				"stock_uom": "Nos" if frappe.db.exists("UOM", "Nos") else "Unit",
				"is_stock_item": 1,
				"is_jewellery_item": 1,
				"metal_type": "Gold",
			}).insert(ignore_permissions=True)
		self.item_code = "_TEST-BRD-RING"

		self.company = frappe.defaults.get_global_default("company")
		abbr = frappe.db.get_value("Company", self.company, "abbr") or "OB"
		self.warehouse = f"Retail Showroom - {abbr}"
		if not frappe.db.exists("Warehouse", self.warehouse):
			self.warehouse = frappe.db.get_value("Warehouse", {"company": self.company, "is_group": 0}, "name")

		# Ensure stock exists in warehouse for Delivery Note / Sales Invoice tests
		if (frappe.db.get_value("Bin", {"item_code": self.item_code, "warehouse": self.warehouse}, "actual_qty") or 0) < 5:
			se = frappe.get_doc({
				"doctype": "Stock Entry",
				"stock_entry_type": "Material Receipt",
				"purpose": "Material Receipt",
				"company": self.company,
				"posting_date": nowdate(),
				"posting_time": "09:00:00",
				"set_posting_time": 1,
				"items": [{
					"item_code": self.item_code,
					"qty": 10,
					"t_warehouse": self.warehouse,
					"basic_rate": 1000,
					"allow_zero_valuation_rate": 1,
				}],
			})
			se.flags.ignore_permissions = True
			se.flags.ignore_mandatory = True
			se.insert()
			se.submit()

	def _make_tag(self, huid="HUID42"):
		tag = frappe.get_doc({
			"doctype": "Jewellery Tag",
			"item_code": self.item_code,
			"metal_type": "Gold",
			"touch": 91.6,
			"gross_weight": 10.0,
			"stone_weight": 1.0,
			"warehouse": self.warehouse,
			"tag_status": "Available",
			"qc_status": "Passed",
			"huid": huid,
		}).insert(ignore_permissions=True)
		return tag

	def test_custom_fields_created(self):
		self.assertTrue(frappe.db.exists("Custom Field", {"dt": "Purchase Receipt Item", "fieldname": "jewellery_tag"}))
		self.assertTrue(frappe.db.exists("Custom Field", {"dt": "Sales Invoice Item", "fieldname": "making_rate"}))

	def test_metal_rate_submit_cancel_status(self):
		rate = frappe.get_doc({
			"doctype": "Metal Rate",
			"metal_type": "Gold",
			"purity_basis": "916 (22K)",
			"rate_date_time": now_datetime(),
			"rate": 7900.0,
			"unit": "Per Gram",
		}).insert(ignore_permissions=True)
		self.assertEqual(rate.status, "Draft")

		rate.submit()
		rate.reload()
		self.assertEqual(rate.status, "Approved")

		rate.cancel()
		rate.reload()
		self.assertEqual(rate.status, "Draft")

	def test_old_metal_intake_valuation_and_cancel_status(self):
		omi = frappe.get_doc({
			"doctype": "Old Metal Intake",
			"intake_date": now_datetime(),
			"customer": self.customer,
			"metal_type": "Gold",
			"gross_weight": 12.0,
			"deductions_weight": 2.0,
			"tested_touch": 90.0,
			"approved_touch": 88.0,
			"metal_rate": 7000.0,
		}).insert(ignore_permissions=True)
		self.assertEqual(flt(omi.net_weight, 3), 10.0)
		self.assertEqual(flt(omi.fine_weight, 3), 8.8)
		self.assertEqual(flt(omi.valuation_amount, 2), 61600.0)

		omi.submit()
		omi.reload()
		self.assertEqual(omi.status, "Posted")

		omi.cancel()
		omi.reload()
		self.assertEqual(omi.status, "Cancelled")

	def test_retail_settlement_totals(self):
		rs = frappe.get_doc({
			"doctype": "Retail Settlement",
			"pos_invoice": "ACC-PSINV-DUMMY",
			"customer": self.customer,
			"invoice_total": 50000.0,
			"cash_amount": 20000.0,
			"upi_amount": 35000.0,
		})
		rs.validate()
		self.assertEqual(flt(rs.total_settled, 2), 55000.0)
		self.assertEqual(flt(rs.balance_due, 2), 0.0)
		self.assertEqual(flt(rs.refund_amount, 2), 5000.0)

	def test_metal_rate_fixing_syncs_sales_order(self):
		so = frappe.get_doc({
			"doctype": "Sales Order",
			"customer": self.customer,
			"company": self.company,
			"transaction_date": nowdate(),
			"delivery_date": nowdate(),
			"metal_type": "Gold",
			"touch_basis": 91.6,
			"estimated_net_weight": 20.0,
			"items": [{
				"item_code": self.item_code,
				"qty": 1,
				"rate": 100000.0,
				"warehouse": self.warehouse,
			}],
		}).insert(ignore_permissions=True)
		self.assertEqual(flt(so.estimated_fine_weight, 3), 18.32)
		so.submit()

		fx = frappe.get_doc({
			"doctype": "Metal Rate Fixing",
			"customer": self.customer,
			"sales_order": so.name,
			"metal_type": "Gold",
			"fixing_time": now_datetime(),
			"fixed_weight": 10.0,
			"touch": 91.6,
			"agreed_rate": 7800.0,
		}).insert(ignore_permissions=True)
		fx.submit()
		fx.reload()
		so.reload()

		self.assertEqual(fx.status, "Approved")
		self.assertEqual(so.rate_fixing_status, "Partially Fixed")
		self.assertEqual(flt(so.fixed_fine_weight, 3), 9.16)
		self.assertEqual(flt(so.unfixed_fine_weight, 3), 9.16)

		fx.cancel()
		so.reload()
		self.assertEqual(so.rate_fixing_status, "Unfixed")
		self.assertEqual(flt(so.fixed_fine_weight, 3), 0.0)

	def test_delivery_note_and_sales_invoice_tag_lifecycle(self):
		tag = self._make_tag(huid="HUID9988")

		dn = frappe.get_doc({
			"doctype": "Delivery Note",
			"customer": self.customer,
			"company": self.company,
			"posting_date": nowdate(),
			"items": [{
				"item_code": self.item_code,
				"qty": 1,
				"rate": 80000.0,
				"warehouse": self.warehouse,
				"jewellery_tag": tag.name,
				"gross_weight": 10.0,
			}],
		}).insert(ignore_permissions=True)
		dn.submit()
		dn.reload()
		tag.reload()

		self.assertEqual(tag.tag_status, "Sold")
		self.assertEqual(dn.items[0].dispatch_verified, 1)

		# Invoicing from the submitted Delivery Note should be allowed even though tag is Sold
		si = frappe.get_doc({
			"doctype": "Sales Invoice",
			"customer": self.customer,
			"company": self.company,
			"posting_date": nowdate(),
			"due_date": nowdate(),
			"items": [{
				"item_code": self.item_code,
				"qty": 1,
				"rate": 80000.0,
				"warehouse": self.warehouse,
				"delivery_note": dn.name,
				"dn_detail": dn.items[0].name,
				"jewellery_tag": tag.name,
				"gross_weight": 10.0,
			}],
		}).insert(ignore_permissions=True)
		si.submit()

		# Cancelling Sales Invoice while Delivery Note is still submitted keeps tag Sold
		si.cancel()
		tag.reload()
		self.assertEqual(tag.tag_status, "Sold")

		# Cancelling Delivery Note releases tag back to Available
		dn.reload()
		dn.cancel()
		dn.reload()
		tag.reload()
		self.assertEqual(tag.tag_status, "Available")
		self.assertEqual(dn.items[0].dispatch_verified, 0)

	def test_pos_closing_entry_metal_reconciliation_and_print_huid(self):
		tag = self._make_tag(huid="REALHUID1")
		pos_doc = frappe.get_doc({
			"doctype": "POS Invoice",
			"company": self.company,
			"name": "POS-TEST",
			"owner": "Administrator",
			"pos_profile": "Main Showroom",
			"customer": self.customer,
			"customer_name": "Test Customer",
			"posting_date": nowdate(),
			"posting_time": "10:00:00",
			"net_total": 50000.0,
			"total": 50000.0,
			"grand_total": 50000.0,
			"paid_amount": 50000.0,
			"items": [{
				"item_name": "Gold Ring",
				"item_code": self.item_code,
				"jewellery_tag": tag.name,
				"touch": 91.6,
				"gross_weight": 10.0,
				"stone_weight": 1.0,
				"net_metal_weight": 9.0,
				"metal_rate": 5000.0,
				"making_amount": 5000.0,
				"amount": 50000.0,
				"rate": 50000.0,
				"qty": 1,
			}],
		})
		html = frappe.get_print("POS Invoice", None, print_format="Jewellery Tax Invoice", doc=pos_doc)
		self.assertIn("REALHUID1", html)
		self.assertNotIn("HUID782190", html)
		self.assertNotIn("33AAAAA0000A1Z5", html)

		# POS Closing Entry variance check
		closing = SimpleNamespace(
			doctype="POS Closing Entry",
			pos_invoices=[],
			actual_metal_credit_g=2.5,
			expected_metal_credit_g=0.0,
			expected_metal_val=0.0,
			metal_variance_g=0.0,
		)
		validate_jewellery_document(closing)
		self.assertEqual(closing.expected_metal_credit_g, 0.0)
		self.assertEqual(closing.metal_variance_g, 2.5)

	def test_boot_navigation_keeps_ob_silver_shell(self):
		from frappe.boot import get_bootinfo

		from ob_silver.boot import extend_bootinfo

		bootinfo = get_bootinfo()
		sidebars = bootinfo.get("module_sidebars") or {}
		owners = [
			shell for shell, entry in sidebars.items() if "Ob Silver" in (entry.get("workspaces") or [])
		]
		self.assertEqual(owners, ["Rates and Masters"])
		self.assertEqual(sidebars["Rates and Masters"]["items"][0]["link_to"], "Ob Silver")

		dock_apps = {app.get("app_name"): app.get("dock") for app in (bootinfo.get("app_data") or [])}
		app_routes = {app.get("app_name"): app.get("app_route") for app in (bootinfo.get("app_data") or [])}
		ob_dock = dock_apps["ob_silver"]
		self.assertEqual(app_routes["ob_silver"], "/desk/rates-and-masters/ob-silver")
		self.assertEqual(len(ob_dock), 7)
		self.assertEqual(ob_dock[0]["link_to"], "Rates and Masters")
		self.assertEqual(ob_dock[-1]["link_to"], "Jewellery Reports")
		self.assertEqual(ob_dock[-1]["icon"], "chart-column")
		self.assertNotIn("Ob Silver", [row["link_to"] for row in ob_dock])

		# Simulated home_shell fallback when user's default_workspace landed on Bullion Inward before hook
		synthetic = {
			"module_sidebars": {
				"Bullion Inward": {"app": "ob_silver", "workspaces": ["Ob Silver"], "items": []},
				"Ob Silver": {"app": "ob_silver", "workspaces": ["Ob Silver"], "items": []},
				"Rates and Masters": {"app": "ob_silver", "workspaces": ["Ob Silver"], "items": []},
			},
			"home_shell": "Bullion Inward",
		}
		extend_bootinfo(synthetic)
		self.assertEqual(synthetic["module_sidebars"]["Bullion Inward"]["workspaces"], [])
		self.assertEqual(synthetic["module_sidebars"]["Ob Silver"]["workspaces"], [])
		self.assertEqual(synthetic["module_sidebars"]["Rates and Masters"]["workspaces"], ["Ob Silver"])
		self.assertEqual(synthetic["home_shell"], "Rates and Masters")
