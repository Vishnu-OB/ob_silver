# Copyright (c) 2026, vishnu and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import flt


class MetalRateFixing(Document):
	def validate(self):
		fixed_wt = flt(self.fixed_weight)
		touch = flt(self.touch) or 91.6
		self.fine_weight = round(fixed_wt * (touch / 100.0), 3)

		rate = flt(self.agreed_rate)
		basis = self.fine_weight if self.fine_weight > 0 else fixed_wt
		self.fixed_value = round(basis * rate, 2)

	def on_submit(self):
		self.db_set("status", "Approved")
		_sync_sales_order_rate_fixing(self.sales_order)

	def on_cancel(self):
		self.db_set("status", "Cancelled")
		_sync_sales_order_rate_fixing(self.sales_order)


def _sync_sales_order_rate_fixing(sales_order):
	"""Recalculate fixed/unfixed fine weights and status on a linked Sales Order."""
	if not sales_order or not frappe.db.exists("Sales Order", sales_order):
		return

	fixed_fine = sum(
		flt(w)
		for w in frappe.get_all(
			"Metal Rate Fixing",
			filters={"sales_order": sales_order, "docstatus": 1},
			pluck="fine_weight",
		)
	)
	fixed_fine = round(fixed_fine, 3)

	so = frappe.db.get_value(
		"Sales Order",
		sales_order,
		["estimated_fine_weight", "estimated_net_weight", "touch_basis"],
		as_dict=True,
	)
	target_fine = flt(so.estimated_fine_weight) if so else 0.0
	if target_fine <= 0 and so and flt(so.estimated_net_weight) > 0:
		target_fine = round(flt(so.estimated_net_weight) * ((flt(so.touch_basis) or 91.6) / 100.0), 3)
	if target_fine <= 0:
		target_fine = sum(
			flt(w)
			for w in frappe.get_all("Sales Order Item", filters={"parent": sales_order}, pluck="fine_weight")
		)
		target_fine = round(target_fine, 3)

	if fixed_fine <= 0:
		status = "Unfixed"
	elif target_fine > 0 and fixed_fine >= target_fine:
		status = "Fully Fixed"
	else:
		status = "Partially Fixed"

	frappe.db.set_value(
		"Sales Order",
		sales_order,
		{
			"fixed_fine_weight": fixed_fine,
			"unfixed_fine_weight": round(max(0.0, target_fine - fixed_fine), 3),
			"rate_fixing_status": status,
		},
	)
