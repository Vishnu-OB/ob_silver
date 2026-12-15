import frappe
from frappe import _


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"fieldname": "name", "label": _("Tag ID"), "fieldtype": "Link", "options": "Jewellery Tag", "width": 160},
		{"fieldname": "item_code", "label": _("Item Code"), "fieldtype": "Link", "options": "Item", "width": 130},
		{"fieldname": "item_name", "label": _("Item Name"), "fieldtype": "Data", "width": 180},
		{"fieldname": "metal_type", "label": _("Metal Type"), "fieldtype": "Link", "options": "Metal Type", "width": 100},
		{"fieldname": "touch", "label": _("Touch %"), "fieldtype": "Float", "precision": 2, "width": 85},
		{"fieldname": "gross_weight", "label": _("Gross (g)"), "fieldtype": "Float", "precision": 3, "width": 95},
		{"fieldname": "stone_weight", "label": _("Stone (g)"), "fieldtype": "Float", "precision": 3, "width": 90},
		{"fieldname": "net_metal_weight", "label": _("Net (g)"), "fieldtype": "Float", "precision": 3, "width": 95},
		{"fieldname": "fine_weight", "label": _("Fine (g)"), "fieldtype": "Float", "precision": 3, "width": 95},
		{"fieldname": "huid", "label": _("HUID"), "fieldtype": "Data", "width": 110},
		{"fieldname": "warehouse", "label": _("Warehouse"), "fieldtype": "Link", "options": "Warehouse", "width": 150},
		{"fieldname": "tag_status", "label": _("Tag Status"), "fieldtype": "Data", "width": 100},
		{"fieldname": "qc_status", "label": _("QC Status"), "fieldtype": "Data", "width": 95},
		{"fieldname": "making_value", "label": _("Making (₹)"), "fieldtype": "Currency", "width": 110},
	]

	cond = {}
	for key in ("metal_type", "tag_status", "qc_status", "warehouse"):
		if filters.get(key):
			cond[key] = filters[key]

	data = frappe.get_all(
		"Jewellery Tag",
		filters=cond,
		fields=[c["fieldname"] for c in columns],
		order_by="creation desc",
	)
	return columns, data
