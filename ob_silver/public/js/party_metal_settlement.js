// Copyright (c) 2026, vishnu and contributors
// For license information, please see license.txt

function setup_party_metal_settlement(doctype) {
	frappe.ui.form.on(doctype, {
		refresh(frm) {
			if (frm.is_new()) {
				render_metal_balance_html(frm, []);
				return;
			}

			if (doctype === "Supplier" && (frm.doc.is_karigar || frm.doc.supplier_group === "Karigar")) {
				frm.dashboard.add_indicator(__("Karigar / Artisan"), "blue");
			}

			let balances = frm.doc.__onload && frm.doc.__onload.metal_balances;
			if (Array.isArray(balances)) {
				apply_metal_balance_ui(frm, balances);
			} else {
				frappe.call({
					method: "ob_silver.jewellery_logic.get_party_metal_balance",
					args: { party_type: frm.doctype, party: frm.doc.name },
					callback(r) {
						if (r.message) {
							apply_metal_balance_ui(frm, r.message.balances || []);
						}
					},
				});
			}
		},
	});
}

function apply_metal_balance_ui(frm, balances) {
	render_metal_balance_html(frm, balances);

	let pending = (balances || []).filter((b) => Math.abs(flt(b.balance_fine_weight)) >= 0.001);
	pending.forEach((b) => {
		let wt = flt(b.balance_fine_weight, 3);
		let color = wt > 0 ? "orange" : "blue";
		frm.dashboard.add_indicator(__("{0} Remaining: {1} g", [b.metal_type, wt.toFixed(3)]), color);
	});

	frm.add_custom_button(__("Settle Metal"), () => open_metal_settlement(frm, pending), __("Actions"));
}

function render_metal_balance_html(frm, balances) {
	let field = frm.fields_dict.remaining_metal_html;
	if (!field || !field.$wrapper) return;

	if (!balances || !balances.length) {
		field.$wrapper.html(`<div class="text-muted small">${__("No metal ledger entries recorded.")}</div>`);
		return;
	}

	let rows = balances
		.map((b) => {
			let bal = flt(b.balance_fine_weight, 3);
			let cls = Math.abs(bal) >= 0.001 ? "text-warning font-weight-bold" : "text-muted";
			return `<tr>
				<td>${frappe.utils.escape_html(b.metal_type || "")}</td>
				<td class="text-right">${flt(b.in_fine_weight, 3).toFixed(3)}</td>
				<td class="text-right">${flt(b.out_fine_weight, 3).toFixed(3)}</td>
				<td class="text-right ${cls}">${bal.toFixed(3)}</td>
			</tr>`;
		})
		.join("");

	field.$wrapper.html(`
		<table class="table table-bordered table-condensed small" style="margin-bottom: 0;">
			<thead>
				<tr>
					<th>${__("Metal")}</th>
					<th class="text-right">${__("Fine In (g)")}</th>
					<th class="text-right">${__("Fine Out (g)")}</th>
					<th class="text-right">${__("Remaining (g)")}</th>
				</tr>
			</thead>
			<tbody>${rows}</tbody>
		</table>
	`);
}

function open_metal_settlement(frm, pending) {
	let launch = (metal_type, fine_weight) => {
		frappe.new_doc("Metal Settlement", {
			party_type: frm.doctype,
			party: frm.doc.name,
			metal_type: metal_type || undefined,
			fine_weight_settled: fine_weight ? Math.abs(flt(fine_weight, 3)) : 0,
		});
	};

	if (pending.length === 1) {
		launch(pending[0].metal_type, pending[0].balance_fine_weight);
		return;
	}

	if (pending.length > 1) {
		frappe.prompt(
			[
				{
					fieldname: "metal_type",
					fieldtype: "Select",
					label: __("Metal Type to Settle"),
					options: pending.map((b) => b.metal_type).join("\n"),
					default: pending[0].metal_type,
					reqd: 1,
				},
			],
			(values) => {
				let selected = pending.find((b) => b.metal_type === values.metal_type);
				launch(values.metal_type, selected ? selected.balance_fine_weight : 0);
			},
			__("Select Metal to Settle"),
			__("Continue")
		);
		return;
	}

	launch(null, 0);
}

setup_party_metal_settlement("Customer");
setup_party_metal_settlement("Supplier");
