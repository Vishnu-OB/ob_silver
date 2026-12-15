import frappe


def has_app_permission():
	"""Check if current user has permission to view OB Silver app."""
	return frappe.session.user != "Guest"
