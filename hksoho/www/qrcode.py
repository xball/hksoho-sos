# Copyright (c) 2026, HKSoHo and contributors
# For license information, please see license.txt

"""Tolerant replacement for Frappe's ``/qrcode`` page.

Frappe emails ``/qrcode?k=<key>`` so a first-time 2FA user can scan the
provisioning QR code. Two things break that link in practice:

1. The email is sent as a quoted-printable MIME part, so the ``=`` of ``k=``
   can reach the browser as ``3D`` (``?k=3D<key>``) when the client does not
   decode the transfer encoding. The cache lookup then fails and the page
   wrongly reports "Page has expired!".
2. The key only lives in redis for ``lifespan_qrcode_image`` seconds; mail that
   is greylisted or deferred easily outlives it.

This page accepts the mangled forms of the key (and still prefers the exact
key when it exists) and shows an actionable message instead of a bare error
when the key really has expired. The login screen now also renders the QR code
inline, so a user never depends on this page alone.
"""

import re
from urllib.parse import parse_qsl

import frappe
from frappe import _
from frappe.twofactor import get_qr_svg_code

KEY_PATTERN = re.compile(r"^[0-9a-zA-Z]{8,64}$")
# A leading "3D" is the quoted-printable encoding of "=" (see module docstring).
QP_EQUALS_PREFIX = re.compile(r"^(?:3D)+")


def get_context(context):
	context.no_cache = 1
	context.qr_expired = 0
	context.qr_code_user = None
	context.qrcode_svg = None

	try:
		user, svg = get_user_svg_from_cache()
	except frappe.PermissionError:
		context.qr_expired = 1
		# Same status core returns, but with a page that explains what to do.
		context.http_status_code = 403
		return

	context.qr_code_user = user
	context.qrcode_svg = svg


def get_user_svg_from_cache():
	"""Return the user and QR svg for the first key that is still cached."""

	raw_key = get_query_key()
	for key in key_candidates(raw_key):
		totp_uri = frappe.cache.get_value(f"{key}_uri")
		user = frappe.cache.get_value(f"{key}_user")
		if totp_uri and user:
			break
	else:
		raise frappe.PermissionError

	if not frappe.db.exists("User", user):
		frappe.throw(_("Not Permitted"), frappe.PermissionError)

	svg = get_qr_svg_code(totp_uri)
	if isinstance(svg, bytes):
		svg = svg.decode()

	return frappe.get_doc("User", user), svg


def get_query_key():
	"""Read `k` from the query string, tolerating bytes/cached requests."""

	key = (frappe.form_dict.get("k") or "").strip()
	if not key:
		query_string = frappe.local.request.query_string
		if isinstance(query_string, bytes):
			query_string = query_string.decode("utf-8", errors="replace")
		query = dict(parse_qsl(query_string))
		key = (query.get("k") or "").strip()

	if not key:
		frappe.throw(_("Not Permitted"), frappe.PermissionError)
	return key


def key_candidates(key: str):
	"""Yield the literal key first, then its quoted-printable repairs."""

	cleaned = key.replace("\n", "").replace("\r", "").replace(" ", "").strip("'\"")
	if not cleaned:
		return

	yield cleaned

	# "?k=3D<key>"  ->  "?k=<key>"
	unquoted = QP_EQUALS_PREFIX.sub("", cleaned)
	# "?k==<key>"   ->  "?k=<key>"
	unquoted = unquoted.lstrip("=")
	if unquoted and unquoted != cleaned and KEY_PATTERN.match(unquoted):
		yield unquoted
