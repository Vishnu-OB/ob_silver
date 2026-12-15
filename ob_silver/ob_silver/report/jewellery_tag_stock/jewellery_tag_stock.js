frappe.query_reports["Jewellery Tag Stock"] = {
	filters: [
		{ fieldname: "metal_type", label: __("Metal Type"), fieldtype: "Link", options: "Metal Type" },
		{ fieldname: "tag_status", label: __("Tag Status"), fieldtype: "Select", options: "\nDraft\nQC Hold\nAvailable\nReserved\nAt Karigar\nSold\nReturned\nRepair\nScrap" },
		{ fieldname: "qc_status", label: __("QC Status"), fieldtype: "Select", options: "\nPending\nPassed\nRejected" },
		{ fieldname: "warehouse", label: __("Warehouse"), fieldtype: "Link", options: "Warehouse" },
	],
};
