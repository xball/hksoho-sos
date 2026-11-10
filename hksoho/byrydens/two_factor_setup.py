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


def apply() -> None:
	"""Install the patch once per process. Never raises."""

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
