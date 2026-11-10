# Copyright (c) 2026, HKSoHo and contributors
# For license information, please see license.txt

"""Backfill Product Sheet issue date from the record creation date."""

import frappe


def execute():
	if not frappe.db.has_column("Product Sheet", "issue_date"):
		return
	frappe.db.sql(
		"""
		update `tabProduct Sheet`
		set `issue_date` = date(`creation`)
		where `issue_date` is null
		"""
	)
