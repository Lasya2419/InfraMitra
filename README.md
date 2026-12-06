# InfraMitra — AI-Based Public Infrastructure Monitoring System

> An academic B.Tech AIML mini-project prototype for QR-based public infrastructure issue reporting, AI-assisted image categorization, rule-based prioritization, duplicate grouping, and water loss estimation at transit facilities such as railway stations and bus stands.

> **Disclaimer:** InfraMitra is an academic engineering prototype. It is **not** officially integrated with, affiliated with, or endorsed by Indian Railways, IRCTC, or any State Road Transport Corporation (RTC).

---

## 1. Project Title

**InfraMitra** — AI-Based Public Infrastructure Monitoring System

---

## 2. Project Overview

InfraMitra is a Flask web application designed to simplify civic defect reporting at public transit locations such as railway platforms and bus terminals. Instead of requiring commuters to install a dedicated mobile application or manually type long location descriptions, each monitored tap, pipe, drainage point, or amenity can be tagged with a location-specific QR code.

Scanning the QR code opens a mobile-friendly web form prefilled with the facility name, platform/bay area, and asset identifier. When a commuter uploads a photograph of the issue, the backend runs an OpenCV + PyTorch MobileNetV2 classification pipeline, checks for potential duplicate reports at the same asset, assigns a transparent rule-based priority score, persists the record in SQLite, and surfaces it on an administrative maintenance dashboard alongside estimated water wastage analytics.

---

## 3. Problem Statement

Public transit hubs experience high daily footfall, making shared water taps, pipelines, drainage grates, and passenger seating prone to wear and failure. Minor defects—such as dripping faucets, overflowing tanks, or clogged drains—often go unreported for extended periods because commuters lack a fast, zero-install reporting channel and cannot easily specify which exact asset on which platform is affected. Delayed reporting increases water wastage, creates slip or sanitation hazards, and makes maintenance triage harder for facility staff.

---

## 4. Project Objectives

- Provide a **zero-install, QR-driven reporting workflow** that prefills exact asset and location metadata in a mobile web browser.
- Assist maintenance staff with **automated image inspection** combining OpenCV visual feature extraction and a PyTorch MobileNetV2 classifier, while flagging low-confidence predictions for human review.
- Prioritize incoming issues using a **transparent, rule-based scoring engine** (`Low`, `Medium`, `High`, `Urgent`).
- Detect and group **potential duplicate reports** at the same asset without discarding individual commuter submissions or photographs.
- Enable **end-to-end issue tracking** for commuters (`/track`) and **maintenance workflow management** (`Pending` → `In Progress` → `Resolved`) with before/after photo proof for administrators.
- Estimate **potential water wastage** using standard hydraulic flow benchmarks to help highlight chronic leakage hotspots.

---

## 5. Key Features

- **QR-Based Location Prefill:** Generates printable high-contrast PNG QR placards (`/report?location_id=<ID>`) that automatically populate station/terminal, platform/bay, and asset fields.
- **Mobile-Friendly Reporting Form:** Supports image upload (`PNG`, `JPG`, `JPEG`, `WEBP`, up to 16 MB), client-side image preview, category selection, severity selection, and optional remarks.
- **AI Vision Pipeline (MobileNetV2 + OpenCV):** Extracts HSV specular sheen, Canny edge density, grayscale variance, and blue/cyan coloration cues via OpenCV, and runs 6-class softmax classification via a MobileNetV2 transfer-learning model (`InfraNet`).
- **Low-Confidence Review Flag:** Predictions below `AI_CONFIDENCE_THRESHOLD` (default `0.60`) are flagged as uncertain for manual review.
- **Rule-Based Priority Assessment:** Scores reports based on problem category impact, reported severity, active duplicate count, and (when supplied) elapsed unresolved time.
- **Duplicate Report Grouping:** Correlates reports at the same `location_id` (unresolved or within 3 days) using category/subsystem matching, description token overlap, and resolution status, linking `duplicate_of` to the earliest matching report while retaining all records.
- **Public Ticket Tracking:** Commuters receive a unique report ID (`IM-YYYYMMDD-XXXX`) and can track status, priority, submitted/after-repair photos, and the maintenance activity timeline.
- **Administrative Operations Console:** Session-authenticated portal with KPI summary cards, Chart.js category/status visualizations, filtering, status/priority/category overrides, and after-repair photo uploads.
- **QR Asset Manager:** Register new transit locations, download individual QR PNGs, print placards, or bulk-regenerate QR codes when `APP_BASE_URL` changes.
- **Water Conservation Dashboard:** Aggregates water-related reports, computes mathematical water-loss estimates from benchmark flow rates and elapsed duration, and ranks repeat-leakage hotspots.

---

## 6. System Modules

| Module | File | Responsibility |
| :--- | :--- | :--- |
| **Web Controller** | `app.py` | Flask routes, upload validation, pipeline orchestration, session auth, error handlers |
| **Configuration** | `config.py` | Loads `.env` settings, categories, priority/status levels, upload rules, folder paths |
| **Database Layer** | `database.py` | SQLite connection (`WAL` mode, foreign keys), 5-table schema creation, CRUD & dashboard queries |
| **AI Classifier** | `ai_classifier.py` | `InfraNet` (MobileNetV2 + custom head), `model_weights.pth` loading, OpenCV visual cues, confidence thresholding |
| **Priority Engine** | `priority_engine.py` | Transparent multi-factor point scoring (`Low`, `Medium`, `High`, `Urgent`) |
| **Duplicate Detector** | `duplicate_detector.py` | Location, category cluster, and Jaccard description similarity heuristic |
| **Water Analytics** | `water_analytics.py` | Hydraulic flow benchmark table and elapsed-time water wastage estimations |
| **QR Generator** | `qr_generator.py` | Generates branded PNG QR placards targeting `APP_BASE_URL/report?location_id=...` |
| **Admin Provisioning** | `create_admin.py` | CLI tool to create or update administrator passwords securely using `getpass` or arguments |
| **Data Seeder** | `seed_data.py` | Initializes tables, creates initial admin if configured, seeds 6 sample transit locations & QRs |
| **Dataset & Training Utilities** | `create_dataset.py`, `create_test_dataset.py`, `train_classifier.py`, `evaluate_model.py` | Synthetic pattern generator, training loop, and scikit-learn evaluation report generator |

---

## 7. System Architecture

InfraMitra follows a modular monolithic Flask architecture backed by SQLite and PyTorch/OpenCV inference:

1. **Passenger Flow:** Scan QR → `/report?location_id=...` prefilled form → upload photo → Flask validates extension/size and saves image → OpenCV + MobileNetV2 inference → Duplicate Detector checks `reports` → Priority Engine computes priority → records saved to `reports` and `ai_predictions` → confirmation page with `IM-YYYYMMDD-XXXX` ID → `/track` public status lookup.
2. **Admin Flow:** `/admin/login` (PBKDF2-SHA256 hashed credentials via Werkzeug) → `/admin/dashboard` (filter, inspect AI prediction, override category/priority, update status, upload after-repair photo, append `maintenance_logs`) → `/admin/locations` (register assets & generate/download QR PNGs) → `/admin/water-conservation` (estimated water loss & hotspots) → `/admin/model-eval` (view/re-run `eval_results.json` metrics).

For detailed component interactions, Mermaid data-flow diagrams, and the full 5-table SQLite schema, see [ARCHITECTURE.md](ARCHITECTURE.md).

---

## 8. Technology Stack

- **Backend:** Python 3.10+, Flask (`>=3.0.0`), Werkzeug (session & password hashing), Gunicorn (`>=21.2.0`, Linux/cloud WSGI)
- **Database:** SQLite3 (`WAL` mode, foreign key constraints, indexed lookup columns)
- **AI / Computer Vision:** PyTorch (`>=2.0.0`), Torchvision (`MobileNetV2`), OpenCV (`opencv-python>=4.8.0`), Pillow (`>=10.0.0`), NumPy (`>=1.24.0`), scikit-learn (`>=1.3.0`)
- **QR Code Generation:** `qrcode[pil]>=8.0`
- **Configuration:** `python-dotenv>=1.0.0`
- **Frontend:** HTML5 (Jinja2 templates), Vanilla CSS3 (`style.css`, `dashboard.css`), Vanilla JavaScript (`main.js`, `dashboard.js`), Chart.js 4.x (CDN), FontAwesome 6.4 (CDN)

---

## 9. Project Folder Structure

```text
InfraMitra/
├── app.py                     # Main Flask application & route controllers
├── config.py                  # Central configuration & .env loader
├── database.py                # SQLite schema, indexes, and query helpers
├── ai_classifier.py           # MobileNetV2 (InfraNet) + OpenCV feature extraction
├── priority_engine.py         # Rule-based multi-factor priority scoring
├── duplicate_detector.py      # Heuristic duplicate complaint grouping
├── water_analytics.py         # Hydraulic benchmark water-loss estimation engine
├── qr_generator.py            # Printable QR placard PNG generator
├── create_admin.py            # Interactive/CLI admin user provisioning script
├── seed_data.py               # Database schema init & sample transit locations seeder
├── create_dataset.py          # Synthetic 224x224 pattern generator (train/val/test)
├── create_test_dataset.py     # Compatibility wrapper calling create_dataset.py
├── train_classifier.py        # Training script producing model_weights.pth
├── evaluate_model.py          # Evaluation script writing eval_results.json
├── model_weights.pth          # Pre-generated PyTorch model checkpoint (~9.3 MB)
├── eval_results.json          # Stored evaluation metrics rendered by /admin/model-eval
├── requirements.txt           # Python package dependencies
├── Procfile                   # Gunicorn web process entrypoint for PaaS deployment
├── .env.example               # Safe environment configuration template
├── .gitignore                 # Excludes .env, venv, *.db, uploads, caches, IDE files
├── README.md                  # Project documentation
├── ARCHITECTURE.md            # System architecture, Mermaid diagram & DB schema
├── dataset/                   # Synthetic demonstration image splits & manifest
│   ├── dataset_manifest.json
│   ├── train/                 # 24 synthetic training images (4 per class)
│   ├── val/                   # 12 synthetic validation images (2 per class)
│   └── test/                  # 12 synthetic test images (2 per class)
├── static/
│   ├── css/
│   │   ├── style.css          # Core styles & passenger UI
│   │   └── dashboard.css      # Admin console cards, tables & modals
│   ├── js/
│   │   ├── main.js            # Image preview, drag-drop, location autofill
│   │   └── dashboard.js       # Chart.js initialization & update modal logic
│   ├── qr_codes/              # QR placard directory (keeps ST01-P01-T01.png sample)
│   ├── test_samples/          # Sample synthetic images for manual/automated testing
│   └── uploads/               # Runtime passenger & repair uploads (gitignored)
├── templates/                 # 10 Jinja2 HTML templates
│   ├── base.html
│   ├── index.html
│   ├── report.html
│   ├── confirmation.html
│   ├── track.html
│   ├── admin_login.html
│   ├── admin_dashboard.html
│   ├── admin_locations.html
│   ├── admin_water.html
│   └── admin_model_eval.html
└── tests/
    ├── test_full_system.py    # 12+ stage end-to-end Flask test client suite
    └── test_stage2.py         # Core passenger reporting & tracking flow test
```

---

## 10. Installation and Setup Instructions

### Prerequisites

- Python **3.10+** installed and available on `PATH`
- `pip` package manager

### Step 1: Clone the Repository

```powershell
git clone <your-repository-url>
cd InfraMitra
```

### Step 2: Create and Activate a Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### Step 3: Install Dependencies

```powershell
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

Copy `.env.example` to `.env`:

```powershell
copy .env.example .env
```

Edit `.env` and configure your values:
- Generate a strong `SECRET_KEY`:
  ```powershell
  python -c "import secrets; print(secrets.token_hex(32))"
  ```
- For local development, set `FLASK_ENV=development` and `FLASK_DEBUG=1` (or keep `0` for non-debug mode).
- Set `APP_BASE_URL=http://localhost:5000` (or your machine's LAN IPv4 address such as `http://192.168.1.15:5000` when scanning QR codes from a smartphone on the same Wi-Fi network).
- Optionally set `INITIAL_ADMIN_USERNAME` and a strong `INITIAL_ADMIN_PASSWORD` in `.env` before seeding, **or** leave `INITIAL_ADMIN_PASSWORD` unset and provision an admin interactively with `create_admin.py` (recommended).

### Step 5: Initialize the Database & Seed Sample Locations

```powershell
python seed_data.py
```

This creates the SQLite database tables (`inframitra.db` by default), registers 6 sample railway station and bus terminal locations (`ST01-P01-T01`, `ST01-P01-T02`, `ST01-P02-T01`, `BS01-WP01`, `BS01-DR01`, `ST02-P03-T01`), and generates their QR PNG files in `static/qr_codes/`.

### Step 6: Create an Administrator Account Safely

If you did not set `INITIAL_ADMIN_PASSWORD` in `.env` (or want to create/reset an admin account securely without storing passwords in files), run:

```powershell
python create_admin.py
```

The script prompts interactively for a username and hidden password (with confirmation) and stores a PBKDF2-SHA256 hash in the `admin_users` table.

---

## 11. How to Run the Application

Start the Flask development server from the project root:

```powershell
python app.py
```

The server binds to `0.0.0.0:5000`. Open your browser to:
- Homepage: `http://localhost:5000`
- Report form: `http://localhost:5000/report`
- Sample QR prefilled form: `http://localhost:5000/report?location_id=ST01-P01-T01`
- Ticket tracker: `http://localhost:5000/track`

*(Note: `Procfile` runs `web: gunicorn app:app` for Linux-based cloud platforms such as Render or Railway; on Windows, use `python app.py`. Note also that SQLite data and uploaded images require a persistent disk/volume on ephemeral cloud hosts.)*

---

## 12. How to Access the Admin Dashboard

1. Ensure an administrator user exists in `inframitra.db` (created via `python create_admin.py` or `.env` + `python seed_data.py`).
2. Navigate to `http://localhost:5000/admin/login` (or click **Staff Login** in the top navigation bar).
3. Sign in with your configured administrator username and password.
4. Once authenticated, you can access:
   - **Maintenance Overview:** `http://localhost:5000/admin/dashboard`
   - **Water Conservation Dashboard:** `http://localhost:5000/admin/water-conservation`
   - **QR Asset Manager:** `http://localhost:5000/admin/locations`
   - **AI Model Metrics:** `http://localhost:5000/admin/model-eval`

---

## 13. Dataset Description

### Current Dataset Scope & Critical Limitations

- The image dataset included in this prototype consists solely of **programmatically generated synthetic 224×224 OpenCV images** across 6 problem categories (simple geometric shapes, color fills, and noise representing taps, overflowing tanks, broken pipes, drainage grates, broken benches, and debris).
- The stored evaluation output in `eval_results.json` evaluates **12 synthetic images across the 6 categories (2 images per category)** (`leak_tap_01.jpg` through `debris_rubble_02.jpg` in `static/test_samples/`). **The same 12 synthetic images/pattern domain were used for training and testing.**
- The repository also includes `create_dataset.py`, which generates 48 synthetic pattern images divided into `dataset/train/` (24 images, 4 per class), `dataset/val/` (12 images, 2 per class), and `dataset/test/` (12 images, 2 per class) using the exact same `generate_pattern()` drawing template with minor pixel noise and position jitter.

### Evaluation Honesty Notice

- **Do not treat the reported metrics as independent test performance.** Because the dataset is small, synthetic, and derived from the same template (and in the stored evaluation, the same 12 images were used for training and testing), these metrics **do not** establish that the model generalizes to unseen images or real-world photographs.
- **No verified real-world accuracy is claimed.** The dataset and evaluation scripts exist solely to verify end-to-end ML pipeline integration (preprocessing, PyTorch inference, confidence thresholding, and scikit-learn metric reporting).

---

## 14. Model Information

- **Architecture (`InfraNet` in `ai_classifier.py`):**
  - **Backbone:** `torchvision.models.mobilenet_v2` initialized with `MobileNet_V2_Weights.DEFAULT` (first 10 feature blocks frozen during training).
  - **Classification Head:** `Dropout(0.3) → Linear(1280, 128) → ReLU → BatchNorm1d(128) → Dropout(0.2) → Linear(128, 6)` outputting logits for the 6 infrastructure categories.
  - **Preprocessing:** Resize to `224×224`, RGB conversion, ImageNet mean/std normalization.
  - **Weights:** Stored in `model_weights.pth` (~9.3 MB). If loading weights or PyTorch inference fails, `ai_classifier.py` falls back to an OpenCV feature-based heuristic.
- **Auxiliary OpenCV Inspection (`extract_opencv_visual_features`):**
  - Grayscale pixel variance.
  - HSV specular reflection ratio (`V >= 180`, `S <= 70`), flagging wet-surface sheen when `> 12%`.
  - Canny edge density (`thresholds 50, 150`), flagging high edge frequency when `> 8%`.
  - Blue/cyan HSV mask check (`H: 85–135`), flagging water/pipe coloration when `> 6%`.
- **Uncertainty Threshold:**
  - `AI_CONFIDENCE_THRESHOLD` defaults to `0.60`. Predictions below `0.60` set `is_uncertain = True` (`Uncertain / Manual Review Recommended`) so staff verify or override the category.
- **Stored Baseline Evaluation (`eval_results.json`, 12 synthetic samples, same-distribution / non-independent):**
  - Overall accuracy on the 12 synthetic samples: **50.0%** (6/12)
  - Macro F1-score: **0.406** | Macro Precision: **0.400** | Macro Recall: **0.500**
  - Low-confidence predictions (`< 0.60`): **10 of 12** samples flagged for manual review.
  - *(Again, this reflects pipeline verification on 12 synthetic images, not real-world performance.)*

---

## 15. Testing Instructions

Make sure you have installed dependencies (`pip install -r requirements.txt`) and initialized the database (`python seed_data.py`) before running the tests.

### Run the Full End-to-End Workflow Suite (12+ Checks)

```powershell
python tests/test_full_system.py
```

Covers unauthorized route protection, admin login, location registration, QR PNG generation, QR location prefill, photo upload, SQLite persistence, AI prediction, duplicate detection, dashboard visibility, status updates with after-repair photos, maintenance history logs, invalid location/file rejection, water conservation dashboard, AI model evaluation page, and bulk QR regeneration.

### Run the Stage 2 Passenger Flow Test

```powershell
python tests/test_stage2.py
```

Covers homepage rendering, QR prefill, invalid location handling, report submission, SQLite check, public ticket tracking, and invalid upload rejection.

*(Note: Running the tests writes sample records and test images into your local SQLite database and `static/uploads/`.)*

---

## 16. Current Limitations

- **Synthetic Training/Evaluation Data:** The classifier has only been trained and checked on synthetic OpenCV-generated images (`12` images in the stored evaluation, `48` generated across splits in `create_dataset.py`). It has **not** been trained or validated on real-world photographs of railway stations or bus stands.
- **Estimated Water Conservation Figures:** Water loss numbers in `water_analytics.py` are mathematical approximations from static hydraulic flow benchmarks multiplied by ticket elapsed duration—not physical flow-meter measurements.
- **No CSRF Token Protection on Forms:** Flask forms currently rely on session cookies and server-side validation; CSRF tokens (e.g., Flask-WTF) are not yet implemented.
- **Extension-Only Upload Check:** `allowed_file()` validates filename extensions (`png`, `jpg`, `jpeg`, `webp`) rather than deep image header/MIME inspection before saving (though `PIL.Image.open` handles decoding during AI inference).
- **Single-Node SQLite Storage:** Suitable for prototype/single-instance deployments; concurrent multi-worker cloud deployments require persistent storage or migration to PostgreSQL.
- **No Automated Notifications:** Status updates are visible via `/track` and the admin console; SMS, email, or WhatsApp alerts are not implemented.

---

## 17. Future Enhancements

- Collect and annotate a real-world dataset of transit infrastructure defects under diverse lighting, angles, and backgrounds, and retrain/evaluate on genuinely independent real-world splits.
- Feed administrator `admin_override` corrections from `ai_predictions` back into an active-learning retraining loop.
- Add CSRF protection (`Flask-WTF`), strict magic-byte/MIME upload verification, and rate limiting on public endpoints.
- Migrate storage to PostgreSQL + cloud object storage (e.g., S3/GCS) for horizontal scalability.
- Add automated email/SMS/push notifications to commuters and maintenance technicians upon ticket assignment or resolution.
- Integrate optional IoT smart water-meter telemetry alongside passenger reports.

---

## 18. Screenshots

> Screenshots of the running web interface can be added here before or after publishing the repository (e.g., inside a `docs/screenshots/` folder):

- **Homepage & Sample QR Placard** — *Add screenshot of `/` (`templates/index.html`)*
- **QR-Prefilled Passenger Report Form** — *Add screenshot of `/report?location_id=ST01-P01-T01` (`templates/report.html`)*
- **Public Ticket Tracker & Timeline** — *Add screenshot of `/track` (`templates/track.html`)*
- **Admin Maintenance Operations Console** — *Add screenshot of `/admin/dashboard` (`templates/admin_dashboard.html`)*
- **QR Code Asset Manager** — *Add screenshot of `/admin/locations` (`templates/admin_locations.html`)*
- **Water Conservation Dashboard** — *Add screenshot of `/admin/water-conservation` (`templates/admin_water.html`)*
- **AI Model Evaluation Console** — *Add screenshot of `/admin/model-eval` (`templates/admin_model_eval.html`)*

---

## 19. Author and Project Information

- **Project Name:** InfraMitra — AI-Based Public Infrastructure Monitoring System
- **Project Type:** B.Tech AIML Mini-Project Prototype
- **Domain:** Civic Tech, Smart Transit Infrastructure Monitoring & Water Conservation
- **Author:** *Add your name, roll number / department, and contact or GitHub profile link here*
- **Academic Year:** 2026
