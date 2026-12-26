# HKSoHo

Custom [Frappe](https://frappe.io) ERP application for **By Rydéns** sourcing operations — purchase orders, quality inspection, transport logistics, product master data, and legacy XPIN data migration.

| | |
|---|---|
| **Framework** | Frappe **v16** (bench currently on **16.68.0**) |
| **App** | `hksoho` (tailor-made), branch **`v16`** |
| **Production site** | `sos.byrydens.com` |
| **Request domains** | `sos.byrydens.com`, `sos2.byrydens.com` |
| **Publisher** | [HKSoHo](mailto:paul@hksoho.net) |
| **License** | MIT |

Companion apps on this bench (not part of this repo): `print_designer`, `infintrix_theme`, `drive`, `offsite_backups`.

**Desk theme note:** v16 Desk theming is `infintrix_theme` plus site files under `/files/sos-theme/` (By Rydéns brand CSS/JS). `frappe_desk_theme` is **not** installed on v16; leftover copies of its CSS under site files are static leftovers, not a reason to install that app.

**Login / Desk customizations that live outside this repo:** animated unseen notification bell; navbar **ToDo** icon with open-count badge (`9+` when > 9); By Rydéns login dialog (frosted card, black/gold website bar, transparent logo). Those files are in the `infintrix_theme` checkout and site public files. This app still owns the OTP inline-QR patch and loads the brand assets onto Desk + login.

## Modules

| Module | Path | Purpose |
|--------|------|---------|
| **byrydens** | `hksoho/byrydens/` | Core business logic — POs, QC, shipping, products, partners |
| **xpin** | `hksoho/xpin/` | Legacy XPIN DocTypes and one-off migration/import scripts |
| **HKSoHo** | `hksoho/hksoho/` | App shell DocTypes / shared placeholders |

Declared in `hksoho/modules.txt`.

## Features

### Purchase Order Management

- Purchase Order header with buyer, supplier, ports, delivery terms, QC/booking status
- PO is **not** submittable (`is_submittable = 0`); lifecycle is driven by **PO-Workflow** on the live site (not exported as app fixtures)
- Line-level quantity tracking: requested → confirmed → booked → delivered → remaining
- PO types: Standard, Sample, New Item, Spareparts
- Automatic totals, ship-week calculation, and ship-date propagation to lines
- QC status tracking per line (`qc_accepted_qty`, `qc_rejected_qty`, `qc_update_status`)
- Hourly CSV import from legacy XPIN flat files on FTP (updates allowed only when workflow is `Draft` or `Submitted`)
- Manual single-PO reload from FTP (`reload_single_po_from_txt`)
- Reverse sync to **Pyramid ERP** — exports `.txt` files when `sync_back_pyramid` is enabled (skips `Draft`)
- Email notification **`PO notify`** — live site uses event **Value Change** (repo export still says `Submit`; do not rely on Submit)
- **Reports:** PO Detail, PO Normal List, Undelivered Items, Orders Due to Pay
- **Workspace:** Purchase Orders

**PO-Workflow states (live):** Draft → Submitted → Supplier Confirmed → Ready to QC → QC Checked → Ready to Ship → Booked QTY → Partial Shipout → Shipout → Rejected / Cancelled

### Quality Inspection

- Reusable **Inspection Templates** with checklist items in four categories: Carton, Construction, Product, Shade
- Per-line **Inspection** records with AQL qty, pass/fail, reinspection flag, and template results
- **Inspection Events** — schedule multi-PO inspections with calendar view and child line rows
- **Item Inspection Wizard** web form for guided field QC entry (supplier → PO → line → checklist) — **published on live**; repo JSON may show `published: 0`
- Live site also has **`item-inspection-wizard2`** (site-only; not in the app tree)
- Email invitations to inspectors with `.ics` calendar attachments
- Hourly timezone-aware reminder emails to inspectors
- Daily job auto-completes event lines when matching Inspection records exist
- API to increment accepted qty on PO lines after inspection (`update_qc_accepted_qty`)
- **Reports:** Inspection Report -A
- **Workspace:** Purchase Orders (inspection shortcuts)

### Transport & Logistics

- **Transport Order** header with forwarder, vessel, container, ETD/ETA, booking
- Lifecycle driven by **TO-Workflow** on the live site (not exported as app fixtures)
- **Transport Order Line** — shipped PO lines with qty, vendor invoice fields, and SEK exchange rates
- **Vessels** and **Vessels Time Table** — sailing schedules (CFS close, ETD, ETA, free days)
- **Load Dest Port** reference data
- APIs to pick ready-to-ship / partial-shipout PO lines, batch-update invoice fields, and sync vessel dates to PO ship dates
- Transport web forms exist in the app but are **unpublished on live**
- **Reports:** Shipment On Water Report with status (canonical). Legacy JS-only tree `hksoho/report/shipment_on_water_report` is incomplete — do not use
- **Workspace:** Transports

**TO-Workflow states (live):** Unconfirmed → Empty TO Head → Confirmed → Shipped → ETA Passed → Arrived → Undelivered → Delivered / Cancelled

### Products & Article Master

- **Product** catalog with dimensions, packaging, tariff codes, supplier, and primary image
- **Product Attachment** — multi-file attachments linkable to multiple products; Product form **Attachments** tab is filled by `get_product_attachments` (staff: all products; **Supplier Only**: Partner-scoped products only via `check_product_supplier_permission`; upload/link stays staff-only). **File Type** is one of: Assembly Instruction, BOM List, Certificate, DoC (CE / RoHS / REACH), DoC (PPWR), Artwork layout, Drawing, Label, Packing Detail, Product sheet, QC report, Technical document, Other. Retired types (Document, Image, Offer, Reference, …) were migrated to **Other** by patch `update_product_attachment_file_types`; the Excel importer `import_product_attachment.py` maps unknown types to **Other**. Report View stores linked **Article Name** values (comma-separated when several products share a file) so the list can show, filter, and sort by that column
- **Article Master** — detailed lighting specifications (lampholder, bulb, cable, shade, certifications); files live in child table `files` (`Product Attachment Item`). **Packing Info.** tab holds **Number of separate packing** (`1` / `2` / `3`, default `1`) and that many packing sets (inner / middle / outer box, Pcs/ctn, Qty/20', Packing method). Set 1 keeps the original fieldnames so quotations can still fetch `qty20`
- **Product Sheet** — supplier/product information sheet (general → LED → RoHS + additional information → comments → labels → packing → photos/support files → version control); named by **Rydéns Model No**; default print format **Product Information Sheet** (PDF-friendly tables)
- **Customer Quotation** and **Internal Evaluation** — cost build-up worksheets (freight, customs, royalty, selling price)
- **Quo-Report print attachments** — on Customer Quotation, **Print Attachments** tab (`print_files` / `Customer Quotation File`) lets users fetch Article Master files (PDF/image), tick **Print**, then append those pages after the **Quo-Report** PDF (Print Designer format)
- Sync product images, CBM, weight, and HS code from Product to PO lines
- Hourly product CSV import from FTP (uses `partner_import_*` site_config keys — naming is historical)
- Supplier-scoped product visibility APIs (`get_supplier_allowed_articles`, etc.)
- Embedded PO history on Product form (current system + legacy XPIN). Inspection, PO, and attachment HTML tables keep their column widths; when the form is narrower than the table, the table scrolls horizontally so the form sidebar stays clear
- **Reports:** Supplier Products
- **Workspace:** Products

### Product Sheet collaboration

- Desk URL: `/app/product-sheet/<Rydéns-Model-No>`
- **Assign To** creates a ToDo (Complete By / Priority optional); email/in-app notification to assignee
- On Product Sheet assignment, auto-**Share** with **Can Read** + **Can Write** (`hksoho.byrydens.assignment.share_on_todo_assign`)
- Manual **Share** still available; unticking Read/Write removes share access
- Roles with share on Product Sheet: System Manager, Co-operator, Purchase Manager, Accounts Manager
- **Supplier Only** has **read / write / print** on Product Sheet (no create, delete, share, export). Access is scoped to the supplier's own sheets by a **User Permission** (`allow = Partner`) on the sheet's `supplier` link; a sheet with an empty `supplier` is not covered by that scope
- **Confirmed lock:** once a sheet's **Status** is `Confirmed`, **Supplier Only** users can only view it (form is read-only, Save disabled; the server also rejects saves and write-like permission checks, even for shared sheets). Staff roles can still edit

### Product Sheet fields and print

- Header fields include **Supplier** (Partner), **Customer** (free-text name), **Version**, **Issue Date**, **Last Update**, and **Status** (`Draft` / `Waiting for supplier reply` / `Confirmed`)
- **Issue Date** is a Date that defaults to **Today**; existing records were backfilled from their creation date (patch `backfill_product_sheet_issue_date`). It is **not printed** on the Product Information Sheet
- **Category** (`description`) is a **Select** of product families: Floor lamp, Floorbase, Table lamp, Lampbase, Wall lamp, Wallbase, Hanging lamp, Plafond, Spot light, Window pendant, Clip lamp, Shade w/clip, Shade w/rack, Electrical fitting, Light-chain w/plug, Light-chain use battery, Component, Spare part, Bulb
- Six lighting fields are **Select** lists with the same options as **Article Master**: Visible Cable Length, Visible Suspension Length, Cable Color, Switch/Dimmer Color (AM cable colors), Cable Type, Switch Type
- **RoHS** is a child table of Article Master links (`Product Sheet RoHS`); duplicate codes are blocked on the form and on validate
- **Additional Information** sits next to RoHS on the form and prints immediately after the RoHS block
- **Comment for the Product** is a child table. The PDF prints **two stacked comments per page**, with text above the photo
- **Complaint Record** is a child table (No., complaint date, complaint, supplier reply + reply date, optional photo). It sits after Comments on the form and prints in the same two-cards-per-page layout
- **Version** tab holds **Version Control** rows (version, comment, date); the PDF prints that table at the end
- **Q'ty / 20'** is read-only. Formula: `round(28 × quantity / outer carton ÷ outer carton volume)` (existing sheets were recalculated by patch `recalculate_product_sheet_qty_20`). The same formula is shown as the field description. Recalculated when packing volume or outer-carton qty changes, and again on save
- **Packing Information** is three fields: **Packing Method**, **Hangtag**, and **Droptest**
  - Packing Method: Light Box, Standard Box, Grand Box, Color Box, Mailbox, Shrink pack, OPP, Others
  - Hangtag: N/A, COTTEX hangtag, RYDENS hangtag, RYDENS handmade hangtag, Designer hangtag, Others
  - Droptest: N/A, ISTA 1, Others
  - **Others** opens a required custom text box for Packing Method and Hangtag; the PDF prints that text. Droptest has no custom text field yet, so an `Others` droptest prints literally as `Others`
- **Shipping Mark Information** is a **Select**: N/A, COTTEX format, ELLOS format, JOTEX format, RYDENS format, Others. It prints in the Packing information table, next to **Q'ty / 20'**
- **Label Information** covers Product, Wattage, Designer, and Energy labels. Each has a file, position, size, color, and preview. Product and Wattage **Position / Size / Color** are **Select** lists (including `Others`); Designer and Energy still use free text
  - Product position: N/A, base (under), canopy (inside), lampholder (near), plug (near), wall box (inside), Others
  - Product size: N/A, 55mm x 30mm, 75mm x 50mm, Others
  - Wattage position: N/A, lampholder (on), lampholder cup (on), swivel (on), Others
  - Wattage size: N/A, 25mm x 10mm, 40mm x 15mm, Others
  - Color (Product / Wattage): N/A, clear label in black text, clear label in white text, silver label in black text, Others
- The **Product Information Sheet** PDF:
  - Draws its own **repeating page header** on every page — **By Rydéns** logo on the left, the AB Rydéns address block in the middle, and the **Cottex** logo on the right. The old default Letterhead logo lookup was removed
  - Implements that header with `#header-html`, which Frappe hands to wkhtmltopdf as `--header-html`. The header document is rendered with a different px→mm ratio and is bottom-anchored in the top margin, so every header size is in `mm` and `.print-format` reserves the slot with `margin-top: 27mm` and **no bottom padding**
  - Left logo is scaled proportionally (`width: auto`) to `14.6mm`, matching the 14.5mm ink height of the address block, and the two bottoms are aligned to within ~0.15mm
  - Header and body share the same 8mm horizontal padding, so the logos line up with the tables at 22.99mm from the paper edge
  - Prints **Version** and **Last update** once, above General information (not repeated as the first GI row). **Issue Date is not printed**
  - Places the product photo to the right of Supplier through Sewed label (~24% column); Shade Pantone onward is full width under the photo. Nested 100% tables keep the photo’s right edge lined up with the General information header
  - Names label rows by group (for example Product position, Designer size, Wattage color, Energy color). It does not print the removed Other information block
  - Packing information ends with **Shipping mark information** and **Q'ty / 20'**

### Note sharing & login popups

Core Frappe `Note` ignores the Share dialog: it only ever allows `owner = me` or `public = 1`. On this site the Share dialog is the single source of truth instead.

- **Share dialog drives access** — Read / Write / Share are the rights ticked per user (`DocShare`); no tick, no access. Note role permissions stay as core (`Desk User`, `System Manager`); **delete is never granted by sharing** (owner/roles only)
- **Owner** keeps full access; **legacy `public = 1`** is still honoured so restored backups never lock anybody out
- **Public checkbox is hidden** on the form (Property Setter); the Share dialog is used instead. **Notify users with a popup when they log in** is kept and no longer cleared on save
- **Status pill** in list and form views comes from the hidden `Note.share_status` field, kept in sync on every share change and by a daily reconcile job:
  - **Private** (gray) — no shares at all
  - **Shared** (blue) — shared with at least one specific user
  - **Public** (green) — shared with **Everyone** (or legacy `public = 1`)
- **Login popups are permission-scoped** — a note with *Notify users with a popup when they log in* pops up **only** for the owner and the users it is shared with (or everyone, when shared with Everyone). The core implementation showed it to every user on the site
- Filtering uses one extra query per boot, so **share changes (grant or revoke) apply on the next page load**; closing a popup marks it seen per user (`Note Seen By`)
- Existing `public = 1` notes were converted to an **Everyone** share and set back to `public = 0`; `share_status` was backfilled for all notes
- Implementation: `hksoho/byrydens/note_permissions.py`, `hksoho/public/js/note_override.js`, `hksoho/public/js/note_list_override.js`, patches `add_note_share_status_field` / `migrate_note_public_to_share` / `hide_note_public_field`

### Login page

`/login` is served on both request domains. The themed page is a By Rydéns lighting-brand dialog over the interior wallpaper:

- Frosted warm-paper card (not a solid white box), black/gold split bar matching the public website header, transparent By Rydéns mark
- Wrong-password and other login errors stay **inside** the dialog. The gold **Login** / **Verify** button keeps its short label; long messages are not written onto the button
- Self-service forgot-password is disabled; users are asked to contact the website administrator
- Brand CSS/JS live in site files (`/files/sos-theme/css/byrydens-brand.css`, `/files/sos-theme/js/byrydens-brand.js`). Bump the `?v=byrydensN` query when those files change — `/files` is cached hard
- `two_factor_setup.py` injects those brand assets onto Desk and website/login, last in the stack
- After a successful login, Desk users open the **SOS** app on the same host they used to sign in (`sos.byrydens.com` or `sos2.byrydens.com`). Staff land on `/desk/partners`. **Supplier Only** users (no internal staff role) land on `/desk/supplier-workspaces/supplier`
- Supplier Workspaces sidebar header uses the compact black By Rydéns mark (`/files/rydens-200x94.jpg`) in place of the default hammer icon
- Desk **Search** is hidden in the sidebar, dock, and mobile nav for every user except **System Manager**

### Login & two-factor (OTP App)

Frappe's first-time "OTP App" login only emails a `/qrcode?k=…` link. That link lives in redis for a short time and its `=` is often mangled to `3D` by quoted-printable mail transport, so `?k=3D<key>` reaches the browser and the page falsely reports *Page has expired!*. Users then cannot finish setup.

This app makes setup independent of email delivery:

- **Inline provisioning QR** — `hksoho/byrydens/two_factor_setup.py` patches `frappe.twofactor.get_verification_obj` at runtime and returns the provisioning QR (`qrcode` + `setup: True` + `inline_qr`) in the login response. Email stays a fallback but is no longer required. Applied from `before_request` and `before_job`; idempotent, never raises, logs failures
- **Inline renderer** — `hksoho/public/js/login_otp_qr_v1.js` (registered via `web_include_js`) wraps the theme's `continue_otp_app(setup, qrcode)` and shows the QR above the verification input. The filename is versioned because `web_include_js` adds no cache-busting query
- **Tolerant `/qrcode` page** — `hksoho/www/qrcode.py` + `qrcode.html` accept the quoted-printable-damaged forms of the key (`?k=3D<key>`, `?k==<key>`) before giving up, and show an actionable "link has expired" page instead of a bare error
- **OTP / login errors** stay in `#login-status-message` inside the card, including the long “contact Administrator” setup text

No core file is modified; everything is a runtime patch or an app-level override.

### Partners & Master Data

- Unified **Partner** DocType: Supplier, Buyer, Customer, Agent/Buyer, Transporter
- FSC/BSCI compliance tracking
- **Payment Term**, **Delivery Term**, and **Currency Rate** reference tables
- Hourly partner and currency CSV imports from FTP
- **Workspace:** Partners

### Legacy XPIN Data

- Separate DocTypes preserving historical POs, order items, inspection records, and file attachments
- Excel and batch import tooling for one-time migration
- Cross-reference APIs on Product form for legacy PO line history
- **xpin_po** Viewer tab renders a fixed-width HTML layout. When the window shrinks, the Viewer scrolls horizontally; vertical movement stays on the page scroll
- **Workspace:** XPIN

## Workspaces

| Workspace | Key shortcuts |
|-----------|---------------|
| Partners | Partner, roles, permissions |
| Products | Product, Product Attachment, Article Master, Product Sheet, Customer Quotation, Internal Evaluation |
| Purchase Orders | PO list, Inspection wizard, Inspection list, Inspection Event calendar, Undelivered Items |
| Transports | Transport Order, Vessels, Vessels Time Table, TO Details |
| Reports | Orders Due To Pay, Shipment On Water, Undelivered Items |
| Utilities | ToDo, Drive, Note |
| XPIN | XPIN PO, XPIN Files, XPIN Inspection Items |

## Integrations

### Microsoft 365 Email

Outbound email is routed through Microsoft Graph API using OAuth credentials in `site_config.json` (key names only — never commit secrets):

- `ms365_client_id`
- `ms365_client_secret`
- `ms365_tenant_id`
- `ms365_user_email`

Implementation: `hksoho/utils/ms365_smtp_wrapper.py`, `hksoho/utils/email_utils.py`

### Pyramid ERP (export)

When a Purchase Order is saved with `sync_back_pyramid` enabled (and not `Draft`), the app generates `B{sequence}.txt` flat files.

Hardcoded output dirs in `purchase_order.py` (not site-config driven):

- `/home/ftpuser/topyramid`
- `/home/frappe/topyramid`

### XPIN FTP Import (hourly)

Flat-file imports from directories configured in `site_config.json` (defaults shown):

| Config keys | Default | Used by |
|-------------|---------|---------|
| `partner_import_input_dir` / `partner_import_proceed_dir` / `partner_import_image_dir` | `/home/ftpuser/ftp`, `/home/ftpuser/done`, `/home/ftpuser/ftp/img` | Product, partner, product-group, primary photo |
| `po_import_input_dir` / `po_import_proceed_dir` | `/home/ftpuser/ftp`, `/home/ftpuser/done` | PO import |
| `currency_import_input_dir` / `currency_import_proceed_dir` | `/home/ftpuser/ftp`, `/home/ftpuser/done` | Currency rates |

| Source file | Target |
|-------------|--------|
| `xpin_products.txt` | Product, Product Group |
| `xpin_supplier.txt`, `xpin_customer.txt`, `xpin_forwarder.txt` | Partner |
| `xpin_currency.txt` | Currency Rate |
| `po*.txt` | Purchase Order + Items |

Import scripts: `hksoho/byrydens/importing/`. Product-group helper: `import_csv2pgroup.py` (manual / supporting; not on the hourly scheduler).

### Object storage (XPIN PO files)

Production stores large XPIN PO file trees under site private files, commonly backed by S3-compatible storage (e.g. Lightsail/S3 bucket linked under `private/files/xpin/po`). Configure outside the app; **never store credentials in the repo or bench markdown files**.

## Scheduled Jobs

Configured in `hksoho/hooks.py`:

| Schedule | Job |
|----------|-----|
| Hourly | `import_csv2product.execute` |
| Hourly | `import_csv2partner.execute` |
| Hourly | `import_csv2currency.execute` |
| Hourly | `import_csv2po.execute` |
| Hourly | `utils.send_daily_inspection_reminders` |
| Daily | `inspection_check.execute` (Inspection Event line completion sync) |
| Daily | `note_permissions.reconcile_share_status` (repair drifted Note status pills) |

## Custom APIs

Whitelisted server methods used by web forms and desk UI:

| Module | Key methods |
|--------|-------------|
| `inspection_api.py` | `get_suppliers`, `get_po_items`, `get_po_items_qcstatus`, `add_po_items_to_inspection_event`, `send_inspection_invitation`, `update_qc_accepted_qty` |
| `transport_order_api.py` | `get_po_items`, `update_to_line_invoice`, `update_vessel_dates`, maintenance helpers `fix_po_item_order_status_*` (treat as destructive; prefer dry-run) |
| `product_files_api.py` | `get_product_attachments` (staff or Partner-scoped supplier), `link_attachments_to_products` (staff-only), `get_po_items_for_product`, `get_xpin_po_items_for_product`, supplier visibility helpers |
| `customer_quotation.py` | `get_article_master_files` — load Article Master `files` + `product_image` into CQ Print Attachments |
| `customer_quotation_pdf.py` | Overrides `frappe.utils.print_format.download_pdf` — appends selected CQ print files after **Quo-Report** |
| `utils.py` | `load_product_images_to_po_items`, `make_product_images_public`, `get_due_po_details`, `get_image_datauri` (Jinja) |
| `import_csv2po.py` | `reload_single_po_from_txt` |
| `xpin/import_xpin_po.py` | `import_xpin_po_from_xlsx` |

## Web Forms

| Web Form | DocType | Route | Live publish |
|----------|---------|-------|--------------|
| Item Inspection Wizard | Inspection | `item-inspection-wizard` | **Published** on live (repo export may say 0) |
| item-inspection-wizard2 | Inspection | `item-inspection-wizard2` | **Published** on live; **site-only** (not in app) |
| Transport Order Detail | Transport Order | `transport-order-detail` | Unpublished on live |
| Transport Order 2 Detail | Transport Order | `transport-order2-detail` | Unpublished on live |

Folder name `transport-order-detial` is a historical typo.

## Desk UI assets

- CSS: `/assets/hksoho/css/custom2.css` and `/assets/hksoho/css/v16-mobile-fix.css` (included via `app_include_css` in `hooks.py`; bump the query when editing). `custom2.css` (`?v=1.8`) keeps the **xpin_po** Viewer and Product HTML tables at their layout width and adds a horizontal scrollbar when the form column is too narrow, so the right form sidebar does not cover the content
- JS: `hksoho/public/js/hksoho.js`
- Login OTP QR: `hksoho/public/js/login_otp_qr_v1.js` (included on website pages via `web_include_js`; bump the `_vN` suffix when editing, since these includes carry no cache-busting query)
- Brand overlay (site files, not this repo): `/files/sos-theme/css/byrydens-brand.css` and `/files/sos-theme/js/byrydens-brand.js`
- Print format assets: `hksoho/public/images/pis/by_rydens_logo.jpg` and `cottex_logo.png` (Product Information Sheet header)
- Note form / list overrides: `hksoho/public/js/note_override.js` (form status pill, public share awareness, refresh hooks) and `hksoho/public/js/note_list_override.js` (`Private` / `Shared` / `Public` indicator with a `share_status` filter route), registered via `doctype_js` / `doctype_list_js`

## Installation

Requires a Frappe **v16** bench:

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app $URL_OF_THIS_REPO --branch v16
bench --site your-site install-app hksoho
bench build --app hksoho
bench restart
```

**Note:** Active Workflows (`PO-Workflow`, `TO-Workflow`), live Notification event, and published web forms live primarily in the **site DB**. There are no fixtures in `hooks.py` — a fresh install will not recreate production workflow/notification/publish state automatically.

## Configuration

Add the following to your site or common `site_config.json` as needed (values are secrets — keep out of git):

```json
{
  "ms365_client_id": "...",
  "ms365_client_secret": "...",
  "ms365_tenant_id": "...",
  "ms365_user_email": "...",
  "partner_import_input_dir": "/home/ftpuser/ftp",
  "partner_import_proceed_dir": "/home/ftpuser/done",
  "partner_import_image_dir": "/home/ftpuser/ftp/img",
  "po_import_input_dir": "/home/ftpuser/ftp",
  "po_import_proceed_dir": "/home/ftpuser/done",
  "currency_import_input_dir": "/home/ftpuser/ftp",
  "currency_import_proceed_dir": "/home/ftpuser/done"
}
```

## Production safety

This app runs on a live production site. Prefer minimal, reversible changes. **Take a site backup before any database-related work** (DocType/schema, patches, fixtures, SQL, migrations):

```bash
bench --site sos.byrydens.com backup
# or with files:
bench --site sos.byrydens.com backup --with-files
```

See also [SPEC.md](SPEC.md) for the full technical inventory.

## Known issues

High / ops (needs explicit approval to change production):

- Plaintext cloud credentials must not live in bench markdown (e.g. avoid committing key material under the bench root)
- Production `developer_mode` is **0** on `sos.byrydens.com` (set 2026-11-17); keep it off unless actively customizing
- `fix_po_item_order_status_for_shipped_to(dry_run=False)` mutates by default — safer default is `True`
- Prefer **DB-only** on-disk backups; store `--with-files` archives off-box (private files alone are ~14G). Keep Node **20** for `bench build` / socketio (nvm path in `config/supervisor.conf`)

Medium (documented; code fix only if approved):

- Orphan incomplete report client under `hksoho/report/shipment_on_water_report/`
- Duplicate `'Undelivered'` in Transport Order `read_only_depends_on`
- PO FTP import skips states beyond `Draft`/`Submitted`
- Pyramid export paths hardcoded; product import reuses `partner_import_*` key names
- Workflows / notification publish state not fixture-exported; app git may be dirty vs `upstream/main`
- Product Sheet **Droptest** gained an `Others` option but has no custom text field, so it prints literally as `Others` (Packing Method and Hangtag do have one)
- Some Product Sheet **Shipping Mark Information** rows hold pre-Select values (`NO`, `No, with COTTEX Shipping Mark`) that are outside the current option list; they print verbatim until re-saved
- The **Product Information Sheet** repeating header depends on wkhtmltopdf's `--header-html`. A browser `Ctrl+P` of the Desk print view cannot repeat headers, so it shows the header on page 1 only. Generated/downloaded PDFs repeat it on every page
- Note permissions depend on the `before_request` / `before_job` runtime patch in `hksoho/byrydens/note_permissions.py`. If those hooks are removed, Frappe core's owner-or-public rule applies again (Share dialog silently stops working). The OTP inline-QR patch in `two_factor_setup.py` is wired to the same two hooks
- `sos.byrydens.com` and `sos2.byrydens.com` are request domains. Do not rename, drop, or retarget either hostname in DNS, nginx, certificates, or site `domains`
- Login brand CSS/JS are site files. Editing them without bumping `?v=byrydensN` in `two_factor_setup.py` leaves browsers on the previous copy

## Contributing

```bash
cd apps/hksoho
pre-commit install
```

Tools: ruff, eslint, prettier, pyupgrade

## License

MIT
