# Copyright (c) 2026, HKSoHo and contributors
# For license information, please see license.txt

"""Recalculate Product Sheet qty_20 with pieces = 28 * qty / volume."""

import frappe
from frappe.utils import cint, flt


def execute():
	if not frappe.db.has_column("Product Sheet", "qty_20"):
		return

	for name, volume, qty, current in frappe.db.sql(
		"""
		select name, outer_carton_volume_m3, quantity_outer_carton, qty_20
		from `tabProduct Sheet`
		"""
	):
		volume = flt(volume)
		qty = cint(qty)
		new_val = round(28 * qty / volume) if volume and qty else 0
		if cint(current) != new_val:
			frappe.db.set_value("Product Sheet", name, "qty_20", new_val, update_modified=False)
