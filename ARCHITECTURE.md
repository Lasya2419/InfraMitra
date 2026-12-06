# InfraMitra System Architecture

## 1. Executive Summary

**InfraMitra** is an AI-assisted, QR-code-driven public infrastructure monitoring and water conservation web application built as an academic prototype for transit hubs such as railway stations and bus stands. Passengers scan asset-specific QR codes to open a prefilled reporting form in any mobile browser without installing a native app. Submitted reports pass through image validation, OpenCV feature extraction, PyTorch MobileNetV2 classification, heuristic duplicate detection, and rule-based priority scoring before being stored in SQLite and surfaced to both public ticket tracking and the administrative maintenance console.

---

## 2. End-to-End Data Flow

```mermaid
flowchart TD
    QR["1. Asset QR Code<br/>(Printed PNG Placard)"] -->|Scan with phone camera| Form["2. Location-Specific Reporting Form<br/>(GET /report?location_id=...)"]
    Form -->|Prefilled location + severity + description| Upload["3. Image Upload<br/>(POST /report, max 16 MB)"]
    Upload -->|Validate extension & save photo| Backend["4. Flask Backend<br/>(app.py)"]

    Backend --> Preprocess["5. Image Preprocessing & OpenCV Features<br/>(224x224 RGB + Sheen / Canny / Color)"]
    Preprocess --> Classifier["6. MobileNetV2 Classification<br/>(InfraNet -> category + confidence)"]
    Backend --> DupDetect["7. Duplicate Detection<br/>(Location + category cluster + Jaccard text)"]
    DupDetect --> Priority["8. Rule-Based Priority Assessment<br/>(Category + Severity + Duplicates -> Low..Urgent)"]
    Classifier --> Priority

    Classifier -->|Save prediction & confidence| DB[("9. SQLite Database<br/>(WAL mode, 5 tables)")]
    Priority -->|Save report & priority| DB
    DupDetect -->|Link duplicate_of if matched| DB

    Backend -->|Generate IM-YYYYMMDD-XXXX| Track["10. Passenger Report Tracking<br/>(GET /track?report_id=...)"]
    DB --> Track

    Admin["Maintenance Staff"] --> Auth["Admin Login<br/>(PBKDF2-SHA256 Session Auth)"]
    Auth --> AdminDash["11. Admin Dashboard & Sub-Consoles<br/>(Overview, Water Analytics, QR Manager, Model Eval)"]
    DB <-->|Filter, status/priority update, after-photo, logs| AdminDash
    AdminDash -->|Generate / regenerate PNG placards| QR
```

---

## 3. Core Architectural Modules

### 3.1 Passenger QR Scanning & Location-Specific Reporting (`qr_generator.py`, `app.py`, `templates/report.html`)
- Each registered transit asset has a unique `location_id` (for example, `ST01-P01-T01`) encoded into a PNG QR placard pointing to `<APP_BASE_URL>/report?location_id=<LOCATION_ID>`.
- On `GET /report?location_id=...`, `app.py` looks up the location in SQLite and prefills `facility_type`, `facility_name`, `platform_area`, and `asset_id`. If no QR parameter is supplied, commuters can choose a registered location from a dropdown (`main.js` autofills the fields) or enter location details manually.

### 3.2 Image Upload & Flask Backend (`app.py`, `config.py`)
- `POST /report` enforces `MAX_CONTENT_LENGTH` (16 MB) and checks allowed file extensions (`png`, `jpg`, `jpeg`, `webp`).
- Valid uploads are saved to `static/uploads/` using server-generated unique names (`<report_id>_<6-char-hex>.<ext>`).
- If the submitted `location_id` is new, the backend auto-registers it in `locations` and generates a QR code PNG in `static/qr_codes/`.

### 3.3 Image Preprocessing & MobileNetV2 Classification (`ai_classifier.py`)
- **OpenCV Feature Extraction (`extract_opencv_visual_features`):**
  - Computes grayscale pixel variance (`color_variance`).
  - Measures bright/low-saturation specular reflection ratio in HSV (`wet_reflection_pct`; cue triggered above `12.0%`).
  - Computes Canny edge density (`edge_density`; cue triggered above `8.0%`).
  - Checks blue/cyan HSV pixel ratio (cue triggered above `6.0%`).
- **Deep Learning Classification (`InfraNet`):**
  - Resizes input images to `224×224` RGB and applies ImageNet mean/std normalization.
  - Uses a `torchvision.models.mobilenet_v2` backbone with a 2-layer classification head (`Dropout(0.3) -> Linear(1280, 128) -> ReLU -> BatchNorm1d(128) -> Dropout(0.2) -> Linear(128, 6)`), loading `model_weights.pth` if present.
  - Applies softmax to produce probabilities across the 6 supported categories. If the top probability is below `AI_CONFIDENCE_THRESHOLD` (default `0.60`), `is_uncertain` is set to `True` so administrators review the report manually.
  - Falls back to an OpenCV-based heuristic distribution if model inference raises an exception (e.g., corrupt or non-image bytes).

### 3.4 Duplicate Detection (`duplicate_detector.py`)
- Queries `reports` at the exact `location_id` that are either unresolved (`status != 'Resolved'`) or created within the last `3` days.
- Scores candidate similarity:
  - `+0.70` for exact category match, or `+0.40` if both belong to the same subsystem cluster (e.g., freshwater plumbing categories).
  - `+0.25` when Jaccard token similarity of descriptions exceeds `0.20`.
  - `+0.15` when the earlier report is still unresolved.
- Matches with score `>= 0.65` set `is_duplicate = 1` and link `duplicate_of` to the earliest matching `report_id`. **All individual reports, timestamps, and uploaded images are preserved.**

### 3.5 Priority Assessment (`priority_engine.py`)
- Computes an additive score from:
  - **Category weight:** `Overflowing taps or water tanks` (40), `Damaged water pipes` (38), `Water leakage or dripping taps` (25), `Drainage or waterlogging` (22), `Damaged public facilities` (15), `Other maintenance problems` (10).
  - **Reported severity weight:** `Severe` (35), `High` (25), `Medium` (15), `Low` (5).
  - **Active duplicate escalation:** `>= 3` candidates (`+25`), `>= 1` candidate (`+12`).
  - **Optional aging escalation:** `> 48h` (`+20`), `> 24h` (`+10`) when `created_at_str` is supplied.
- Maps total score to `Urgent` (`>= 70`), `High` (`>= 50`), `Medium` (`>= 30`), or `Low` (`< 30`).

### 3.6 SQLite Persistence (`database.py`)
- Uses SQLite3 with `PRAGMA foreign_keys = ON` and `PRAGMA journal_mode = WAL`, indexed on `location_id`, `status`, `priority`, and `created_at`.

### 3.7 Admin Dashboard & Water Conservation Analytics (`app.py`, `water_analytics.py`, `templates/admin_*.html`)
- Protected by session authentication (`@admin_required`) backed by Werkzeug PBKDF2-SHA256 password hashes (`admin_users`).
- **Operations Console (`/admin/dashboard`):** Filter by status, priority, category, facility type, or search text; view Chart.js category/status charts; inspect AI predictions and duplicate links; update workflow status (`Pending` → `In Progress` → `Resolved`), priority, category override (`ai_predictions.admin_override`), maintenance notes, and after-repair verification photos.
- **QR Asset Manager (`/admin/locations`):** Register new locations, download printable QR PNGs, and bulk-regenerate QR codes for the active `APP_BASE_URL`.
- **Water Conservation (`/admin/water-conservation`):** Computes mathematical water-loss estimates (`BENCHMARKS` L/hr × elapsed hours) for the 4 water-related categories and ranks repeat-leakage hotspots. Clearly labeled as engineering approximations rather than physical water meter readings.
- **AI Model Evaluation (`/admin/model-eval`):** Displays stored metrics from `eval_results.json` and lets admins trigger `evaluate_model.run_evaluation()`. *(See `README.md` Section 13 for synthetic dataset scope and evaluation limitations.)*

### 3.8 Passenger Report Tracking (`app.py`, `templates/track.html`)
- Commuters look up any ticket via `GET /track?report_id=IM-YYYYMMDD-XXXX` to view current status, assigned priority, submitted photo, after-repair photo (when uploaded), and the chronological `maintenance_logs` timeline.

---

## 4. Database Schema Design (SQLite)

### Table 1: `locations`
- `id`: `INTEGER PRIMARY KEY AUTOINCREMENT`
- `location_id`: `TEXT UNIQUE NOT NULL` (e.g., `ST01-P01-T01`)
- `facility_type`: `TEXT NOT NULL` (`'railway'` | `'bus'`)
- `facility_name`: `TEXT NOT NULL`
- `platform_area`: `TEXT NOT NULL`
- `asset_id`: `TEXT NOT NULL`
- `qr_filename`: `TEXT NOT NULL`
- `created_at`: `TIMESTAMP DEFAULT CURRENT_TIMESTAMP`

### Table 2: `reports`
- `id`: `INTEGER PRIMARY KEY AUTOINCREMENT`
- `report_id`: `TEXT UNIQUE NOT NULL` (e.g., `IM-20261027-4B9E`)
- `location_id`: `TEXT NOT NULL` (`FOREIGN KEY -> locations.location_id ON DELETE RESTRICT`)
- `facility_type`: `TEXT NOT NULL`
- `facility_name`: `TEXT NOT NULL`
- `platform_area`: `TEXT NOT NULL`
- `asset_id`: `TEXT NOT NULL`
- `reported_category`: `TEXT NOT NULL`
- `severity`: `TEXT NOT NULL` (`'Low'` | `'Medium'` | `'High'` | `'Severe'`)
- `description`: `TEXT`
- `photo_path`: `TEXT NOT NULL`
- `after_photo_path`: `TEXT`
- `priority`: `TEXT NOT NULL` (`'Low'` | `'Medium'` | `'High'` | `'Urgent'`)
- `status`: `TEXT NOT NULL DEFAULT 'Pending'` (`'Pending'` | `'In Progress'` | `'Resolved'`)
- `is_duplicate`: `INTEGER DEFAULT 0`
- `duplicate_of`: `TEXT`
- `notes`: `TEXT`
- `created_at`: `TIMESTAMP DEFAULT CURRENT_TIMESTAMP`
- `resolved_at`: `TIMESTAMP`

### Table 3: `ai_predictions`
- `id`: `INTEGER PRIMARY KEY AUTOINCREMENT`
- `report_id`: `TEXT UNIQUE NOT NULL` (`FOREIGN KEY -> reports.report_id ON DELETE CASCADE`)
- `predicted_category`: `TEXT NOT NULL`
- `confidence`: `REAL NOT NULL`
- `is_uncertain`: `INTEGER DEFAULT 0`
- `top_features`: `TEXT` (JSON serialized OpenCV feature metrics and cues)
- `admin_override`: `TEXT`
- `created_at`: `TIMESTAMP DEFAULT CURRENT_TIMESTAMP`

### Table 4: `maintenance_logs`
- `id`: `INTEGER PRIMARY KEY AUTOINCREMENT`
- `report_id`: `TEXT NOT NULL` (`FOREIGN KEY -> reports.report_id ON DELETE CASCADE`)
- `previous_status`: `TEXT NOT NULL`
- `new_status`: `TEXT NOT NULL`
- `notes`: `TEXT`
- `updated_by`: `TEXT NOT NULL`
- `updated_at`: `TIMESTAMP DEFAULT CURRENT_TIMESTAMP`

### Table 5: `admin_users`
- `id`: `INTEGER PRIMARY KEY AUTOINCREMENT`
- `username`: `TEXT UNIQUE NOT NULL`
- `password_hash`: `TEXT NOT NULL`
- `role`: `TEXT DEFAULT 'admin'`
- `created_at`: `TIMESTAMP DEFAULT CURRENT_TIMESTAMP`

---

## 5. Security Boundaries & Notes

- **Implemented:** Werkzeug PBKDF2-SHA256 password hashing (`database.py`, `create_admin.py`), Flask signed session cookies (`SECRET_KEY`), `@admin_required` route guard on all `/admin/*` management routes, upload extension whitelist (`ALLOWED_EXTENSIONS`), 16 MB upload size cap (`MAX_CONTENT_LENGTH`), parameterized SQLite queries, and randomized upload filenames.
- **Not Yet Implemented:** Form CSRF tokens (`Flask-WTF`) and deep MIME/magic-byte validation before file write are not implemented in this prototype and are documented under Current Limitations in [README.md](README.md).
