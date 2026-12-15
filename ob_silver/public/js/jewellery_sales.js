// Copyright (c) 2026, vishnu and contributors
// For license information, please see license.txt

function setup_jewellery_item_listeners(parent_doctype, item_child_table) {
	frappe.ui.form.on(item_child_table, {
		jewellery_tag(frm, cdt, cdn) {
			let row = locals[cdt][cdn];
			if (!row.jewellery_tag) return;

			frappe.call({
				method: "frappe.client.get",
				args: {
					doctype: "Jewellery Tag",
					name: row.jewellery_tag
				},
				callback: function(r) {
					if (r.message) {
						let tag = r.message;
						frappe.model.set_value(cdt, cdn, "item_code", tag.item_code);
						frappe.model.set_value(cdt, cdn, "qty", 1);
						frappe.model.set_value(cdt, cdn, "gross_weight", tag.gross_weight);
						frappe.model.set_value(cdt, cdn, "stone_weight", tag.stone_weight || 0);
						if (row.other_deduction !== undefined) {
							frappe.model.set_value(cdt, cdn, "other_deduction", tag.other_deductions || 0);
						}
						let net = tag.net_metal_weight || (tag.gross_weight - (tag.stone_weight || 0));
						if (row.net_metal_weight !== undefined) {
							frappe.model.set_value(cdt, cdn, "net_metal_weight", net);
						}
						if (row.net_weight !== undefined) {
							frappe.model.set_value(cdt, cdn, "net_weight", net);
						}
						frappe.model.set_value(cdt, cdn, "touch", tag.touch || 91.6);
						frappe.model.set_value(cdt, cdn, "fine_weight", tag.fine_weight);
						
						if (row.making_mode !== undefined) {
							frappe.model.set_value(cdt, cdn, "making_mode", tag.making_charge_type || "Per Gram");
						}
						if (row.making_rate !== undefined) {
							frappe.model.set_value(cdt, cdn, "making_rate", tag.making_rate || 0);
						}
						if (row.making_amount !== undefined) {
							frappe.model.set_value(cdt, cdn, "making_amount", tag.making_value || 0);
						}
						if (row.wastage_pct !== undefined) {
							frappe.model.set_value(cdt, cdn, "wastage_pct", tag.wastage_pct || 0);
						}

						// Fetch Metal Rate Fixing for Sales Order first, else fallback to active daily Metal Rate
						if (row.metal_rate !== undefined && !row.metal_rate && tag.metal_type) {
							let fetch_daily_rate = function() {
								frappe.call({
									method: "frappe.client.get_list",
									args: {
										doctype: "Metal Rate",
										filters: { metal_type: tag.metal_type, status: "Approved", docstatus: 1 },
										fields: ["rate", "name", "unit"],
										order_by: "rate_date_time desc, creation desc",
										limit: 1
									},
									callback: function(res) {
										if (res.message && res.message.length) {
											let raw_rate = flt(res.message[0].rate);
											let unit = res.message[0].unit || "Per Gram";
											let per_gram_rate = raw_rate;
											if (unit === "Per 10 Gram") {
												per_gram_rate = flt(raw_rate / 10.0, 2);
											} else if (unit === "Per 1 Kg") {
												per_gram_rate = flt(raw_rate / 1000.0, 2);
											}
											frappe.model.set_value(cdt, cdn, "metal_rate", per_gram_rate);
											if (row.metal_rate_ref !== undefined) {
												frappe.model.set_value(cdt, cdn, "metal_rate_ref", res.message[0].name);
											}
										}
										calculate_jewellery_row(cdt, cdn);
									}
								});
							};

							if (row.sales_order) {
								frappe.call({
									method: "frappe.client.get_list",
									args: {
										doctype: "Metal Rate Fixing",
										filters: { sales_order: row.sales_order, metal_type: tag.metal_type, docstatus: 1 },
										fields: ["agreed_rate", "fixed_weight"],
										order_by: "fixing_time desc, creation desc",
										limit: 1
									},
									callback: function(fx) {
										if (fx.message && fx.message.length && flt(fx.message[0].agreed_rate) > 0) {
											frappe.model.set_value(cdt, cdn, "metal_rate", fx.message[0].agreed_rate);
											if (flt(fx.message[0].fixed_weight) > 0) {
												frappe.model.set_value(cdt, cdn, "gross_weight", flt(fx.message[0].fixed_weight));
											}
											calculate_jewellery_row(cdt, cdn);
										} else {
											fetch_daily_rate();
										}
									}
								});
							} else {
								fetch_daily_rate();
							}
						} else {
							calculate_jewellery_row(cdt, cdn);
						}
					}
				}
			});
		},
		gross_weight(frm, cdt, cdn) {
			calculate_jewellery_row(cdt, cdn);
		},
		stone_weight(frm, cdt, cdn) {
			calculate_jewellery_row(cdt, cdn);
		},
		other_deduction(frm, cdt, cdn) {
			calculate_jewellery_row(cdt, cdn);
		},
		touch(frm, cdt, cdn) {
			calculate_jewellery_row(cdt, cdn);
		},
		metal_rate(frm, cdt, cdn) {
			calculate_jewellery_row(cdt, cdn);
		},
		making_rate(frm, cdt, cdn) {
			calculate_jewellery_row(cdt, cdn);
		},
		making_mode(frm, cdt, cdn) {
			calculate_jewellery_row(cdt, cdn);
		},
		wastage_pct(frm, cdt, cdn) {
			calculate_jewellery_row(cdt, cdn);
		},
		stone_value(frm, cdt, cdn) {
			calculate_jewellery_row(cdt, cdn);
		}
	});
}

function calculate_jewellery_row(cdt, cdn) {
	let row = locals[cdt][cdn];
	let gross = flt(row.gross_weight) || 0;
	let stone = flt(row.stone_weight) || 0;
	let other = flt(row.other_deduction) || 0;
	let net = Math.max(0, gross - (stone + other));

	if (row.net_metal_weight !== undefined) {
		frappe.model.set_value(cdt, cdn, "net_metal_weight", flt(net, 3));
	}
	if (row.net_weight !== undefined) {
		frappe.model.set_value(cdt, cdn, "net_weight", flt(net, 3));
	}

	let touch = flt(row.touch) || 91.6;
	let fine = flt(net * (touch / 100.0), 3);
	if (row.fine_weight !== undefined) {
		frappe.model.set_value(cdt, cdn, "fine_weight", fine);
	}

	// Calculate Making Amount
	let mode = row.making_mode || "Per Gram";
	let m_rate = flt(row.making_rate) || 0;
	let m_val = 0;
	let metal_rate = flt(row.metal_rate) || 0;

	if (mode === "Per Gram") {
		m_val = net * m_rate;
	} else if (mode === "Fixed" || mode === "Piece Rate") {
		m_val = m_rate;
	} else if (mode === "Percentage") {
		m_val = (net * metal_rate) * (m_rate / 100.0);
	}
	if (row.making_amount !== undefined) {
		frappe.model.set_value(cdt, cdn, "making_amount", flt(m_val, 2));
	}

	// Calculate Wastage / VA Weight & Amount
	let wastage_pct = flt(row.wastage_pct) || 0;
	let wastage_wt = flt(net * (wastage_pct / 100.0), 3);
	let wastage_val = flt(wastage_wt * metal_rate, 2);
	if (row.wastage_weight !== undefined) {
		frappe.model.set_value(cdt, cdn, "wastage_weight", wastage_wt);
	}
	if (row.wastage_amount !== undefined) {
		frappe.model.set_value(cdt, cdn, "wastage_amount", wastage_val);
	}

	// If rate field exists, update line rate = (net * metal_rate) + making_amount + wastage_amount + stone_value
	if (row.rate !== undefined && (metal_rate > 0 || m_val > 0 || wastage_val > 0)) {
		let metal_value = net * metal_rate;
		let stone_val = flt(row.stone_value) || 0;
		let row_total = metal_value + m_val + wastage_val + stone_val;
		frappe.model.set_value(cdt, cdn, "rate", flt(row_total, 2));
	}
}

// Register for standard sales doctypes
setup_jewellery_item_listeners("POS Invoice", "POS Invoice Item");
setup_jewellery_item_listeners("Sales Invoice", "Sales Invoice Item");
setup_jewellery_item_listeners("Sales Order", "Sales Order Item");
setup_jewellery_item_listeners("Delivery Note", "Delivery Note Item");

// Auto-fill fixed rate on Sales Invoice created from a Sales Order
frappe.ui.form.on("Sales Invoice", {
	refresh(frm) {
		if (frm.doc.docstatus !== 0 || !frm.doc.items) return;
		frm.doc.items.forEach(row => {
			if (row.sales_order && !flt(row.metal_rate)) {
				frappe.call({
					method: "frappe.client.get_list",
					args: {
						doctype: "Metal Rate Fixing",
						filters: { sales_order: row.sales_order, docstatus: 1 },
						fields: ["agreed_rate", "fixed_weight", "touch"],
						order_by: "fixing_time desc, creation desc",
						limit: 1
					},
					callback: function(fx) {
						if (fx.message && fx.message.length && flt(fx.message[0].agreed_rate) > 0) {
							frappe.model.set_value(row.doctype, row.name, "metal_rate", fx.message[0].agreed_rate);
							if (flt(fx.message[0].fixed_weight) > 0) {
								frappe.model.set_value(row.doctype, row.name, "gross_weight", flt(fx.message[0].fixed_weight));
							}
							if (flt(fx.message[0].touch) > 0 && !flt(row.touch)) {
								frappe.model.set_value(row.doctype, row.name, "touch", flt(fx.message[0].touch));
							}
							calculate_jewellery_row(row.doctype, row.name);
						}
					}
				});
			}
		});
	}
});
