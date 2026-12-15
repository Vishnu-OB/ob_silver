# Copyright (c) 2026, vishnu and contributors
# For license information, please see license.txt

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import now_datetime, nowdate, nowtime


def after_migrate():
	setup_jewellery_warehouses()
	setup_jewellery_item_groups()
	setup_karigar_supplier_group()
	setup_custom_fields()
	setup_sample_metal_types_and_rates()
	setup_workspace_and_sidebar_records()


def setup_karigar_supplier_group():
	"""Ensures a 'Karigar' Supplier Group exists so Karigars can be grouped on Supplier."""
	if not frappe.db.exists("Supplier Group", "Karigar"):
		parent = "All Supplier Groups" if frappe.db.exists("Supplier Group", "All Supplier Groups") else None
		try:
			doc = {
				"doctype": "Supplier Group",
				"supplier_group_name": "Karigar",
				"is_group": 0,
			}
			if parent:
				doc["parent_supplier_group"] = parent
			frappe.get_doc(doc).insert(ignore_permissions=True)
		except Exception:
			pass


def setup_jewellery_warehouses():
	"""Ensures the 7 essential jewellery warehouses exist."""
	warehouses_to_create = [
		("Raw Metal & Stones", "Pure metal, alloy, stones, findings and consumables"),
		("Work In Progress", "Metal & items issued to manufacturing / Karigars"),
		("Recoverable Scrap & Dust", "Scrap awaiting testing, refining or reuse"),
		("Finished Jewellery", "Inspected internally manufactured / tagged jewellery"),
		("QC Hold", "Pieces awaiting assay, hallmarking, or quality check"),
		("Karigar Custody", "Metal and material in custody of outside artisans"),
		("Retail Showroom", "Stock available on retail counter for sale"),
	]

	for company in frappe.get_all("Company", fields=["name", "abbr"]):
		parent_wh = f"All Warehouses - {company.abbr}"
		if not frappe.db.exists("Warehouse", parent_wh):
			continue

		for wh_title, desc in warehouses_to_create:
			wh_name = f"{wh_title} - {company.abbr}"
			if not frappe.db.exists("Warehouse", wh_name):
				try:
					frappe.get_doc({
						"doctype": "Warehouse",
						"warehouse_name": wh_title,
						"parent_warehouse": parent_wh,
						"company": company.name,
						"is_group": 0,
					}).insert(ignore_permissions=True)
				except Exception as e:
					frappe.log_error(f"Error creating warehouse {wh_name}: {e}", "Jewellery Setup")


def setup_jewellery_item_groups():
	"""Sets up standard item groups for jewellery."""
	if not frappe.db.exists("Item Group", "Jewellery"):
		frappe.get_doc({
			"doctype": "Item Group",
			"item_group_name": "Jewellery",
			"is_group": 1,
		}).insert(ignore_permissions=True)

	groups = [
		{"item_group_name": "Gold Jewellery", "parent": "Jewellery", "is_group": 0},
		{"item_group_name": "Silver Jewellery", "parent": "Jewellery", "is_group": 0},
		{"item_group_name": "Precious Stones & Diamonds", "parent": "Jewellery", "is_group": 0},
		{"item_group_name": "Bullion & Raw Metal", "parent": "Jewellery", "is_group": 0},
		{"item_group_name": "Recoverable Scrap", "parent": "Jewellery", "is_group": 0},
	]

	for g in groups:
		if not frappe.db.exists("Item Group", g["item_group_name"]):
			try:
				frappe.get_doc({
					"doctype": "Item Group",
					"item_group_name": g["item_group_name"],
					"parent_item_group": g["parent"],
					"is_group": g["is_group"],
				}).insert(ignore_permissions=True)
			except Exception:
				pass


def setup_sample_metal_types_and_rates():
	"""Sets up standard metal types (Gold, Silver, Platinum) and initial board rates."""
	if not frappe.db.exists("DocType", "Metal Type"):
		return

	metals = [
		{"metal_name": "Gold", "metal_code": "AU", "symbol": "Au", "base_purity": 999.0, "description": "Pure Gold 24K"},
		{"metal_name": "Silver", "metal_code": "AG", "symbol": "Ag", "base_purity": 999.0, "description": "Pure Silver 99.9%"},
		{"metal_name": "Platinum", "metal_code": "PT", "symbol": "Pt", "base_purity": 950.0, "description": "Platinum 950"},
	]

	for m in metals:
		if not frappe.db.exists("Metal Type", m["metal_name"]):
			frappe.get_doc({
				"doctype": "Metal Type",
				**m
			}).insert(ignore_permissions=True)

	# Seed initial Metal Rate if empty
	if frappe.db.exists("DocType", "Metal Rate") and frappe.db.count("Metal Rate") == 0:
		rates = [
			{"metal_type": "Gold", "purity_basis": "916 (22K)", "rate": 7850.0, "unit": "Per Gram", "status": "Approved"},
			{"metal_type": "Gold", "purity_basis": "750 (18K)", "rate": 6420.0, "unit": "Per Gram", "status": "Approved"},
			{"metal_type": "Silver", "purity_basis": "999 (Pure)", "rate": 105.0, "unit": "Per Gram", "status": "Approved"},
			{"metal_type": "Silver", "purity_basis": "925 (Sterling Silver)", "rate": 98.0, "unit": "Per Gram", "status": "Approved"},
		]
		for r in rates:
			try:
				doc = frappe.get_doc({
					"doctype": "Metal Rate",
					"rate_date_time": now_datetime(),
					"rate_source": "Internal Board",
					**r
				})
				doc.flags.ignore_permissions = True
				doc.insert()
				doc.submit()
			except Exception:
				pass


def setup_custom_fields():
	"""Creates all custom fields across standard ERPNext DocTypes."""
	custom_fields = {
		"Item": [
			{"fieldname": "jewellery_sec_break", "label": "Jewellery Master Attributes", "fieldtype": "Section Break", "insert_after": "item_group", "collapsible": 1},
			{"fieldname": "is_jewellery_item", "label": "Is Jewellery Item", "fieldtype": "Check", "default": "1", "insert_after": "jewellery_sec_break", "in_list_view": 1, "in_standard_filter": 1},
			{"fieldname": "jewellery_design_code", "label": "Design Code", "fieldtype": "Data", "depends_on": "eval:doc.is_jewellery_item == 1", "insert_after": "is_jewellery_item"},
		{"fieldname": "jewellery_design", "label": "Jewellery Design", "fieldtype": "Link", "options": "Jewellery Design", "depends_on": "eval:doc.is_jewellery_item == 1", "insert_after": "jewellery_design_code"},
			{"fieldname": "metal_type", "label": "Metal Type", "fieldtype": "Link", "options": "Metal Type", "depends_on": "eval:doc.is_jewellery_item == 1", "insert_after": "jewellery_design_code", "in_list_view": 1, "in_standard_filter": 1},
			{"fieldname": "purity_standard", "label": "Purity Standard", "fieldtype": "Data", "default": "916", "depends_on": "eval:doc.is_jewellery_item == 1", "insert_after": "metal_type"},
			{"fieldname": "default_touch", "label": "Default Touch (%)", "fieldtype": "Float", "precision": "2", "default": "91.6", "depends_on": "eval:doc.is_jewellery_item == 1", "insert_after": "purity_standard"},
			{"fieldname": "col_break_jewellery_1", "fieldtype": "Column Break", "insert_after": "default_touch"},
			{"fieldname": "making_mode", "label": "Making Mode", "fieldtype": "Select", "options": "Fixed\nPer Gram\nPercentage\nPiece Rate\nAll-in", "default": "Per Gram", "depends_on": "eval:doc.is_jewellery_item == 1", "insert_after": "col_break_jewellery_1"},
			{"fieldname": "default_making_rate", "label": "Default Making Rate", "fieldtype": "Currency", "depends_on": "eval:doc.is_jewellery_item == 1", "insert_after": "making_mode"},
			{"fieldname": "tag_required", "label": "Tag Required (Unique Piece Tracking)", "fieldtype": "Check", "default": "1", "depends_on": "eval:doc.is_jewellery_item == 1", "insert_after": "default_making_rate"},
			{"fieldname": "stone_type", "label": "Stone Type / Quality", "fieldtype": "Data", "depends_on": "eval:doc.is_jewellery_item == 1", "insert_after": "tag_required"},
		],
		"Purchase Receipt Item": [
			{"fieldname": "col_break_jewellery_pr", "fieldtype": "Section Break", "label": "Jewellery Metal Details", "insert_after": "received_qty"},
			{"fieldname": "jewellery_tag", "label": "Jewellery Tag", "fieldtype": "Link", "options": "Jewellery Tag", "insert_after": "col_break_jewellery_pr", "in_list_view": 1},
			{"fieldname": "metal_type", "label": "Metal Type", "fieldtype": "Link", "options": "Metal Type", "insert_after": "jewellery_tag", "in_list_view": 1},
			{"fieldname": "gross_weight", "label": "Gross Weight (g)", "fieldtype": "Float", "precision": "3", "insert_after": "metal_type", "in_list_view": 1},
			{"fieldname": "net_metal_weight", "label": "Net Metal Weight (g)", "fieldtype": "Float", "precision": "3", "insert_after": "gross_weight", "in_list_view": 1},
			{"fieldname": "touch", "label": "Touch / Purity", "fieldtype": "Float", "precision": "2", "default": "91.6", "insert_after": "net_metal_weight", "in_list_view": 1},
			{"fieldname": "fine_weight", "label": "Fine Weight (g)", "fieldtype": "Float", "precision": "3", "read_only": 1, "insert_after": "touch", "in_list_view": 1},
			{"fieldname": "supplier_lot_ref", "label": "Supplier Lot Reference", "fieldtype": "Data", "insert_after": "fine_weight"},
			{"fieldname": "jewellery_qc_status", "label": "QC Status", "fieldtype": "Select", "options": "Pending\nPassed\nRejected", "default": "Pending", "insert_after": "supplier_lot_ref", "in_list_view": 1},
			{"fieldname": "tested_touch", "label": "Tested Touch (%)", "fieldtype": "Float", "precision": "2", "insert_after": "jewellery_qc_status"},
		],
		"Payment Entry": [
			{"fieldname": "jewellery_sec_break_pe", "label": "Jewellery Metal Settlement", "fieldtype": "Section Break", "insert_after": "target_exchange_rate", "collapsible": 1},
			{"fieldname": "settlement_type", "label": "Settlement Type", "fieldtype": "Select", "options": "Cash\nBank\nMetal\nMixed", "default": "Cash", "insert_after": "jewellery_sec_break_pe", "in_list_view": 1},
			{"fieldname": "metal_credit_fine_g", "label": "Metal Credit Fine (g)", "fieldtype": "Float", "precision": "3", "insert_after": "settlement_type", "in_list_view": 1},
			{"fieldname": "metal_credit_value", "label": "Metal Credit Value (\u20b9)", "fieldtype": "Currency", "insert_after": "metal_credit_fine_g", "in_list_view": 1},
			{"fieldname": "metal_settlement", "label": "Metal Settlement Reference", "fieldtype": "Link", "options": "Metal Settlement", "insert_after": "metal_credit_value"},
		],
		"Quality Inspection": [
			{"fieldname": "jewellery_sec_break_qi", "label": "Jewellery Inspection & Assay", "fieldtype": "Section Break", "insert_after": "sample_size"},
			{"fieldname": "jewellery_tag", "label": "Jewellery Tag", "fieldtype": "Link", "options": "Jewellery Tag", "insert_after": "jewellery_sec_break_qi", "in_list_view": 1},
			{"fieldname": "gross_weight", "label": "Gross Weight (g)", "fieldtype": "Float", "precision": "3", "insert_after": "jewellery_tag"},
			{"fieldname": "stone_deduction_weight", "label": "Stone Deduction (g)", "fieldtype": "Float", "precision": "3", "insert_after": "gross_weight"},
			{"fieldname": "other_deduction_weight", "label": "Other Deduction (g)", "fieldtype": "Float", "precision": "3", "insert_after": "stone_deduction_weight"},
			{"fieldname": "net_metal_weight", "label": "Net Metal Weight (g)", "fieldtype": "Float", "precision": "3", "read_only": 1, "insert_after": "other_deduction_weight"},
			{"fieldname": "tested_touch", "label": "Tested Touch (%)", "fieldtype": "Float", "precision": "2", "insert_after": "net_metal_weight", "in_list_view": 1},
			{"fieldname": "fine_weight", "label": "Fine Weight (g)", "fieldtype": "Float", "precision": "3", "read_only": 1, "insert_after": "tested_touch"},
			{"fieldname": "xrf_assay_reading", "label": "XRF / Assay Reading", "fieldtype": "Small Text", "insert_after": "fine_weight"},
			{"fieldname": "hallmark_status", "label": "Hallmark Status", "fieldtype": "Select", "options": "Verified\nMissing\nTampered", "default": "Verified", "insert_after": "xrf_assay_reading"},
			{"fieldname": "huid", "label": "HUID", "fieldtype": "Data", "insert_after": "hallmark_status"},
			{"fieldname": "stone_inspection_status", "label": "Stone Inspection", "fieldtype": "Select", "options": "Pass\nFail\nRework", "default": "Pass", "insert_after": "huid"},
			{"fieldname": "jewellery_qc_disposition", "label": "QC Disposition", "fieldtype": "Select", "options": "Passed\nRejected\nRework", "default": "Passed", "insert_after": "stone_inspection_status", "in_list_view": 1},
			{"fieldname": "defects_observed", "label": "Defects / Observations", "fieldtype": "Small Text", "insert_after": "jewellery_qc_disposition"},
		],
		"Stock Entry Detail": [
			{"fieldname": "jewellery_tag", "label": "Jewellery Tag", "fieldtype": "Link", "options": "Jewellery Tag", "insert_after": "item_code", "in_list_view": 1},
			{"fieldname": "gross_weight", "label": "Gross Weight (g)", "fieldtype": "Float", "precision": "3", "insert_after": "jewellery_tag", "in_list_view": 1},
			{"fieldname": "net_metal_weight", "label": "Net Metal Weight (g)", "fieldtype": "Float", "precision": "3", "insert_after": "gross_weight", "in_list_view": 1},
			{"fieldname": "touch", "label": "Touch / Purity", "fieldtype": "Float", "precision": "2", "default": "91.6", "insert_after": "net_metal_weight", "in_list_view": 1},
			{"fieldname": "fine_weight", "label": "Fine Weight (g)", "fieldtype": "Float", "precision": "3", "read_only": 1, "insert_after": "touch", "in_list_view": 1},
			{"fieldname": "metal_movement_type", "label": "Metal Movement Type", "fieldtype": "Select", "options": "\nIssue to WIP\nWIP Return\nFinished Receipt\nScrap / Dust\nMelting\nPolish Loss", "insert_after": "fine_weight", "in_list_view": 1},
		],
		"Customer": [
			{"fieldname": "jewellery_sec_break_cust", "label": "Jewellery Trade Terms", "fieldtype": "Section Break", "insert_after": "customer_group", "collapsible": 1},
			{"fieldname": "business_type", "label": "Business Type", "fieldtype": "Select", "options": "Retail\nWholesale\nBoth", "default": "Retail", "insert_after": "jewellery_sec_break_cust", "in_list_view": 1, "in_standard_filter": 1},
			{"fieldname": "metal_exchange_allowed", "label": "Metal Exchange Allowed", "fieldtype": "Check", "default": "1", "insert_after": "business_type"},
			{"fieldname": "metal_settlement_allowed", "label": "Metal Settlement Allowed", "fieldtype": "Check", "default": "0", "insert_after": "metal_exchange_allowed"},
			{"fieldname": "wholesale_rate_policy", "label": "Wholesale Rate Policy", "fieldtype": "Select", "options": "Fixed\nUnfixed\nAt Fixing", "default": "Fixed", "insert_after": "metal_settlement_allowed"},
			{"fieldname": "making_charge_mode", "label": "Making Charge Mode", "fieldtype": "Select", "options": "Fixed\nPer Gram\nPercentage\nPiece Rate\nAll-in", "default": "Per Gram", "insert_after": "wholesale_rate_policy"},
			{"fieldname": "default_making_rate", "label": "Default Making Rate", "fieldtype": "Float", "insert_after": "making_charge_mode"},
			{"fieldname": "credit_approval_required", "label": "Credit Approval Required", "fieldtype": "Check", "default": "0", "insert_after": "default_making_rate"},
			{"fieldname": "remaining_metal_to_settle", "label": "Remaining Metal to Settle", "fieldtype": "Data", "read_only": 1, "no_copy": 1, "insert_after": "credit_approval_required"},
			{"fieldname": "remaining_metal_html", "label": "Metal Balance Breakdown", "fieldtype": "HTML", "insert_after": "remaining_metal_to_settle"},
		],
		"Supplier": [
			{"fieldname": "jewellery_sec_break_supp", "label": "Jewellery & Karigar Terms", "fieldtype": "Section Break", "insert_after": "supplier_group", "collapsible": 1},
			{"fieldname": "is_karigar", "label": "Is Karigar / Artisan", "fieldtype": "Check", "default": "0", "insert_after": "jewellery_sec_break_supp", "in_list_view": 1, "in_standard_filter": 1},
			{"fieldname": "metal_settlement_allowed", "label": "Metal Settlement Allowed", "fieldtype": "Check", "default": "1", "insert_after": "is_karigar"},
			{"fieldname": "remaining_metal_to_settle", "label": "Remaining Metal to Settle", "fieldtype": "Data", "read_only": 1, "no_copy": 1, "insert_after": "metal_settlement_allowed"},
			{"fieldname": "remaining_metal_html", "label": "Metal Balance Breakdown", "fieldtype": "HTML", "insert_after": "remaining_metal_to_settle"},
		],
		"POS Invoice": [
			{"fieldname": "jewellery_sec_pos", "label": "Jewellery Rates & Settlement", "fieldtype": "Section Break", "insert_after": "customer", "collapsible": 1},
			{"fieldname": "metal_rate_ref", "label": "Metal Rate Reference", "fieldtype": "Link", "options": "Metal Rate", "insert_after": "jewellery_sec_pos", "in_list_view": 1},
			{"fieldname": "retail_settlement", "label": "Retail Settlement Link", "fieldtype": "Link", "options": "Retail Settlement", "insert_after": "metal_rate_ref"},
			{"fieldname": "metal_exchange_total", "label": "Metal Exchange Total (\u20b9)", "fieldtype": "Currency", "insert_after": "retail_settlement", "read_only": 1, "in_list_view": 1},
			{"fieldname": "old_metal_intake", "label": "Linked Old Metal Intake", "fieldtype": "Link", "options": "Old Metal Intake", "insert_after": "metal_exchange_total"},
			{"fieldname": "pricing_mode", "label": "Pricing Mode", "fieldtype": "Select", "options": "Retail Standard\nWholesale\nSpecial Rate", "default": "Retail Standard", "insert_after": "old_metal_intake"},
			{"fieldname": "rate_locked_time", "label": "Rate Locked Time", "fieldtype": "Datetime", "insert_after": "pricing_mode"},
			{"fieldname": "supervisor_approval", "label": "Supervisor Approval for Rate/Discount", "fieldtype": "Check", "default": "0", "insert_after": "rate_locked_time"},
		],
		"POS Invoice Item": [
			{"fieldname": "jewellery_tag", "label": "Jewellery Tag", "fieldtype": "Link", "options": "Jewellery Tag", "insert_after": "item_code", "in_list_view": 1},
			{"fieldname": "gross_weight", "label": "Gross Weight (g)", "fieldtype": "Float", "precision": "3", "insert_after": "jewellery_tag", "in_list_view": 1},
			{"fieldname": "stone_weight", "label": "Stone Weight (g)", "fieldtype": "Float", "precision": "3", "insert_after": "gross_weight", "in_list_view": 1},
			{"fieldname": "other_deduction", "label": "Other Deduction (g)", "fieldtype": "Float", "precision": "3", "insert_after": "stone_weight"},
			{"fieldname": "net_metal_weight", "label": "Net Metal Weight (g)", "fieldtype": "Float", "precision": "3", "read_only": 1, "insert_after": "other_deduction", "in_list_view": 1},
			{"fieldname": "touch", "label": "Touch / Purity", "fieldtype": "Float", "precision": "2", "default": "91.6", "insert_after": "net_metal_weight", "in_list_view": 1},
			{"fieldname": "fine_weight", "label": "Fine Weight (g)", "fieldtype": "Float", "precision": "3", "read_only": 1, "insert_after": "touch", "in_list_view": 1},
			{"fieldname": "metal_rate", "label": "Metal Rate (\u20b9/g)", "fieldtype": "Currency", "insert_after": "fine_weight", "in_list_view": 1},
			{"fieldname": "making_mode", "label": "Making Mode", "fieldtype": "Select", "options": "Fixed\nPer Gram\nPercentage\nPiece Rate\nAll-in", "default": "Per Gram", "insert_after": "metal_rate"},
			{"fieldname": "making_rate", "label": "Making Rate", "fieldtype": "Currency", "insert_after": "making_mode"},
			{"fieldname": "making_amount", "label": "Making Amount (\u20b9)", "fieldtype": "Currency", "insert_after": "making_rate", "in_list_view": 1},
			{"fieldname": "wastage_pct", "label": "Wastage / VA (%)", "fieldtype": "Percent", "default": "0", "insert_after": "making_amount"},
			{"fieldname": "wastage_weight", "label": "Wastage Weight (g)", "fieldtype": "Float", "precision": "3", "read_only": 1, "insert_after": "wastage_pct"},
			{"fieldname": "wastage_amount", "label": "Wastage Amount (\u20b9)", "fieldtype": "Currency", "read_only": 1, "insert_after": "wastage_weight"},
			{"fieldname": "stone_value", "label": "Stone Value (\u20b9)", "fieldtype": "Currency", "insert_after": "wastage_amount"},
		],
		"POS Closing Entry": [
			{"fieldname": "jewellery_sec_close", "label": "Metal Reconciliation", "fieldtype": "Section Break", "insert_after": "pos_profile"},
			{"fieldname": "expected_metal_credit_g", "label": "Expected Metal Credit (g)", "fieldtype": "Float", "precision": "3", "insert_after": "jewellery_sec_close"},
			{"fieldname": "actual_metal_credit_g", "label": "Actual Metal Credit (g)", "fieldtype": "Float", "precision": "3", "insert_after": "expected_metal_credit_g"},
			{"fieldname": "metal_variance_g", "label": "Metal Variance (g)", "fieldtype": "Float", "precision": "3", "read_only": 1, "insert_after": "actual_metal_credit_g"},
			{"fieldname": "expected_metal_val", "label": "Expected Metal Value (\u20b9)", "fieldtype": "Currency", "insert_after": "metal_variance_g"},
			{"fieldname": "actual_metal_val", "label": "Actual Metal Value (\u20b9)", "fieldtype": "Currency", "insert_after": "expected_metal_val"},
		],
		"Quotation": [
			{"fieldname": "jewellery_sec_quot", "label": "Jewellery Wholesale & Metal Fixing", "fieldtype": "Section Break", "insert_after": "party_name", "collapsible": 1},
			{"fieldname": "metal_type", "label": "Metal Type", "fieldtype": "Link", "options": "Metal Type", "insert_after": "jewellery_sec_quot", "in_list_view": 1},
			{"fieldname": "pricing_mode", "label": "Pricing Mode", "fieldtype": "Select", "options": "Retail Standard\nWholesale\nSpecial Rate", "default": "Wholesale", "insert_after": "metal_type"},
			{"fieldname": "touch_basis", "label": "Touch Basis", "fieldtype": "Float", "precision": "2", "default": "91.6", "insert_after": "pricing_mode"},
			{"fieldname": "estimated_net_weight", "label": "Estimated Net Weight (g)", "fieldtype": "Float", "precision": "3", "insert_after": "touch_basis"},
			{"fieldname": "estimated_fine_weight", "label": "Estimated Fine Weight (g)", "fieldtype": "Float", "precision": "3", "read_only": 1, "insert_after": "estimated_net_weight"},
			{"fieldname": "metal_rate_ref", "label": "Metal Rate Reference", "fieldtype": "Link", "options": "Metal Rate", "insert_after": "estimated_fine_weight"},
			{"fieldname": "rate_valid_until", "label": "Rate Valid Until", "fieldtype": "Datetime", "insert_after": "metal_rate_ref"},
			{"fieldname": "making_mode", "label": "Making Mode", "fieldtype": "Select", "options": "Fixed\nPer Gram\nPercentage\nPiece Rate\nAll-in", "default": "Per Gram", "insert_after": "rate_valid_until"},
			{"fieldname": "making_rate", "label": "Making Rate", "fieldtype": "Float", "insert_after": "making_mode"},
			{"fieldname": "rate_fixed", "label": "Rate Fixed", "fieldtype": "Check", "default": "0", "insert_after": "making_rate"},
			{"fieldname": "weight_fixed", "label": "Weight Fixed (g)", "fieldtype": "Float", "precision": "3", "insert_after": "rate_fixed"},
		],
		"Sales Order": [
			{"fieldname": "jewellery_sec_so", "label": "Jewellery Wholesale Rate Fixing", "fieldtype": "Section Break", "insert_after": "customer", "collapsible": 1},
			{"fieldname": "metal_type", "label": "Metal Type", "fieldtype": "Link", "options": "Metal Type", "insert_after": "jewellery_sec_so", "in_list_view": 1},
			{"fieldname": "touch_basis", "label": "Touch Basis", "fieldtype": "Float", "precision": "2", "default": "91.6", "insert_after": "metal_type"},
			{"fieldname": "estimated_net_weight", "label": "Estimated Net Weight (g)", "fieldtype": "Float", "precision": "3", "insert_after": "touch_basis"},
			{"fieldname": "estimated_fine_weight", "label": "Estimated Fine Weight (g)", "fieldtype": "Float", "precision": "3", "read_only": 1, "insert_after": "estimated_net_weight"},
			{"fieldname": "rate_fixing_status", "label": "Rate-Fixing Status", "fieldtype": "Select", "options": "Unfixed\nPartially Fixed\nFully Fixed", "default": "Unfixed", "insert_after": "estimated_fine_weight", "in_list_view": 1},
			{"fieldname": "agreed_making_mode", "label": "Agreed Making Mode", "fieldtype": "Select", "options": "Fixed\nPer Gram\nPercentage\nPiece Rate\nAll-in", "default": "Per Gram", "insert_after": "rate_fixing_status"},
			{"fieldname": "agreed_making_rate", "label": "Agreed Making Rate", "fieldtype": "Float", "insert_after": "agreed_making_mode"},
			{"fieldname": "metal_rate_ref", "label": "Metal Rate Reference", "fieldtype": "Link", "options": "Metal Rate", "insert_after": "agreed_making_rate"},
			{"fieldname": "fixed_fine_weight", "label": "Fixed Fine Weight (g)", "fieldtype": "Float", "precision": "3", "insert_after": "metal_rate_ref"},
			{"fieldname": "unfixed_fine_weight", "label": "Unfixed Fine Weight (g)", "fieldtype": "Float", "precision": "3", "insert_after": "fixed_fine_weight"},
		],
		"Sales Order Item": [
			{"fieldname": "jewellery_tag", "label": "Jewellery Tag", "fieldtype": "Link", "options": "Jewellery Tag", "insert_after": "item_code", "in_list_view": 1},
			{"fieldname": "gross_weight", "label": "Gross Weight (g)", "fieldtype": "Float", "precision": "3", "insert_after": "jewellery_tag", "in_list_view": 1},
			{"fieldname": "net_weight", "label": "Net Metal Weight (g)", "fieldtype": "Float", "precision": "3", "insert_after": "gross_weight", "in_list_view": 1},
			{"fieldname": "touch", "label": "Touch / Purity", "fieldtype": "Float", "precision": "2", "default": "91.6", "insert_after": "net_weight"},
			{"fieldname": "fine_weight", "label": "Fine Weight (g)", "fieldtype": "Float", "precision": "3", "read_only": 1, "insert_after": "touch", "in_list_view": 1},
			{"fieldname": "making_mode", "label": "Making Mode", "fieldtype": "Select", "options": "Fixed\nPer Gram\nPercentage\nPiece Rate\nAll-in", "default": "Per Gram", "insert_after": "fine_weight"},
			{"fieldname": "making_rate", "label": "Making Rate", "fieldtype": "Currency", "insert_after": "making_mode"},
			{"fieldname": "making_amount", "label": "Making Amount (\u20b9)", "fieldtype": "Currency", "insert_after": "making_rate"},
			{"fieldname": "weight_fixed", "label": "Weight Fixed (g)", "fieldtype": "Float", "precision": "3", "insert_after": "making_amount"},
		],
		"Delivery Note Item": [
			{"fieldname": "jewellery_tag", "label": "Jewellery Tag", "fieldtype": "Link", "options": "Jewellery Tag", "insert_after": "item_code", "in_list_view": 1},
			{"fieldname": "gross_weight", "label": "Gross Weight (g)", "fieldtype": "Float", "precision": "3", "insert_after": "jewellery_tag", "in_list_view": 1},
			{"fieldname": "net_weight", "label": "Net Weight (g)", "fieldtype": "Float", "precision": "3", "insert_after": "gross_weight", "in_list_view": 1},
			{"fieldname": "touch", "label": "Touch / Purity", "fieldtype": "Float", "precision": "2", "default": "91.6", "insert_after": "net_weight"},
			{"fieldname": "fine_weight", "label": "Fine Weight (g)", "fieldtype": "Float", "precision": "3", "read_only": 1, "insert_after": "touch", "in_list_view": 1},
			{"fieldname": "dispatch_verified", "label": "Dispatch Tag Verified", "fieldtype": "Check", "default": "0", "insert_after": "fine_weight", "in_list_view": 1},
		],
		"Delivery Note": [
			{"fieldname": "jewellery_dispatch_sec", "label": "Wholesale Tag Dispatches", "fieldtype": "Section Break", "insert_after": "items", "collapsible": 1},
			{"fieldname": "wholesale_dispatch_tag_details", "label": "Wholesale Dispatch Tag Detail Rows", "fieldtype": "Table", "options": "Wholesale Dispatch Tag Detail", "insert_after": "jewellery_dispatch_sec"}
		],
		"Sales Invoice Item": [
			{"fieldname": "jewellery_tag", "label": "Jewellery Tag", "fieldtype": "Link", "options": "Jewellery Tag", "insert_after": "item_code", "in_list_view": 1},
			{"fieldname": "gross_weight", "label": "Gross Weight (g)", "fieldtype": "Float", "precision": "3", "insert_after": "jewellery_tag", "in_list_view": 1},
			{"fieldname": "stone_weight", "label": "Stone Weight (g)", "fieldtype": "Float", "precision": "3", "insert_after": "gross_weight"},
			{"fieldname": "net_weight", "label": "Net Weight (g)", "fieldtype": "Float", "precision": "3", "read_only": 1, "insert_after": "stone_weight", "in_list_view": 1},
			{"fieldname": "touch", "label": "Touch / Purity", "fieldtype": "Float", "precision": "2", "default": "91.6", "insert_after": "net_weight"},
			{"fieldname": "fine_weight", "label": "Fine Weight (g)", "fieldtype": "Float", "precision": "3", "read_only": 1, "insert_after": "touch", "in_list_view": 1},
			{"fieldname": "metal_rate", "label": "Metal Rate (\u20b9/g)", "fieldtype": "Currency", "insert_after": "fine_weight", "in_list_view": 1},
			{"fieldname": "making_mode", "label": "Making Mode", "fieldtype": "Select", "options": "Fixed\nPer Gram\nPercentage\nPiece Rate\nAll-in", "default": "Per Gram", "insert_after": "metal_rate"},
			{"fieldname": "making_rate", "label": "Making Rate", "fieldtype": "Currency", "insert_after": "making_mode"},
			{"fieldname": "making_amount", "label": "Making Amount (\u20b9)", "fieldtype": "Currency", "insert_after": "making_rate", "in_list_view": 1},
			{"fieldname": "wastage_pct", "label": "Wastage / VA (%)", "fieldtype": "Percent", "default": "0", "insert_after": "making_amount"},
			{"fieldname": "wastage_weight", "label": "Wastage Weight (g)", "fieldtype": "Float", "precision": "3", "read_only": 1, "insert_after": "wastage_pct"},
			{"fieldname": "wastage_amount", "label": "Wastage Amount (\u20b9)", "fieldtype": "Currency", "read_only": 1, "insert_after": "wastage_weight"},
			{"fieldname": "metal_rate_ref", "label": "Metal Rate Reference", "fieldtype": "Link", "options": "Metal Rate", "insert_after": "wastage_amount"},
		]
	}

	create_custom_fields(custom_fields, update=True)
	print("Custom fields successfully configured across ERPNext DocTypes.")


def setup_workspace_and_sidebar_records():
	"""Ensures the Workspace, Sidebars, and Dock are imported/updated in the database."""
	from frappe.modules.import_file import import_file_by_path
	import glob
	import os

	base_path = os.path.dirname(__file__)
	ws_file = os.path.join(base_path, "ob_silver", "workspace", "ob_silver", "ob_silver.json")
	if os.path.exists(ws_file):
		try:
			import_file_by_path(ws_file, force=True, ignore_version=True)
			print("Workspace imported into database.")
		except Exception as e:
			frappe.log_error(f"Error importing workspace: {e}", "Jewellery Setup")

	for sb_file in sorted(glob.glob(os.path.join(base_path, "ob_silver", "sidebar", "*", "*.json"))):
		try:
			import_file_by_path(sb_file, force=True, ignore_version=True)
		except Exception as e:
			frappe.log_error(f"Error importing sidebar {sb_file}: {e}", "Jewellery Setup")

	dock_file = os.path.join(base_path, "dock", "ob_silver", "ob_silver.json")
	if os.path.exists(dock_file):
		try:
			import_file_by_path(dock_file, force=True, ignore_version=True)
			print("Dock imported into database.")
		except Exception as e:
			frappe.log_error(f"Error importing dock: {e}", "Jewellery Setup")
