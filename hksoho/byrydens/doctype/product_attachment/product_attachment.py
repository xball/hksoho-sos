# Copyright (c) 2025, HKSoHo and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class ProductAttachment(Document):
	def validate(self):
		self.article_name = build_article_name(self)


def build_article_name(doc):
	"""Return unique linked Product article names, sorted for stable display and sort."""
	products = []
	for row in doc.get("product_link") or []:
		product = (row.product or "").strip()
		if product and product not in products:
			products.append(product)

	if not products:
		return ""

	names = frappe.get_all(
		"Product",
		filters={"name": ["in", products]},
		pluck="article_name",
	)
	unique_names = sorted({(name or "").strip() for name in names if (name or "").strip()})
	return ", ".join(unique_names)


def refresh_article_name(attachment_name, update_modified=False):
	"""Recompute stored Article Name for one Product Attachment."""
	if not attachment_name or not frappe.db.exists("Product Attachment", attachment_name):
		return

	doc = frappe.get_doc("Product Attachment", attachment_name)
	article_name = build_article_name(doc)
	if (doc.article_name or "") == article_name:
		return

	frappe.db.set_value(
		"Product Attachment",
		attachment_name,
		"article_name",
		article_name,
		update_modified=update_modified,
	)


def refresh_article_names_for_product(doc, method=None, *args, **kwargs):
	"""Keep Product Attachment.article_name in sync when a Product name changes."""
	if method not in ("after_delete", "after_rename") and not doc.is_new() and not doc.has_value_changed(
		"article_name"
	):
		return

	parents = frappe.get_all(
		"Product Attachment Link",
		filters={"product": doc.name},
		pluck="parent",
	)
	for parent in sorted(set(parents)):
		refresh_article_name(parent)
