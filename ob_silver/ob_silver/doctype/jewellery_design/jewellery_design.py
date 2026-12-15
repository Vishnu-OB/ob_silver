# Copyright (c) 2026, vishnu and contributors
# For license information, please see license.txt

from frappe.model.document import Document
from frappe.utils import flt


class JewelleryDesign(Document):
	def validate(self):
		gross = flt(self.target_gross_weight)
		stone = flt(self.stone_weight)
		if gross > 0 and stone > gross:
			from frappe import throw, _
			throw(_("Stone Weight cannot exceed Target Gross Weight."))
		self.target_net_weight = max(0.0, gross - stone)
