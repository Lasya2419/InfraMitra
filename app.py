import os
import uuid
import json
import datetime
from pathlib import Path
from functools import wraps

from flask import (
    Flask, render_template, request, redirect, url_for,
    flash, session, send_from_directory, abort, jsonify
)
from werkzeug.utils import secure_filename

from config import Config
import database as db
from qr_generator import generate_location_qr
from ai_classifier import classify_infrastructure_image
from priority_engine import calculate_priority
from duplicate_detector import find_potential_duplicates
from water_analytics import get_water_conservation_data
import evaluate_model

# Initialize application & directories
Config.init_app()
app = Flask(__name__)
app.config.from_object(Config)

# Ensure database tables exist
db.init_db()

# ----------------- Security & Helper Utilities -----------------

def allowed_file(filename):
    """Check if uploaded file extension is permitted."""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in Config.ALLOWED_EXTENSIONS

def generate_report_id():
    """Generate human-readable unique report ID: IM-YYYYMMDD-XXXX."""
    date_str = datetime.datetime.now().strftime("%Y%m%d")
    unique_suffix = uuid.uuid4().hex[:4].upper()
    return f"IM-{date_str}-{unique_suffix}"

def admin_required(f):
    """Decorator to protect administrative maintenance routes."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("admin_user"):
            flash("Please sign in to access administrative maintenance functions.", "warning")
            return redirect(url_for("admin_login", next=request.url))
        return f(*args, **kwargs)
    return decorated_function

# ----------------- Passenger Web Routes -----------------

@app.route("/")
def index():
    """Homepage with project intro, QR workflow explainer, and quick CTA."""
    return render_template("index.html")

@app.route("/report", methods=["GET", "POST"])
def report_problem():
    """Passenger reporting form with auto-prefill, camera upload, and AI pipeline."""
    if request.method == "POST":
        location_id = request.form.get("location_id", "").strip().upper()
        facility_type = request.form.get("facility_type", "railway").strip().lower()
        facility_name = request.form.get("facility_name", "").strip()
        platform_area = request.form.get("platform_area", "").strip()
        asset_id = request.form.get("asset_id", "").strip()
        reported_category = request.form.get("reported_category", "").strip()
        severity = request.form.get("severity", "Medium").strip()
        description = request.form.get("description", "").strip()

        # Validation
        if not location_id or not facility_name or not platform_area or not asset_id or not reported_category:
            flash("Please fill in all required location details and problem category.", "danger")
            return redirect(url_for("report_problem", location_id=location_id))

        if "photo" not in request.files:
            flash("Please upload or snap a photograph of the issue.", "danger")
            return redirect(url_for("report_problem", location_id=location_id))

        file = request.files["photo"]
        if file.filename == "":
            flash("No photograph selected.", "danger")
            return redirect(url_for("report_problem", location_id=location_id))

        if not allowed_file(file.filename):
            flash("Invalid image format. Allowed formats: PNG, JPG, JPEG, WEBP.", "danger")
            return redirect(url_for("report_problem", location_id=location_id))

        # Check or auto-register location in database
        existing_loc = db.get_location_by_id(location_id)
        if not existing_loc:
            qr_file = generate_location_qr(location_id, asset_id, facility_name)
            db.insert_location(location_id, facility_type, facility_name, platform_area, asset_id, qr_file)

        # Generate unique report ID
        report_id = generate_report_id()

        # Securely save uploaded photograph
        ext = file.filename.rsplit(".", 1)[1].lower()
        safe_photo_name = f"{report_id}_{uuid.uuid4().hex[:6]}.{ext}"
        photo_save_path = Config.UPLOAD_FOLDER / safe_photo_name
        file.save(photo_save_path)
        photo_db_path = f"uploads/{safe_photo_name}"

        # 1. AI Computer Vision Pipeline
        ai_res = classify_infrastructure_image(str(photo_save_path), reported_category)

        # 2. Duplicate Detection
        is_dup, parent_rep_id, dup_candidates = find_potential_duplicates(
            location_id, reported_category, description, current_report_id=report_id
        )

        # 3. Transparent Priority Engine
        priority_info = calculate_priority(
            category=reported_category,
            severity=severity,
            duplicate_count=len(dup_candidates)
        )
        assigned_priority = priority_info["priority"]

        # 4. Insert Report into SQLite
        db.insert_report(
            report_id=report_id,
            location_id=location_id,
            facility_type=facility_type,
            facility_name=facility_name,
            platform_area=platform_area,
            asset_id=asset_id,
            reported_category=reported_category,
            severity=severity,
            description=description,
            photo_path=photo_db_path,
            priority=assigned_priority,
            status="Pending",
            is_duplicate=1 if is_dup else 0,
            duplicate_of=parent_rep_id
        )

        # 5. Insert AI Prediction Record
        db.insert_ai_prediction(
            report_id=report_id,
            predicted_category=ai_res["predicted_category"],
            confidence=ai_res["confidence"],
            is_uncertain=1 if ai_res["is_uncertain"] else 0,
            top_features=ai_res["top_features"]
        )

        flash("Your report has been successfully registered! Station maintenance dispatched.", "success")
        return redirect(url_for("report_confirmation", report_id=report_id))

    # GET Request: Prefill if location_id is supplied in QR query param
    location_id_query = request.args.get("location_id", "").strip().upper()
    location = None
    if location_id_query:
        location = db.get_location_by_id(location_id_query)

    all_locations = db.get_all_locations()

    return render_template(
        "report.html",
        location=location,
        location_id_query=location_id_query,
        all_locations=all_locations,
        categories=Config.CATEGORIES
    )

@app.route("/confirmation/<report_id>")
def report_confirmation(report_id):
    """Post-submission confirmation screen with ticket details."""
    report = db.get_report_by_id(report_id)
    if not report:
        flash("Report not found.", "danger")
        return redirect(url_for("index"))
    return render_template("confirmation.html", report=report)

@app.route("/track")
def track_report():
    """Public passenger issue tracking screen."""
    search_id = request.args.get("report_id", "").strip().upper()
    report = None
    history = []
    if search_id:
        report = db.get_report_by_id(search_id)
        if report:
            history = db.get_maintenance_history(search_id)

    return render_template("track.html", search_id=search_id, report=report, history=history)

# ----------------- Admin Authentication Routes -----------------

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    """Maintenance staff and administrator login."""
    if session.get("admin_user"):
        return redirect(url_for("admin_dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        user = db.verify_admin_user(username, password)
        if user:
            session["admin_user"] = user["username"]
            session["admin_role"] = user["role"]
            flash(f"Welcome back, {user['username']}! Signed into Maintenance Console.", "success")
            next_url = request.args.get("next")
            return redirect(next_url or url_for("admin_dashboard"))
        else:
            flash("Invalid username or password. Please try again or contact your administrator.", "danger")

    return render_template("admin_login.html")

@app.route("/admin/logout")
def admin_logout():
    """Sign out administrator session."""
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("admin_login"))

# ----------------- Admin Maintenance Operations -----------------

@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    """Comprehensive maintenance operations command center."""
    status_filter = request.args.get("status", "All")
    priority_filter = request.args.get("priority", "All")
    category_filter = request.args.get("category", "All")
    facility_filter = request.args.get("facility_type", "All")
    search_query = request.args.get("search", "").strip()

    reports = db.get_reports_filtered(
        status=status_filter,
        priority=priority_filter,
        category=category_filter,
        facility_type=facility_filter,
        search=search_query
    )

    summary = db.get_dashboard_summary()

    current_filters = {
        "status": status_filter,
        "priority": priority_filter,
        "category": category_filter,
        "facility_type": facility_filter,
        "search": search_query
    }

    return render_template(
        "admin_dashboard.html",
        reports=reports,
        summary=summary,
        categories=Config.CATEGORIES,
        current_filters=current_filters
    )

@app.route("/admin/report/<report_id>/update-status", methods=["POST"])
@admin_required
def admin_update_report(report_id):
    """Update report workflow status, notes, priority, category override, and after-photo."""
    new_status = request.form.get("status", "").strip()
    new_priority = request.form.get("priority", "").strip()
    new_category = request.form.get("category", "").strip()
    notes = request.form.get("notes", "").strip()
    admin_name = session.get("admin_user", "Admin")

    after_photo_db_path = None
    if "after_photo" in request.files:
        after_file = request.files["after_photo"]
        if after_file and after_file.filename != "" and allowed_file(after_file.filename):
            ext = after_file.filename.rsplit(".", 1)[1].lower()
            safe_name = f"after_{report_id}_{uuid.uuid4().hex[:6]}.{ext}"
            save_path = Config.UPLOAD_FOLDER / safe_name
            after_file.save(save_path)
            after_photo_db_path = f"uploads/{safe_name}"

    # Update status & history
    if new_status:
        db.update_report_status(
            report_id=report_id,
            new_status=new_status,
            notes=notes,
            updated_by=admin_name,
            after_photo_path=after_photo_db_path
        )

    # Update priority and category override
    db.update_report_priority_and_category(
        report_id=report_id,
        new_priority=new_priority,
        new_category=new_category
    )

    flash(f"Report {report_id} updated successfully: Status={new_status}, Priority={new_priority}.", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/locations")
@admin_required
def admin_locations():
    """Location & QR Code Asset Manager."""
    locations = db.get_all_locations()
    return render_template(
        "admin_locations.html",
        locations=locations,
        base_url=Config.APP_BASE_URL
    )

@app.route("/admin/locations/new", methods=["POST"])
@admin_required
def admin_new_location():
    """Register a new transit location and generate a high-contrast QR code."""
    location_id = request.form.get("location_id", "").strip().upper()
    facility_type = request.form.get("facility_type", "railway").strip().lower()
    facility_name = request.form.get("facility_name", "").strip()
    platform_area = request.form.get("platform_area", "").strip()
    asset_id = request.form.get("asset_id", "").strip()

    if not location_id or not facility_name or not platform_area or not asset_id:
        flash("Please provide all location details.", "danger")
        return redirect(url_for("admin_locations"))

    existing = db.get_location_by_id(location_id)
    if existing:
        flash(f"Location ID '{location_id}' is already registered.", "warning")
        return redirect(url_for("admin_locations"))

    # Generate QR PNG
    qr_filename = generate_location_qr(location_id, asset_id, facility_name)

    # Store in SQLite
    db.insert_location(location_id, facility_type, facility_name, platform_area, asset_id, qr_filename)

    flash(f"Location {location_id} registered and QR code generated!", "success")
    return redirect(url_for("admin_locations"))

@app.route("/admin/locations/download-qr/<location_id>")
@admin_required
def admin_download_qr(location_id):
    """Download location QR code PNG for printing."""
    loc = db.get_location_by_id(location_id)
    if not loc or not loc["qr_filename"]:
        flash("QR Code file not found.", "danger")
        return redirect(url_for("admin_locations"))
    return send_from_directory(Config.QR_FOLDER, loc["qr_filename"], as_attachment=True)

@app.route("/admin/water-conservation")
@admin_required
def admin_water_conservation():
    """Dedicated water conservation surveillance dashboard."""
    water_data = get_water_conservation_data()
    return render_template("admin_water.html", data=water_data)

@app.route("/admin/model-eval")
@admin_required
def admin_model_eval():
    """AI Model accuracy, confusion matrix, and performance metrics."""
    eval_file = Path(__file__).parent / "eval_results.json"
    eval_data = None
    if eval_file.exists():
        try:
            with open(eval_file, "r") as f:
                eval_data = json.load(f)
        except Exception as e:
            print(f"Error loading eval results: {e}")

    return render_template(
        "admin_model_eval.html",
        eval_data=eval_data,
        confidence_threshold=Config.AI_CONFIDENCE_THRESHOLD
    )

@app.route("/admin/model-eval/run", methods=["POST"])
@admin_required
def admin_run_eval():
    """Re-run AI model evaluation on held-out test images."""
    try:
        evaluate_model.run_evaluation()
        flash("AI model evaluation re-executed successfully on held-out test dataset!", "success")
    except Exception as e:
        flash(f"Evaluation failed: {e}", "danger")
    return redirect(url_for("admin_model_eval"))

@app.route("/admin/locations/regenerate-qr", methods=["POST"])
@admin_required
def admin_regenerate_all_qr():
    """Regenerate QR codes for all locations using the current APP_BASE_URL."""
    locations = db.get_all_locations()
    count = 0
    for loc in locations:
        generate_location_qr(
            loc["location_id"],
            asset_name=loc["asset_id"],
            facility_name=loc["facility_name"],
            base_url=Config.APP_BASE_URL
        )
        count += 1
    flash(f"Successfully regenerated {count} QR placards targeting current base URL: {Config.APP_BASE_URL}", "success")
    return redirect(url_for("admin_locations"))

# ----------------- Error Handlers -----------------

@app.errorhandler(404)
def page_not_found(e):
    return render_template("base.html"), 404

@app.errorhandler(413)
def request_entity_too_large(error):
    flash("Uploaded photo exceeds maximum permitted size of 16MB.", "danger")
    return redirect(request.url)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=Config.FLASK_DEBUG)
