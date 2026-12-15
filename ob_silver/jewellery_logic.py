# Copyright (c) 2026, vishnu and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt, nowdate, nowtime, now_datetime


def validate_jewellery_document(doc, method=None):
	"""
	Validates jewellery items, calculates weights, purity, fine grams and making charges.
	Enforces BRD Section 20.4 & 20.5 server-side validation guards.
	"""
	items = getattr(doc, "items", None)
	if not items and hasattr(doc, "weight_details"):
		items = doc.weight_details
	if not items and doc.doctype == "Quality Inspection":
		items = [doc]

	if items:
		# Auto-fill metal_rate on Sales Invoice from submitted/approved Metal Rate Fixing linked to Sales Order
		if doc.doctype == "Sales Invoice":
			so_names = list({getattr(r, "sales_order", None) for r in items if getattr(r, "sales_order", None) and not flt(getattr(r, "metal_rate", 0.0))})
			if so_names:
				fixings = frappe.get_all(
					"Metal Rate Fixing",
					filters={"sales_order": ["in", so_names], "docstatus": ["!=", 2]},
					or_filters=[["docstatus", "=", 1], ["status", "in", ["Approved", "Posted"]]],
					fields=["name", "sales_order", "metal_type", "agreed_rate", "fixed_weight", "touch"],
					order_by="fixing_time desc, creation desc",
				)
				fixing_by_so = {}
				for fx in fixings:
					fixing_by_so.setdefault(fx.sales_order, []).append(fx)

				tag_ids = [getattr(r, "jewellery_tag", None) for r in items if getattr(r, "jewellery_tag", None)]
				tag_metals = {}
				if tag_ids:
					tag_metals = dict(
						frappe.get_all("Jewellery Tag", filters={"name": ["in", tag_ids]}, fields=["name", "metal_type"], as_list=True)
					)

				for row in items:
					so = getattr(row, "sales_order", None)
					if so and not flt(getattr(row, "metal_rate", 0.0)) and so in fixing_by_so:
						row_metal = tag_metals.get(getattr(row, "jewellery_tag", None))
						matched = next((fx for fx in fixing_by_so[so] if not row_metal or fx.metal_type == row_metal), fixing_by_so[so][0])
						if flt(matched.agreed_rate) > 0:
							row.metal_rate = flt(matched.agreed_rate)
						fixed_wt = flt(matched.fixed_weight)
						if fixed_wt > 0:
							if not flt(getattr(row, "gross_weight", 0.0)):
								row.gross_weight = fixed_wt
							elif flt(row.gross_weight) > fixed_wt:
								frappe.throw(
									_("Row: Gross Weight ({0}g) exceeds Fixed Gross Weight ({1}g) in Metal Rate Fixing {2}.").format(
										round(flt(row.gross_weight), 3), round(fixed_wt, 3), matched.name
									),
									title=_("Fixed Weight Exceeded"),
								)

		for idx, row in enumerate(items, 1):
			gross = flt(getattr(row, "gross_weight", 0.0))
			stone = flt(getattr(row, "stone_weight", 0.0)) or flt(getattr(row, "stone_deduction_weight", 0.0))
			other = (
				flt(getattr(row, "other_deduction", 0.0))
				or flt(getattr(row, "deduction_weight", 0.0))
				or flt(getattr(row, "other_deductions", 0.0))
				or flt(getattr(row, "other_deduction_weight", 0.0))
			)
			
			# Guard: Deductions cannot exceed gross weight (BRD Section 20.4)
			if gross > 0 and (stone + other) > gross:
				frappe.throw(
					_("Row #{0}: Total deductions ({1}g) cannot exceed Gross Weight ({2}g).").format(
						idx, round(stone + other, 3), round(gross, 3)
					),
					title=_("Invalid Weight Deductions")
				)

			net = max(0.0, gross - (stone + other))
			if hasattr(row, "net_metal_weight"):
				row.net_metal_weight = net
			if hasattr(row, "net_weight"):
				row.net_weight = net

			touch = flt(getattr(row, "touch", 0.0)) or flt(getattr(row, "tested_touch", 0.0)) or flt(getattr(row, "approved_touch", 0.0)) or 91.6
			if hasattr(row, "fine_weight") and net > 0:
				row.fine_weight = round(net * (touch / 100.0), 3)

			# Making Charge Calculation
			making_mode = getattr(row, "making_mode", None)
			making_rate = flt(getattr(row, "making_rate", 0.0))
			if making_mode and making_rate > 0 and hasattr(row, "making_amount"):
				if making_mode == "Per Gram":
					row.making_amount = round(net * making_rate, 2)
				elif making_mode == "Fixed":
					row.making_amount = round(making_rate, 2)
				elif making_mode == "Percentage":
					metal_rate = flt(getattr(row, "metal_rate", 0.0))
					row.making_amount = round((net * metal_rate) * (making_rate / 100.0), 2)

			# Wastage / VA Calculation
			wastage_pct = flt(getattr(row, "wastage_pct", 0.0))
			wastage_wt = round(net * (wastage_pct / 100.0), 3) if net > 0 else 0.0
			if hasattr(row, "wastage_weight"):
				row.wastage_weight = wastage_wt
			if hasattr(row, "wastage_amount"):
				metal_rate = flt(getattr(row, "metal_rate", 0.0))
				row.wastage_amount = round(wastage_wt * metal_rate, 2)

			# Guard: Tag Status & QC validation on Sales / Dispatch (BRD Section 20.4 & 20.5 / AC-04)
			tag_id = getattr(row, "jewellery_tag", None)
			if tag_id and doc.doctype in ["POS Invoice", "Sales Invoice", "Delivery Note"]:
				_validate_tag_for_sale(tag_id, idx, doc, row)

	# Validate Wholesale Dispatch Tag Detail rows on Delivery Note
	if doc.doctype == "Delivery Note" and getattr(doc, "wholesale_dispatch_tag_details", None):
		for idx, row in enumerate(doc.wholesale_dispatch_tag_details, 1):
			if getattr(row, "tag_id", None):
				_validate_tag_for_sale(row.tag_id, idx, doc, row)

	# Document-level validations & calculations:
	# 1. Quotation & Sales Order header estimated_fine_weight
	if doc.doctype in ["Quotation", "Sales Order"] and flt(getattr(doc, "estimated_net_weight", 0.0)) > 0:
		touch_basis = flt(getattr(doc, "touch_basis", 0.0)) or 91.6
		doc.estimated_fine_weight = round(flt(doc.estimated_net_weight) * (touch_basis / 100.0), 3)

	# 2. POS Closing Entry old metal exchange reconciliation
	if doc.doctype == "POS Closing Entry":
		_reconcile_pos_closing_metal(doc)

	# 3. POS Invoice Old Metal Intake Guard (BRD Section 20.5 / AC-05)
	if doc.doctype == "POS Invoice" and getattr(doc, "old_metal_intake", None):
		intake = frappe.db.get_value(
			"Old Metal Intake",
			doc.old_metal_intake,
			["status", "valuation_amount"],
			as_dict=True
		)
		if intake and intake.status not in ["QC Approved", "Valued", "Settlement Approved", "Posted"]:
			frappe.throw(
				_("Old Metal Intake {0} must be QC Approved before exchange credit can be applied.").format(
					doc.old_metal_intake
				),
				title=_("Unapproved Old Metal Exchange")
			)

	# 2. Karigar Job Variance Tolerance Guard (BRD Section 20.4 & 20.5 / AC-10)
	if doc.doctype == "Karigar Job":
		issued = flt(doc.issued_fine_weight)
		returned = flt(doc.returned_piece_fine_weight) + flt(doc.scrap_fine_weight)
		doc.total_fine_returned = returned
		variance = issued - returned
		doc.fine_variance = variance

		tolerance_pct = flt(doc.loss_tolerance_pct) or 1.0
		allowed_loss = issued * (tolerance_pct / 100.0)

		# If variance exceeds allowed loss tolerance, require supervisor approval
		if variance > allowed_loss and not doc.supervisor_approval:
			if doc.status in ["Closed", "Reconciliation"]:
				frappe.throw(
					_("Actual fine metal loss ({0}g) exceeds allowed tolerance of {1}% ({2}g). Supervisor approval is mandatory to close this Karigar Job.").format(
						round(variance, 3), tolerance_pct, round(allowed_loss, 3)
					),
					title=_("Loss Tolerance Exceeded")
				)


def on_submit_metal_transaction(doc, method=None):
	"""Auto-posts fine pure metal grams into Metal Ledger Entry on document submission."""
	if doc.doctype == "Purchase Receipt":
		for row in doc.items:
			if flt(getattr(row, "fine_weight", 0.0)) > 0:
				create_metal_ledger_entry(
					metal_type=row.metal_type or "Gold",
					party_type="Supplier",
					party=doc.supplier,
					voucher_type=doc.doctype,
					voucher_no=doc.name,
					direction="In",
					gross_weight=row.gross_weight,
					net_weight=row.net_metal_weight,
					touch=row.touch,
					fine_weight=row.fine_weight,
					rate=row.rate,
					value=row.amount,
					remarks=f"Purchase Receipt fine metal intake from {doc.supplier}"
				)
				# Update Jewellery Tag status if present
				if getattr(row, "jewellery_tag", None):
					frappe.db.set_value("Jewellery Tag", row.jewellery_tag, {
						"tag_status": "Available" if getattr(row, "jewellery_qc_status", "Pending") == "Passed" else "QC Hold",
						"warehouse": row.warehouse
					})

	elif doc.doctype == "Old Metal Intake":
		if flt(doc.fine_weight) > 0:
			create_metal_ledger_entry(
				metal_type=doc.metal_type or "Gold",
				party_type="Customer",
				party=doc.customer,
				voucher_type=doc.doctype,
				voucher_no=doc.name,
				direction="In",
				gross_weight=doc.gross_weight,
				net_weight=doc.net_weight,
				touch=doc.approved_touch or doc.tested_touch,
				fine_weight=doc.fine_weight,
				rate=doc.metal_rate,
				value=doc.valuation_amount,
				remarks=f"Old Metal Intake exchange credit for {doc.customer}"
			)
			frappe.db.set_value("Old Metal Intake", doc.name, "status", "Posted")

	elif doc.doctype == "Metal Settlement":
		if flt(doc.fine_weight_settled) > 0:
			direction = "Out" if doc.party_type == "Customer" else "In"
			mle_name = create_metal_ledger_entry(
				metal_type=doc.metal_type or "Gold",
				party_type=doc.party_type,
				party=doc.party,
				voucher_type=doc.doctype,
				voucher_no=doc.name,
				direction=direction,
				fine_weight=doc.fine_weight_settled,
				rate=doc.settlement_rate,
				value=doc.settlement_amount,
				remarks=f"{doc.settlement_type} settlement of {doc.fine_weight_settled}g pure {doc.metal_type}"
			)
			frappe.db.set_value("Metal Settlement", doc.name, {
				"status": "Submitted",
				"metal_ledger_entry": mle_name,
			})

	elif doc.doctype in ["POS Invoice", "Sales Invoice"]:
		for row in doc.items:
			if getattr(row, "jewellery_tag", None):
				frappe.db.set_value("Jewellery Tag", row.jewellery_tag, {
					"tag_status": "Sold"
				})

	elif doc.doctype == "Delivery Note":
		for row in doc.items:
			if getattr(row, "jewellery_tag", None):
				frappe.db.set_value("Jewellery Tag", row.jewellery_tag, "tag_status", "Sold")
				if getattr(row, "name", None):
					frappe.db.set_value("Delivery Note Item", row.name, "dispatch_verified", 1)
		for row in getattr(doc, "wholesale_dispatch_tag_details", None) or []:
			if getattr(row, "tag_id", None) and getattr(row, "dispatched", 1):
				frappe.db.set_value("Jewellery Tag", row.tag_id, "tag_status", "Sold")

	elif doc.doctype == "Quality Inspection":
		tag_id = getattr(doc, "jewellery_tag", None)
		if tag_id and frappe.db.exists("Jewellery Tag", tag_id):
			disposition = getattr(doc, "jewellery_qc_disposition", None) or (
				"Passed" if doc.status == "Accepted" else "Rejected"
			)
			passed = disposition == "Passed" and doc.status != "Rejected"
			updates = {
				"qc_status": "Passed" if passed else "Rejected",
				"tag_status": "Available" if passed else "QC Hold",
			}
			if getattr(doc, "huid", None):
				updates["huid"] = doc.huid
			if getattr(doc, "hallmark_status", None) == "Verified":
				updates["hallmark_status"] = "Hallmarked"
			frappe.db.set_value("Jewellery Tag", tag_id, updates)


def on_cancel_metal_transaction(doc, method=None):
	"""Reverses metal ledger entries when parent transaction is cancelled."""
	entries = frappe.get_all(
		"Metal Ledger Entry",
		filters={"voucher_type": doc.doctype, "voucher_no": doc.name},
		pluck="name"
	)
	for entry_name in entries:
		frappe.delete_doc("Metal Ledger Entry", entry_name, force=1, ignore_permissions=True)

	if doc.doctype == "Metal Settlement":
		frappe.db.set_value("Metal Settlement", doc.name, {
			"status": "Cancelled",
			"metal_ledger_entry": None,
		})
		return

	if doc.doctype == "Old Metal Intake":
		frappe.db.set_value("Old Metal Intake", doc.name, "status", "Cancelled")
		return

	if doc.doctype == "Quality Inspection":
		tag_id = getattr(doc, "jewellery_tag", None)
		if tag_id and frappe.db.exists("Jewellery Tag", tag_id):
			frappe.db.set_value("Jewellery Tag", tag_id, {
				"qc_status": "Pending",
				"tag_status": "QC Hold",
			})
		return

	# Reset tag statuses on cancellation unless another submitted sale/dispatch still holds the tag
	items = getattr(doc, "items", []) or []
	for row in items:
		tag_id = getattr(row, "jewellery_tag", None)
		if tag_id and frappe.db.exists("Jewellery Tag", tag_id):
			if not _is_tag_sold_elsewhere(tag_id, doc.doctype, doc.name):
				frappe.db.set_value("Jewellery Tag", tag_id, "tag_status", "Available")
		if doc.doctype == "Delivery Note" and getattr(row, "name", None):
			frappe.db.set_value("Delivery Note Item", row.name, "dispatch_verified", 0)

	if doc.doctype == "Delivery Note":
		for row in getattr(doc, "wholesale_dispatch_tag_details", None) or []:
			tag_id = getattr(row, "tag_id", None)
			if tag_id and frappe.db.exists("Jewellery Tag", tag_id):
				if not _is_tag_sold_elsewhere(tag_id, doc.doctype, doc.name):
					frappe.db.set_value("Jewellery Tag", tag_id, "tag_status", "Available")


def _validate_tag_for_sale(tag_id, idx, doc, row):
	"""Ensure a Jewellery Tag is Available/Reserved and QC-passed before sale or dispatch."""
	tag = frappe.db.get_value(
		"Jewellery Tag",
		tag_id,
		["tag_status", "qc_status", "item_code"],
		as_dict=True,
	)
	if not tag or doc.docstatus == 2:
		return

	# Allow invoicing an already-dispatched Delivery Note, or dispatching an already-billed Sales Invoice
	already_sold_on_paired_doc = False
	if tag.tag_status == "Sold":
		if doc.doctype == "Sales Invoice" and getattr(row, "delivery_note", None):
			already_sold_on_paired_doc = bool(
				frappe.db.get_value("Delivery Note", row.delivery_note, "docstatus") == 1
				and frappe.db.exists("Delivery Note Item", {"parent": row.delivery_note, "jewellery_tag": tag_id})
			)
		elif doc.doctype == "Delivery Note" and getattr(row, "against_sales_invoice", None):
			already_sold_on_paired_doc = bool(
				frappe.db.get_value("Sales Invoice", row.against_sales_invoice, "docstatus") == 1
				and frappe.db.exists("Sales Invoice Item", {"parent": row.against_sales_invoice, "jewellery_tag": tag_id})
			)

	if not already_sold_on_paired_doc and tag.tag_status not in ["Available", "Reserved"]:
		if not getattr(doc, "supervisor_approval", False):
			frappe.throw(
				_("Row #{0}: Jewellery Tag {1} is in '{2}' status. Only 'Available' tags can be sold or dispatched.").format(
					idx, tag_id, tag.tag_status
				),
				title=_("Tag Not Available for Sale"),
			)

	if tag.qc_status in ["Rejected", "Hold"]:
		frappe.throw(
			_("Row #{0}: Jewellery Tag {1} has QC Status '{2}'. It cannot be released.").format(
				idx, tag_id, tag.qc_status
			),
			title=_("Tag QC Blocked"),
		)


def _is_tag_sold_elsewhere(tag_id, exclude_doctype, exclude_name):
	"""Return True if another submitted Sales Invoice, POS Invoice, or Delivery Note references tag_id."""
	checks = [
		("POS Invoice", "POS Invoice Item"),
		("Sales Invoice", "Sales Invoice Item"),
		("Delivery Note", "Delivery Note Item"),
	]
	for parent_dt, child_dt in checks:
		parents = frappe.get_all(child_dt, filters={"jewellery_tag": tag_id}, pluck="parent")
		for p in set(parents):
			if parent_dt == exclude_doctype and p == exclude_name:
				continue
			if frappe.db.get_value(parent_dt, p, "docstatus") == 1:
				return True
	return False


def _reconcile_pos_closing_metal(doc):
	"""Compute expected old metal exchange weight/value and variance on POS Closing Entry."""
	pos_names = [
		r.pos_invoice
		for r in (getattr(doc, "pos_invoices", None) or [])
		if getattr(r, "pos_invoice", None)
	]
	expected_val = 0.0
	expected_g = 0.0
	if pos_names:
		pos_rows = frappe.get_all(
			"POS Invoice",
			filters={"name": ["in", pos_names], "docstatus": 1},
			fields=["metal_exchange_total", "old_metal_intake"],
		)
		expected_val = sum(flt(r.metal_exchange_total) for r in pos_rows)
		omi_names = list({r.old_metal_intake for r in pos_rows if r.old_metal_intake})
		if omi_names:
			expected_g = sum(
				flt(w)
				for w in frappe.get_all(
					"Old Metal Intake",
					filters={"name": ["in", omi_names], "docstatus": ["!=", 2]},
					pluck="fine_weight",
				)
			)

	doc.expected_metal_credit_g = round(expected_g, 3)
	doc.expected_metal_val = round(expected_val, 2)
	doc.metal_variance_g = round(flt(getattr(doc, "actual_metal_credit_g", 0.0)) - flt(doc.expected_metal_credit_g), 3)


def _cancel_karigar_mle(karigar_job_name):
	"""Delete Metal Ledger Entries posted for a Karigar Job."""
	entries = frappe.get_all(
		"Metal Ledger Entry",
		filters={"voucher_type": "Karigar Job", "voucher_no": karigar_job_name},
		pluck="name",
	)
	for entry_name in entries:
		frappe.delete_doc("Metal Ledger Entry", entry_name, force=1, ignore_permissions=True)


def create_metal_ledger_entry(
	metal_type,
	party_type,
	party,
	voucher_type,
	voucher_no,
	direction,
	fine_weight,
	gross_weight=0.0,
	net_weight=0.0,
	touch=100.0,
	rate=0.0,
	value=0.0,
	remarks=""
):
	"""Helper to create an immutable sub-ledger record."""
	mle = frappe.get_doc({
		"doctype": "Metal Ledger Entry",
		"posting_date": nowdate(),
		"posting_time": nowtime(),
		"metal_type": metal_type,
		"party_type": party_type,
		"party": party,
		"voucher_type": voucher_type,
		"voucher_no": voucher_no,
		"direction": direction,
		"gross_weight": flt(gross_weight, 3),
		"net_weight": flt(net_weight, 3),
		"touch": flt(touch, 2),
		"fine_weight": flt(fine_weight, 3),
		"rate": flt(rate, 2),
		"value": flt(value, 2),
		"remarks": remarks
	})
	mle.flags.ignore_permissions = True
	mle.insert()
	return mle.name


def get_party_metal_balances(party_type, party):
	"""Return per-metal net fine balance rows for a Customer or Supplier."""
	if not (party_type and party):
		return []

	return frappe.db.sql(
		"""
		SELECT
			metal_type,
			SUM(CASE WHEN direction = 'In' THEN fine_weight ELSE 0 END) AS in_fine_weight,
			SUM(CASE WHEN direction = 'Out' THEN fine_weight ELSE 0 END) AS out_fine_weight,
			SUM(CASE WHEN direction = 'In' THEN fine_weight ELSE -fine_weight END) AS balance_fine_weight
		FROM `tabMetal Ledger Entry`
		WHERE party_type = %(party_type)s AND party = %(party)s
		GROUP BY metal_type
		ORDER BY metal_type
		""",
		{"party_type": party_type, "party": party},
		as_dict=True,
	)


def format_metal_balance_summary(balances):
	"""Format non-zero per-metal fine balances into a compact read-only string."""
	parts = [
		f"{row.metal_type}: {flt(row.balance_fine_weight, 3):.3f} g"
		for row in (balances or [])
		if abs(flt(row.balance_fine_weight)) >= 0.001
	]
	return " | ".join(parts) if parts else "0.000 g"


def onload_party_metal_balance(doc, method=None):
	"""Populate read-only remaining metal summary and onload data on Customer/Supplier."""
	if not doc.name or doc.is_new():
		return
	balances = get_party_metal_balances(doc.doctype, doc.name)
	if hasattr(doc, "remaining_metal_to_settle"):
		doc.remaining_metal_to_settle = format_metal_balance_summary(balances)
	doc.set_onload("metal_balances", balances)


@frappe.whitelist()
def get_party_metal_balance(party_type: str, party: str):
	"""Whitelisted lookup for live remaining metal balance per party."""
	if party_type not in ("Customer", "Supplier"):
		frappe.throw(_("Invalid party type for metal balance lookup."))
	frappe.has_permission(party_type, "read", party, throw=True)
	balances = get_party_metal_balances(party_type, party)
	return {"balances": balances, "summary": format_metal_balance_summary(balances)}


def _add_metal_settlement_to_dashboard(data):
	data.setdefault("non_standard_fieldnames", {})["Metal Settlement"] = "party"
	transactions = data.setdefault("transactions", [])
	for group in transactions:
		if "Metal Settlement" in group.get("items", []):
			return data
	transactions.append({"label": _("Metal Settlements"), "items": ["Metal Settlement"]})
	return data


def get_customer_dashboard_data(data):
	return _add_metal_settlement_to_dashboard(data)


def get_supplier_dashboard_data(data):
	return _add_metal_settlement_to_dashboard(data)


def get_tag_qr_code(val, scale=2):
	"""Returns a Base64-encoded PNG QR code data URI for print formats and Jinja templates."""
	from pyqrcode import create as qrcreate
	tag_val = str(val or "TAG")
	qr = qrcreate(tag_val)
	return f"data:image/png;base64,{qr.png_as_base64_str(scale=scale)}"

