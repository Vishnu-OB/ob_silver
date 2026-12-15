frappe.query_reports["Metal Ledger Balance"] = {
	filters: [
		{ fieldname: "metal_type", label: __("Metal Type"), fieldtype: "Link", options: "Metal Type" },
		{ fieldname: "party_type", label: __("Party Type"), fieldtype: "Select", options: "\nSupplier\nCustomer\nKarigar\nInternal" },
		{ fieldname: "party", label: __("Party"), fieldtype: "Dynamic Link", options: "party_type" },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date" },
	],
};
