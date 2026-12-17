# Copyright (c) 2026, HKSoHo and contributors
# For license information, please see license.txt

"""Migrate Product Attachment.file_type values to the revised File Type list."""

import frappe

RENAMES = {
	"Packaging Instruction": "Packing Detail",
	"Production sheet": "Product sheet",
}

MOVE_TO_OTHER = (
	"Business Intelligence",
	"Corrective Action Report",
	"Document",
	"Guarantee Letter",
	"Image",
	"Initial Sample Report",
	"Offer",
	"Quotation sheet",
	"Reference",
	"Technical change note",
	"Technical Specification",
)


def execute():
	for old, new in RENAMES.items():
		frappe.db.sql(
			"update `tabProduct Attachment` set file_type = %s where file_type = %s",
			(new, old),
		)

	frappe.db.sql(
		"update `tabProduct Attachment` set file_type = 'Other' where file_type in %s",
		(MOVE_TO_OTHER,),
	)
