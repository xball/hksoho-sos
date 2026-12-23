# Copyright (c) 2026, HKSoHo and contributors
# For license information, please see license.txt

"""Append selected Customer Quotation print files after Quo-Report PDF."""

from __future__ import annotations

import io
import os
from typing import Literal

import frappe
from frappe.translate import print_language
from frappe.utils.print_format import download_pdf as _download_pdf
from frappe.utils.print_utils import get_print
from frappe.www.printview import validate_print_permission
from pypdf import PdfReader, PdfWriter

from hksoho.byrydens.doctype.customer_quotation.customer_quotation import (
	IMAGE_EXTENSIONS,
	PDF_EXTENSIONS,
	get_file_type_from_url,
)

QUO_REPORT_FORMAT = "Quo-Report"

# Match /printview paper inset (8mm CSS padding). wkhtmltopdf otherwise adds
# 15mm left/right on top of that, so desk PDF looks tighter than printview.
PRODUCT_SHEET_PDF_MARGINS = {
	"margin-top": "10mm",
	"margin-bottom": "12mm",
	"margin-left": "0mm",
	"margin-right": "0mm",
	"footer-center": "Page [page] of [topage]",
	"footer-font-size": "9",
	"footer-spacing": "3",
}


@frappe.whitelist()
def download_pdf(
	doctype: str,
	name: str,
	format: str | None = None,
	doc=None,
	no_letterhead: bool | int = 0,
	language: str | None = None,
	letterhead: str | None = None,
	pdf_generator: Literal["wkhtmltopdf", "chrome", "PlutoPrint", "Typst", "WeasyPrint"] | None = None,
	style: str | None = None,
	settings: str | None = None,
):
	if doctype == "Product Sheet":
		doc = doc or frappe.get_doc(doctype, name)
		validate_print_permission(doc)
		with print_language(language):
			pdf_file = get_print(
				doctype,
				name,
				format,
				doc=doc,
				as_pdf=True,
				letterhead=None,
				no_letterhead=1,
				pdf_generator=pdf_generator,
				style=style,
				settings=settings,
				pdf_options=dict(PRODUCT_SHEET_PDF_MARGINS),
			)
		frappe.local.response.filename = "{name}.pdf".format(
			name=name.replace(" ", "-").replace("/", "-")
		)
		frappe.local.response.filecontent = pdf_file
		frappe.local.response.type = "pdf"
		return

	_download_pdf(
		doctype=doctype,
		name=name,
		format=format,
		doc=doc,
		no_letterhead=no_letterhead,
		language=language,
		letterhead=letterhead,
		pdf_generator=pdf_generator,
		style=style,
		settings=settings,
	)

	if doctype != "Customer Quotation" or format != QUO_REPORT_FORMAT:
		return

	base_pdf = frappe.local.response.get("filecontent")
	if not base_pdf:
		return

	try:
		merged = append_print_files(name, base_pdf)
		if merged:
			frappe.local.response.filecontent = merged
	except Exception:
		frappe.log_error(
			title=f"Quo-Report attachment merge failed for {name}",
			message=frappe.get_traceback(),
		)


def append_print_files(quotation_name: str, base_pdf: bytes) -> bytes | None:
	doc = frappe.get_doc("Customer Quotation", quotation_name)
	rows = [
		row
		for row in (doc.get("print_files") or [])
		if cint_print(row.print) and row.attach_file
	]
	if not rows:
		return None

	writer = PdfWriter()
	writer.append_pages_from_reader(PdfReader(io.BytesIO(base_pdf)))

	appended = 0
	for row in rows:
		try:
			page_pdf = file_url_to_pdf_bytes(row.attach_file)
			if not page_pdf:
				frappe.logger("customer_quotation_pdf").warning(
					f"Skipped unsupported/missing file on {quotation_name}: {row.attach_file}"
				)
				continue
			writer.append_pages_from_reader(PdfReader(io.BytesIO(page_pdf)))
			appended += 1
		except Exception:
			frappe.logger("customer_quotation_pdf").warning(
				f"Failed to append {row.attach_file} to {quotation_name}: {frappe.get_traceback()}"
			)

	if not appended:
		return None

	out = io.BytesIO()
	writer.write(out)
	return out.getvalue()


def cint_print(value) -> bool:
	return int(value or 0) == 1


def file_url_to_pdf_bytes(file_url: str) -> bytes | None:
	file_type = get_file_type_from_url(file_url)
	ext = os.path.splitext(file_url.split("?")[0])[1].lower()

	file_path = get_local_file_path(file_url)
	if not file_path or not os.path.exists(file_path):
		return None

	if ext in PDF_EXTENSIONS or file_type == "PDF":
		with open(file_path, "rb") as f:
			return f.read()

	if ext in IMAGE_EXTENSIONS:
		return image_to_pdf_bytes(file_path)

	return None


def get_local_file_path(file_url: str) -> str | None:
	"""Resolve a Frappe file_url to a site-local filesystem path."""
	if not file_url:
		return None

	# Prefer File doctype lookup
	file_name = frappe.db.get_value("File", {"file_url": file_url}, "name")
	if file_name:
		file_doc = frappe.get_doc("File", file_name)
		try:
			return file_doc.get_full_path()
		except Exception:
			pass

	# Fallback: map /private/files/... or /files/... under site path
	if file_url.startswith("/private/files/"):
		return frappe.get_site_path("private", "files", file_url[len("/private/files/") :])
	if file_url.startswith("/files/"):
		return frappe.get_site_path("public", "files", file_url[len("/files/") :])
	if file_url.startswith("private/files/"):
		return frappe.get_site_path(file_url)
	if file_url.startswith("files/"):
		return frappe.get_site_path("public", file_url)

	return None


def image_to_pdf_bytes(image_path: str) -> bytes:
	from PIL import Image

	with Image.open(image_path) as img:
		# PDF encoder expects RGB
		if img.mode in ("RGBA", "P", "LA"):
			background = Image.new("RGB", img.size, (255, 255, 255))
			if img.mode == "P":
				img = img.convert("RGBA")
			background.paste(img, mask=img.split()[-1] if img.mode in ("RGBA", "LA") else None)
			img = background
		elif img.mode != "RGB":
			img = img.convert("RGB")

		buf = io.BytesIO()
		img.save(buf, format="PDF", resolution=150.0)
		return buf.getvalue()
