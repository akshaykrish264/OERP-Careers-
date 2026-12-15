// Careers portal: ATS score, shortlist and selection on the Job Applicant.
frappe.ui.form.on("Job Applicant", {
	refresh(frm) {
		if (frm.is_new()) return;
		const group = __("Careers Portal");
		const call = (method, args, message) =>
			frappe.call({ method, args, freeze: true }).then(() => {
				frappe.show_alert({ message, indicator: "green" });
				frm.reload_doc();
			});

		if (frm.doc.custom_ats_score !== undefined && frm.doc.custom_ats_scored_on) {
			const score = flt(frm.doc.custom_ats_score);
			const colour = score >= 70 ? "green" : score >= 40 ? "orange" : "red";
			frm.dashboard.set_headline(
				`<b>${__("ATS score")}: ${score}%</b> &middot; ${__("Stage")}: <b>${__(frm.doc.custom_stage || "Applied")}</b>` +
					(frm.doc.custom_ats_breakdown
						? `<div class="text-muted small" style="margin-top:4px;white-space:pre-line">${frappe.utils.escape_html(
								frm.doc.custom_ats_breakdown
						  )}</div>`
						: ""),
				colour
			);
		}

		frm.add_custom_button(
			__("Recalculate ATS Score"),
			() => call("oerp_careers.ats.rescore_applicant", { name: frm.doc.name }, __("ATS score updated")),
			group
		);
		if (frm.doc.custom_shortlisted) {
			frm.add_custom_button(
				__("Remove from Shortlist"),
				() => call("oerp_careers.pipeline.set_shortlisted", { applicant: frm.doc.name, value: 0 }, __("Removed from shortlist")),
				group
			);
		} else {
			frm.add_custom_button(
				__("Shortlist"),
				() => call("oerp_careers.pipeline.set_shortlisted", { applicant: frm.doc.name, value: 1 }, __("Shortlisted")),
				group
			);
		}
		if (frm.doc.custom_selected) {
			frm.add_custom_button(
				__("Undo Selection"),
				() => call("oerp_careers.pipeline.set_selected", { applicant: frm.doc.name, value: 0 }, __("Selection removed")),
				group
			);
		} else if (frm.doc.status !== "Rejected") {
			frm.add_custom_button(
				__("Mark as Selected"),
				() => call("oerp_careers.pipeline.set_selected", { applicant: frm.doc.name, value: 1 }, __("Marked as selected")),
				group
			);
		}
		if (frm.doc.custom_candidate_profile) {
			frm.add_custom_button(
				__("Candidate Profile"),
				() => frappe.set_route("Form", "Candidate Profile", frm.doc.custom_candidate_profile),
				group
			);
		}
		if (frm.doc.job_title) {
			frm.add_custom_button(
				__("Ranking for this Opening"),
				() => frappe.set_route("query-report", "Candidate Ranking", { job_opening: frm.doc.job_title }),
				group
			);
		}
	},
});
