# Copyright (c) 2026, vishnu and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class OldMetalIntake(Document):
	def validate(self):
		gross = flt(self.gross_weight)
		deductions = flt(self.deductions_weight)
		if gross > 0 and deductions > gross:
			frappe.throw(_("Deductions Weight cannot exceed Gross Weight."))

		net_wt = max(0.0, gross - deductions)
		self.net_weight = round(net_wt, 3)

		touch = flt(self.approved_touch) or flt(self.tested_touch)
		self.fine_weight = round(net_wt * (touch / 100.0), 3) if touch > 0 else 0.0
		self.valuation_amount = round(flt(self.fine_weight) * flt(self.metal_rate), 2)
