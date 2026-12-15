// Copyright (c) 2026, Faircode Next and contributors
// For license information, please see license.txt

const CANDIDATE_STAGES = [
	"",
	"Applied",
	"Shortlisted",
	"Interview",
	"Selected",
	"Offer Sent",
	"Offer Accepted",
	"Hired",
	"Offer Declined",
	"Not Selected",
	"On Hold",
];

const STAGE_COLOURS = {
	Applied: "blue",
	Shortlisted: "purple",
	Interview: "orange",
	Selected: "cyan",
	"Offer Sent": "blue",
	"Offer Accepted": "green",
	Hired: "green",
	"Offer Declined": "red",
	"Not Selected": "red",
	"On Hold": "gray",
};

frappe.query_reports["Candidate Ranking"] = {
	filters: [
		{
			fieldname: "job_opening",
			label: __("Job Opening"),
			fieldtype: "Link",
			options: "Job Opening",
		},
		{
			fieldname: "stage",
			label: __("Stage"),
			fieldtype: "Select",
			options: CANDIDATE_STAGES.join("\n"),
		},
		{
			fieldname: "include_closed",
			label: __("Include Not Selected / Declined"),
			fieldtype: "Check",
			default: 0,
		},
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "stage" && data && data.stage) {
			const colour = STAGE_COLOURS[data.stage] || "gray";
			return `<span class="indicator-pill ${colour}">${value}</span>`;
		}
		if (column.fieldname === "rank" && data && data.rank <= 3) {
			return `<b>${value}</b>`;
		}
		return value;
	},
};
