import frappe
from frappe import _


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"fieldname": "name", "label": _("Karigar Job"), "fieldtype": "Link", "options": "Karigar Job", "width": 150},
		{"fieldname": "karigar", "label": _("Artisan / Karigar"), "fieldtype": "Link", "options": "Supplier", "width": 170},
		{"fieldname": "job_type", "label": _("Job Type"), "fieldtype": "Data", "width": 115},
		{"fieldname": "metal_type", "label": _("Metal Type"), "fieldtype": "Link", "options": "Metal Type", "width": 100},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 115},
		{"fieldname": "issued_fine_weight", "label": _("Issued Fine (g)"), "fieldtype": "Float", "precision": 3, "width": 120},
		{"fieldname": "total_fine_returned", "label": _("Returned Fine (g)"), "fieldtype": "Float", "precision": 3, "width": 130},
		{"fieldname": "fine_variance", "label": _("Variance / Loss (g)"), "fieldtype": "Float", "precision": 3, "width": 135},
		{"fieldname": "loss_tolerance_pct", "label": _("Tolerance %"), "fieldtype": "Percent", "width": 100},
		{"fieldname": "labour_charge", "label": _("Labour (₹)"), "fieldtype": "Currency", "width": 110},
		{"fieldname": "supervisor_approval", "label": _("Approved"), "fieldtype": "Check", "width": 85},
	]

	cond = {"docstatus": ["!=", 2]}
	for key in ("karigar", "metal_type", "status"):
		if filters.get(key):
			cond[key] = filters[key]

	data = frappe.get_all(
		"Karigar Job",
		filters=cond,
		fields=[c["fieldname"] for c in columns],
		order_by="creation desc",
	)
	return columns, data
