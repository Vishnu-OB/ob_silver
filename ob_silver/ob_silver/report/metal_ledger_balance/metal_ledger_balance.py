import frappe
from frappe import _


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"fieldname": "party_type", "label": _("Party Type"), "fieldtype": "Data", "width": 110},
		{"fieldname": "party", "label": _("Party"), "fieldtype": "Dynamic Link", "options": "party_type", "width": 180},
		{"fieldname": "metal_type", "label": _("Metal Type"), "fieldtype": "Link", "options": "Metal Type", "width": 110},
		{"fieldname": "in_fine_weight", "label": _("Fine In (g)"), "fieldtype": "Float", "precision": 3, "width": 120},
		{"fieldname": "out_fine_weight", "label": _("Fine Out (g)"), "fieldtype": "Float", "precision": 3, "width": 120},
		{"fieldname": "balance_fine_weight", "label": _("Net Fine Balance (g)"), "fieldtype": "Float", "precision": 3, "width": 150},
		{"fieldname": "net_value", "label": _("Net Value (₹)"), "fieldtype": "Currency", "width": 130},
		{"fieldname": "entry_count", "label": _("Entries"), "fieldtype": "Int", "width": 85},
	]

	conditions = []
	values = {}
	if filters.get("metal_type"):
		conditions.append("metal_type = %(metal_type)s")
		values["metal_type"] = filters["metal_type"]
	if filters.get("party_type"):
		conditions.append("party_type = %(party_type)s")
		values["party_type"] = filters["party_type"]
	if filters.get("party"):
		conditions.append("party = %(party)s")
		values["party"] = filters["party"]
	if filters.get("from_date"):
		conditions.append("posting_date >= %(from_date)s")
		values["from_date"] = filters["from_date"]
	if filters.get("to_date"):
		conditions.append("posting_date <= %(to_date)s")
		values["to_date"] = filters["to_date"]

	where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
	data = frappe.db.sql(
		f"""
		SELECT
			party_type,
			party,
			metal_type,
			SUM(CASE WHEN direction = 'In' THEN fine_weight ELSE 0 END) AS in_fine_weight,
			SUM(CASE WHEN direction = 'Out' THEN fine_weight ELSE 0 END) AS out_fine_weight,
			SUM(CASE WHEN direction = 'In' THEN fine_weight ELSE -fine_weight END) AS balance_fine_weight,
			SUM(CASE WHEN direction = 'In' THEN IFNULL(value, 0) ELSE -IFNULL(value, 0) END) AS net_value,
			COUNT(name) AS entry_count
		FROM `tabMetal Ledger Entry`
		{where_clause}
		GROUP BY party_type, party, metal_type
		ORDER BY party_type, party, metal_type
		""",
		values,
		as_dict=True,
	)
	return columns, data
