# Copyright (c) 2026, vishnu and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, now_datetime, nowdate, nowtime


class KarigarJob(Document):
	# ------------------------------------------------------------------
	# validate
	# ------------------------------------------------------------------
	def validate(self):
		# Auto-link Jewellery Design from Finished Item if not explicitly chosen
		if self.item_code and not self.jewellery_design:
			item_design = frappe.db.get_value("Item", self.item_code, "jewellery_design")
			if item_design:
				self.jewellery_design = item_design

		# Fetch design defaults on new doc / when design changes / when touch unset
		if self.jewellery_design and (self.is_new() or self.has_value_changed("jewellery_design") or not self.issued_touch):
			design = frappe.db.get_value(
				"Jewellery Design",
				self.jewellery_design,
				["default_touch", "loss_tolerance_pct"],
				as_dict=True,
			)
			if design:
				if design.default_touch and (self.is_new() or self.has_value_changed("jewellery_design") or not self.issued_touch):
					# Keep caller-specified touch only if it wasn't just the DocType default 91.6 on a new doc
					if not self.issued_touch or self.issued_touch == 91.6 or self.has_value_changed("jewellery_design"):
						self.issued_touch = design.default_touch
						self.returned_touch = design.default_touch
				if design.loss_tolerance_pct and (not self.loss_tolerance_pct or self.loss_tolerance_pct == 1.0 or self.has_value_changed("jewellery_design")):
					self.loss_tolerance_pct = design.loss_tolerance_pct

		self._calc_issued_fine()
		self._calc_return_fines()

		# Variance guard (only when receiving/closing)
		if self.status in ("Received", "Variance Approved", "Closed"):
			self._check_variance()

	# ------------------------------------------------------------------
	# Whitelisted action — Issue metal to Karigar
	# ------------------------------------------------------------------
	@frappe.whitelist()
	def issue_metal(self):
		if self.status != "Draft":
			frappe.throw(_("Job must be in Draft status to Issue metal."))
		if not self.issued_gross_weight or self.issued_gross_weight <= 0:
			frappe.throw(_("Issued Gross Weight is required before issuing."))
		if not self.karigar:
			frappe.throw(_("Artisan / Karigar is required."))

		self._calc_issued_fine()

		issue_wh = self.issue_warehouse or self._default_wh("Raw Metal & Stones")
		karigar_wh = self._default_wh("Karigar Custody")

		item_code = self._get_or_create_metal_item(warehouse=issue_wh)
		se = self._make_stock_entry(
			entry_type="Material Transfer",
			items=[{
				"item_code": item_code,
				"qty": flt(self.issued_gross_weight, 3),
				"s_warehouse": issue_wh,
				"t_warehouse": karigar_wh,
				"gross_weight": flt(self.issued_gross_weight, 3),
				"touch": flt(self.issued_touch, 2),
				"fine_weight": flt(self.issued_fine_weight, 3),
				"metal_movement_type": "Issue to WIP",
				"jewellery_tag": None,
			}],
			remarks=f"Metal issued to {self.karigar} for {self.name} ({self.job_type})",
		)

		from ob_silver.jewellery_logic import create_metal_ledger_entry
		create_metal_ledger_entry(
			metal_type=self.metal_type or "Gold",
			party_type="Supplier",
			party=self.karigar,
			voucher_type="Karigar Job",
			voucher_no=self.name,
			direction="Out",
			gross_weight=flt(self.issued_gross_weight, 3),
			touch=flt(self.issued_touch, 2),
			fine_weight=flt(self.issued_fine_weight, 3),
			remarks=f"Metal issued to Karigar for {self.job_type}",
		)

		self.db_set({
			"status": "Issued",
			"issue_stock_entry": se,
			"issued_on": now_datetime(),
			"issue_warehouse": issue_wh,
		})
		frappe.msgprint(_("Metal issued. Stock Entry {0} created.").format(se), alert=True)

	# ------------------------------------------------------------------
	# Whitelisted action — Receive finished piece + scrap from Karigar
	# ------------------------------------------------------------------
	@frappe.whitelist()
	def receive_piece(self):
		if self.status not in ("Issued", "WIP"):
			frappe.throw(_("Job must be in Issued / WIP status to receive piece."))
		if not self.returned_piece_weight and not self.scrap_dust_weight:
			frappe.throw(_("Enter Returned Piece Weight or Scrap Dust Weight before receiving."))
		if not self.item_code:
			frappe.throw(_("Finished Item is required to create a Jewellery Tag on receive."))

		self._calc_return_fines()
		self._check_variance()

		karigar_wh = self._default_wh("Karigar Custody")
		qc_wh = self.receive_warehouse or self._default_wh("QC Hold")
		scrap_wh = self._default_wh("Recoverable Scrap & Dust")

		se_items = []
		issued_item = self._get_issued_raw_item() if self.issue_stock_entry else None
		if issued_item and flt(self.issued_gross_weight) > 0:
			entry_type = "Repack"
			se_items.append({
				"item_code": issued_item,
				"qty": flt(self.issued_gross_weight, 3),
				"s_warehouse": karigar_wh,
				"t_warehouse": None,
				"gross_weight": flt(self.issued_gross_weight, 3),
				"touch": flt(self.issued_touch, 2),
				"fine_weight": flt(self.issued_fine_weight, 3),
				"metal_movement_type": "WIP Return",
				"jewellery_tag": None,
			})
		else:
			entry_type = "Material Receipt"

		if flt(self.returned_piece_weight) > 0:
			se_items.append({
				"item_code": self.item_code,
				"qty": 1,
				"s_warehouse": None,
				"t_warehouse": qc_wh,
				"is_finished_item": 1 if entry_type == "Repack" else 0,
				"gross_weight": flt(self.returned_piece_weight, 3),
				"touch": flt(self.returned_touch, 2),
				"fine_weight": flt(self.returned_piece_fine_weight, 3),
				"metal_movement_type": "Finished Receipt",
				"jewellery_tag": None,
			})

		if flt(self.scrap_dust_weight) > 0:
			scrap_item = self._get_or_create_scrap_item()
			se_items.append({
				"item_code": scrap_item,
				"qty": flt(self.scrap_dust_weight, 3),
				"s_warehouse": None,
				"t_warehouse": scrap_wh,
				"is_scrap_item": 1 if entry_type == "Repack" else 0,
				"gross_weight": flt(self.scrap_dust_weight, 3),
				"touch": flt(self.scrap_touch, 2),
				"fine_weight": flt(self.scrap_fine_weight, 3),
				"metal_movement_type": "Scrap / Dust",
				"jewellery_tag": None,
			})

		se = self._make_stock_entry(
			entry_type=entry_type,
			items=se_items,
			remarks=f"Finished piece + scrap received from {self.karigar} for {self.name}",
		)

		# Metal Ledger Entry — returns to our stock from karigar
		from ob_silver.jewellery_logic import create_metal_ledger_entry
		if flt(self.total_fine_returned) > 0:
			create_metal_ledger_entry(
				metal_type=self.metal_type or "Gold",
				party_type="Supplier",
				party=self.karigar,
				voucher_type="Karigar Job",
				voucher_no=self.name,
				direction="In",
				gross_weight=flt(self.returned_piece_weight, 3) + flt(self.scrap_dust_weight, 3),
				fine_weight=flt(self.total_fine_returned, 3),
				remarks="Finished piece + scrap fine metal returned by Karigar",
			)

		# Auto-create Jewellery Tag in QC Hold
		tag_name = self._create_jewellery_tag(qc_wh)

		# Labour Purchase Invoice if charge set
		pi_name = None
		if flt(self.labour_charge) > 0:
			pi_name = self._create_labour_pi()

		self.db_set({
			"status": "Received",
			"receive_stock_entry": se,
			"received_on": now_datetime(),
			"receive_warehouse": qc_wh,
			"jewellery_tag": tag_name,
			"labour_purchase_invoice": pi_name,
		})
		frappe.msgprint(
			_("Piece received. Stock Entry {0} and Jewellery Tag {1} created.").format(se, tag_name),
			alert=True,
		)

	# ------------------------------------------------------------------
	# Whitelisted action — Close / mark Closed
	# ------------------------------------------------------------------
	@frappe.whitelist()
	def close_job(self):
		allowed = ("Received", "Variance Approved")
		if self.status not in allowed:
			frappe.throw(_("Job must be Received or Variance Approved to close."))
		self.db_set("status", "Closed")
		frappe.msgprint(_("Karigar Job {0} closed.").format(self.name), alert=True)

	# ------------------------------------------------------------------
	# Whitelisted action — Cancel job & reverse stock entries / MLE
	# ------------------------------------------------------------------
	@frappe.whitelist()
	def cancel_job(self):
		if self.status in ("Closed", "Cancelled"):
			frappe.throw(_("Cannot cancel a job that is already {0}.").format(self.status))
		self.on_cancel()
		frappe.msgprint(_("Karigar Job {0} cancelled.").format(self.name), alert=True)

	# ------------------------------------------------------------------
	# on_cancel — reverse stock entries (receive first to keep Custody non-negative) and MLE
	# ------------------------------------------------------------------
	def on_cancel(self):
		for se_field in ("receive_stock_entry", "issue_stock_entry"):
			se_name = self.get(se_field)
			if se_name and frappe.db.exists("Stock Entry", se_name):
				se = frappe.get_doc("Stock Entry", se_name)
				if se.docstatus == 1:
					se.cancel()

		from ob_silver.jewellery_logic import _cancel_karigar_mle
		_cancel_karigar_mle(self.name)

		if self.jewellery_tag and frappe.db.exists("Jewellery Tag", self.jewellery_tag):
			frappe.db.set_value("Jewellery Tag", self.jewellery_tag, "tag_status", "Scrap")

		self.db_set("status", "Cancelled")

	# ------------------------------------------------------------------
	# helpers
	# ------------------------------------------------------------------
	def _calc_issued_fine(self):
		gross = flt(self.issued_gross_weight)
		touch = flt(self.issued_touch) or 91.6
		self.issued_fine_weight = round(gross * touch / 100.0, 3)

	def _calc_return_fines(self):
		ret_fine = round(flt(self.returned_piece_weight) * (flt(self.returned_touch) or 91.6) / 100.0, 3)
		scrap_fine = round(flt(self.scrap_dust_weight) * (flt(self.scrap_touch) or 91.6) / 100.0, 3)
		self.returned_piece_fine_weight = ret_fine
		self.scrap_fine_weight = scrap_fine
		self.total_fine_returned = round(ret_fine + scrap_fine, 3)
		self.fine_variance = round(flt(self.issued_fine_weight) - self.total_fine_returned, 3)

	def _check_variance(self):
		issued = flt(self.issued_fine_weight)
		if issued <= 0:
			return
		tolerance = flt(self.loss_tolerance_pct) or 1.0
		allowed = round(issued * tolerance / 100.0, 3)
		variance = flt(self.fine_variance)
		if variance > allowed and not self.supervisor_approval:
			frappe.throw(
				_("Metal loss ({0}g) exceeds allowed tolerance {1}% ({2}g). "
				  "Enter a Loss Reason and check Supervisor Approval to proceed.").format(
					round(variance, 3), tolerance, allowed
				),
				title=_("Loss Tolerance Exceeded"),
			)

	def _default_wh(self, prefix):
		"""Find warehouse matching '<prefix> - OB' pattern for the site's company."""
		company_abbr = frappe.db.get_value("Company", frappe.defaults.get_global_default("company"), "abbr") or "OB"
		name = f"{prefix} - {company_abbr}"
		if frappe.db.exists("Warehouse", name):
			return name
		# Fallback: any warehouse containing the prefix
		found = frappe.db.get_value("Warehouse", {"warehouse_name": ["like", f"%{prefix}%"], "is_group": 0}, "name")
		return found or f"Stores - {company_abbr}"

	def _get_issued_raw_item(self):
		"""Return the raw metal item_code used in the issue Stock Entry."""
		if self.issue_stock_entry:
			item = frappe.db.get_value(
				"Stock Entry Detail",
				{"parent": self.issue_stock_entry, "s_warehouse": ["is", "set"]},
				"item_code",
			)
			if item:
				return item
		return self._get_or_create_metal_item()

	def _get_or_create_metal_item(self, warehouse=None):
		"""Return an existing Bullion & Raw Metal item for metal_type (preferring stocked ones), or create one."""
		candidates = frappe.get_all(
			"Item",
			filters={
				"item_group": "Bullion & Raw Metal",
				"metal_type": self.metal_type,
				"is_stock_item": 1,
				"disabled": 0,
			},
			pluck="name",
		)
		if candidates and warehouse:
			stocked = frappe.db.get_value(
				"Bin",
				{"item_code": ["in", candidates], "warehouse": warehouse, "actual_qty": [">", 0]},
				"item_code",
			)
			if stocked:
				return stocked
		if candidates:
			return candidates[0]

		item_code = f"RAW-{(self.metal_type or 'METAL').upper()[:6].replace(' ', '-')}"
		if not frappe.db.exists("Item", item_code):
			frappe.get_doc({
				"doctype": "Item",
				"item_code": item_code,
				"item_name": f"{self.metal_type} Raw Metal",
				"metal_type": self.metal_type,
				"item_group": "Bullion & Raw Metal" if frappe.db.exists("Item Group", "Bullion & Raw Metal") else "All Item Groups",
				"stock_uom": "Gram" if frappe.db.exists("UOM", "Gram") else "g",
				"is_stock_item": 1,
			}).insert(ignore_permissions=True)
		return item_code

	def _get_or_create_scrap_item(self):
		"""Return an existing Recoverable Scrap item for metal_type, or fall back to raw metal item."""
		scrap = frappe.db.get_value(
			"Item",
			{
				"item_group": "Recoverable Scrap",
				"metal_type": self.metal_type,
				"is_stock_item": 1,
				"disabled": 0,
			},
			"name",
		)
		return scrap or self._get_or_create_metal_item()

	def _make_stock_entry(self, entry_type, items, remarks=""):
		"""Create and submit a Stock Entry; return the name."""
		company = frappe.defaults.get_global_default("company")
		se = frappe.get_doc({
			"doctype": "Stock Entry",
			"stock_entry_type": entry_type,
			"company": company,
			"posting_date": nowdate(),
			"posting_time": nowtime(),
			"purpose": entry_type,
			"remarks": remarks,
			"items": [],
		})
		for row in items:
			se.append("items", {
				"item_code": row["item_code"],
				"qty": row["qty"],
				"s_warehouse": row.get("s_warehouse"),
				"t_warehouse": row.get("t_warehouse"),
				"is_finished_item": row.get("is_finished_item", 0),
				"is_scrap_item": row.get("is_scrap_item", 0),
				"basic_rate": 0,
				"set_basic_rate_manually": 1 if (row.get("t_warehouse") and not row.get("s_warehouse")) else 0,
				"allow_zero_valuation_rate": 1,
				# custom jewellery fields (may not exist on all sites but safe to set)
				"gross_weight": row.get("gross_weight", 0.0),
				"net_metal_weight": row.get("gross_weight", 0.0),
				"touch": row.get("touch", 91.6),
				"fine_weight": row.get("fine_weight", 0.0),
				"metal_movement_type": row.get("metal_movement_type", ""),
			})
		se.flags.ignore_permissions = True
		se.flags.ignore_mandatory = True
		se.insert()
		se.submit()
		return se.name

	def _create_jewellery_tag(self, qc_wh):
		"""Create a Jewellery Tag linked to this job and place it in QC Hold."""
		tag = frappe.get_doc({
			"doctype": "Jewellery Tag",
			"item_code": self.item_code,
			"metal_type": self.metal_type,
			"touch": flt(self.returned_touch) or 91.6,
			"gross_weight": flt(self.returned_piece_weight, 3),
			"stone_weight": 0.0,
			"other_deductions": 0.0,
			"making_charge_type": "Per Gram",
			"warehouse": qc_wh,
			"tag_status": "QC Hold",
			"qc_status": "Pending",
			"source_doctype": "Karigar Job",
			"source_docname": self.name,
		})
		tag.flags.ignore_permissions = True
		tag.insert()
		return tag.name

	def _create_labour_pi(self):
		"""Create a draft Purchase Invoice for the labour/making charge."""
		company = frappe.defaults.get_global_default("company")
		expense_account = frappe.db.get_value("Company", company, "default_expense_account") or "Cost of Goods Sold - OB"
		# Use a service item for labour; create if missing
		service_item = "LABOUR-MAKING-CHARGE"
		if not frappe.db.exists("Item", service_item):
			frappe.get_doc({
				"doctype": "Item",
				"item_code": service_item,
				"item_name": "Labour / Making Charge",
				"item_group": "All Item Groups",
				"stock_uom": "Nos" if frappe.db.exists("UOM", "Nos") else "Unit",
				"is_stock_item": 0,
				"is_purchase_item": 1,
			}).insert(ignore_permissions=True)

		pi = frappe.get_doc({
			"doctype": "Purchase Invoice",
			"supplier": self.karigar,
			"company": company,
			"posting_date": nowdate(),
			"bill_no": self.name,
			"bill_date": nowdate(),
			"items": [{
				"item_code": service_item,
				"item_name": "Labour / Making Charge",
				"qty": 1,
				"rate": flt(self.labour_charge, 2),
				"uom": "Nos" if frappe.db.exists("UOM", "Nos") else "Unit",
				"expense_account": expense_account,
				"cost_center": frappe.db.get_value("Company", company, "cost_center"),
			}],
			"remarks": f"Making charge for Karigar Job {self.name}",
		})
		pi.flags.ignore_permissions = True
		pi.flags.ignore_mandatory = True
		pi.insert()
		return pi.name
