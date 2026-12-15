frappe.query_reports["Old Metal Intake Summary"] = {
	filters: [
		{ fieldname: "customer", label: __("Customer"), fieldtype: "Link", options: "Customer" },
		{ fieldname: "metal_type", label: __("Metal Type"), fieldtype: "Link", options: "Metal Type" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: "\nIntake\nWeighed\nTested\nQC Approved\nValued\nSettlement Approved\nPosted" },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date" },
	],
};
