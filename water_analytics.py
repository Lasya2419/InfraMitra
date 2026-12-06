"""
Water Conservation Analytics Module for InfraMitra.
Provides transparent estimation of water loss based on standard hydraulic
engineering flow benchmarks and timestamps. Clearly marks all figures as estimated.
"""
from datetime import datetime
import database as db

# Standard hydraulic engineering benchmarks (Litres per hour)
BENCHMARKS = {
    # Minor leak: dripping tap (~30 drips/min to 60 drips/min)
    "Water leakage or dripping taps": {
        "Low": 1.5,       # ~36 litres/day
        "Medium": 4.0,    # ~96 litres/day
        "High": 12.0,     # steady trickle, ~288 litres/day
        "Severe": 25.0    # continuous fast stream
    },
    # Overflowing taps or tanks (6-15 L/min full faucet open)
    "Overflowing taps or water tanks": {
        "Low": 150.0,
        "Medium": 360.0,  # ~6 L/min
        "High": 600.0,    # ~10 L/min
        "Severe": 900.0   # ~15 L/min
    },
    # Pressurized pipe fracture
    "Damaged water pipes": {
        "Low": 50.0,
        "Medium": 200.0,
        "High": 800.0,
        "Severe": 1800.0  # ~30 L/min burst pipe
    },
    # Drainage / pooled water
    "Drainage or waterlogging": {
        "Low": 10.0,
        "Medium": 30.0,
        "High": 100.0,
        "Severe": 300.0
    }
}

def compute_water_loss_estimate(report):
    """
    Compute estimated water loss (in litres) for a specific water-related report.
    Returns:
        dict: {
            'elapsed_hours': float,
            'rate_litres_per_hour': float,
            'estimated_litres_wasted': float,
            'is_resolved': bool,
            'status': str
        }
    """
    category = report["reported_category"]
    severity = report["severity"] or "Medium"
    
    rates = BENCHMARKS.get(category, {})
    rate = rates.get(severity, 2.0)
    
    # Calculate duration
    try:
        created = datetime.strptime(report["created_at"], "%Y-%m-%d %H:%M:%S")
    except Exception:
        # Fallback if format differs
        created = datetime.utcnow()

    if report["status"] == "Resolved" and report["resolved_at"]:
        try:
            end_time = datetime.strptime(report["resolved_at"], "%Y-%m-%d %H:%M:%S")
        except Exception:
            end_time = datetime.utcnow()
    else:
        end_time = datetime.utcnow()

    elapsed_seconds = max((end_time - created).total_seconds(), 60) # minimum 1 minute
    elapsed_hours = elapsed_seconds / 3600.0
    estimated_litres = elapsed_hours * rate

    return {
        "elapsed_hours": round(elapsed_hours, 1),
        "rate_litres_per_hour": rate,
        "estimated_litres_wasted": round(estimated_litres, 1),
        "is_resolved": report["status"] == "Resolved",
        "status": report["status"]
    }

def get_water_conservation_data():
    """
    Aggregate all water reports and compute holistic conservation analytics.
    """
    conn = db.get_db()
    water_categories = (
        'Water leakage or dripping taps',
        'Overflowing taps or water tanks',
        'Damaged water pipes',
        'Drainage or waterlogging'
    )
    
    query = f"""
        SELECT * FROM reports 
        WHERE reported_category IN ({','.join(['?']*len(water_categories))})
        ORDER BY created_at DESC
    """
    reports = conn.execute(query, water_categories).fetchall()
    
    # Compute repeat locations with leakages
    hotspot_query = f"""
        SELECT location_id, facility_name, platform_area, asset_id, 
               COUNT(*) as incident_count,
               SUM(CASE WHEN status != 'Resolved' THEN 1 ELSE 0 END) as active_count
        FROM reports 
        WHERE reported_category IN ({','.join(['?']*len(water_categories))})
        GROUP BY location_id
        HAVING incident_count >= 1
        ORDER BY incident_count DESC
        LIMIT 10
    """
    hotspots = conn.execute(hotspot_query, water_categories).fetchall()
    conn.close()

    total_reported_leaks = len(reports)
    unresolved_leaks = sum(1 for r in reports if r["status"] != "Resolved")
    resolved_leaks = sum(1 for r in reports if r["status"] == "Resolved")
    awaiting_dispatch = sum(1 for r in reports if r["status"] == "Pending")
    
    total_estimated_wasted = 0.0
    total_prevented_after_repair = 0.0
    report_details = []

    for r in reports:
        est = compute_water_loss_estimate(r)
        total_estimated_wasted += est["estimated_litres_wasted"]
        if est["is_resolved"]:
            # If resolved, count potential water saved per day going forward (assumed 24h baseline)
            total_prevented_after_repair += (est["rate_litres_per_hour"] * 24)
            
        report_details.append({
            "report": dict(r),
            "estimate": est
        })

    return {
        "total_reported_leaks": total_reported_leaks,
        "unresolved_leaks": unresolved_leaks,
        "resolved_leaks": resolved_leaks,
        "awaiting_dispatch": awaiting_dispatch,
        "total_estimated_wasted_litres": round(total_estimated_wasted, 1),
        "prevented_daily_litres": round(total_prevented_after_repair, 1),
        "hotspots": [dict(h) for h in hotspots],
        "water_reports": report_details
    }
