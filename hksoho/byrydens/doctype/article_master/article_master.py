# Copyright (c) 2026, HKSoHo and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

PACKING_SET_SUFFIXES = ("", "_2", "_3")


class ArticleMaster(Document):
	def validate(self):
		self.normalize_separate_packing()
		self.calculate_packing_volumes_and_qty()

	def normalize_separate_packing(self):
		count = cint(self.number_of_separate_packing) or 1
		if count < 1 or count > 3:
			frappe.throw(_("Number of separate packing must be 1, 2, or 3"))
		self.number_of_separate_packing = str(count)

	def calculate_packing_volumes_and_qty(self):
		for suffix in PACKING_SET_SUFFIXES:
			self._set_box_volume(suffix, "inner")
			self._set_box_volume(suffix, "middle")
			self._set_box_volume(suffix, "outer")
			self._set_qty20(suffix)

	def _set_box_volume(self, suffix, box):
		length = flt(self.get(f"lenght_{box}_box_cm{suffix}"))
		width = flt(self.get(f"width_{box}_box_cm{suffix}"))
		height = flt(self.get(f"height_{box}_box_cm{suffix}"))
		volume = round((length * width * height) / 1000000, 6) if length and width and height else 0
		self.set(f"volumn_{box}_box_m3{suffix}", volume)

	def _set_qty20(self, suffix):
		volume = flt(self.get(f"volumn_outer_box_m3{suffix}"))
		pcs = cint(self.get(f"pcsctn{suffix}"))
		self.set(f"qty20{suffix}", round((28 / volume) * pcs) if volume > 0 and pcs else 0)
