// Copyright (c) 2026, vishnu and contributors
// For license information, please see license.txt

frappe.ui.form.on("Metal Settlement", {
	refresh(frm) {
		calculate_settlement_amount(frm);
	},
	fine_weight_settled(frm) {
		calculate_settlement_amount(frm);
	},
	settlement_rate(frm) {
		calculate_settlement_amount(frm);
	},
	party(frm) {
		if (!frm.doc.party_type || !frm.doc.party || flt(frm.doc.fine_weight_settled)) return;
		frappe.call({
			method: "ob_silver.jewellery_logic.get_party_metal_balance",
			args: { party_type: frm.doc.party_type, party: frm.doc.party },
			callback(r) {
				let balances = (r.message && r.message.balances) || [];
				let target = balances.find((b) =>
					(!frm.doc.metal_type || b.metal_type === frm.doc.metal_type) &&
					Math.abs(flt(b.balance_fine_weight)) >= 0.001
				);
				if (target) {
					if (!frm.doc.metal_type) {
						frm.set_value("metal_type", target.metal_type);
					}
					frm.set_value("fine_weight_settled", Math.abs(flt(target.balance_fine_weight, 3)));
				}
			},
		});
	},
});

function calculate_settlement_amount(frm) {
	let amt = flt(flt(frm.doc.fine_weight_settled) * flt(frm.doc.settlement_rate), 2);
	if (flt(frm.doc.settlement_amount) !== amt) {
		frm.set_value("settlement_amount", amt);
	}
}
