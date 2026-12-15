// Copyright (c) 2026, vishnu and contributors
// For license information, please see license.txt

frappe.ui.form.on("Jewellery Tag", {
	refresh(frm) {
	},
	gross_weight(frm) {
		calculate_tag_weights(frm);
	},
	stone_weight(frm) {
		calculate_tag_weights(frm);
	},
	other_deductions(frm) {
		calculate_tag_weights(frm);
	},
	touch(frm) {
		calculate_tag_weights(frm);
	},
	making_charge_type(frm) {
		calculate_tag_weights(frm);
	},
	making_rate(frm) {
		calculate_tag_weights(frm);
	},
	wastage_pct(frm) {
		calculate_tag_weights(frm);
	}
});

frappe.ui.form.on("Jewellery Weight Detail", {
	component_type(frm, cdt, cdn) {
		rollup_tag_details(frm);
	},
	gross_weight(frm, cdt, cdn) {
		rollup_tag_details(frm);
	},
	deduction_weight(frm, cdt, cdn) {
		rollup_tag_details(frm);
	},
	weight_details_remove(frm) {
		rollup_tag_details(frm);
	}
});

function calculate_tag_weights(frm) {
	let gross = flt(frm.doc.gross_weight) || 0;
	let stone = flt(frm.doc.stone_weight) || 0;
	let other = flt(frm.doc.other_deductions) || 0;
	let net = Math.max(0, gross - (stone + other));
	
	frm.set_value("net_metal_weight", flt(net, 3));
	
	let touch = flt(frm.doc.touch) || 91.6;
	let fine = flt(net * (touch / 100.0), 3);
	frm.set_value("fine_weight", fine);

	// Making Charge
	let mode = frm.doc.making_charge_type || "Per Gram";
	let rate = flt(frm.doc.making_rate) || 0;
	let making_amount = 0;

	if (mode === "Per Gram") {
		making_amount = net * rate;
		frm.set_value("making_value", flt(making_amount, 2));
	} else if (mode === "Fixed" || mode === "Piece Rate") {
		making_amount = rate;
		frm.set_value("making_value", flt(making_amount, 2));
	} else if (mode === "Percentage") {
		let metal_rate = flt(frm.doc.metal_rate) || 0;
		if (metal_rate > 0) {
			making_amount = (net * metal_rate) * (rate / 100.0);
			frm.set_value("making_value", flt(making_amount, 2));
		}
	}

	let wastage_pct = flt(frm.doc.wastage_pct) || 0;
	frm.set_value("wastage_weight", flt(net * (wastage_pct / 100.0), 3));
}

function rollup_tag_details(frm) {
	let details = frm.doc.weight_details || [];
	if (!details.length) return;

	let total_gross = 0;
	let total_deduction = 0;
	let total_stone = 0;

	details.forEach(row => {
		total_gross += flt(row.gross_weight);
		total_deduction += flt(row.deduction_weight);
		if (row.component_type === "Stone") {
			total_stone += flt(row.gross_weight);
		}
	});

	if (total_gross > 0) {
		frm.set_value("gross_weight", flt(total_gross, 3));
		frm.set_value("stone_weight", flt(total_stone, 3));
		frm.set_value("other_deductions", flt(Math.max(0, total_deduction - total_stone), 3));
		calculate_tag_weights(frm);
	}
}
