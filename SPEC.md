# HKSoHo — Technical Specification

**App:** `hksoho`  
**Framework:** Frappe v16  
**Production site:** `sos.byrydens.com`  
**Request domains:** `sos.byrydens.com`, `sos2.byrydens.com`  
**Scanned from:** `apps/hksoho` on the production bench + live MariaDB  
**Audience:** developers and operators maintaining By Rydéns SOS

This document is the inventory-level spec. For a product overview, see [README.md](README.md).

---

## 1. Purpose

HKSoHo is a tailor-made Frappe app that replaces / complements legacy XPIN sourcing workflows for By Rydéns:

1. Ingest and manage **Purchase Orders** and line quantities
2. Plan and record **quality inspections**
3. Book **transport / shipment** (vessels, containers, ETAs)
4. Maintain **product / article / partner** master data and **Product Sheet** information records
5. Preserve **legacy XPIN** history for lookup and migration
6. Sync selected data back to **Pyramid ERP** and send **M365** email

---

## 2. Runtime environment

| Item | Value |
|------|--------|
| Bench path | `/home/frappe/frappe-bench` |
| Site | `sos.byrydens.com` (folder name; request domains `sos.byrydens.com` and `sos2.byrydens.com`) |
| DB | MariaDB (site `db_type`) |
| Frappe | v16.x (observed **16.68.0**, branch `version-16`, 2026-12-26) |
| Python | site uses **3.14.11** |
| App branch | `hksoho` **`v16`** |
| Installed apps | `frappe`, `hksoho`, `print_designer`, `infintrix_theme`, `drive`, `offsite_backups` |
| Not installed | `frappe_desk_theme` (not needed on v16; leftover CSS under `/files/sos-theme/` is static only) |

**Production rule:** backup before any DB-affecting change (`bench --site sos.byrydens.com backup`).

---

## 3. Architecture

```mermaid
flowchart LR
  subgraph ingest [Ingest]
    FTP[XPIN FTP flat files]
    XLSX[XPIN Excel / scripts]
  end
  subgraph app [hksoho]
    BY[byrydens module]
    XP[xpin module]
  end
  subgraph out [Outbound]
    Pyr[Pyramid ERP txt]
    Mail[MS365 Graph email]
  end
  FTP --> BY
  XLSX --> XP
  BY --> Pyr
  BY --> Mail
  XP --> BY
```

### Modules (`hksoho/modules.txt`)

| Module | Role |
|--------|------|
| `HKSoHo` | App shell (e.g. `test_html`) |
| `byrydens` | Live operational DocTypes, APIs, reports, workspaces, web forms, imports |
| `xpin` | Legacy DocTypes + migration scripts |

### Key packages

| Path | Contents |
|------|----------|
| `hksoho/byrydens/doctype/` | Operational DocTypes |
| `hksoho/byrydens/importing/` | Hourly CSV/TXT importers |
| `hksoho/byrydens/*_api.py` | Whitelisted desk/web APIs |
| `hksoho/byrydens/permissions.py` | Shared auth helpers (`is_internal_user`, `require_internal`, `require_partner_scope`, …) |
| `hksoho/byrydens/customer_quotation_pdf.py` | PDF download override (Quo-Report attachment merge + Product Sheet margins); **login required** (`@frappe.whitelist()`, no `allow_guest`) |
| `hksoho/byrydens/assignment.py` | Auto-share on ToDo assign (Product Sheet → Read+Write) |
| `hksoho/byrydens/note_permissions.py` | Runtime replacement of core `Note` permission functions (Share dialog becomes authoritative) |
| `hksoho/byrydens/two_factor_setup.py` | Runtime patch returning the OTP provisioning QR in the login response; also injects v16 Desk/login theme CSS/JS, SOS apps-screen title, and the v15 desktop sidebar alias |
| `hksoho/www/` | Website pages (`qrcode.py` / `qrcode.html` — tolerant `/qrcode` handler) |
| `hksoho/patches/v1_0/` | Post-model-sync data migrations |
| `hksoho/byrydens/report/` | Script/query reports |
| `hksoho/byrydens/workspace/` | Desk workspaces |
| `hksoho/byrydens/web_form/` | Web forms |
| `hksoho/byrydens/notification/` | PO notify notification (export may drift from live) |
| `hksoho/xpin/` | Legacy DocTypes + import/fix scripts |
| `hksoho/utils/` | MS365 SMTP / email helpers |
| `hksoho/public/` | Desk CSS/JS |
| `hksoho/hooks.py` | Scheduler, doc events, assets, Jinja |

### Site-only vs app export

| Artifact | In app repo | Live site |
|----------|-------------|-----------|
| `PO-Workflow` / `TO-Workflow` | Not exported / no fixtures | Active in DB |
| Notification `PO notify` | JSON export `event: Submit` | Live `event: Value Change` |
| `item-inspection-wizard` published | Often `0` in export | Published `1` |
| `item-inspection-wizard2` | **Missing from app** | Published on live |
| Transport web forms | Present | Unpublished |

---

## 4. Core business flows

```mermaid
flowchart TD
  Master[Partners Products Article Master] --> PO[Purchase Order]
  PO --> QC[Inspection Event / Inspection]
  QC -->|update_qc_accepted_qty| PO
  PO -->|Ready to Ship lines| TO[Transport Order]
  TO --> Vessel[Vessels / Timetable]
  Vessel -->|dates| PO
  PO -->|sync_back_pyramid| Pyramid[Pyramid txt export]
```

1. **Master data** — Partner / Product / Product Group / terms / currency rates (FTP + desk)
2. **PO lifecycle** — import or create PO → workflow transitions → line qty progression (PO is **not** submittable)
3. **Inspection** — Inspection Event schedules lines → Inspection records results → accepted qty written back to PO lines
4. **Transport** — pick Ready-to-Ship / Partial Shipout PO lines onto Transport Order → vessel ETD/ETA → shipment reports
5. **Product Sheet** — create/update information sheet (status, packing, RoHS child, comments, version control) → Assign To for verify → auto Share Read+Write → print **Product Information Sheet** PDF
6. **Legacy** — XPIN DocTypes remain queryable for product PO history

---

## 5. DocType inventory

### 5.1 byrydens (operational)

| DocType | Kind | Role |
|---------|------|------|
| Purchase Order | Doc | PO header (buyer/supplier, ports, QC/booking, Pyramid sync flag); `is_submittable = 0` |
| Purchase Order Item | Child | Line qty, QC qty, product refs, ship dates |
| Temporary PO Item | Child | Temporary line staging |
| Inspection | Doc | QC result for a PO line / template |
| Inspection Result | Child | Checklist outcomes |
| Inspection Template | Doc | Reusable checklist definition |
| Inspection Template Item | Child | Checklist rows (Carton/Construction/Product/Shade) |
| Inspection Event | Doc | Multi-PO inspection schedule |
| Inspection Line | Child | Event lines |
| Reminder Log | Doc | Inspection reminder audit |
| Transport Order | Doc | Shipment / booking header |
| Transport Order Line | Child | Shipped PO lines + invoice fields |
| Vessels | Doc | Vessel master |
| Vessels Time Table | Doc | Sailing schedule (CFS/ETD/ETA/free days) |
| Load-Dest Port | Doc | Port reference |
| Product | Doc | Product catalog |
| Product Group | Doc | Product grouping |
| Product Attachment | Doc | Multi-file attachment set; **File Type** (required Select): Assembly Instruction, BOM List, Certificate, DoC (CE / RoHS / REACH), DoC (PPWR), Artwork layout, Drawing, Label, Packing Detail, Product sheet, QC report, Technical document, Other (legacy types were migrated by `update_product_attachment_file_types`); read-only **Article Name** is filled from linked products and shown on Report View so the list can filter and sort by it |
| Product Attachment Item | Child | Files in a set |
| Product Attachment Link | Child | Link set ↔ products |
| Article Master | Doc | Lighting / article technical specs; **Packing Info.** tab with **Number of separate packing** (`1`–`3`, default `1`) and 1–3 packing sets; Attachments tab includes `product_image` and `files` (`Product Attachment Item`); **Remarks** is Text |
| Product Sheet | Doc | Supplier product information sheet; autoname = `rydens_model_no`; header includes supplier, customer (Data name), version, **issue_date** (Date, default `Today`, not printed), last_update, status; **Category** (`description`) is a Select of product families; sections: general, LED, RoHS child + additional_information, comments child, **complaint_record** child, packing (Packing Method / Hangtag / Droptest — all with `Others`; custom text for Packing Method and Hangtag only), **Shipping Mark Information** (Select), labels (Product, Wattage, Designer, Energy — each with file, position, size, color, preview; Product and Wattage position/size/color are Selects), photos, support files, Version tab (`version_control`) |
| Product Sheet Comment | Child | Comment rows on Product Sheet (text, dates, optional photo) |
| Product Sheet Complaint Record | Child | Complaint rows on Product Sheet: No., complaint date, complaint text, supplier reply + reply date, optional photo (`Attach Image`) |
| Product Sheet RoHS | Child | RoHS Document Relevant Code (Link → Article Master); unique per parent |
| Product Sheet Version Control | Child | Version / comment / date history rows |
| Customer Quotation | Doc | Customer-facing cost / price worksheet; links Article Master via `articale_master`; **Print Attachments** tab (`print_files`) |
| Customer Quotation File | Child | Selectable print rows: `print`, `description`, `attach_file`, `file_type` |
| Internal Evaluation | Doc | Internal cost build-up |
| Partner | Doc | Supplier / Buyer / Customer / Agent / Transporter |
| Payment Term | Doc | Payment terms |
| Delivery Term | Doc | Incoterms-style delivery terms |
| Currency Rate | Doc | FX rates (FTP import) |
| User Item | Child | User-linked helper rows |

### 5.2 xpin (legacy)

| DocType | Kind | Role |
|---------|------|------|
| xpin_po | Doc | Legacy PO header |
| xpin_po_items | Child | Legacy PO lines |
| xpin_po_doc | Child | Legacy PO documents |
| xpin_po_files | Doc | Legacy file attachments index |
| xpin_orders | Doc | Legacy orders |
| xpin_order_items | Doc | Legacy order lines |
| xpin_order_item_inspections | Doc | Legacy line inspections |
| xpin_inspection_data | Doc | Legacy inspection header data |
| xpin_inspection_items | Doc | Legacy inspection items |
| xpin_inspection_results | Doc | Legacy inspection results |
| xpin_inspection_actions | Doc | Legacy inspection actions |
| xpin_inspection_errors | Doc | Legacy inspection errors |

### 5.3 HKSoHo shell

| DocType | Role |
|---------|------|
| test_html | Shell / leftover test DocType |

### 5.4 Core DocType customizations

| DocType | Artifact | Purpose |
|---------|----------|---------|
| Note | Custom Field `share_status` (Select: Private / Shared / Public) | List/form status pill, filterable; written by `note_permissions`, never by the user |
| Note | Property Setter `public.hidden = 1` | Hides the Public checkbox; the Share dialog replaces it |
| Note | Property Setter `notify_on_login.depends_on = eval:1`, `expire_notification_on.depends_on = eval:doc.notify_on_login` | Keeps the popup option visible and the expiry field tied to it |
| Note | Client scripts `note_override.js`, `note_list_override.js` | Form status pill / share refresh and the Private / Shared / Public list indicator |

---

## 6. Reports

| Report | Type | Ref DocType | Location | Notes |
|--------|------|------------|----------|-------|
| PO detail | Query | Purchase Order | `byrydens/report/po_detail` | Canonical |
| PO-Normal-List | Query | Purchase Order | `byrydens/report/po_normal_list` | Canonical |
| Undelivered Items | Query | Purchase Order | `byrydens/report/undelivered_items` | Canonical |
| Orders Due to Pay | Script | Purchase Order | `byrydens/report/orders_due_to_pay` | Canonical |
| Supplier Products | Script | Product | `byrydens/report/supplier_products` | Canonical |
| Inspection Report -A | Report Builder | Inspection | `byrydens/report/inspection_report__a` | Canonical |
| Shipment On Water Report with status | Query | Transport Order | `byrydens/report/shipment_on_water_report_with_status` | Canonical |
| Shipment On Water Report | — | — | `hksoho/report/shipment_on_water_report` | **Orphan / incomplete** (JS filters only; no Report JSON/Python) |

---

## 7. Workspaces

| Workspace | Notable shortcuts |
|-----------|-------------------|
| Partners | Partner, Role / Permission Manager |
| Products | Product, Article Master, Product Attachment, Product Sheet, Customer Quotation, Internal Evaluation |
| Purchase Orders | PO list, PO Detail, Inspection (Create inspection report, Inspection report, Inspection report (list)), Inspection Event (Supplier inspection application, Inspection arrange schedule list / calendar), Undelivered Items (shortcut labels renamed 2026-12-06) |
| Transports | Transport Order, Vessels, Vessels Time Table |
| Reports | Orders Due To Pay, Shipment On Water, Undelivered Items |
| Utilities | ToDo, Drive, Note |
| XPIN | XPIN PO, XPIN Files, XPIN Inspection Items |

---

## 8. Web forms

| Name | DocType | Route | Live published | In app tree |
|------|---------|-------|----------------|-------------|
| item-inspection-wizard | Inspection | `item-inspection-wizard` | Yes | Yes (export may show `published: 0`) |
| item-inspection-wizard2 | Inspection | `item-inspection-wizard2` | Yes | **No** (site-only) |
| transport-order-detial | Transport Order | `transport-order-detail` | No | Yes (folder typo historical) |
| transport-order2-detail | Transport Order | `transport-order2-detail` | No | Yes |

### Website pages (`hksoho/www/`)

| Route | File | Purpose |
|-------|------|---------|
| `/qrcode?k=<key>` | `www/qrcode.py` + `www/qrcode.html` | Tolerant replacement for Frappe's 2FA setup QR page: accepts the literal key, then quoted-printable repairs (`?k=3D<key>`, `?k==<key>`); renders an actionable "link has expired" page (HTTP 403) when the redis key is really gone. The login screen also renders the QR inline, so this page is a fallback only |

---

## 9. Hooks & automation

From `hksoho/hooks.py`:

### Scheduler

| When | Callable |
|------|----------|
| Hourly | `hksoho.byrydens.importing.import_csv2product.execute` |
| Hourly | `hksoho.byrydens.importing.import_csv2partner.execute` |
| Hourly | `hksoho.byrydens.importing.import_csv2currency.execute` |
| Hourly | `hksoho.byrydens.importing.import_csv2po.execute` |
| Hourly | `hksoho.byrydens.utils.send_daily_inspection_reminders` |
| Daily | `hksoho.byrydens.inspection_check.execute` |
| Daily | `hksoho.byrydens.note_permissions.reconcile_share_status` |

### Document events

| DocType | Event | Handler |
|---------|-------|---------|
| Purchase Order | `after_save` | `hksoho.byrydens.doctype.purchase_order.purchase_order.after_save` |
| ToDo | `after_insert` | `hksoho.byrydens.assignment.share_on_todo_assign` |
| DocShare | `after_insert`, `on_update`, `on_trash`, `after_delete` | `hksoho.byrydens.note_permissions.sync_note_share_status` |
| Note | `after_insert` | `hksoho.byrydens.note_permissions.set_status_on_note_insert` |
| Note | `on_update` | `hksoho.byrydens.note_permissions.on_note_update` |

**Assign → Share (Product Sheet):** when a ToDo is created with `reference_type = Product Sheet`, the assignee is automatically DocShared with **read=1, write=1** (`notify=0` so assignment notification is not duplicated). Controlled by `SHARE_ON_ASSIGN_DOCTYPES` in `assignment.py`. Frappe core still shares Read-only only when the user has no permission; this hook always ensures Read+Write for Product Sheet.

### Note permissions (runtime patch)

Core `Note` is hardcoded to `owner = me or public = 1` in `frappe/desk/doctype/note/note.py` and never consults `DocShare`, so the Share dialog has no effect. `hksoho/byrydens/note_permissions.py` **replaces the core functions at runtime** instead of editing core or adding a second `permission_query_conditions` hook (two dict hooks are combined with `AND`, which would collapse back to the core rule):

| Core target | Replacement | Behaviour |
|-------------|-------------|-----------|
| `note.get_permission_query_conditions` | `note_permissions.get_permission_query_conditions` | `owner = me` OR `public = 1` OR `exists(DocShare read=1 for me / everyone)` (Guest never matches `everyone`) |
| `note.has_permission` | `note_permissions.has_permission` | Owner → allow; read-like → public or shared read; `write`/`share`/`submit` → the exact ticked right; other ptypes defer to roles (`None`) |
| `Note.validate` | `patched_note_validate` | Keeps `notify_on_login` when `public = 0` (core wipes it) |
| `note._get_unseen_notes` (on_login cache) | `patched_get_unseen_notes` | Filters cached popups through the permission condition |
| `frappe.boot.get_unseen_notes` (actual `bootinfo.notes`) | `patched_boot_get_unseen_notes` | Filters the per-boot query; this is the function `sessions.get()` and `desk.js` render |

`apply()` is wired to `before_request` and `before_job`, is idempotent, and never raises (failures are logged, not propagated). Both popup paths matter: `frappe.sessions.get()` calls `frappe.boot.get_unseen_notes()` (a fresh query), while `on_login` fills only the `unseen_notes::<user>` cache — filtering one alone leaves the other leaking. `_readable_note_names()` resolves the whole batch in a single SQL statement and **fails closed** (empty set) on error.

**Status field:** hidden Custom Field `Note.share_status` (`Private` / `Shared` / `Public`) maintained by `compute_share_status` → `set_share_status` (written with `update_modified=False`), the `DocShare` events above, and the daily `reconcile_share_status` job. `Public` = an `everyone = 1` share or legacy `public = 1`; `Shared` = at least one named user; `Private` = no shares. `public` is hidden by Property Setter but still honoured by the permission code so old backups stay readable.

**Popup invalidation:** `sync_note_share_status` also calls `clear_unseen_notes_cache` (per user, or globally for an `everyone` share); `on_note_update` clears the current user's cache when `notify_on_login` / `notify_on_every_login` / `content` / `title` changes. `bootinfo.notes` is queried at boot, so grants and revocations apply on the next page load.

### Login page

Themed `/login` is served for both request domains. Visual layout lives in `infintrix_theme` (`www/login.html`, `templates/includes/login/login.js`) plus site files:

| Item | Location | Behaviour |
|------|----------|-----------|
| Dialog | `infintrix_theme/www/login.html` | Frosted warm-paper card, black/gold website bar, transparent `/files/byrydens-login-logo.png`, `novalidate` so empty fields use the in-card status line |
| Errors | `login.js` `login.set_status` | Long errors stay in `#login-status-message`. The gold button keeps `Login` / `Verify`; it is not overwritten with the error sentence (that overflowed the card) |
| Brand CSS/JS | `/files/sos-theme/css/byrydens-brand.css`, `/files/sos-theme/js/byrydens-brand.js` | Loaded last. Cache-bust query is currently `?v=byrydens30` |
| Loader | `two_factor_setup._ensure_v15_theme_assets` | Injects leftover v15 theme CSS from site files plus the brand overlay onto Desk and website/login |

Do not change `sos.byrydens.com` or `sos2.byrydens.com`.

After a successful login, system users enter the SOS app:

| User | Home |
|------|------|
| Staff / Administrator | `/desk/partners` |
| **Supplier Only** with no internal staff role | `/desk/supplier-workspaces/supplier` on the login host |

`two_factor_setup._ensure_login_home` rewrites the login response `home_page` after the session user is known. Theme `login.js` uses that home instead of generic `redirect-to` values such as `/desk` or `/app`, and keeps the hop on the request host (`sos.byrydens.com` or `sos2.byrydens.com`). Supplier Only users always open the Supplier workspace. The Desk module for that workspace is **Supplier Workspaces**. Brand JS replaces the module hammer icon with the compact black By Rydéns mark (`/files/rydens-200x94.jpg`). Brand JS also hides Desk **Search** in the sidebar, dock, and mobile nav unless the user has **System Manager**.

### Two-factor login (OTP App)

Frappe's first-time OTP-App flow depends on an emailed `/qrcode?k=…` link. That key is a short-lived redis entry (`lifespan_qrcode_image`) and travels inside a quoted-printable MIME part, so clients that do not decode it hand over `?k=3D<key>` and the core page reports *Page has expired!*. Users then cannot complete setup.

| Layer | Artifact | Behaviour |
|-------|----------|-----------|
| Server | `byrydens/two_factor_setup.py` | Patches `frappe.twofactor.get_verification_obj`; for `OTP App` when `get_default(user + "_otplogin")` is empty, returns `method: "OTP App"`, `setup: True`, `qrcode: <svg>`, `inline_qr: True` and a prompt. Never raises; failures are logged so login still works |
| Client | `public/js/login_otp_qr_v1.js` | Registered via `web_include_js`; wraps the theme's global `continue_otp_app(setup, qrcode)` (the theme ignores the `qrcode` argument) and inserts the QR above `#otp_div`. Dependency-free; re-patches at 300ms/1500ms/load because themes bind late. Bump the `_vN` suffix when editing — `web_include_js` entries carry no cache-busting query |
| Page | `www/qrcode.py` + `www/qrcode.html` | Accepts the literal key first, then quoted-printable repairs (`3D`-prefixed, leading `=`); returns 403 with an actionable "link has expired" page instead of a bare error. Served at `/qrcode` |

Both `two_factor_setup.apply` and `note_permissions.apply` are listed in `before_request` and `before_job`; core files are never edited.

### Assets / Jinja

- `app_include_css`: `/assets/hksoho/css/custom2.css?v=1.8`, `/assets/hksoho/css/v16-mobile-fix.css?v=4`
- Form overflow: `custom2.css` keeps fixed-width HTML inside the form column. **xpin_po** `.xpin-po-viewer` (`html_viewer`) and Product `inspection_table_viewer` / `po_table_viewer` / `list_of_attachment` use `overflow-x: auto` and `overflow-y: hidden`. Narrow windows get a horizontal scrollbar; page scroll handles vertical movement. The right form sidebar stays in its column.
- `web_include_js`: `/assets/hksoho/js/login_otp_qr_v1.js` (login OTP QR renderer; versioned filename because these includes carry no cache-busting query)
- Runtime theme inject (`two_factor_setup.py`): site-file copies of infintrix / leftover desk-theme CSS, then `/files/sos-theme/css/byrydens-brand.css?v=byrydens30` and matching brand JS
- Jinja global: `get_image_datauri` → `hksoho.byrydens.utils.get_image_datauri` (reads via the `File` doc's `get_content()`, falls back to the site `private/files` / `public/files` path, returns `""` on any error so a missing image never breaks a PDF)
- Print assets: `public/images/pis/by_rydens_logo.jpg`, `public/images/pis/cottex_logo.png` (Product Information Sheet header)

### Override whitelisted methods

| Original | Replacement |
|----------|-------------|
| `frappe.utils.print_format.download_pdf` | `hksoho.byrydens.customer_quotation_pdf.download_pdf` |

When `doctype == Customer Quotation` and `format == Quo-Report`, the override merges selected `print_files` (Print checked) after the Quo-Report PDF: PDF pages via pypdf; images via PIL → single-page PDF. Product Sheet downloads use tighter PDF margins. Other doctypes/formats call through unchanged.

**Auth:** `download_pdf` is `@frappe.whitelist()` only (Guest denied as of 2026-11-17). Print permission is still enforced via `validate_print_permission` / core behaviour for the requested doctype.

**Print format note:** `Quo-Report` is a **Print Designer** format stored in the site DB (not exported as app fixtures). HTML print preview is unchanged; attachment append applies to PDF download only.

### Print formats (Product Sheet)

| Format | Path | Notes |
|--------|------|-------|
| Product Information Sheet | `byrydens/print_format/product_information_sheet/` | Default print for Product Sheet via Property Setter `product_sheet_default_print_format.json`. Table-based layout for wkhtmltopdf (nested 100% tables; no flex/grid). **Header repeats on every page** via `#header-html` → wkhtmltopdf `--header-html`: By Rydéns logo (left, `14.6mm`, scaled with `width:auto`), AB Rydéns address block (middle), Cottex logo (right, `7.9mm`); assets under `public/images/pis/`. Header sizes are in `mm` because that document renders with a different px→mm ratio and is bottom-anchored in the top margin, so `.print-format` uses `margin-top: 27mm` with **no bottom padding**; 8mm horizontal padding keeps header and body aligned. Version + Last update sit above General information only; **Issue Date is not printed**. Product photo is a 24% right column covering Supplier–Sewed label; Shade Pantone onward is full width under the photo, with the photo right edge aligned to the GI header. RoHS child codes print as a list; Additional information follows. Comments: two stacked cards per page, text above image. **Complaint Record** prints after Comments in the same two-cards-per-page layout (complaint + date, supplier reply + date, optional photo; `—` when empty). Packing prints Packing method, Hangtag, Droptest, then **Shipping mark information** + Q'ty / 20' (custom text when Others for Packing method / Hangtag). Label rows are named per group (Product / Designer / Wattage / Energy position, size, and color). Version control table at the end. The removed Other information block is not printed |

### Product Sheet controller

- `product_sheet.py`: `validate_unique_rohs`; `calculate_qty_20` → `qty_20 = round(28 * quantity_outer_carton / outer_carton_volume_m3)` or `0`; `enforce_confirmed_supplier_lock` (non-staff cannot save once the stored status is `Confirmed`); module-level `has_permission` (see Product Sheet permissions)
- `product_sheet.js`: carton volume = L × W × H / 1_000_000; same qty/20 formula on refresh, volume, and outer-carton qty; client duplicate RoHS check; comment_no on add (also for `complaint_record`); version_control date/version defaults; `lock_confirmed_for_supplier` makes the form read-only and disables Save for **Supplier Only** users (who hold no internal role) when status is `Confirmed`
- Select option lists copied from Article Master for: `visible_cable_length`, `visible_suspension_length` (AM `maximum_visible_cable_length`); `cable_color`, `switch_dimmer_color` (AM `cable_color`); `cable_type`; `switch_type`

### Product Sheet permissions

- DocPerm roles: System Manager / Accounts Manager (full), Co-operator / Purchase Manager (no delete), **Supplier Only** (read, write, print only — no create, delete, share, export, report, email; added 2026-12-07)
- Supplier scoping is a Partner `User Permission` (`allow = Partner`, `for_value = <Partner name>`); Frappe applies it to `Product Sheet.supplier` (Link → Partner). No `permission_query_conditions` hook is used for Product Sheet
- **Confirmed lock:** `hooks.py` registers `has_permission = {"Product Sheet": "hksoho.byrydens.doctype.product_sheet.product_sheet.has_permission"}`. For write-like ptypes (`write`, `delete`, `submit`, `cancel`, `amend`) on a sheet whose `status = Confirmed` it returns `False` for anyone who is not Administrator / internal staff (`hksoho.byrydens.permissions.is_internal_user`); all other cases return `None` and defer to roles / shares. `ProductSheet.validate` repeats the check server-side because DocShare write (from assignment auto-share) is evaluated after the controller hook; it throws `PermissionError` when the stored status is already `Confirmed`. The client mirrors this with a read-only form. Form load passes `ptype=None`, which is never denied
- Gaps: sheets with an empty `supplier` are not scoped; `assignment.share_on_todo_assign` shares a sheet (Read+Write) with any ToDo assignee without checking Partner scope; while status is not `Confirmed`, suppliers can edit every field including `status` (so a supplier can set it to `Confirmed`, after which only staff can edit)

### Patches / fixtures

- `hksoho/patches.txt` — pre-model-sync:
  - `hksoho.patches.v1_0.stash_product_sheet_rohs` (stash old single RoHS link before the field becomes a child table)
- `hksoho/patches.txt` — post-model-sync:
  - `hksoho.patches.v1_0.update_po_workflow_sample_qc_approve` (Sample PO QC Approve condition)
  - `hksoho.patches.v1_0.split_product_sheet_packing_method` (keep old Product Sheet packing text that is not in the new option list, under Others)
  - `hksoho.patches.v1_0.rename_product_sheet_others` (rename the free-text option from 空白自填 to Others)
  - `hksoho.patches.v1_0.load_product_sheet_rohs` (restore stashed RoHS codes onto `Product Sheet RoHS`)
  - `hksoho.patches.v1_0.set_product_sheet_status_draft` (empty status → Draft)
  - `hksoho.patches.v1_0.product_sheet_customer_to_name` (replace Partner IDs with partner names after Customer became Data)
  - `hksoho.patches.v1_0.backfill_product_sheet_issue_date` (set `issue_date` from `creation` for existing sheets; new rows default to Today)
  - `hksoho.patches.v1_0.recalculate_product_sheet_qty_20` (recompute stored `qty_20` with the corrected formula `28 × qty / volume`, without touching `modified`)
  - `hksoho.patches.v1_0.update_product_attachment_file_types` (rename Packaging Instruction → Packing Detail and Production sheet → Product sheet; map retired Product Attachment types such as Document, Image, Offer, Reference to Other; ran on live 2026-12-16)
  - `hksoho.patches.v1_0.set_article_master_separate_packing_default` (set Article Master `number_of_separate_packing` to `1` when empty or outside `1`–`3`)
  - `hksoho.patches.v1_0.backfill_product_attachment_article_name` (fill Product Attachment `article_name` from linked products and add the column to List View Settings)
  - `hksoho.patches.v1_0.add_product_attachment_article_name_report_column` (add Article Name to saved Product Attachment Report View columns)
- Note sharing patches (post-model-sync, order matters):
  - `hksoho.patches.v1_0.add_note_share_status_field` (create Custom Field `Note.share_status`, backfill existing notes)
  - `hksoho.patches.v1_0.migrate_note_public_to_share` (convert `public = 1` notes to `DocShare(everyone=1, read=1)` then set `public = 0`)
  - `hksoho.patches.v1_0.hide_note_public_field` (Property Setters hiding `public` and pinning the `notify_on_login` / `expire_notification_on` dependencies)
- `hooks.py` has **no `fixtures`** — Workflows, Notification live event, and web-form publish flags are site DB state
- Property Setter JSON under `byrydens/property_setter/` for Product Sheet default print format

---

## 10. APIs (whitelist)

### Inspection — `byrydens/inspection_api.py`

- `get_suppliers`, `get_sales_orders`, `get_order_items`, `get_inspection_items`
- `get_po_items`, `get_po_items_qcstatus`
- `add_po_items_to_inspection_event`, `send_inspection_invitation`
- `update_qc_accepted_qty`

### Transport — `byrydens/transport_order_api.py`

- `get_po_items` (Ready to Ship / Partial Shipout)
- `update_to_line_invoice`
- `update_vessel_dates`
- `fix_po_item_order_status_for_shipped_to` — **default `dry_run=False` (mutates)**; prefer dry-run
- `fix_po_item_order_status_and_trigger_before_save` — default `dry_run=True`

### Products / files — `byrydens/product_files_api.py`

- `get_product_attachments` — fills Product form **Attachments** tab (`list_of_attachment` HTML via Client Script). **Internal staff** may load any product; **Supplier Only** only when `check_product_supplier_permission(product)` passes (Partner User Permission + Product.supplier or PO history). Requires Product `read`. Upload/write path stays staff-only.
- `link_attachments_to_products` — staff-only (`require_internal`)
- `get_po_items_for_product`, `get_purchase_order_items_for_product`
- `get_xpin_po_items_for_product` (+ older variants)
- `get_supplier_allowed_articles`, `get_supplier_product_query`, `check_product_supplier_permission`

### Customer Quotation — print attachments

| Callable | Role |
|----------|------|
| `byrydens.doctype.customer_quotation.customer_quotation.get_article_master_files` | Returns Article Master `product_image` + `files` rows for the CQ fetch button |
| `byrydens.customer_quotation_pdf.download_pdf` | Whitelist override; appends selected CQ files to Quo-Report PDF |
| Desk button | **Fetch Files from Article Master** on Customer Quotation form |

Flow: link `articale_master` → fetch/select files on **Print Attachments** → Print → Quo-Report → PDF.

### Utils — `byrydens/utils.py`

- `load_product_images_to_po_items`, `make_product_images_public`, `get_due_po_details`

### Import / XPIN

- `import_csv2po.reload_single_po_from_txt`
- `xpin.import_xpin_po.import_xpin_po_from_xlsx`

### Notifications

- `notification_utils.convert_to_user_timezone`

---

## 11. Import & utility scripts

### Scheduled / primary (`byrydens/importing/`)

| Script | Role | Site config keys |
|--------|------|------------------|
| `import_csv2product.py` | Products (+ related) from FTP | `partner_import_input_dir`, `partner_import_proceed_dir`, `partner_import_image_dir` |
| `import_csv2partner.py` | Partners from FTP | `partner_import_*` |
| `import_csv2currency.py` | Currency rates from FTP | `currency_import_input_dir`, `currency_import_proceed_dir` |
| `import_csv2po.py` | POs from `po*.txt` + `reload_single_po_from_txt` | `po_import_input_dir`, `po_import_proceed_dir` |
| `import_csv2pgroup.py` | Product groups (supporting) | `partner_import_*` |
| `update_primaryphoto.py` | Primary product photo maintenance | `partner_import_*` |
| `import_doc.py` | Generic doc import helper | — |

PO importer only updates existing POs when `workflow_state` is `Draft` or `Submitted` (`Supplier Confirmed` was commented out).

### Other byrydens helpers

| Script | Role |
|--------|------|
| `Importing_product_image.py` | Product image import |
| `import_product_attachment.py` | Attachment import; `map_file_type()` renames legacy types and maps anything outside the current File Type list to `Other` |
| `xpin/import_file2product.py` | Legacy file → Product Attachment; `FILE_TYPE_MAP` / `map_file_type()` exist (`Image` → `Other`) but `upsert_product_attachment` assigns the raw legacy `file-type` value, so an unmapped type (e.g. `Document`) fails Select validation on insert — known gap |
| `inspection_check.py` | Daily Inspection Event completion sync |

### XPIN one-offs (`xpin/`)

| Script | Role |
|--------|------|
| `import_xpin_po.py` | Excel → XPIN PO |
| `import_orders.py` / `import_order_items.py` | Legacy orders |
| `import_inspection_data.py` | Legacy inspections |
| `import_pofiles.py` / `import_popdfreport.py` / `fix_pdfreport.py` | PO files / PDF reports |
| `import_file2product.py` | File ↔ product |
| `find_files.py`, `remove_file_pdf.py`, `update-orderitem.py` | Maintenance |

---

## 12. Integrations

| Integration | Direction | Mechanism | Config |
|-------------|-----------|-----------|--------|
| Microsoft 365 | Outbound email | Graph API wrappers in `hksoho/utils/` | `ms365_*` in site config (secrets) |
| Pyramid ERP | Outbound | `B*.txt` on PO `after_save` when `sync_back_pyramid` and not Draft | Hardcoded `/home/ftpuser/topyramid`, `/home/frappe/topyramid` |
| XPIN FTP | Inbound | Hourly importers | `partner_import_*`, `po_import_*`, `currency_import_*` |
| S3 / Lightsail | Files | Site `private/files` (often `xpin/po` mount) | Ops-level; **never commit keys** |
| Drive app | Desk | Workspace Utilities shortcut | Separate app |

### Notification `PO notify`

| | Repo export | Live site |
|--|-------------|-----------|
| Enabled | 1 | 1 |
| Document | Purchase Order | Purchase Order |
| Event | `Submit` (stale) | **`Value Change`** |
| Note | PO is not submittable | Do not restore Submit without enabling submit |

---

## 13. Workflows and select fields

### PO-Workflow (live, site DB)

Draft → Submitted → Supplier Confirmed → Ready to QC → QC Checked → Ready to Ship → Booked QTY → Partial Shipout → Shipout → Rejected / Cancelled

**Sample QC Approve:** Order Type `Sample` still enters Ready to QC (inspection recorded as usual), but `QC Approve` does **not** require any line `qc_update_status == Pass`. Other order types still need at least one Pass. Condition (patch `update_po_workflow_sample_qc_approve`):

`doc.order_type == "Sample" or [item for item in doc.po_items if item.qc_update_status == "Pass"]`

### TO-Workflow (live, site DB)

Unconfirmed → Empty TO Head → Confirmed → Shipped → ETA Passed → Arrived → Undelivered → Delivered / Cancelled

### Purchase Order select fields (DocType)

- **order_type / PO type:** Standard / Sample / New Item / Spareparts
- **po_status:** Pending / Confirmed / Cancel
- **booking_status / delivery_status:** Pending / Confirmed
- **qc_status:** Pending / Pass / Failure / Re-inspection
- **Transport mode:** BY TRUCK / BY BOAT / BY SHIP&AIR / BY AIR
- **sync_back_pyramid:** flag controlling Pyramid export on save

### Transport Order notes

- `read_only_depends_on` on items currently duplicates `'Undelivered'` in the options list (cosmetic bug in JSON)

---

## 14. Security & operations notes

1. Treat `sos.byrydens.com` as production; avoid speculative schema edits.
2. Before DocType JSON, patches, fixtures, or write SQL: run `bench --site sos.byrydens.com backup` (add `--with-files` only when needed — private files ~14G; prefer off-box file archives).
3. Never commit `site_config.json` secrets, AWS keys, or FTP passwords into this repo, docs, or bench-root markdown. Rotate MS365 client secrets if exposed.
4. Keep `developer_mode: 0` on production (confirmed **0** on 2026-11-17) unless actively customizing; restart/reload workers after site_config changes.
5. Whitelisted maintenance APIs (`fix_po_item_order_status_*`) can mutate many rows — run dry-run first; note unsafe default on `fix_po_item_order_status_for_shipped_to`.
6. Scheduler can be paused via site `pause_scheduler`; confirm before debugging “missing imports”.
7. Note access is enforced by a **runtime monkey patch** (`before_request` / `before_job` → `note_permissions.apply`) because core `Note` ignores `DocShare`. Removing those hooks silently reverts Note permissions to `owner = me or public = 1`. Verify with `frappe.get_attr("frappe.desk.doctype.note.note.has_permission")` after deploys.
8. Note login popups are filtered per user (`owner` + shared). A note shared with **Everyone** pops up for the whole site by design — do not tick Everyone on content that is not intended to be site-wide.
9. The OTP inline-QR patch (`two_factor_setup.apply`) rides the same two hooks as note permissions. If it stops running, 2FA setup falls back to the emailed `/qrcode` link (which is what made setup fail in the first place). Check `getattr(frappe.twofactor, "_hksoho_inline_qr_patched", False)` on a request and watch the `Inline OTP QR failed` / `OTP QR patch failed` error log titles.
10. `web_include_js` entries are emitted without a cache-busting query — rename the file (`login_otp_qr_v2.js`) and update `hooks.py` when changing login JS, otherwise browsers keep the old copy.
11. PDF download override must stay **login-only** (`allow_guest` removed 2026-11-17). Guest print probing should return 403/PermissionError.
12. Item Inspection Wizard repo JSON has `apply_document_permissions: 0` — confirm live Role / User Permission scoping for Partner users; prefer enabling document permissions or scoped APIs.
13. `get_product_attachments` is **not** staff-only: suppliers may load file URLs for Partner-scoped products. Do not widen it to unrestricted `get_all` without the supplier gate. `link_attachments_to_products` must remain `require_internal`.
14. Node 20 for builds/socketio: nvm at `~/.nvm`; `config/supervisor.conf` socketio `command=` uses the nvm Node 20 binary. After editing that file: `sudo supervisorctl reread && sudo supervisorctl update`.
15. Keep Frappe on current **version-16** patch releases. This relocated bench is **16.68.0**. Disk: avoid large `--with-files` backups on the root volume; prune `frappe-bench/temp`, rotated logs, and old backup archives.
16. Request domains `sos.byrydens.com` and `sos2.byrydens.com` stay unchanged (nginx `server_name`, certificate SAN, site `domains`, DNS).
17. After editing `/files/sos-theme/` brand CSS or JS, bump `?v=byrydensN` in `two_factor_setup.py` (currently `byrydens30`) and hard-refresh login.

---

## 15. Known issues (audit)

### Critical / high

- Plaintext cloud credentials must not remain in bench markdown files
- `fix_po_item_order_status_for_shipped_to(dry_run=False)` mutates by default
- Item Inspection Wizard `apply_document_permissions: 0` (verify live Partner scoping)

### Medium

- Orphan incomplete shipment report under `hksoho/report/shipment_on_water_report/`
- TO `read_only_depends_on` duplicated `'Undelivered'`
- PO FTP import blocked beyond `Draft`/`Submitted`
- Pyramid paths hardcoded; product importer uses `partner_import_*` key names
- No fixtures for Workflows / Notification / web-form publish state
- App working tree may be dirty vs `upstream/main` (DocTypes, workspaces, untracked reports)
- Product Sheet **Droptest** offers `Others` but has no custom text field (Packing Method and Hangtag do), so it prints literally as `Others`
- Product Sheet **Shipping Mark Information** has legacy rows outside the Select options (`NO`, `No, with COTTEX Shipping Mark`); they print verbatim until re-saved
- Product Information Sheet header repetition depends on wkhtmltopdf `--header-html`; a browser `Ctrl+P` of the Desk print view cannot repeat headers (page 1 only)
- Site `monitor: 1` grows `logs/monitor.json.log` — rotate or set `monitor: 0` if unused
- Root disk is tight for full file backups; use off-box storage for `--with-files`

### Low

- Scheduler “already in queue” skip messages under load
- `test_html` leftover DocType
- `transport-order-detial` folder typo

### Resolved (ops, 2026-11-17)

- Production `developer_mode` set to **0**
- Frappe upgraded **15.123.1 → 15.127.0** (covers published v15 advisory floors through 15.122.0+)
- `download_pdf` Guest access removed
- Socketio / builds on **Node 20.20.2** (nvm); kernel **6.8.0-1069-aws**

---

## 16. Document control

| Field | Value |
|-------|--------|
| Spec version | 1.8 |
| Source of truth | Code under `apps/hksoho` + live site DocTypes/Workflows |
| Last full scan | 2026-09-08 |
| Docs aligned to audit | 2026-09-11 |
| Quo-Report print attachments | 2026-09-11 |
| Note sharing & permission-scoped popups | 2026-11-05 |
| Product Sheet Issue Date + Select fields + Shipping Mark | 2026-11-10 |
| Product Information Sheet repeating logo header | 2026-11-10 |
| Inline OTP setup QR (email-independent 2FA) | 2026-11-10 |
| Security harden + Frappe 15.127.0 + Node 20 ops | 2026-11-17 |
| Supplier-scoped Product Attachments tab API | 2026-11-25 |
| Product Sheet supplier permissions + Confirmed lock, Complaint Record, qty/20 fix | 2026-12-09 |
| Product Attachment File Type revision + import mapping | 2026-12-17 |
| Relocated Frappe v16 bench, request domains, By Rydéns login dialog | 2026-12-26 |
| Product Attachment Report View Article Name column, sort, and filter | 2026-12-26 |
| Post-login SOS home; Supplier Only lands on Supplier workspace | 2026-12-26 |
| Rename Desk module Custom Workspaces to Supplier Workspaces | 2026-12-26 |
| xpin_po Viewer and Product HTML tables scroll horizontally on narrow forms | 2026-12-26 |
| Maintainer | HKSoHo (`paul@hksoho.net`) |

When DocTypes, hooks, or integrations change, update this SPEC and the README feature tables in the same change set.
