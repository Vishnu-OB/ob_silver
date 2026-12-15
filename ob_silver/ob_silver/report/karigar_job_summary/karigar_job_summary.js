frappe.query_reports["Karigar Job Summary"] = {
	filters: [
		{ fieldname: "karigar", label: __("Artisan / Karigar"), fieldtype: "Link", options: "Supplier" },
		{ fieldname: "metal_type", label: __("Metal Type"), fieldtype: "Link", options: "Metal Type" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: "\nDraft\nIssued\nWIP\nReceived\nVariance Approved\nClosed\nCancelled" },
	],
};
