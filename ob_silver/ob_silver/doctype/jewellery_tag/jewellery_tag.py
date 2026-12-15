# Copyright (c) 2026, vishnu and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.model.naming import make_autoname


class JewelleryTag(Document):
	def autoname(self):
		if not self.tag_id:
			abbr_map = {"Gold": "GLD", "Silver": "SLV", "Platinum": "PLA"}
			metal_abbr = abbr_map.get(self.metal_type, (self.metal_type or "GEN")[:3].upper())
			pattern = f"TAG-{metal_abbr}-.YYYY.-.#####"
			candidate = make_autoname(pattern)
			# Advance past manually-seeded Tag IDs if tabSeries lags behind existing records
			while frappe.db.exists("Jewellery Tag", candidate):
				candidate = make_autoname(pattern)
			self.tag_id = candidate
		self.name = self.tag_id

	def get_qr_code(self, scale=2):
		"""Returns a Base64-encoded PNG QR code data URI for the tag ID."""
		from pyqrcode import create as qrcreate
		tag_val = str(self.name or self.tag_id or "TAG")
		qr = qrcreate(tag_val)
		return f"data:image/png;base64,{qr.png_as_base64_str(scale=scale)}"

	def validate(self):
		if not self.tag_id and self.name:
			self.tag_id = self.name
		elif self.tag_id and not self.name:
			self.name = self.tag_id

		# Weight and fine calculation auto-sync
		deductions = (getattr(self, "stone_weight", 0.0) or 0.0) + (getattr(self, "other_deductions", 0.0) or 0.0)
		gross = float(self.gross_weight or 0.0)
		if gross > 0 and deductions > gross:
			frappe.throw(frappe._("Total deductions cannot exceed Gross Weight."))
		self.net_metal_weight = max(0.0, gross - deductions)
		touch = float(self.touch or 91.6)
		self.fine_weight = round(float(self.net_metal_weight) * (touch / 100.0), 3)

		# Making charge auto-sync
		mode = self.making_charge_type or "Per Gram"
		rate = float(self.making_rate or 0.0)
		if mode == "Per Gram":
			self.making_value = round(float(self.net_metal_weight) * rate, 2)
		elif mode in ["Fixed", "Piece Rate"]:
			self.making_value = round(rate, 2)
		elif mode == "Percentage":
			metal_rate = float(getattr(self, "metal_rate", 0.0) or 0.0)
			if metal_rate > 0:
				self.making_value = round((float(self.net_metal_weight) * metal_rate) * (rate / 100.0), 2)

		wastage_pct = float(getattr(self, "wastage_pct", 0.0) or 0.0)
		self.wastage_weight = round(float(self.net_metal_weight) * (wastage_pct / 100.0), 3)
