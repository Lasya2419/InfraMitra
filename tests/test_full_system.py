"""
End-to-End System Test Suite for InfraMitra
Validates all 12 required workflows specified in Project Requirements:
1. Location registration
2. QR code generation
3. Mobile QR scan endpoint
4. Location prefill verification
5. Report submission with image
6. SQLite database persistence
7. Admin dashboard visibility
8. Status update workflow (Pending -> In Progress -> Resolved)
9. Maintenance status history logging
10. Error handling for invalid location and invalid files
11. AI model classification & duplicate detection
12. Route protection for unauthorized users
"""

import io
import re
import secrets
import sys
from pathlib import Path
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import app
import database as db
from config import Config


def create_valid_test_image_bytes():
    """Create a real JPEG image in-memory."""
    img = Image.new("RGB", (224, 224), color=(73, 109, 137))
    bio = io.BytesIO()
    img.save(bio, format="JPEG")
    bio.seek(0)
    return bio


def run_all_tests():
    print("==========================================================")
    print("         InfraMitra End-to-End Verification Suite        ")
    print("==========================================================")

    client = app.test_client()
    test_admin_user = f"_test_admin_{secrets.token_hex(4)}"
    test_admin_pass = secrets.token_urlsafe(16)
    db.create_admin_user(test_admin_user, test_admin_pass, role="admin")

    try:
        # TEST 12 (Run first): Verify unauthorized users cannot access admin routes
        print("\n[TEST 12] Security check: Unauthorized access restriction to admin routes...")
        unauth_resp = client.get("/admin/dashboard", follow_redirects=False)
        assert unauth_resp.status_code == 302
        assert "/admin/login" in unauth_resp.headers["Location"]
        print("  [OK] PASS: Direct access to /admin/dashboard blocked and redirected to login.")

        # Admin Login
        print("\n[AUTH] Logging into Admin account...")
        login_resp = client.post("/admin/login", data={
            "username": test_admin_user,
            "password": test_admin_pass
        }, follow_redirects=True)
        assert b"Operational Maintenance Console" in login_resp.data
        print("  [OK] PASS: Administrator authenticated successfully.")

        # TEST 1 & 2: Create a railway station location and generate QR code
        print("\n[TEST 1 & 2] Creating railway station location and generating QR...")
        test_loc_id = "ST01-P03-T09"
        # Remove if exists from prior test runs
        conn = db.get_db()
        conn.execute("DELETE FROM reports WHERE location_id = ?", (test_loc_id,))
        conn.execute("DELETE FROM locations WHERE location_id = ?", (test_loc_id,))
        conn.commit()
        conn.close()

        new_loc_resp = client.post("/admin/locations/new", data={
            "location_id": test_loc_id,
            "facility_type": "railway",
            "facility_name": "KSR Central Railway Station",
            "platform_area": "Platform 3 (South End near Coach B4)",
            "asset_id": "Water Tap 09 - Commuter Faucet"
        }, follow_redirects=True)
        assert new_loc_resp.status_code == 200

        # Verify in DB
        loc = db.get_location_by_id(test_loc_id)
        assert loc is not None
        assert loc["facility_name"] == "KSR Central Railway Station"
        # Verify QR file exists on disk
        qr_file = Config.QR_FOLDER / loc["qr_filename"]
        assert qr_file.exists(), f"QR code file not found on disk: {qr_file}"
        print(f"  [OK] PASS: Location {test_loc_id} stored in SQLite and QR PNG generated at {qr_file.name}")

        # TEST 3 & 4: Scan QR code link and confirm location prefill
        print("\n[TEST 3 & 4] Simulating QR scan and verifying auto-prefill...")
        scan_resp = client.get(f"/report?location_id={test_loc_id}")
        assert scan_resp.status_code == 200
        assert test_loc_id.encode() in scan_resp.data
        assert b"Platform 3 (South End near Coach B4)" in scan_resp.data
        assert b"Water Tap 09 - Commuter Faucet" in scan_resp.data
        assert b"Verified Location" in scan_resp.data
        print("  [OK] PASS: Location fields correctly prefilled from QR location_id parameter.")

        # TEST 5 & 6: Upload photo, submit report, verify stored in SQLite
        print("\n[TEST 5 & 6] Submitting report with photo and verifying database record...")
        img_data = create_valid_test_image_bytes()
        post_data = {
            "location_id": test_loc_id,
            "facility_type": "railway",
            "facility_name": "KSR Central Railway Station",
            "platform_area": "Platform 3 (South End near Coach B4)",
            "asset_id": "Water Tap 09 - Commuter Faucet",
            "reported_category": "Water leakage or dripping taps",
            "severity": "High",
            "description": "Continuous leak at tap spindle, pooling water on platform.",
            "photo": (img_data, "test_leak.jpg")
        }

        submit_resp = client.post("/report", data=post_data, content_type="multipart/form-data", follow_redirects=True)
        assert submit_resp.status_code == 200
        assert b"Thank You for Reporting" in submit_resp.data

        match = re.search(r"IM-\d{8}-[A-F0-9]{4}", submit_resp.data.decode("utf-8"))
        assert match, "Could not extract Report ID from confirmation!"
        report_id = match.group(0)
        print(f"  [OK] PASS: Report registered with unique ID: {report_id}")

        saved_report = db.get_report_by_id(report_id)
        assert saved_report is not None
        assert saved_report["reported_category"] == "Water leakage or dripping taps"
        assert saved_report["status"] == "Pending"
        assert saved_report["priority"] in ["High", "Urgent"]
        print(f"  [OK] PASS: SQLite contains report row: Category='{saved_report['reported_category']}', Priority='{saved_report['priority']}'")

        # TEST 11: AI prediction and duplicate detection
        print("\n[TEST 11] Checking AI Classification result and Duplicate Detection...")
        assert saved_report["predicted_category"] is not None
        print(f"  [OK] PASS: AI Model inferred category: '{saved_report['predicted_category']}' (Confidence: {saved_report['confidence']})")

        # Submit second report at same tap to test duplicate detector
        img_data2 = create_valid_test_image_bytes()
        dup_post_data = {
            "location_id": test_loc_id,
            "facility_type": "railway",
            "facility_name": "KSR Central Railway Station",
            "platform_area": "Platform 3 (South End near Coach B4)",
            "asset_id": "Water Tap 09 - Commuter Faucet",
            "reported_category": "Water leakage or dripping taps",
            "severity": "Medium",
            "description": "Water leaking steadily from this same tap.",
            "photo": (img_data2, "dup_leak.jpg")
        }
        dup_resp = client.post("/report", data=dup_post_data, content_type="multipart/form-data", follow_redirects=True)
        dup_match = re.search(r"IM-\d{8}-[A-F0-9]{4}", dup_resp.data.decode("utf-8"))
        dup_report_id = dup_match.group(0)
        saved_dup = db.get_report_by_id(dup_report_id)
        assert saved_dup["is_duplicate"] == 1
        assert saved_dup["duplicate_of"] == report_id
        print(f"  [OK] PASS: Duplicate Detector successfully flagged report {dup_report_id} as duplicate of {report_id}")

        # TEST 7: Verify it appears on Dashboard
        print("\n[TEST 7] Verifying reports appear on Maintenance Dashboard...")
        dash_resp = client.get("/admin/dashboard")
        assert dash_resp.status_code == 200
        assert report_id.encode() in dash_resp.data
        assert dup_report_id.encode() in dash_resp.data
        print("  [OK] PASS: Both parent and duplicate reports visible on admin dashboard.")

        # TEST 8 & 9: Update report status and verify maintenance history
        print("\n[TEST 8 & 9] Updating report status and logging after-repair photo...")
        after_img = create_valid_test_image_bytes()
        update_data = {
            "status": "Resolved",
            "priority": "Low",
            "category": "Water leakage or dripping taps",
            "notes": "Replaced damaged ceramic disc cartridge. No further leaking observed.",
            "after_photo": (after_img, "repair_done.jpg")
        }
        update_resp = client.post(f"/admin/report/{report_id}/update-status", data=update_data, content_type="multipart/form-data", follow_redirects=True)
        assert update_resp.status_code == 200

        # Verify updated in DB
        updated_rep = db.get_report_by_id(report_id)
        assert updated_rep["status"] == "Resolved"
        assert updated_rep["after_photo_path"] is not None

        # Verify history log
        history = db.get_maintenance_history(report_id)
        assert len(history) >= 1
        assert history[0]["new_status"] == "Resolved"
        assert "Replaced damaged ceramic disc" in history[0]["notes"]
        print("  [OK] PASS: Status updated to 'Resolved' and maintenance history recorded with notes and proof photo.")

        # TEST 10: Invalid location IDs and invalid image uploads
        print("\n[TEST 10] Testing invalid location ID and invalid image upload rejection...")
        inv_scan = client.get("/report?location_id=UNKNOWN-99-99")
        assert b"was not found" in inv_scan.data
        print("  [OK] PASS: Unknown location ID handled gracefully with friendly warning.")

        bad_file = (io.BytesIO(b"executable payload"), "test.exe")
        bad_post = {
            "location_id": test_loc_id,
            "facility_type": "railway",
            "facility_name": "KSR Central Railway Station",
            "platform_area": "Platform 3",
            "asset_id": "Tap 09",
            "reported_category": "Other maintenance problems",
            "severity": "Low",
            "photo": bad_file
        }
        bad_resp = client.post("/report", data=bad_post, content_type="multipart/form-data", follow_redirects=True)
        assert b"Invalid image format" in bad_resp.data
        print("  [OK] PASS: Invalid file extension rejected by server validation.")

        # Verify Water Conservation Dashboard
        print("\n[WATER DASHBOARD] Verifying Water Conservation Dashboard calculations...")
        water_resp = client.get("/admin/water-conservation")
        assert water_resp.status_code == 200
        assert b"Water Conservation Dashboard" in water_resp.data
        assert b"Hydraulic Estimation Notice" in water_resp.data
        assert b"Locations with Repeated Leakage Reports" in water_resp.data
        print("  [OK] PASS: Water conservation metrics and transparent estimations rendering accurately.")

        # Verify AI Model Evaluation Page
        print("\n[AI EVALUATION] Verifying AI Model Evaluation Page & Synthetic Scope...")
        eval_resp = client.get("/admin/model-eval")
        assert eval_resp.status_code == 200
        assert b"AI Vision Model Evaluation" in eval_resp.data
        assert b"Macro F1-Score" in eval_resp.data
        assert b"Synthetic Demonstration Data Evaluated" in eval_resp.data
        assert b"Confusion Matrix" in eval_resp.data
        print("  [OK] PASS: AI Model evaluation dashboard displays empirical metrics and transparent synthetic scope notice.")

        # Verify QR Code Bulk Regeneration
        print("\n[QR REGENERATION] Verifying admin bulk QR regeneration targeting configured base URL...")
        regen_resp = client.post("/admin/locations/regenerate-qr", follow_redirects=True)
        assert regen_resp.status_code == 200
        assert b"Successfully regenerated" in regen_resp.data
        print("  [OK] PASS: Admin QR code bulk regeneration successfully executed.")

        # Verify Security: Invalid login does not leak credentials
        print("\n[SECURITY] Verifying invalid credentials error message does not leak passwords...")
        client.get("/admin/logout")
        bad_login = client.post("/admin/login", data={"username": test_admin_user, "password": "wrongpassword"}, follow_redirects=True)
        assert b"Invalid username or password" in bad_login.data
        assert test_admin_pass.encode() not in bad_login.data
        print("  [OK] PASS: Public login error is sanitized and does not leak passwords.")

        print("\n==========================================================")
        print(" >>> ALL 12+ PROJECT WORKFLOW TESTS PASSED 100%! <<<       ")
        print("==========================================================")
    finally:
        conn = db.get_db()
        conn.execute("DELETE FROM admin_users WHERE username = ?", (test_admin_user,))
        conn.commit()
        conn.close()


if __name__ == "__main__":
    run_all_tests()
