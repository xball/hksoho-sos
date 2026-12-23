import frappe
from frappe import _

from frappe.website.doctype.web_form.web_form import WebForm

# Forms whose title is already an action label, e.g. "Create inspection report".
# Frappe renders new-record pages as "New {title}", which reads wrong for these.
ACTION_LABELLED_FORMS = {"item-inspection-wizard"}


class ByRydensWebForm(WebForm):
	"""Web Form overrides for By Rydens."""

	def load_form_data(self, context, web_form_request=None):
		super().load_form_data(context, web_form_request)

		if self.name in ACTION_LABELLED_FORMS and frappe.form_dict.get("is_new"):
			# Drop the "New " prefix Frappe adds for new records.
			context.title = _(self.title)
