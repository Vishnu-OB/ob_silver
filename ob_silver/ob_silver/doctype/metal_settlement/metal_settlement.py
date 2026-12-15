# Copyright (c) 2026, vishnu and contributors
# For license information, please see license.txt

from frappe.model.document import Document
from frappe.utils import flt


class MetalSettlement(Document):
	def validate(self):
		# Weight and fine calculation auto-sync
		if hasattr(self, "gross_weight") and hasattr(self, "net_weight"):
			deductions = getattr(self, "deductions_weight", 0.0) or (getattr(self, "stone_weight", 0.0) + getattr(self, "other_deductions", 0.0))
			self.net_weight = max(0.0, (self.gross_weight or 0.0) - deductions)
		if hasattr(self, "net_metal_weight") and hasattr(self, "gross_weight"):
			deductions = (getattr(self, "stone_weight", 0.0) or 0.0) + (getattr(self, "other_deductions", 0.0) or 0.0)
			self.net_metal_weight = max(0.0, (self.gross_weight or 0.0) - deductions)
		net_wt = getattr(self, "net_metal_weight", None) if hasattr(self, "net_metal_weight") else getattr(self, "net_weight", None)
		touch = getattr(self, "approved_touch", None) or getattr(self, "touch", None) or getattr(self, "tested_touch", None)
		if net_wt is not None and touch is not None and hasattr(self, "fine_weight"):
			self.fine_weight = round(float(net_wt) * (float(touch) / 100.0), 3)

		self.settlement_amount = round(flt(self.fine_weight_settled) * flt(self.settlement_rate), 2)
