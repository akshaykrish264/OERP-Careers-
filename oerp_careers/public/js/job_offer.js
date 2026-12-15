// Careers portal: offer letter PDF and the candidate's response.
frappe.ui.form.on("Job Offer", {
	refresh(frm) {
		if (frm.is_new()) return;
		const esc = frappe.utils.escape_html;
		frm.add_custom_button(__("Offer Letter PDF"), () =>
			window.open(
				`/api/method/oerp_careers.offer.download_offer_letter?name=${encodeURIComponent(frm.doc.name)}`,
				"_blank"
			)
		);
		if (frm.doc.docstatus !== 1) {
			if (frm.doc.docstatus === 0) {
				frm.dashboard.set_headline(
					__("Submit the offer to send it to the candidate (e-mail and careers portal)."),
					"blue"
				);
			}
			return;
		}
		const remarks = frm.doc.custom_candidate_remarks
			? `<br>${__("Candidate's remarks")}: ${esc(frm.doc.custom_candidate_remarks)}`
			: "";
		if (frm.doc.status === "Accepted") {
			const joining = frm.doc.custom_employee
				? __("Joining details submitted, Employee {0} created.", [
						`<a href="/desk/employee/${encodeURIComponent(frm.doc.custom_employee)}">${esc(frm.doc.custom_employee)}</a>`,
				  ])
				: frm.doc.custom_documents_submitted
				? __("Joining details submitted.")
				: __("Waiting for the candidate's joining details and documents.");
			frm.dashboard.set_headline(`<b>${__("Accepted by the candidate.")}</b> ${joining}${remarks}`, "green");
		} else if (frm.doc.status === "Rejected") {
			frm.dashboard.set_headline(
				`<b>${__("Declined by the candidate.")}</b> ${__(
					"To send a revised offer: Cancel, then Amend this offer and submit it again. Or offer the role to the next candidate (Candidate Ranking)."
				)}${remarks}`,
				"red"
			);
		} else if (frm.doc.status === "Awaiting Response") {
			const till = frm.doc.custom_valid_till
				? ` ${__("Valid till {0}.", [frappe.datetime.str_to_user(frm.doc.custom_valid_till)])}`
				: "";
			frm.dashboard.set_headline(__("Sent. Waiting for the candidate's response on the careers portal.") + till, "blue");
		}
	},
});
