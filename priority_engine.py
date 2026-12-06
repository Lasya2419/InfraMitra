"""
Transparent Priority Assignment Engine for InfraMitra.
Evaluates multi-factor infrastructure urgency based on category, severity,
potential water loss, passenger risk, duplicate report density, and elapsed time.
"""

from datetime import datetime

# Base points by problem category
CATEGORY_WEIGHTS = {
    "Overflowing taps or water tanks": 40,  # Massive immediate water wastage
    "Damaged water pipes": 38,             # Structural & platform flooding risk
    "Water leakage or dripping taps": 25,   # Continuous resource wastage
    "Drainage or waterlogging": 22,         # Slip hazard & hygiene risk
    "Damaged public facilities": 15,       # Commuter inconvenience
    "Other maintenance problems": 10       # General maintenance
}

# Points by observed severity
SEVERITY_WEIGHTS = {
    "Severe": 35,
    "High": 25,
    "Medium": 15,
    "Low": 5
}

def calculate_priority(category, severity="Medium", duplicate_count=0, created_at_str=None):
    """
    Compute multi-factor priority score and assign a transparent level.
    Returns:
        dict: {
            'priority': 'Low' | 'Medium' | 'High' | 'Urgent',
            'score': int,
            'breakdown': list of strings
        }
    """
    cat_score = CATEGORY_WEIGHTS.get(category, 15)
    sev_score = SEVERITY_WEIGHTS.get(severity, 15)
    
    breakdown = [
        f"Category Impact ({category}): +{cat_score} pts",
        f"Observed Severity ({severity}): +{sev_score} pts"
    ]
    
    total_score = cat_score + sev_score

    # Duplicate / Hotspot Escalation
    if duplicate_count >= 3:
        dup_score = 25
        breakdown.append(f"High Duplicate Volume ({duplicate_count} active reports): +{dup_score} pts")
        total_score += dup_score
    elif duplicate_count >= 1:
        dup_score = 12
        breakdown.append(f"Multiple Commuter Reports ({duplicate_count} reports): +{dup_score} pts")
        total_score += dup_score

    # Time Escalation (if existing report is aging without resolution)
    if created_at_str:
        try:
            created = datetime.strptime(created_at_str, "%Y-%m-%d %H:%M:%S")
            elapsed_hours = (datetime.utcnow() - created).total_seconds() / 3600.0
            if elapsed_hours > 48:
                breakdown.append(f"Unresolved Escalation (>48h): +20 pts")
                total_score += 20
            elif elapsed_hours > 24:
                breakdown.append(f"Unresolved Escalation (>24h): +10 pts")
                total_score += 10
        except Exception:
            pass

    # Threshold Mapping
    if total_score >= 70:
        priority = "Urgent"
    elif total_score >= 50:
        priority = "High"
    elif total_score >= 30:
        priority = "Medium"
    else:
        priority = "Low"

    return {
        "priority": priority,
        "score": total_score,
        "breakdown": breakdown,
        "recommendation_text": f"Score {total_score}/100 -> {priority}"
    }
