// Careers portal: ATS shortlisting and ranking from the Job Opening, and the
// Job Description Assistant (drafts the description and skills; jd_assist.py).
frappe.ui.form.on("Job Opening", {
	refresh(frm) {
		oerp_careers_jd_button(frm);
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

// ------------------------------------------------ Job Description Assistant

let oerp_careers_jd_enabled = null; // asked once per page load

function oerp_careers_jd_button(frm) {
	if (!frm.perm?.[0]?.write) return;
	const add = () => frm.add_custom_button(__("Generate Job Details"), () => oerp_careers_jd_dialog(frm));
	if (oerp_careers_jd_enabled === null) {
		frappe.xcall("oerp_careers.jd_assist.is_enabled").then((on) => {
			oerp_careers_jd_enabled = !!on;
			if (on) add();
		});
	} else if (oerp_careers_jd_enabled) {
		add();
	}
}

function oerp_careers_jd_dialog(frm) {
	const dialog = new frappe.ui.Dialog({
		title: __("Generate job details"),
		fields: [
			{
				fieldtype: "HTML",
				options: `<p class="text-muted small">${__(
					"Type the job title and a few points. A free AI model on your own server drafts the description, " +
						"skills and experience; nothing is sent outside. You review the draft before anything is added."
				)}</p>`,
			},
			{
				fieldname: "job_title",
				fieldtype: "Data",
				label: __("Job Title"),
				reqd: 1,
				default: frm.doc.job_title || frm.doc.designation,
			},
			{
				fieldname: "points",
				fieldtype: "Small Text",
				label: __("Key Points"),
				description: __("For example: offshore rig, 5+ years, HSE, SAP PM, 28 days on / 28 off"),
			},
			{
				fieldname: "experience_level",
				fieldtype: "Select",
				label: __("Experience Level"),
				options: ["", "Entry Level", "Mid Level", "Senior", "Lead / Manager"],
				default: frm.doc.custom_experience_level,
			},
		],
		primary_action_label: __("Generate"),
		primary_action(values) {
			dialog.hide();
			oerp_careers_jd_generate(frm, values);
		},
	});
	dialog.show();
}

function oerp_careers_jd_generate(frm, values) {
	frappe
		.xcall("oerp_careers.jd_assist.generate", {
			job_title: values.job_title,
			points: values.points,
			experience_level: values.experience_level,
			designation: frm.doc.designation,
			department: frm.doc.department,
		})
		.then(({ request_id, timeout }) => {
			const started = Date.now();
			const limit = (timeout + 120) * 1000; // the model's time limit plus time in the queue
			let stopped = false;
			const wait = new frappe.ui.Dialog({ title: __("Drafting job details"), fields: [{ fieldtype: "HTML", fieldname: "body" }] });
			wait.fields_dict.body.$wrapper.html(
				`<p>${__("The AI model is writing the draft. Without a graphics card this takes a minute or more.")}</p>` +
					`<p class="text-muted small" data-jd-elapsed></p>` +
					`<p class="text-muted small">${__("Closing this window stops waiting; nothing is added.")}</p>`
			);
			wait.onhide = () => (stopped = true);
			wait.show();
			const stop = () => {
				stopped = true;
				wait.hide();
			};
			const poll = () => {
				if (stopped) return;
				frappe.xcall("oerp_careers.jd_assist.get_draft", { request_id }).then(
					(r) => {
						if (stopped) return;
						if (r.status === "done") {
							stop();
							oerp_careers_jd_review(frm, values, r.draft);
						} else if (r.status === "error" || r.status === "unknown") {
							stop();
							frappe.msgprint({
								title: __("No draft"),
								indicator: "red",
								message: frappe.utils.escape_html(r.message || __("The draft was lost. Please try again.")),
							});
						} else if (Date.now() - started > limit) {
							stop();
							frappe.msgprint({
								title: __("No draft"),
								indicator: "red",
								message: __("No answer in time. Check that the background workers and the AI server are running."),
							});
						} else {
							const seconds = Math.round((Date.now() - started) / 1000);
							wait.$wrapper.find("[data-jd-elapsed]").text(__("{0} seconds", [seconds]));
							setTimeout(poll, 3000);
						}
					},
					() => stop()
				);
			};
			setTimeout(poll, 2000);
		});
}

function oerp_careers_jd_review(frm, values, draft) {
	const key = (s) => (s || "").toLowerCase().replace(/[^a-z0-9+#]/g, "");
	const current = new Set((frm.doc.custom_required_skills || []).map((row) => key(row.skill)));
	const can_create = frappe.model.can_create("Skill");
	const rows = draft.skills.map((s) => {
		const added = current.has(key(s.skill));
		return {
			skill: s.skill,
			importance: s.importance,
			status: added
				? __("Already on this opening")
				: s.exists
				? __("In the skill list")
				: can_create
				? __("New: will be added to the skill list")
				: __("New: an HR Manager must add it"),
		};
	});
	const has_description = !!(frm.doc.description || "").replace(/<[^>]*>|&nbsp;/g, "").trim();

	const dialog = new frappe.ui.Dialog({
		title: __("Review the draft"),
		size: "extra-large",
		fields: [
			{
				fieldtype: "HTML",
				options: `<p class="text-muted small">${__(
					"Drafted by the AI model {0}. Check every line: it can be wrong. Edit the text, and delete the skills you do not want (tick them, then Delete). " +
						"Nothing is saved until you save the Job Opening.",
					[`<b>${frappe.utils.escape_html(draft.model)}</b>`]
				)}</p>`,
			},
			{ fieldtype: "Section Break", label: __("Description") },
			{ fieldname: "description", fieldtype: "Text Editor", label: __("Description"), default: draft.description },
			...(has_description
				? [
						{
							fieldname: "replace_description",
							fieldtype: "Check",
							label: __("Replace the current description (otherwise it is kept)"),
							default: 0,
						},
				  ]
				: []),
			{ fieldtype: "Section Break", label: __("Skills (the ATS score matches CVs against these)") },
			{
				fieldname: "skills",
				fieldtype: "Table",
				label: __("Skills"),
				in_place_edit: true,
				data: rows,
				get_data: () => rows,
				fields: [
					{ fieldname: "skill", fieldtype: "Data", label: __("Skill"), in_list_view: 1, columns: 5 },
					{
						fieldname: "importance",
						fieldtype: "Select",
						label: __("Importance"),
						options: "Must Have\nNice to Have",
						in_list_view: 1,
						columns: 2,
					},
					{ fieldname: "status", fieldtype: "Data", label: __("Status"), in_list_view: 1, read_only: 1, columns: 3 },
				],
			},
			{ fieldtype: "Section Break", label: __("Experience") },
			{
				fieldname: "experience_level",
				fieldtype: "Select",
				label: __("Experience Level"),
				options: ["", "Entry Level", "Mid Level", "Senior", "Lead / Manager"],
				default: draft.experience_level,
			},
			{ fieldtype: "Column Break" },
			{
				fieldname: "min_experience",
				fieldtype: "Float",
				label: __("Minimum Experience (Years)"),
				default: draft.min_experience,
			},
			{ fieldtype: "Column Break" },
			{
				fieldname: "work_mode",
				fieldtype: "Select",
				label: __("Work Mode"),
				options: ["", "On-site", "Hybrid", "Remote"],
				default: draft.work_mode,
				description: __("Filled only when your job title or points mention it."),
			},
		],
		primary_action_label: __("Add to Job Opening"),
		primary_action(v) {
			const picked = (v.skills || []).filter((r) => (r.skill || "").trim());
			const finish = (resolved, skipped) => {
				if (!frm.doc.job_title) frm.set_value("job_title", values.job_title);
				if (!has_description || v.replace_description) frm.set_value("description", v.description);
				const seen = new Set(current);
				for (const r of picked) {
					const name = resolved[(r.skill || "").trim()];
					if (!name || seen.has(key(name))) continue;
					seen.add(key(name));
					frm.add_child("custom_required_skills", { skill: name, importance: r.importance || "Must Have" });
				}
				frm.refresh_field("custom_required_skills");
				if (v.experience_level) frm.set_value("custom_experience_level", v.experience_level);
				if (v.min_experience) frm.set_value("custom_min_experience", v.min_experience);
				if (v.work_mode) frm.set_value("custom_work_mode", v.work_mode);
				dialog.hide();
				frappe.show_alert({ message: __("Draft added. Review the Job Opening and save it."), indicator: "green" }, 7);
				if (skipped.length) {
					frappe.msgprint({
						title: __("Some skills were not added"),
						indicator: "orange",
						message: __("These are not in the skill list, and only an HR Manager can add new skills: {0}", [
							skipped.map((s) => frappe.utils.escape_html(s)).join(", "),
						]),
					});
				}
			};
			if (!picked.length) return finish({}, []);
			frappe
				.xcall("oerp_careers.jd_assist.prepare_skills", { skills: picked.map((r) => r.skill.trim()) })
				.then((r) => finish(r.skills, r.skipped));
		},
	});
	dialog.show();
}
