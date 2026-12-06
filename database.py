import sqlite3
import json
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from config import Config

def get_db():
    conn = sqlite3.connect(Config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()
    
    # 1. Locations table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS locations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        location_id TEXT UNIQUE NOT NULL,
        facility_type TEXT NOT NULL,
        facility_name TEXT NOT NULL,
        platform_area TEXT NOT NULL,
        asset_id TEXT NOT NULL,
        qr_filename TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    # 2. Reports table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        report_id TEXT UNIQUE NOT NULL,
        location_id TEXT NOT NULL,
        facility_type TEXT NOT NULL,
        facility_name TEXT NOT NULL,
        platform_area TEXT NOT NULL,
        asset_id TEXT NOT NULL,
        reported_category TEXT NOT NULL,
        severity TEXT NOT NULL,
        description TEXT,
        photo_path TEXT NOT NULL,
        after_photo_path TEXT,
        priority TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Pending',
        is_duplicate INTEGER DEFAULT 0,
        duplicate_of TEXT,
        notes TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        resolved_at TIMESTAMP,
        FOREIGN KEY (location_id) REFERENCES locations (location_id) ON DELETE RESTRICT
    )
    """)
    
    # Run migration if notes column doesn't exist
    try:
        cursor.execute("ALTER TABLE reports ADD COLUMN notes TEXT")
    except sqlite3.OperationalError:
        pass # Column already exists
    
    # 3. AI Predictions table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ai_predictions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        report_id TEXT UNIQUE NOT NULL,
        predicted_category TEXT NOT NULL,
        confidence REAL NOT NULL,
        is_uncertain INTEGER DEFAULT 0,
        top_features TEXT,
        admin_override TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (report_id) REFERENCES reports (report_id) ON DELETE CASCADE
    )
    """)
    
    # 4. Maintenance Logs table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS maintenance_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        report_id TEXT NOT NULL,
        previous_status TEXT NOT NULL,
        new_status TEXT NOT NULL,
        notes TEXT,
        updated_by TEXT NOT NULL,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (report_id) REFERENCES reports (report_id) ON DELETE CASCADE
    )
    """)
    
    # 5. Admin Users table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS admin_users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT DEFAULT 'admin',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    # Indexes for fast querying & dashboard lookups
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_reports_location ON reports(location_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_reports_status ON reports(status)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_reports_priority ON reports(priority)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_reports_created ON reports(created_at)")
    
    conn.commit()
    conn.close()

# ----------------- Location Operations -----------------

def get_location_by_id(location_id):
    conn = get_db()
    location = conn.execute("SELECT * FROM locations WHERE location_id = ?", (location_id.strip(),)).fetchone()
    conn.close()
    return location

def get_all_locations():
    conn = get_db()
    locations = conn.execute("SELECT * FROM locations ORDER BY created_at DESC").fetchall()
    conn.close()
    return locations

def insert_location(location_id, facility_type, facility_name, platform_area, asset_id, qr_filename):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO locations (location_id, facility_type, facility_name, platform_area, asset_id, qr_filename)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (location_id.strip().upper(), facility_type, facility_name, platform_area, asset_id, qr_filename))
    conn.commit()
    conn.close()

# ----------------- Report Operations -----------------

def insert_report(report_id, location_id, facility_type, facility_name, platform_area, asset_id,
                  reported_category, severity, description, photo_path, priority,
                  status='Pending', is_duplicate=0, duplicate_of=None):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO reports (
            report_id, location_id, facility_type, facility_name, platform_area, asset_id,
            reported_category, severity, description, photo_path, priority,
            status, is_duplicate, duplicate_of
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        report_id, location_id, facility_type, facility_name, platform_area, asset_id,
        reported_category, severity, description, photo_path, priority,
        status, is_duplicate, duplicate_of
    ))
    conn.commit()
    conn.close()

def get_report_by_id(report_id):
    conn = get_db()
    query = """
        SELECT r.*, 
               ai.predicted_category, ai.confidence, ai.is_uncertain, ai.top_features, ai.admin_override
        FROM reports r
        LEFT JOIN ai_predictions ai ON r.report_id = ai.report_id
        WHERE r.report_id = ?
    """
    report = conn.execute(query, (report_id,)).fetchone()
    conn.close()
    return dict(report) if report else None

def get_reports_filtered(status=None, priority=None, category=None, facility_type=None, search=None):
    conn = get_db()
    query = """
        SELECT r.*, 
               ai.predicted_category, ai.confidence, ai.is_uncertain, ai.admin_override
        FROM reports r
        LEFT JOIN ai_predictions ai ON r.report_id = ai.report_id
        WHERE 1=1
    """
    params = []
    
    if status and status != "All":
        query += " AND r.status = ?"
        params.append(status)
    if priority and priority != "All":
        query += " AND r.priority = ?"
        params.append(priority)
    if category and category != "All":
        query += " AND r.reported_category = ?"
        params.append(category)
    if facility_type and facility_type != "All":
        query += " AND r.facility_type = ?"
        params.append(facility_type)
    if search:
        search_like = f"%{search.strip()}%"
        query += " AND (r.report_id LIKE ? OR r.location_id LIKE ? OR r.facility_name LIKE ? OR r.description LIKE ?)"
        params.extend([search_like, search_like, search_like, search_like])
        
    query += " ORDER BY r.created_at DESC"
    reports = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in reports]

def update_report_status(report_id, new_status, notes="", updated_by="Admin", after_photo_path=None):
    conn = get_db()
    cursor = conn.cursor()
    
    current = cursor.execute("SELECT status FROM reports WHERE report_id = ?", (report_id,)).fetchone()
    if not current:
        conn.close()
        return False
        
    prev_status = current["status"]
    resolved_at = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S") if new_status == "Resolved" else None
    
    if after_photo_path:
        cursor.execute("""
            UPDATE reports 
            SET status = ?, notes = ?, resolved_at = COALESCE(?, resolved_at), after_photo_path = ?
            WHERE report_id = ?
        """, (new_status, notes, resolved_at, after_photo_path, report_id))
    else:
        cursor.execute("""
            UPDATE reports 
            SET status = ?, notes = ?, resolved_at = COALESCE(?, resolved_at)
            WHERE report_id = ?
        """, (new_status, notes, resolved_at, report_id))
        
    # Append to maintenance history log
    cursor.execute("""
        INSERT INTO maintenance_logs (report_id, previous_status, new_status, notes, updated_by)
        VALUES (?, ?, ?, ?, ?)
    """, (report_id, prev_status, new_status, notes, updated_by))
    
    conn.commit()
    conn.close()
    return True

def update_report_priority_and_category(report_id, new_priority=None, new_category=None, admin_override_note=None):
    conn = get_db()
    cursor = conn.cursor()
    
    if new_priority:
        cursor.execute("UPDATE reports SET priority = ? WHERE report_id = ?", (new_priority, report_id))
        
    if new_category:
        cursor.execute("UPDATE reports SET reported_category = ? WHERE report_id = ?", (new_category, report_id))
        cursor.execute("""
            UPDATE ai_predictions 
            SET admin_override = ? 
            WHERE report_id = ?
        """, (new_category, report_id))
        
    conn.commit()
    conn.close()

def get_maintenance_history(report_id):
    conn = get_db()
    history = conn.execute("""
        SELECT * FROM maintenance_logs 
        WHERE report_id = ? 
        ORDER BY updated_at DESC
    """, (report_id,)).fetchall()
    conn.close()
    return history

def get_duplicates_for_report(location_id, category, current_report_id=None):
    conn = get_db()
    query = """
        SELECT report_id, created_at, status, priority, severity, description, photo_path
        FROM reports 
        WHERE location_id = ? 
          AND reported_category = ?
          AND (status != 'Resolved' OR created_at >= datetime('now', '-7 days'))
    """
    params = [location_id, category]
    if current_report_id:
        query += " AND report_id != ?"
        params.append(current_report_id)
        
    query += " ORDER BY created_at DESC"
    duplicates = conn.execute(query, params).fetchall()
    conn.close()
    return duplicates

# ----------------- AI Prediction Operations -----------------

def insert_ai_prediction(report_id, predicted_category, confidence, is_uncertain, top_features=None):
    conn = get_db()
    cursor = conn.cursor()
    features_json = json.dumps(top_features) if top_features else "{}"
    cursor.execute("""
        INSERT INTO ai_predictions (report_id, predicted_category, confidence, is_uncertain, top_features)
        VALUES (?, ?, ?, ?, ?)
    """, (report_id, predicted_category, confidence, is_uncertain, features_json))
    conn.commit()
    conn.close()

# ----------------- Dashboard Analytics Operations -----------------

def get_dashboard_summary():
    conn = get_db()
    total = conn.execute("SELECT COUNT(*) FROM reports").fetchone()[0]
    pending = conn.execute("SELECT COUNT(*) FROM reports WHERE status = 'Pending'").fetchone()[0]
    in_progress = conn.execute("SELECT COUNT(*) FROM reports WHERE status = 'In Progress'").fetchone()[0]
    resolved = conn.execute("SELECT COUNT(*) FROM reports WHERE status = 'Resolved'").fetchone()[0]
    urgent_high = conn.execute("SELECT COUNT(*) FROM reports WHERE priority IN ('High', 'Urgent') AND status != 'Resolved'").fetchone()[0]
    
    water_keywords = ('%leak%', '%overflow%', '%pipe%', '%drain%')
    water_total = conn.execute("""
        SELECT COUNT(*) FROM reports 
        WHERE reported_category IN (
            'Water leakage or dripping taps',
            'Overflowing taps or water tanks',
            'Damaged water pipes',
            'Drainage or waterlogging'
        )
    """).fetchone()[0]
    
    water_unresolved = conn.execute("""
        SELECT COUNT(*) FROM reports 
        WHERE reported_category IN (
            'Water leakage or dripping taps',
            'Overflowing taps or water tanks',
            'Damaged water pipes',
            'Drainage or waterlogging'
        ) AND status != 'Resolved'
    """).fetchone()[0]
    
    # Reports by category
    categories_stat = conn.execute("""
        SELECT reported_category, COUNT(*) as count 
        FROM reports 
        GROUP BY reported_category
    """).fetchall()
    
    # Reports by status
    status_stat = conn.execute("""
        SELECT status, COUNT(*) as count 
        FROM reports 
        GROUP BY status
    """).fetchall()
    
    # Top 5 most reported locations
    top_locations = conn.execute("""
        SELECT location_id, facility_name, platform_area, asset_id, COUNT(*) as report_count
        FROM reports
        GROUP BY location_id
        ORDER BY report_count DESC
        LIMIT 5
    """).fetchall()
    
    conn.close()
    
    return {
        "total": total,
        "pending": pending,
        "in_progress": in_progress,
        "resolved": resolved,
        "urgent_high": urgent_high,
        "water_total": water_total,
        "water_unresolved": water_unresolved,
        "categories_stat": [dict(r) for r in categories_stat],
        "status_stat": [dict(r) for r in status_stat],
        "top_locations": [dict(r) for r in top_locations]
    }

# ----------------- Admin Authentication Operations -----------------

def create_admin_user(username, password, role="admin"):
    conn = get_db()
    cursor = conn.cursor()
    password_hash = generate_password_hash(password)
    try:
        cursor.execute("""
            INSERT INTO admin_users (username, password_hash, role)
            VALUES (?, ?, ?)
        """, (username.strip().lower(), password_hash, role))
        conn.commit()
        success = True
    except sqlite3.IntegrityError:
        success = False
    finally:
        conn.close()
    return success

def verify_admin_user(username, password):
    conn = get_db()
    user = conn.execute("SELECT * FROM admin_users WHERE username = ?", (username.strip().lower(),)).fetchone()
    conn.close()
    if user and check_password_hash(user["password_hash"], password):
        return user
    return None
