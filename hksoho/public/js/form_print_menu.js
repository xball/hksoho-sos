// Keep Print reachable when the form sidebar is collapsed, and show Ctrl+P.
//
// Desk ships a Print row in the form's "..." menu (toolbar.js add_print), but
// tags that row `.hidden-xl`, which is `display: none` from 992px up — the
// widths where the printer icon in the sidebar was assumed to be the only
// route. Toggling the sidebar hides `.layout-side-section` outright, so on a
// desktop a collapsed sidebar leaves the document with no print entry at all.
//
// Overriding add_print drops the breakpoint clamp so the row stays in the menu
// at every width for every DocType, and paints the Ctrl+P hint next to the
// label. The actual key binding stays in form.js (we only display it here so
// we do not replace that shortcut's condition).

(function () {
	function patch(Toolbar) {
		if (!Toolbar || Toolbar.prototype._hksoho_print_menu) return;

		Toolbar.prototype._hksoho_print_menu = true;
		Toolbar.prototype.add_print = function () {
			if (!frappe.model.can_print_doc(this.frm)) return;

			const $link = this.page.add_menu_item(
				__("Print"),
				() => {
					this.frm.print_doc();
				},
				true
			);

			// Display-only: form.js already binds ctrl+p with the right condition.
			if ($link && !$link.find(".menu-item-shortcut").length) {
				const label =
					(frappe.ui.keys &&
						frappe.ui.keys.get_shortcut_label &&
						frappe.ui.keys.get_shortcut_label("ctrl+p")) ||
					"Ctrl+P";
				$link.append(`<span class="menu-item-shortcut">${label}</span>`);
			}
		};
	}

	function try_patch() {
		try {
			patch(frappe.ui && frappe.ui.form && frappe.ui.form.Toolbar);
		} catch (e) {
			/* desk bundle not ready yet */
		}
	}

	// The toolbar lives in a lazily loaded bundle, so patch now and keep trying
	// briefly — same approach as product_sheet_print.js.
	try_patch();
	if (
		!(
			frappe.ui &&
			frappe.ui.form &&
			frappe.ui.form.Toolbar &&
			frappe.ui.form.Toolbar.prototype._hksoho_print_menu
		)
	) {
		const timer = setInterval(() => {
			try_patch();
			if (
				frappe.ui &&
				frappe.ui.form &&
				frappe.ui.form.Toolbar &&
				frappe.ui.form.Toolbar.prototype._hksoho_print_menu
			) {
				clearInterval(timer);
			}
		}, 250);
		setTimeout(() => clearInterval(timer), 15000);
	}
})();
