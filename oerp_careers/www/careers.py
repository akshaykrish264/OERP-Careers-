# Candidate portal (React, built from ../../careers).
# Serves the built index.html for /careers and every /careers/<path>
# (website_route_rules in hooks.py); the React router picks the screen.
# Data comes from oerp_careers.api; access rules in oerp_careers.access.

import frappe

no_cache = 1


def get_context(context):
	from oerp_careers.api import session_payload

	context.no_cache = 1
	context.boot = session_payload()
	context.boot["csrf_token"] = frappe.sessions.get_csrf_token()
	context.title = context.boot["app_title"]
	return context
