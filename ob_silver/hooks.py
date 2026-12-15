app_name = "ob_silver"
app_title = "OB Silver"
app_publisher = "vishnu"
app_description = "Jewellery ERP Management for Frappe & ERPNext - Buying, Manufacturing, Selling, Metal Rates, Karigar & Tag Inventory"
app_email = "vishnuelango23@gmail.com"
app_license = "mit"

required_apps = ["erpnext"]

# Apps Screen
# -----------
add_to_apps_screen = [
	{
		"name": "ob_silver",
		"logo": "/assets/ob_silver/logo.png",
		"title": "OB Silver",
		"route": "/desk/rates-and-masters/ob-silver",
	}
]

app_include_js = "/assets/ob_silver/js/shell_guard.js"
boot_session = "ob_silver.boot.extend_bootinfo"

# Installation & Migration
# ------------------------
after_install = "ob_silver.setup.after_migrate"
after_migrate = "ob_silver.setup.after_migrate"

# Jinja Environment Methods
# -------------------------
jinja = {
	"methods": [
		"ob_silver.jewellery_logic.get_tag_qr_code"
	]
}

# Document Events
# ---------------
doctype_js = {
	"POS Invoice": "public/js/jewellery_sales.js",
	"Sales Invoice": "public/js/jewellery_sales.js",
	"Sales Order": "public/js/jewellery_sales.js",
	"Delivery Note": "public/js/jewellery_sales.js",
	"Customer": "public/js/party_metal_settlement.js",
	"Supplier": "public/js/party_metal_settlement.js",
}

override_doctype_dashboards = {
	"Customer": "ob_silver.jewellery_logic.get_customer_dashboard_data",
	"Supplier": "ob_silver.jewellery_logic.get_supplier_dashboard_data",
}

doc_events = {
	"Purchase Receipt": {
		"validate": "ob_silver.jewellery_logic.validate_jewellery_document",
		"on_submit": "ob_silver.jewellery_logic.on_submit_metal_transaction",
		"on_cancel": "ob_silver.jewellery_logic.on_cancel_metal_transaction",
	},
	"Old Metal Intake": {
		"validate": "ob_silver.jewellery_logic.validate_jewellery_document",
		"on_submit": "ob_silver.jewellery_logic.on_submit_metal_transaction",
		"on_cancel": "ob_silver.jewellery_logic.on_cancel_metal_transaction",
	},
	"Metal Settlement": {
		"validate": "ob_silver.jewellery_logic.validate_jewellery_document",
		"on_submit": "ob_silver.jewellery_logic.on_submit_metal_transaction",
		"on_cancel": "ob_silver.jewellery_logic.on_cancel_metal_transaction",
	},
	"POS Invoice": {
		"validate": "ob_silver.jewellery_logic.validate_jewellery_document",
		"on_submit": "ob_silver.jewellery_logic.on_submit_metal_transaction",
		"on_cancel": "ob_silver.jewellery_logic.on_cancel_metal_transaction",
	},
	"POS Closing Entry": {
		"validate": "ob_silver.jewellery_logic.validate_jewellery_document",
	},
	"Sales Invoice": {
		"validate": "ob_silver.jewellery_logic.validate_jewellery_document",
		"on_submit": "ob_silver.jewellery_logic.on_submit_metal_transaction",
		"on_cancel": "ob_silver.jewellery_logic.on_cancel_metal_transaction",
	},
	"Delivery Note": {
		"validate": "ob_silver.jewellery_logic.validate_jewellery_document",
		"on_submit": "ob_silver.jewellery_logic.on_submit_metal_transaction",
		"on_cancel": "ob_silver.jewellery_logic.on_cancel_metal_transaction",
	},
	"Sales Order": {
		"validate": "ob_silver.jewellery_logic.validate_jewellery_document",
	},
	"Quotation": {
		"validate": "ob_silver.jewellery_logic.validate_jewellery_document",
	},
	"Stock Entry": {
		"validate": "ob_silver.jewellery_logic.validate_jewellery_document",
	},
	"Quality Inspection": {
		"validate": "ob_silver.jewellery_logic.validate_jewellery_document",
		"on_submit": "ob_silver.jewellery_logic.on_submit_metal_transaction",
		"on_cancel": "ob_silver.jewellery_logic.on_cancel_metal_transaction",
	},
	"Customer": {
		"onload": "ob_silver.jewellery_logic.onload_party_metal_balance",
	},
	"Supplier": {
		"onload": "ob_silver.jewellery_logic.onload_party_metal_balance",
	},
}

# Fixtures
# --------
fixtures = [
	{
		"dt": "Workspace",
		"filters": [["name", "in", ["Ob Silver"]]],
	},
	{
		"dt": "Sidebar",
		"filters": [["name", "in", ["Ob Silver"]]],
	},
	{
		"dt": "Custom Field",
		"filters": [
			["dt", "in", [
				"Item",
				"Purchase Receipt Item",
				"Payment Entry",
				"Quality Inspection",
				"Stock Entry Detail",
				"Customer",
				"Supplier",
				"POS Invoice",
				"POS Invoice Item",
				"POS Closing Entry",
				"Quotation",
				"Sales Order",
				"Sales Order Item",
				"Delivery Note",
				"Delivery Note Item",
				"Sales Invoice Item"
			]]
		]
	}
]
