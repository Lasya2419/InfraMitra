import io
import re
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import app
import database as db


def test_stage2_flow():
    client = app.test_client()

    print("=== TEST 1: Homepage access ===")
    res = client.get("/")
    assert res.status_code == 200, f"Expected 200, got {res.status_code}"
    assert b"InfraMitra" in res.data
    print("PASS: Homepage accessible and rendered branding.")

    print("\n=== TEST 2: QR Scan URL with prefilled location ===")
    res = client.get("/report?location_id=ST01-P01-T01")
    assert res.status_code == 200
    assert b"ST01-P01-T01" in res.data
    assert b"KSR Central Railway Station" in res.data
    assert b"Verified Location" in res.data
    print("PASS: QR scan location prefill successful.")

    print("\n=== TEST 3: Invalid location ID handling ===")
    res = client.get("/report?location_id=NON-EXISTENT-99")
    assert res.status_code == 200
    assert b"was not found" in res.data
    print("PASS: Non-existent location ID gracefully flagged with friendly warning.")

    print("\n=== TEST 4: Submit valid report with image ===")
    # Create dummy in-memory image
    fake_image = (io.BytesIO(b"fake image data in jpeg format"), "test_leak.jpg")

    post_data = {
        "location_id": "ST01-P01-T01",
        "facility_type": "railway",
        "facility_name": "KSR Central Railway Station",
        "platform_area": "Platform 1 (North End near Coach S3)",
        "asset_id": "Water Tap 01 - Drinking Fountain",
        "reported_category": "Water leakage or dripping taps",
        "severity": "High",
        "description": "Continuous leak at tap joint, pooling near waiting bench.",
        "photo": fake_image
    }

    res = client.post("/report", data=post_data, content_type="multipart/form-data", follow_redirects=True)
    assert res.status_code == 200
    assert b"Report Submitted Successfully" in res.data
    assert b"Water leakage or dripping taps" in res.data

    # Extract report ID from response
    match = re.search(r"IM-\d{8}-[A-F0-9]{4}", res.data.decode("utf-8"))
    assert match, "Report ID not found in confirmation output!"
    report_id = match.group(0)
    print(f"PASS: Report created successfully with ID: {report_id}")

    print("\n=== TEST 5: Verify report stored in SQLite ===")
    saved_report = db.get_report_by_id(report_id)
    assert saved_report is not None
    assert saved_report["location_id"] == "ST01-P01-T01"
    assert saved_report["severity"] == "High"
    assert saved_report["priority"] in ["High", "Urgent"]
    assert saved_report["status"] == "Pending"
    print(f"PASS: SQLite database contains valid row: status={saved_report['status']}, priority={saved_report['priority']}")

    print("\n=== TEST 6: Track report status ===")
    track_res = client.get(f"/track?report_id={report_id}")
    assert track_res.status_code == 200
    assert report_id.encode() in track_res.data
    assert b"Pending" in track_res.data
    print("PASS: Public status tracker successfully retrieved report details.")

    print("\n=== TEST 7: Invalid file upload rejection ===")
    bad_file = (io.BytesIO(b"malicious script"), "exploit.exe")
    bad_post_data = {
        "location_id": "ST01-P01-T01",
        "facility_type": "railway",
        "facility_name": "KSR Central Railway Station",
        "platform_area": "Platform 1",
        "asset_id": "Tap 01",
        "reported_category": "Other maintenance problems",
        "severity": "Low",
        "photo": bad_file
    }
    bad_res = client.post("/report", data=bad_post_data, content_type="multipart/form-data", follow_redirects=True)
    assert b"Invalid image format" in bad_res.data
    print("PASS: Non-image file upload blocked by validation.")

    print("\n>>> ALL STAGE 2 TESTS PASSED PERFECTLY! <<<")


if __name__ == "__main__":
    test_stage2_flow()
