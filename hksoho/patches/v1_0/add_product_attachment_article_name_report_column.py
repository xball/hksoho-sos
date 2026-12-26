# Copyright (c) 2026, HKSoHo and contributors
# For license information, please see license.txt

"""Add Article Name to saved Product Attachment Report View columns."""

from hksoho.patches.v1_0.backfill_product_attachment_article_name import (
	_add_article_name_to_saved_report_fields,
)


def execute():
	_add_article_name_to_saved_report_fields()
