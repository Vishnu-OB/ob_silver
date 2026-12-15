// Copyright (c) 2026, vishnu and contributors
// For license information, please see license.txt

frappe.ui.form.on("Wholesale Dispatch Tag Detail", {
	refresh(frm) {
	},
	gross_weight(frm) {
		calculate_weights(frm);
	},
	stone_weight(frm) {
		calculate_weights(frm);
	},
	touch(frm) {
		calculate_weights(frm);
	}
});

function calculate_weights(frm) {
	let gross = flt(frm.doc.gross_weight) || 0;
	let stone = flt(frm.doc.stone_weight) || flt(frm.doc.deductions_weight) || 0;
	let net = Math.max(0, gross - stone);
	if (frm.doc.net_metal_weight !== undefined) frm.set_value("net_metal_weight", net);
	if (frm.doc.net_weight !== undefined) frm.set_value("net_weight", net);
	let touch = flt(frm.doc.touch) || flt(frm.doc.approved_touch) || flt(frm.doc.tested_touch) || 0;
	if (touch > 0 && frm.doc.fine_weight !== undefined) {
		frm.set_value("fine_weight", flt(net * (touch / 100.0), 3));
	}
}
