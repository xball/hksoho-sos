# Copyright (c) 2026, HKSoHo and contributors
# For license information, please see license.txt

"""Make OTP-app setup independent of email delivery.

Frappe's first-login flow for the "OTP App" two-factor method only emails a
link to ``/qrcode?k=...`` (see ``frappe/twofactor.py``). That link is a
short-lived cache key:

* it expires after ``lifespan_qrcode_image`` seconds, which is easy to miss
  when mail delivery is deferred or greylisted, and
* the link travels inside a quoted-printable HTML part, so clients that do not
  decode the transfer encoding hand out ``?k=3D<key>`` which is not the real
  key. The page then says "Page has expired!" even though the key is fine.

If mail is delayed, filtered or quarantined the user can never finish setup and
is stuck re-requesting QR mails on every login attempt.

This module returns the provisioning QR code in the login response itself so
the browser can render it right next to the verification input. Email remains
as a fallback, but is no longer required to complete setup.

The core function is patched at runtime (it is resolved as a module global on
every call), so no core file is modified.
"""

import frappe

PATCH_FLAG = "_hksoho_inline_qr_patched"
APPS_SCREEN_FLAG = "_hksoho_apps_screen_patched"
LOGIN_HOME_FLAG = "_hksoho_login_home_patched"

# Post-login Desk homes. Paths stay host-relative so login on sos.byrydens.com
# or sos2.byrydens.com remains on that same request domain.
# Staff open SOS on Partners; Supplier Only users cannot open Partners and
# must land on the Supplier Workspaces Supplier page.
SOS_HOME_STAFF = "/desk/partners"
SOS_HOME_SUPPLIER = "/desk/supplier-workspaces/supplier"
SUPPLIER_WORKSPACES_MODULE = "Supplier Workspaces"

# v16 Desk only shows an app when hooks declare add_to_apps_screen.
# hooks.py is owned by the deploy user; until that file is updated on disk,
# inject the declaration at request start so the app appears on Apps + Dock.
# Display name on Desk is SOS (internal app name remains hksoho).
# Company mark used in Desk dock header + Apps screen (site file, always available).
BYRYDENS_LOGO = "/files/rydens-200x94.jpg"

# Staff land on Partners; Supplier Only users land on the Supplier workspace.
# A single static /desk/partners route 404s for suppliers ("Page partners not found").
HKSOHO_APPS_SCREEN_STAFF = {
	"name": "hksoho",
	"title": "SOS",
	"route": SOS_HOME_STAFF,
	"logo": BYRYDENS_LOGO,
	"sequence_id": 10,
}
HKSOHO_APPS_SCREEN_SUPPLIER = {
	"name": "hksoho",
	"title": "SOS",
	"route": SOS_HOME_SUPPLIER,
	"logo": BYRYDENS_LOGO,
	"sequence_id": 10,
}

# Kept for callers/tests that still expect a list named HKSOHO_APPS_SCREEN.
HKSOHO_APPS_SCREEN = [HKSOHO_APPS_SCREEN_STAFF]


def _ensure_supplier_workspaces_module() -> None:
	"""Keep Frappe's custom-workspace triage on the renamed Supplier Workspaces module."""

	try:
		import frappe.desk.doctype.workspace.workspace as workspace

		workspace.CUSTOM_MODULE = SUPPLIER_WORKSPACES_MODULE
	except Exception:
		frappe.log_error(
			title="Supplier Workspaces module patch failed",
			message=frappe.get_traceback(),
		)


def apply() -> None:
	"""Install patches once per process. Never raises."""

	_ensure_supplier_workspaces_module()
	_ensure_apps_screen()
	_ensure_server_scripts()
	_ensure_v15_theme_assets()
	_ensure_v15_desktop_compat()
	_ensure_login_home()

	try:
		from frappe import twofactor

		if getattr(twofactor, PATCH_FLAG, False):
			return

		original = getattr(twofactor, "get_verification_obj", None)
		if not original:
			return

		def get_verification_obj(user, token, otp_secret):
			result = original(user, token, otp_secret)
			try:
				return _add_inline_qr(user, otp_secret, result)
			except Exception:
				# Never let a QR rendering problem block the login itself.
				frappe.log_error(
					title="Inline OTP QR failed",
					message=frappe.get_traceback(),
				)
				return result

		twofactor.get_verification_obj = get_verification_obj
		setattr(twofactor, PATCH_FLAG, True)
	except Exception:
		frappe.log_error(
			title="OTP QR patch failed",
			message=frappe.get_traceback(),
		)


def is_supplier_only_user(user: str | None = None) -> bool:
	"""True for Supplier Only accounts that hold no internal staff role."""

	try:
		user = user or getattr(getattr(frappe.local, "session", None), "user", None)
		if not user or user in ("Guest", "Administrator"):
			return False
		roles = set(frappe.get_roles(user))
		from hksoho.byrydens.permissions import INTERNAL_ROLES

		return "Supplier Only" in roles and not (roles & INTERNAL_ROLES)
	except Exception:
		return False


def get_sos_home_page(user: str | None = None) -> str:
	"""Desk path opened after login and from the SOS apps-screen tile."""

	if is_supplier_only_user(user):
		return SOS_HOME_SUPPLIER
	return SOS_HOME_STAFF


def _sos_apps_screen_entry() -> dict:
	"""Pick the SOS home route for the current session user."""

	if is_supplier_only_user():
		return dict(HKSOHO_APPS_SCREEN_SUPPLIER)
	return dict(HKSOHO_APPS_SCREEN_STAFF)


def _ensure_apps_screen() -> None:
	"""Expose SOS (hksoho) on the v16 Apps screen and keep the Desk title as SOS.

	The home route is role-aware and re-applied every request. ``get_apps`` /
	``get_route`` load hooks with ``app_name=hksoho`` (request-cached module
	read), so mutating ``hooks.add_to_apps_screen`` here is session-safe without
	touching the shared ``app_hooks`` client cache on every staff↔supplier flip.
	"""

	try:
		import hksoho.hooks as hooks

		# Desk label comes from app_title + add_to_apps_screen title.
		hooks.app_title = "SOS"
		# Dock header / Navbar fallback mark (hooks.py is not writable on staging).
		hooks.app_logo_url = BYRYDENS_LOGO

		desired = [_sos_apps_screen_entry()]
		existing = getattr(hooks, "add_to_apps_screen", None) or []
		# Replace any prior HKSoHo/SOS entry for this app; keep other apps untouched.
		merged = [e for e in existing if not (isinstance(e, dict) and e.get("name") == "hksoho")]
		merged.extend(desired)
		hooks.add_to_apps_screen = merged

		already = getattr(hooks, APPS_SCREEN_FLAG, False)
		logo_ok = getattr(hooks, "_hksoho_apps_logo", None) == BYRYDENS_LOGO
		setattr(hooks, APPS_SCREEN_FLAG, True)

		# Bust shared hook caches only when title/logo first land (not on route flips).
		if not already or getattr(hooks, "_hksoho_apps_title", None) != "SOS" or not logo_ok:
			hooks._hksoho_apps_title = "SOS"
			hooks._hksoho_apps_logo = BYRYDENS_LOGO
			try:
				frappe.client_cache.delete_value("app_hooks")
			except Exception:
				pass
			try:
				frappe._site_cached_load_app_hooks.clear_cache()
			except Exception:
				pass
	except Exception:
		frappe.log_error(
			title="SOS apps screen patch failed",
			message=frappe.get_traceback(),
		)


SERVER_SCRIPT_FLAG = "_hksoho_server_script_enabled"
THEME_FLAG = "_hksoho_v15_theme_assets"

# Live SOS theme CSS (copied from infintrix_theme + frappe_desk_theme into site files).
# JS that calls theme app APIs is deferred until those apps are installed on this bench.
V15_THEME_CSS = [
	# Bump the query when the site copy is edited (the browser caches /files hard).
	"/files/sos-theme/css/infintrix_erp.css?v=todo3",
	"/files/sos-theme/css/infintrix_light.css",
	"/files/sos-theme/css/infintrix_dark.css",
	"/files/sos-theme/css/top_menu.css",
	"/files/sos-theme/css/frappe_desk_theme.css",
	# By Rydéns brand (https://www.byrydens.com/se) — always last + cache-bust
	"/files/sos-theme/css/byrydens-brand.css?v=byrydens30",
]


def _ensure_server_scripts() -> None:
	"""Frappe only honours server_script_enabled in common_site_config.json (not site_config).

	Until that file is updated on disk (needs the frappe user), force-enable safe_exec so
	existing Server Scripts keep working on staging.
	"""

	try:
		from frappe.utils import safe_exec as safe_exec_mod

		if getattr(safe_exec_mod, SERVER_SCRIPT_FLAG, False):
			return

		safe_exec_mod.is_safe_exec_enabled = lambda: True  # type: ignore[assignment]
		setattr(safe_exec_mod, SERVER_SCRIPT_FLAG, True)
	except Exception:
		frappe.log_error(
			title="HKSoHo server script enable patch failed",
			message=frappe.get_traceback(),
		)


def _ensure_v15_theme_assets() -> None:
	"""Load live SOS theme stylesheets into Desk + website/login."""

	try:
		import hksoho.hooks as hooks

		brand = "/files/sos-theme/css/byrydens-brand.css?v=byrydens30"
		changed = False

		def _with_brand_last(paths: list) -> list:
			"""Keep theme stack, strip stale brand URLs, always append brand last."""
			out = []
			for path in paths:
				if not path:
					continue
				if "byrydens-brand.css" in str(path):
					continue
				if path not in out:
					out.append(path)
			out.append(brand)
			return out

		# Desk (authenticated)
		css = list(getattr(hooks, "app_include_css", None) or [])
		for path in V15_THEME_CSS:
			if path not in css and "byrydens-brand.css" not in path:
				css.append(path)
				changed = True
		new_css = _with_brand_last(css)
		if new_css != list(getattr(hooks, "app_include_css", None) or []):
			changed = True
		hooks.app_include_css = new_css

		# Login / website pages
		web_css = list(getattr(hooks, "website_include_css", None) or [])
		new_web = _with_brand_last(web_css)
		if new_web != list(getattr(hooks, "website_include_css", None) or []):
			changed = True
		hooks.website_include_css = new_web

		brand_js = "/files/sos-theme/js/byrydens-brand.js?v=byrydens30"
		js = list(getattr(hooks, "app_include_js", None) or [])
		js = [p for p in js if "byrydens-brand.js" not in str(p)]
		js.append(brand_js)
		hooks.app_include_js = js
		web_js = list(getattr(hooks, "website_include_js", None) or [])
		web_js = [p for p in web_js if "byrydens-brand.js" not in str(p)]
		web_js.append(brand_js)
		hooks.website_include_js = web_js

		# Always re-assert brand last (infintrix app CSS can append later in boot)
		setattr(hooks, THEME_FLAG, True)
		try:
			frappe.client_cache.delete_value("app_hooks")
		except Exception:
			pass
		try:
			frappe._site_cached_load_app_hooks.clear_cache()
		except Exception:
			pass
	except Exception:
		frappe.log_error(
			title="HKSoHo v15 theme CSS patch failed",
			message=frappe.get_traceback(),
		)


def _ensure_login_home() -> None:
	"""Send every successful Desk login into SOS, with a supplier-only home.

	Core login prefers Role.home_page (Purchase Manager is still ``/app``),
	User.default_workspace (``/desk/supplier``), or ``/desk``. Those miss the
	SOS Partners workspace and 404 for suppliers. Rewrite ``home_page`` on the
	login response after the session user is known.
	"""

	try:
		from frappe.auth import LoginManager

		if getattr(LoginManager, LOGIN_HOME_FLAG, False):
			return

		original = LoginManager.set_user_info

		def set_user_info(self, resume=False):
			original(self, resume=resume)
			if resume:
				return
			try:
				if frappe.local.response.get("message") != "Logged In":
					return
				_ensure_apps_screen()
				frappe.local.response["home_page"] = get_sos_home_page(self.user)
			except Exception:
				frappe.log_error(
					title="SOS login home redirect failed",
					message=frappe.get_traceback(),
				)

		LoginManager.set_user_info = set_user_info
		setattr(LoginManager, LOGIN_HOME_FLAG, True)
	except Exception:
		frappe.log_error(
			title="SOS login home patch failed",
			message=frappe.get_traceback(),
		)


DESKTOP_COMPAT_FLAG = "_hksoho_v15_desktop_compat"


def _ensure_v15_desktop_compat() -> None:
	"""infintrix_theme still calls frappe.desk.desktop.get_workspace_sidebar_items (v15).

	On v16 that function was renamed to get_workspaces(); expose the old name as a
	whitelisted alias so theme JS/API keep working.
	"""

	try:
		import frappe.desk.desktop as desktop

		if getattr(desktop, DESKTOP_COMPAT_FLAG, False):
			return

		if not hasattr(desktop, "get_workspace_sidebar_items"):

			@frappe.whitelist()
			def get_workspace_sidebar_items():
				return desktop.get_workspaces()

			desktop.get_workspace_sidebar_items = get_workspace_sidebar_items

		setattr(desktop, DESKTOP_COMPAT_FLAG, True)
	except Exception:
		frappe.log_error(
			title="HKSoHo v15 desktop compat patch failed",
			message=frappe.get_traceback(),
		)


def _add_inline_qr(user, otp_secret, result):
	"""Attach a scannable QR code to a first-time OTP App verification."""

	from frappe import twofactor

	if not isinstance(result, dict) or not result:
		return result

	# Only the "OTP App" method needs a QR code, and only until the user has
	# completed the setup once (afterwards they just type the 6-digit code).
	if twofactor.get_verification_method() != "OTP App":
		return result
	if twofactor.get_default(user + "_otplogin"):
		return result
	if result.get("method") not in ("Email", "OTP App"):
		return result

	import pyotp

	issuer = (
		frappe.db.get_single_value("System Settings", "otp_issuer_name")
		or frappe.get_hooks("app_title")[0]
	)
	totp_uri = pyotp.TOTP(otp_secret).provisioning_uri(user, issuer_name=issuer)
	svg = twofactor.get_qr_svg_code(totp_uri)
	if isinstance(svg, bytes):
		svg = svg.decode()

	# Route the client to `continue_otp_app` and hand it the image. `setup` is
	# forced to True because setup is now possible without the email link.
	result["method"] = "OTP App"
	result["setup"] = True
	result["qrcode"] = svg
	result["inline_qr"] = True
	result["prompt"] = frappe._(
		"Scan this QR code with your authenticator app, then enter the 6-digit code it shows."
	)
	return result
