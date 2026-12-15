"""Candidate users stay inside the careers portal.

A candidate is a Website User with the Candidate role, created by the
portal's Register page (oerp_careers.api.register). On every request of such
a user (auth_hooks, i.e. after cookie *and* token auth):

    * Desk (/app, /desk), the site home (/) and /me open the portal instead.
    * Other website pages redirect to the portal (GET) or are refused.
    * The REST API is closed except the careers API (oerp_careers.api.*) and
      the few Frappe methods a signed-in page needs (log out, password).

Candidates hold no DocType permissions at all: everything they see or change
goes through oerp_careers.api, which scopes each call to the signed-in
user's own Candidate Profile.
"""

import frappe
from frappe import _
from werkzeug.exceptions import HTTPException
from werkzeug.utils import redirect

from oerp_careers.utils import PORTAL_ROUTE, is_candidate

ALLOWED_ROUTES = (
	PORTAL_ROUTE,
	"/login",
	"/logout",
	"/update-password",
	"/message",
	"/website_script.js",
	"/files",  # public files (logos)
)
DESK_ROUTES = ("/app", "/desk")
HOME_ROUTES = {"/": PORTAL_ROUTE, "/me": PORTAL_ROUTE + "/profile"}

ALLOWED_METHODS = {
	"login",
	"logout",
	"web_logout",
	"frappe.auth.get_logged_user",
	"frappe.realtime.get_user_info",
	"frappe.translate.get_all_languages",
	"frappe.translate.load_all_translations",
	"frappe.website.doctype.web_page_view.web_page_view.make_view_log",
	"frappe.core.doctype.user.user.update_password",
	"frappe.core.doctype.user.user.test_password_strength",
}
ALLOWED_PREFIX = "oerp_careers.api."


class _Redirect(HTTPException):
	"""302 from a hook (Frappe returns werkzeug HTTPExceptions as they are).
	Not 301: browsers would cache it."""

	code = 302

	def __init__(self, location):
		super().__init__()
		self.location = location

	def get_response(self, environ=None, scope=None):
		return redirect(self.location, 302)


def _forbid():
	raise frappe.PermissionError(_("This is not available on the careers portal."))


def _route_matches(path, routes):
	return any(path == route or path.startswith(route + "/") for route in routes)


def _api_method(path, form_dict):
	if form_dict.get("cmd"):
		return form_dict.get("cmd")
	for prefix in ("/api/method/", "/api/v1/method/", "/api/v2/method/"):
		if path.startswith(prefix):
			return path[len(prefix) :].strip("/")
	return None


def _method_allowed(method):
	if method in ALLOWED_METHODS:
		return True
	# a function directly in oerp_careers.api, nothing deeper
	return method.startswith(ALLOWED_PREFIX) and method[len(ALLOWED_PREFIX) :].isidentifier()


def enforce_candidate_access():
	request = getattr(frappe.local, "request", None)
	user = frappe.session.user if getattr(frappe.local, "session", None) else "Guest"
	if not request or user in ("Guest", "Administrator") or not is_candidate(user):
		return

	path = request.path.rstrip("/") or "/"
	method = _api_method(path, frappe.local.form_dict)
	if method is not None:
		if not _method_allowed(method):
			frappe.logger("oerp_careers.access").info(f"blocked {user}: {method}")
			_forbid()
		return

	if path.startswith("/api/"):
		frappe.logger("oerp_careers.access").info(f"blocked {user}: {path}")
		_forbid()

	if path in HOME_ROUTES:
		raise _Redirect(HOME_ROUTES[path])
	if _route_matches(path, DESK_ROUTES):
		raise _Redirect(PORTAL_ROUTE)

	# Frappe's own File permission check decides (own uploads only)
	if request.path.startswith("/private/files/"):
		return

	if not _route_matches(path, ALLOWED_ROUTES):
		if request.method in ("GET", "HEAD"):
			raise _Redirect(PORTAL_ROUTE)
		_forbid()
