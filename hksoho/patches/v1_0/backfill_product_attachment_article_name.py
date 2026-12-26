# Copyright (c) 2026, HKSoHo and contributors
# For license information, please see license.txt

"""Fill Product Attachment.article_name from linked products and show it in Report View."""

import json

import frappe


def execute():
	if not frappe.db.has_column("Product Attachment", "article_name"):
		return

	frappe.db.sql("SET SESSION group_concat_max_len = 100000")
	frappe.db.sql(
		"""
		update `tabProduct Attachment` pa
		left join (
			select
				pal.parent,
				group_concat(
					distinct p.article_name
					order by p.article_name
					separator ', '
				) as article_name
			from `tabProduct Attachment Link` pal
			inner join `tabProduct` p on p.name = pal.product
			where ifnull(p.article_name, '') != ''
			group by pal.parent
		) names on names.parent = pa.name
		set pa.article_name = ifnull(names.article_name, '')
		"""
	)
	_add_article_name_to_list_view()
	_add_article_name_to_saved_report_fields()


def _add_article_name_to_list_view():
	if not frappe.db.exists("List View Settings", "Product Attachment"):
		return

	settings = frappe.get_doc("List View Settings", "Product Attachment")
	fields = json.loads(settings.fields or "[]")
	if any(field.get("fieldname") == "article_name" for field in fields):
		return

	insert_at = 1 if fields and fields[0].get("fieldname") == "name" else 0
	fields.insert(insert_at, {"label": "Article Name", "fieldname": "article_name"})
	settings.fields = json.dumps(fields)
	try:
		settings.total_fields = str(int(settings.total_fields or 0) + 1)
	except (TypeError, ValueError):
		settings.total_fields = str(len(fields) + 2)
	settings.save(ignore_permissions=True)


def _add_article_name_to_saved_report_fields():
	"""Show Article Name on saved Report View column sets for Product Attachment."""
	rows = frappe.db.sql(
		"select `user`, `data` from `__UserSettings` where `doctype`=%s",
		"Product Attachment",
		as_dict=True,
	)
	changed = False
	for row in rows:
		try:
			data = json.loads(row.data or "{}")
		except json.JSONDecodeError:
			continue

		report = data.get("Report") or {}
		fields = report.get("fields")
		if not fields:
			continue

		fieldnames = [field[0] if isinstance(field, (list, tuple)) else field for field in fields]
		if "article_name" in fieldnames:
			continue

		if "docstatus" in fieldnames:
			insert_at = fieldnames.index("docstatus") + 1
		elif "name" in fieldnames:
			insert_at = fieldnames.index("name") + 1
		else:
			insert_at = 0

		fields.insert(insert_at, ["article_name", "Product Attachment"])
		report["fields"] = fields
		data["Report"] = report
		frappe.db.sql(
			"update `__UserSettings` set `data`=%s where `user`=%s and `doctype`=%s",
			(json.dumps(data), row.user, "Product Attachment"),
		)
		changed = True

	if changed:
		from frappe.model.utils.user_settings import clear_user_settings_cache

		clear_user_settings_cache("Product Attachment")

