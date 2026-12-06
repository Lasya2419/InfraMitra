"""
Duplicate Report Detection & Grouping Module for InfraMitra.
Identifies potential duplicate reports based on location ID, category similarity,
temporal proximity, and optional description token overlap.
Crucially preserves all individual records, timestamps, and images for administrative review.
"""

from datetime import datetime
import re
import database as db

# Related category clusters (e.g., both relate to freshwater plumbing failure)
CATEGORY_CLUSTERS = [
    {"Water leakage or dripping taps", "Overflowing taps or water tanks", "Damaged water pipes"},
    {"Drainage or waterlogging"},
    {"Damaged public facilities"},
    {"Other maintenance problems"}
]

def token_similarity(text1, text2):
    """Simple Jaccard token similarity for passenger descriptions."""
    if not text1 or not text2:
        return 0.0
    words1 = set(re.findall(r"\w+", text1.lower()))
    words2 = set(re.findall(r"\w+", text2.lower()))
    if not words1 or not words2:
        return 0.0
    intersection = len(words1 & words2)
    union = len(words1 | words2)
    return intersection / union if union > 0 else 0.0

def find_potential_duplicates(location_id, category, description="", current_report_id=None, max_age_days=3):
    """
    Search for candidate duplicate complaints for a given location and category.
    Returns:
        tuple: (is_duplicate: bool, parent_report_id: str or None, candidate_list: list)
    """
    conn = db.get_db()
    # Find recent or unresolved reports at the exact same location
    query = """
        SELECT * FROM reports 
        WHERE location_id = ? 
          AND (status != 'Resolved' OR created_at >= datetime('now', ?))
    """
    params = [location_id, f"-{max_age_days} days"]
    if current_report_id:
        query += " AND report_id != ?"
        params.append(current_report_id)
        
    query += " ORDER BY created_at ASC" # Earliest first to find parent
    candidates = conn.execute(query, params).fetchall()
    conn.close()

    matches = []
    parent_report_id = None

    for cand in candidates:
        cand_cat = cand["reported_category"]
        cand_desc = cand["description"] or ""

        # Exact category match
        is_exact_cat = cand_cat == category

        # Cluster match
        is_cluster_cat = False
        for cluster in CATEGORY_CLUSTERS:
            if category in cluster and cand_cat in cluster:
                is_cluster_cat = True
                break

        # Text overlap
        text_sim = token_similarity(description, cand_desc)

        # Duplicate heuristics:
        # 1. Same location + Exact category -> High probability duplicate
        # 2. Same location + Related water category + text similarity > 0.25 -> Moderate duplicate
        score = 0.0
        reasons = []

        if is_exact_cat:
            score += 0.70
            reasons.append("Exact category match at identical asset location")
        elif is_cluster_cat:
            score += 0.40
            reasons.append("Related infrastructure subsystem at same asset location")

        if text_sim > 0.2:
            score += 0.25
            reasons.append(f"Description keyword overlap ({int(text_sim * 100)}%)")

        if cand["status"] != "Resolved":
            score += 0.15
            reasons.append("Previous issue remains currently unresolved in queue")

        if score >= 0.65:
            matches.append({
                "report_id": cand["report_id"],
                "created_at": cand["created_at"],
                "status": cand["status"],
                "priority": cand["priority"],
                "category": cand["reported_category"],
                "confidence_score": round(score, 2),
                "reasons": reasons,
                "photo_path": cand["photo_path"]
            })
            if parent_report_id is None:
                parent_report_id = cand["report_id"]

    is_duplicate = len(matches) > 0
    return is_duplicate, parent_report_id, matches
