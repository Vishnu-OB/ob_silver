import frappe
from frappe import _


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"fieldname": "name", "label": _("Intake Voucher"), "fieldtype": "Link", "options": "Old Metal Intake", "width": 150},
		{"fieldname": "intake_date", "label": _("Intake Date"), "fieldtype": "Datetime", "width": 150},
		{"fieldname": "customer", "label": _("Customer"), "fieldtype": "Link", "options": "Customer", "width": 160},
		{"fieldname": "metal_type", "label": _("Metal Type"), "fieldtype": "Link", "options": "Metal Type", "width": 100},
		{"fieldname": "intake_type", "label": _("Intake Type"), "fieldtype": "Data", "width": 120},
		{"fieldname": "gross_weight", "label": _("Gross (g)"), "fieldtype": "Float", "precision": 3, "width": 95},
		{"fieldname": "net_weight", "label": _("Net (g)"), "fieldtype": "Float", "precision": 3, "width": 95},
		{"fieldname": "approved_touch", "label": _("Approved Touch %"), "fieldtype": "Float", "precision": 2, "width": 125},
		{"fieldname": "fine_weight", "label": _("Fine (g)"), "fieldtype": "Float", "precision": 3, "width": 95},
		{"fieldname": "valuation_amount", "label": _("Valuation (₹)"), "fieldtype": "Currency", "width": 125},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 115},
	]

	cond = {"docstatus": ["!=", 2]}
	for key in ("customer", "metal_type", "status"):
		if filters.get(key):
			cond[key] = filters[key]
	if filters.get("from_date") and filters.get("to_date"):
		cond["intake_date"] = ["between", [f"{filters['from_date']} 00:00:00", f"{filters['to_date']} 23:59:59"]]
	elif filters.get("from_date"):
		cond["intake_date"] = [">=", f"{filters['from_date']} 00:00:00"]
	elif filters.get("to_date"):
		cond["intake_date"] = ["<=", f"{filters['to_date']} 23:59:59"]

	data = frappe.get_all(
		"Old Metal Intake",
		filters=cond,
		fields=[c["fieldname"] for c in columns],
		order_by="intake_date desc",
	)
	return columns, data
