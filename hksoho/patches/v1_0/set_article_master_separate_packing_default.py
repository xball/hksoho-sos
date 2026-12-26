# Copyright (c) 2026, HKSoHo and contributors
# For license information, please see license.txt

"""Default existing Article Master records to one separate packing set."""

import frappe


def execute():
	if not frappe.db.has_column("Article Master", "number_of_separate_packing"):
		return
	frappe.db.sql(
		"""
		update `tabArticle Master`
		set `number_of_separate_packing` = '1'
		where ifnull(`number_of_separate_packing`, '') not in ('1', '2', '3')
		"""
	)
