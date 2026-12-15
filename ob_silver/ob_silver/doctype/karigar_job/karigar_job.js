// Copyright (c) 2026, vishnu and contributors
// For license information, please see license.txt

frappe.ui.form.on("Karigar Job", {
	refresh(frm) {
		// Action buttons based on status
		frm.clear_custom_buttons();

		if (frm.doc.status === "Draft" && !frm.doc.__islocal) {
			frm.add_custom_button(__("Issue Metal to Karigar"), () => {
				frappe.confirm(
					__("Issue {0}g of {1} to {2}? This will create a Stock Entry and Metal Ledger Entry.",
						[frm.doc.issued_gross_weight, frm.doc.metal_type, frm.doc.karigar]),
					() => {
						frm.call("issue_metal").then(() => frm.reload_doc());
					}
				);
			}, __("Actions")).addClass("btn-primary");
		}

		if (["Issued", "WIP"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Receive Piece from Karigar"), () => {
				frappe.confirm(
					__("Record receipt of finished piece and scrap from {0}?", [frm.doc.karigar]),
					() => {
						frm.call("receive_piece").then(() => frm.reload_doc());
					}
				);
			}, __("Actions")).addClass("btn-primary");
		}

		if (["Received", "Variance Approved"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Close Job"), () => {
				frm.call("close_job").then(() => frm.reload_doc());
			}, __("Actions"));
		}

		if (!frm.doc.__islocal && !["Closed", "Cancelled"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Cancel Job"), () => {
				frappe.confirm(
					__("Cancel Karigar Job {0} and reverse its Stock Entries & Metal Ledger entries?", [frm.doc.name]),
					() => {
						frm.call("cancel_job").then(() => frm.reload_doc());
					}
				);
			}, __("Actions"));
		}

		// Status indicator colour
		const colour_map = {
			Draft: "gray", Issued: "blue", WIP: "yellow",
			Received: "green", "Variance Approved": "orange",
			Closed: "darkgray", Cancelled: "red"
		};
		frm.page.set_indicator(frm.doc.status, colour_map[frm.doc.status] || "gray");

		// Quick links
		if (frm.doc.issue_stock_entry) {
			frm.add_custom_button(__("Issue Stock Entry"), () => {
				frappe.set_route("Form", "Stock Entry", frm.doc.issue_stock_entry);
			}, __("View"));
		}
		if (frm.doc.receive_stock_entry) {
			frm.add_custom_button(__("Receive Stock Entry"), () => {
				frappe.set_route("Form", "Stock Entry", frm.doc.receive_stock_entry);
			}, __("View"));
		}
		if (frm.doc.jewellery_tag) {
			frm.add_custom_button(__("Jewellery Tag"), () => {
				frappe.set_route("Form", "Jewellery Tag", frm.doc.jewellery_tag);
			}, __("View"));
		}
		if (frm.doc.labour_purchase_invoice) {
			frm.add_custom_button(__("Labour Invoice"), () => {
				frappe.set_route("Form", "Purchase Invoice", frm.doc.labour_purchase_invoice);
			}, __("View"));
		}
	},

		item_code(frm) {
			if (!frm.doc.item_code || frm.doc.jewellery_design) return;
			frappe.db.get_value("Item", frm.doc.item_code, "jewellery_design").then(r => {
				if (r && r.message && r.message.jewellery_design) {
					frm.set_value("jewellery_design", r.message.jewellery_design);
				}
			});
		},

		jewellery_design(frm) {
			if (!frm.doc.jewellery_design) return;
			frappe.db.get_doc("Jewellery Design", frm.doc.jewellery_design).then(d => {
				if (d.metal_type) frm.set_value("metal_type", d.metal_type);
				if (d.default_touch) {
					frm.set_value("issued_touch", d.default_touch);
					frm.set_value("returned_touch", d.default_touch);
				}
				if (d.loss_tolerance_pct) frm.set_value("loss_tolerance_pct", d.loss_tolerance_pct);
				frm.set_value("jewellery_design_image_url", d.design_image);
				frm.set_value("karigar_instructions", d.karigar_instructions);
			});
		},

		issued_gross_weight(frm) { calculate_karigar_job(frm); },
		issued_touch(frm) { calculate_karigar_job(frm); },
		returned_piece_weight(frm) { calculate_karigar_job(frm); },
		returned_touch(frm) { calculate_karigar_job(frm); },
		scrap_dust_weight(frm) { calculate_karigar_job(frm); },
		scrap_touch(frm) { calculate_karigar_job(frm); },
		loss_tolerance_pct(frm) { calculate_karigar_job(frm); },
	});

function calculate_karigar_job(frm) {
	// Issued fine
	const issued_gross = flt(frm.doc.issued_gross_weight);
	const issued_touch = flt(frm.doc.issued_touch) || 91.6;
	const issued_fine = flt(issued_gross * issued_touch / 100.0, 3);
	frm.set_value("issued_fine_weight", issued_fine);

	// Returns
	const ret_gross = flt(frm.doc.returned_piece_weight);
	const ret_touch = flt(frm.doc.returned_touch) || 91.6;
	const ret_fine = flt(ret_gross * ret_touch / 100.0, 3);
	frm.set_value("returned_piece_fine_weight", ret_fine);

	const scrap_gross = flt(frm.doc.scrap_dust_weight);
	const scrap_touch = flt(frm.doc.scrap_touch) || 91.6;
	const scrap_fine = flt(scrap_gross * scrap_touch / 100.0, 3);
	frm.set_value("scrap_fine_weight", scrap_fine);

	const total_returned = flt(ret_fine + scrap_fine, 3);
	frm.set_value("total_fine_returned", total_returned);

	// Variance
	if (issued_fine > 0) {
		const variance = flt(issued_fine - total_returned, 3);
		frm.set_value("fine_variance", variance);

			const tolerance = flt(frm.doc.loss_tolerance_pct) || 1.0;
			const max_loss = flt(issued_fine * tolerance / 100.0, 3);
			if (variance > max_loss) {
				frappe.msgprint({
					title: __("Loss Tolerance Exceeded"),
					indicator: "orange",
						message: __("Metal loss of {0}g ({1}%) exceeds tolerance of {2}g ({3}%). "
							+ "Supervisor approval will be required to receive.", [
							variance,
							flt((variance / issued_fine) * 100, 2),
					max_loss,
						tolerance,
					]),
				});
			}
		}
	}
