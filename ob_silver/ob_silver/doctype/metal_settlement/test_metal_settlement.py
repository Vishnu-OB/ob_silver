# Copyright (c) 2026, vishnu and contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import now_datetime

from ob_silver.jewellery_logic import (
	create_metal_ledger_entry,
	get_customer_dashboard_data,
	get_party_metal_balance,
	get_supplier_dashboard_data,
	onload_party_metal_balance,
)

IGNORE_TEST_RECORD_DEPENDENCIES = [
	"Customer",
	"Supplier",
	"Metal Type",
	"Old Metal Intake",
	"Metal Settlement",
	"Payment Entry",
	"Metal Ledger Entry",
]


class TestMetalSettlementPartyFlow(IntegrationTestCase):
	def setUp(self):
		if not frappe.db.exists("Metal Type", "Gold"):
			frappe.get_doc({"doctype": "Metal Type", "metal_name": "Gold"}).insert(ignore_permissions=True)

		cust_group = frappe.db.get_value("Customer Group", {"is_group": 0}, "name") or "All Customer Groups"
		territory = frappe.db.get_value("Territory", {"is_group": 0}, "name") or "All Territories"
		if frappe.db.exists("Customer", "_Test Jewellery Customer"):
			self.customer = frappe.get_doc("Customer", "_Test Jewellery Customer")
		else:
			self.customer = frappe.get_doc({
				"doctype": "Customer",
				"customer_name": "_Test Jewellery Customer",
				"customer_group": cust_group,
				"territory": territory,
			}).insert(ignore_permissions=True)

		supp_group = "Karigar" if frappe.db.exists("Supplier Group", "Karigar") else (
			frappe.db.get_value("Supplier Group", {"is_group": 0}, "name") or "All Supplier Groups"
		)
		if frappe.db.exists("Supplier", "_Test Jewellery Karigar"):
			self.karigar = frappe.get_doc("Supplier", "_Test Jewellery Karigar")
		else:
			self.karigar = frappe.get_doc({
				"doctype": "Supplier",
				"supplier_name": "_Test Jewellery Karigar",
				"supplier_group": supp_group,
				"is_karigar": 1,
			}).insert(ignore_permissions=True)

	def test_party_remaining_balance_and_settlement(self):
		intake = frappe.get_doc({
			"doctype": "Old Metal Intake",
			"intake_date": now_datetime(),
			"customer": self.customer.name,
			"metal_type": "Gold",
			"gross_weight": 10.0,
			"tested_touch": 100.0,
			"approved_touch": 100.0,
			"metal_rate": 7500.0,
		}).insert(ignore_permissions=True)
		intake.submit()

		job = frappe.get_doc({
			"doctype": "Karigar Job",
			"job_type": "New Making",
			"karigar": self.karigar.name,
			"metal_type": "Gold",
			"issued_gross_weight": 5.0,
			"issued_touch": 100.0,
			"issued_fine_weight": 5.0,
		}).insert(ignore_permissions=True)
		create_metal_ledger_entry(
			metal_type="Gold",
			party_type="Supplier",
			party=self.karigar.name,
			voucher_type="Karigar Job",
			voucher_no=job.name,
			direction="Out",
			gross_weight=5.0,
			touch=100.0,
			fine_weight=5.0,
			remarks="Test issue to Karigar",
		)

		onload_party_metal_balance(self.customer)
		onload_party_metal_balance(self.karigar)
		self.assertEqual(self.customer.remaining_metal_to_settle, "Gold: 10.000 g")
		self.assertEqual(self.karigar.remaining_metal_to_settle, "Gold: -5.000 g")

		settlement = frappe.get_doc({
			"doctype": "Metal Settlement",
			"settlement_type": "Physical Metal Return",
			"party_type": "Customer",
			"party": self.customer.name,
			"metal_type": "Gold",
			"fine_weight_settled": 4.0,
			"settlement_rate": 7500.0,
		}).insert(ignore_permissions=True)
		self.assertEqual(settlement.settlement_amount, 30000.0)
		settlement.submit()
		settlement.reload()

		self.assertEqual(settlement.status, "Submitted")
		self.assertTrue(settlement.metal_ledger_entry)
		self.assertEqual(get_party_metal_balance("Customer", self.customer.name)["summary"], "Gold: 6.000 g")

		settlement.cancel()
		settlement.reload()
		self.assertEqual(settlement.status, "Cancelled")
		self.assertEqual(get_party_metal_balance("Customer", self.customer.name)["summary"], "Gold: 10.000 g")

	def test_party_dashboard_overrides(self):
		for fn in (get_customer_dashboard_data, get_supplier_dashboard_data):
			data = fn({"non_standard_fieldnames": {}, "transactions": []})
			self.assertEqual(data["non_standard_fieldnames"].get("Metal Settlement"), "party")
			items = [item for grp in data["transactions"] for item in grp.get("items", [])]
			self.assertIn("Metal Settlement", items)
