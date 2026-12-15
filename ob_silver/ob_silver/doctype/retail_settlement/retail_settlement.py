# Copyright (c) 2026, vishnu and contributors
# For license information, please see license.txt

from frappe.model.document import Document
from frappe.utils import flt


class RetailSettlement(Document):
	def validate(self):
		header_total = sum(
			flt(getattr(self, field, 0.0))
			for field in ("cash_amount", "card_amount", "upi_amount", "bank_amount", "metal_exchange_amount")
		)
		rows_total = sum(flt(row.amount) for row in (self.settlement_summary or []))
		total_settled = round(rows_total if rows_total > 0 else header_total, 2)
		invoice_total = flt(self.invoice_total)

		self.total_settled = total_settled
		self.balance_due = round(max(0.0, invoice_total - total_settled), 2)
		self.refund_amount = round(max(0.0, total_settled - invoice_total), 2)
