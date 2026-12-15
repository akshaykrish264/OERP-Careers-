// Careers portal: ATS shortlisting and ranking from the Job Opening.
frappe.ui.form.on("Job Opening", {
	refresh(frm) {
		if (frm.is_new()) return;
		const group = __("Careers Portal");

		frm.add_custom_button(
			__("Shortlist Top CVs (ATS)"),
			() => oerp_careers_shortlist(frm),
			group
		);
		frm.add_custom_button(
			__("Candidate Ranking"),
			() => frappe.set_route("query-report", "Candidate Ranking", { job_opening: frm.doc.name }),
			group
		);
		frm.add_custom_button(
			__("Applications"),
			() => frappe.set_route("List", "Job Applicant", { job_title: frm.doc.name }),
			group
		);
		if (frm.doc.publish && frm.doc.status === "Open") {
			frm.add_custom_button(
				__("View on Careers Portal"),
				() => window.open(`/careers/openings/${encodeURIComponent(frm.doc.name)}`, "_blank"),
				group
			);
		}
		if (!frm.doc.publish) {
			frm.dashboard.set_headline(
				__("Not on the careers portal. Tick <b>Publish on Website</b> to list it there."),
				"orange"
			);
		}
	},
});

function oerp_careers_shortlist(frm) {
	const dialog = new frappe.ui.Dialog({
		title: __("Shortlist top CVs"),
		fields: [
			{
				fieldtype: "HTML",
				options: `<p class="text-muted small">${__(
					"Every open application is scored again (skills in the CV and profile, experience, profile quality). " +
						"The best ones are shortlisted until this opening has the number below, and those candidates get the " +
						"<b>Shortlisted</b> e-mail. Scores under the minimum are never shortlisted."
				)}</p>`,
			},
			{
				fieldname: "limit",
				fieldtype: "Int",
				label: __("Shortlist up to (CVs in total)"),
				default: frm.doc.custom_shortlist_limit || 5,
				reqd: 1,
			},
			{
				fieldname: "min_score",
				fieldtype: "Percent",
				label: __("Minimum ATS score"),
				default: frm.doc.custom_min_ats_score || 40,
			},
		],
		primary_action_label: __("Score and Shortlist"),
		primary_action(values) {
			dialog.hide();
			frappe
				.call({
					method: "oerp_careers.ats.shortlist",
					args: { job_opening: frm.doc.name, limit: values.limit, min_score: values.min_score },
					freeze: true,
					freeze_message: __("Scoring CVs..."),
				})
				.then(({ message: r }) => {
					const names = (r.shortlisted || [])
						.map((row) => `<li>${frappe.utils.escape_html(row.applicant_name)} (${row.score}%)</li>`)
						.join("");
					frappe.msgprint({
						title: __("ATS shortlisting done"),
						indicator: "green",
						message:
							`<p>${__("{0} applications scored. {1} were already shortlisted (limit {2}).", [
								r.scored,
								r.already_shortlisted,
								r.limit,
							])}</p>` +
							(names
								? `<p>${__("Newly shortlisted:")}</p><ul>${names}</ul>`
								: `<p>${__("No new candidates were shortlisted.")}</p>`) +
							`<p class="text-muted">${__("{0} below the minimum score of {1}%, {2} not picked because the limit was reached.", [
								r.below_min_score,
								r.min_score,
								r.not_picked,
							])}</p>`,
					});
				});
		},
	});
	dialog.show();
}
