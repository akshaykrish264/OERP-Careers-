// Job Description Assistant: check that the AI server answers and has the model.
frappe.ui.form.on("Candidate Portal Settings", {
	jd_test_connection(frm) {
		if (frm.is_dirty()) {
			frappe.msgprint(__("Save the settings first, then test."));
			return;
		}
		frappe
			.call({
				method: "oerp_careers.jd_assist.test_connection",
				freeze: true,
				freeze_message: __("Contacting the AI server..."),
			})
			.then(({ message: r }) => {
				if (!r.ok) {
					frappe.msgprint({ title: __("Not connected"), indicator: "red", message: frappe.utils.escape_html(r.message) });
					return;
				}
				const model = frappe.utils.escape_html(r.model);
				frappe.msgprint({
					title: __("Connected"),
					indicator: r.model_ready ? "green" : "orange",
					message: r.model_ready
						? __("The AI server answers and the model {0} is ready.", [`<b>${model}</b>`])
						: __("The AI server answers, but the model {0} is not downloaded yet. On that server run: {1}", [
								`<b>${model}</b>`,
								`<code>ollama pull ${model}</code>`,
						  ]),
				});
			});
	},
});
