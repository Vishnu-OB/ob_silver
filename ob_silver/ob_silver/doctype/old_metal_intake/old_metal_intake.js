// Copyright (c) 2026, vishnu and contributors
// For license information, please see license.txt

frappe.ui.form.on("Old Metal Intake", {
	refresh(frm) {
	},
	gross_weight(frm) {
		calculate_old_metal(frm);
	},
	deductions_weight(frm) {
		calculate_old_metal(frm);
	},
	tested_touch(frm) {
		if (!frm.doc.approved_touch) {
			frm.set_value("approved_touch", frm.doc.tested_touch);
		}
		calculate_old_metal(frm);
	},
	approved_touch(frm) {
		calculate_old_metal(frm);
	},
	metal_rate(frm) {
		calculate_old_metal(frm);
	}
});

function calculate_old_metal(frm) {
	let gross = flt(frm.doc.gross_weight) || 0;
	let deductions = flt(frm.doc.deductions_weight) || 0;
	let net = Math.max(0, gross - deductions);
	frm.set_value("net_weight", flt(net, 3));

	let touch = flt(frm.doc.approved_touch) || flt(frm.doc.tested_touch) || 0;
	let fine = 0;
	if (touch > 0) {
		fine = flt(net * (touch / 100.0), 3);
	}
	frm.set_value("fine_weight", fine);

	let rate = flt(frm.doc.metal_rate) || 0;
	let val = flt(fine * rate, 2);
	frm.set_value("valuation_amount", val);
}
