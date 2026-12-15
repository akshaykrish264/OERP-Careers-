// Careers portal: the candidate's answer to the interview slot.
frappe.ui.form.on("Interview", {
	refresh(frm) {
		if (frm.is_new() || frm.doc.docstatus === 2) return;
		const response = frm.doc.custom_candidate_response || "Awaiting Response";
		const esc = frappe.utils.escape_html;
		if (response === "Reschedule Requested") {
			const preferred = [
				frm.doc.custom_preferred_date ? frappe.datetime.str_to_user(frm.doc.custom_preferred_date) : "",
				frm.doc.custom_preferred_time ? String(frm.doc.custom_preferred_time).slice(0, 5) : "",
			]
				.filter(Boolean)
				.join(" ");
			frm.dashboard.set_headline(
				`<b>${__("The candidate asked for another time.")}</b> ` +
					`${__("Reason")}: ${esc(frm.doc.custom_reschedule_reason || "-")}` +
					(preferred ? ` &middot; ${__("Preferred")}: ${esc(preferred)}` : "") +
					`<br><span class="text-muted">${__(
						"Use Reschedule Interview; the candidate is then asked to confirm the new slot."
					)}</span>`,
				"orange"
			);
		} else if (response === "Accepted") {
			frm.dashboard.set_headline(__("The candidate accepted this interview slot."), "green");
		} else if (frm.doc.docstatus === 0) {
			frm.dashboard.set_headline(__("Waiting for the candidate to accept the slot on the careers portal."), "blue");
		}
	},
});
