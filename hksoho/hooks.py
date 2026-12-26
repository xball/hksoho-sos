app_name = "hksoho"
app_title = "SOS"
app_publisher = "HKSoHo"
app_description = "ERP app by HKSoHo"
app_email = "paul@hksoho.net"
app_license = "mit"
default_app = "desk"
# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "hksoho",
# 		"logo": "/assets/hksoho/logo.png",
# 		"title": "HKSoHo",
# 		"route": "/hksoho",
# 		"has_permission": "hksoho.api.permission.has_app_permission"
# 	}
# ]
# 確保 CSS 檔案被包含在應用程式的資源中
app_include_css = ["/assets/hksoho/css/custom2.css?v=1.5", "/assets/hksoho/css/v16-mobile-fix.css?v=4"]  # 將 your_app_name 替換為您的應用程式名稱
#web_include_css = ["/assets/hksoho/css/custom.css"]
scheduler_events = {
    "hourly": [
        "hksoho.byrydens.importing.import_csv2product.execute",
        "hksoho.byrydens.importing.import_csv2partner.execute",
        "hksoho.byrydens.importing.import_csv2currency.execute",
        "hksoho.byrydens.importing.import_csv2po.execute",
        "hksoho.byrydens.utils.send_daily_inspection_reminders"
    ],
	"daily": [
		"hksoho.byrydens.inspection_check.execute",
		"hksoho.byrydens.note_permissions.reconcile_share_status",
		"hksoho.byrydens.utils.clear_cache_daily"
	]
}

doc_events = {
    "Purchase Order": {
        "after_save": "hksoho.byrydens.doctype.purchase_order.purchase_order.after_save"
    },
    "ToDo": {
        "after_insert": "hksoho.byrydens.assignment.share_on_todo_assign"
    },
    # Note sharing: the Share dialog (DocShare) drives Note visibility, and
    # Note.share_status is kept in sync for the Private / Shared / Public pill.
    "DocShare": {
        "after_insert": "hksoho.byrydens.note_permissions.sync_note_share_status",
        "on_update": "hksoho.byrydens.note_permissions.sync_note_share_status",
        "on_trash": "hksoho.byrydens.note_permissions.sync_note_share_status",
        "after_delete": "hksoho.byrydens.note_permissions.sync_note_share_status",
    },
    "Note": {
        "after_insert": "hksoho.byrydens.note_permissions.set_status_on_note_insert",
        "on_update": "hksoho.byrydens.note_permissions.on_note_update",
    },
    "Product": {
        "on_update": "hksoho.byrydens.doctype.product_attachment.product_attachment.refresh_article_names_for_product",
        "after_delete": "hksoho.byrydens.doctype.product_attachment.product_attachment.refresh_article_names_for_product",
        "after_rename": "hksoho.byrydens.doctype.product_attachment.product_attachment.refresh_article_names_for_product",
    },
}

# Note permissions are resolved with frappe.get_attr() on every call, so
# swapping the module attributes is enough to replace the core implementation.
#
# two_factor_setup returns the 2FA provisioning QR code in the login response so
# first-time users can scan it on the login screen instead of depending on an
# emailed /qrcode link (which expires quickly and is often mangled by mail
# clients). It patches frappe.twofactor at runtime, so it must run per request.
before_request = [
    "hksoho.byrydens.note_permissions.apply",
    "hksoho.byrydens.two_factor_setup.apply",
]
before_job = [
    "hksoho.byrydens.note_permissions.apply",
    "hksoho.byrydens.two_factor_setup.apply",
]

# Renders the inline OTP QR code on the login page. The filename carries a
# version because `web_include_js` entries are emitted without a cache-busting
# query string; bump it when the file changes.
web_include_js = ["/assets/hksoho/js/login_otp_qr_v1.js"]

doctype_js = {
    "Note": "public/js/note_override.js",
}

doctype_list_js = {
    "Note": "public/js/note_list_override.js",
}



# app_include_hooks = [
#     "hksoho.utils.email_utils.setup_email"
# ]

# Website context hook to change login text
# def get_website_context(context):
#     context.login_text = "Login to SOS"
#     return context

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/hksoho/css/hksoho.css"
app_include_js = [
    "/assets/hksoho/js/product_sheet_print.js",
    "/assets/hksoho/js/form_print_menu.js",
]

# include js, css files in header of web template
# web_include_css = "/assets/hksoho/css/hksoho.css"
# web_include_js = "/assets/hksoho/js/hksoho.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "hksoho/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
page_js = {"print": "public/js/product_sheet_print.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "hksoho/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "hksoho.utils.jinja_methods",
# 	"filters": "hksoho.utils.jinja_filters"
# }

jinja = {
    "methods": [
        "hksoho.byrydens.utils.get_image_datauri",
        "hksoho.byrydens.doctype.product_sheet.product_sheet.fit_print_image",
    ],
    "globals": {
        "get_image_datauri": "hksoho.byrydens.utils.get_image_datauri",
        "fit_print_image": "hksoho.byrydens.doctype.product_sheet.product_sheet.fit_print_image",
    }
}
# Installation
# ------------

# before_install = "hksoho.install.before_install"
# after_install = "hksoho.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "hksoho.uninstall.before_uninstall"
# after_uninstall = "hksoho.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "hksoho.utils.before_app_install"
# after_app_install = "hksoho.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "hksoho.utils.before_app_uninstall"
# after_app_uninstall = "hksoho.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "hksoho.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }

has_permission = {
	"Product Sheet": "hksoho.byrydens.doctype.product_sheet.product_sheet.has_permission",
}

# DocType Class
# ---------------
# Override standard doctype classes

override_doctype_class = {
	"Web Form": "hksoho.byrydens.overrides_web_form.ByRydensWebForm",
}

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"hksoho.tasks.all"
# 	],
# 	"daily": [
# 		"hksoho.tasks.daily"
# 	],
# 	"hourly": [
# 		"hksoho.tasks.hourly"
# 	],
# 	"weekly": [
# 		"hksoho.tasks.weekly"
# 	],
# 	"monthly": [
# 		"hksoho.tasks.monthly"
# 	],

    # "cron": {
    #     "0 8 * * *": [
    #         "hksoho.byrydens.utils.send_daily_inspection_reminders"
    #     ]
    # }
# }

# Testing
# -------

# before_tests = "hksoho.install.before_tests"

# Overriding Methods
# ------------------------------
#
override_whitelisted_methods = {
	"frappe.utils.print_format.download_pdf": "hksoho.byrydens.customer_quotation_pdf.download_pdf"
}
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "hksoho.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["hksoho.utils.before_request"]
# after_request = ["hksoho.utils.after_request"]

# Job Events
# ----------
# before_job = ["hksoho.utils.before_job"]
# after_job = ["hksoho.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"hksoho.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

