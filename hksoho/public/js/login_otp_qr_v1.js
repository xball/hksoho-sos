// Render the OTP setup QR code directly on the login screen.
//
// Frappe's first-time "OTP App" login only emails a /qrcode link. If that mail
// is delayed, quarantined or its link is mangled by the mail client, the user
// can never finish setup. The server now returns the provisioning QR in the
// login response (`verification.qrcode`); this script displays it next to the
// verification input.
//
// The login form of the active theme defines `continue_otp_app(setup, qrcode)`
// as a global and ignores the `qrcode` argument, so we wrap it. The wrapper is
// installed after the theme's inline script has run (DOMContentLoaded) and is
// re-checked once, in case the theme re-binds it.
//
// Deliberately dependency free: the login page has jQuery, but not every page
// that loads this file does.
(function () {
	var DEFAULT_HINT =
		"Scan this QR code with your authenticator app, then enter the 6-digit code it shows.";

	function hintText() {
		try {
			if (typeof window.__ === "function") return window.__(DEFAULT_HINT);
		} catch (e) {
			/* ignore */
		}
		return DEFAULT_HINT;
	}

	function render(setup, qrcode) {
		if (!setup || !qrcode) return;

		var otp = document.getElementById("otp_div");
		if (!otp || otp.querySelector(".hksoho-otp-qr")) return;

		var src = /^data:image\//.test(qrcode)
			? qrcode
			: "data:image/svg+xml;base64," + qrcode;

		var wrap = document.createElement("div");
		wrap.className = "hksoho-otp-qr";
		wrap.style.paddingBottom = "12px";

		var hint = document.createElement("div");
		hint.className = "text-muted";
		hint.style.paddingBottom = "8px";
		hint.textContent = hintText();

		var img = document.createElement("img");
		img.alt = "OTP QR code";
		img.src = src;
		img.style.cssText =
			"width: 200px; height: 200px; background: #eee; padding: 8px; border-radius: 6px;";

		wrap.appendChild(hint);
		wrap.appendChild(img);
		otp.insertBefore(wrap, otp.firstChild);
	}

	function patch() {
		if (typeof window.continue_otp_app !== "function") return;
		if (window.continue_otp_app.__hksoho_inline_qr) return;

		var original = window.continue_otp_app;
		window.continue_otp_app = function (setup, qrcode) {
			original.apply(this, arguments);
			try {
				render(setup, qrcode);
			} catch (e) {
				console.error("hksoho: could not render OTP QR code", e);
			}
		};
		window.continue_otp_app.__hksoho_inline_qr = true;
	}

	function boot() {
		patch();
		// The theme declares the function inline; re-check in case it binds late.
		setTimeout(patch, 300);
		setTimeout(patch, 1500);
	}

	if (window.frappe && typeof frappe.ready === "function") {
		try {
			frappe.ready(boot);
		} catch (e) {
			/* ignore */
		}
	}
	if (document.readyState === "loading") {
		document.addEventListener("DOMContentLoaded", boot);
	} else {
		boot();
	}
	window.addEventListener("load", boot);
})();
