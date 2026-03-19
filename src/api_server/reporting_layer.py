from flask import Flask, jsonify, request
from datetime import datetime, timedelta
from collections import defaultdict
import sys
import os

sys.path.insert(0, os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../..")))

from dotenv import load_dotenv
load_dotenv()

app = Flask(__name__)

DATA_LAYER_URL    = os.getenv("DATA_LAYER_URL",
                               "http://localhost:5001")
BACKEND_LAYER_URL = os.getenv("BACKEND_LAYER_URL",
                               "http://localhost:5002")


def get_all_campaigns() -> list:
    """Fetch all campaigns from Data Layer."""
    try:
        import requests as req
        resp = req.get(f"{DATA_LAYER_URL}/campaigns")
        return resp.json().get("campaigns", [])
    except Exception as e:
        print(f"Error fetching campaigns: {e}")
        return []


def get_all_events() -> list:
    """Fetch all events from Backend Layer."""
    try:
        import requests as req
        resp = req.get(f"{BACKEND_LAYER_URL}/events")
        return resp.json().get("events", [])
    except Exception as e:
        print(f"Error fetching events: {e}")
        return []


def calculate_rates(campaign: dict,
                    events: list) -> dict:
    """
    Calculate open rate and click rate
    for a single campaign.
    """
    camp_events = [
        e for e in events
        if e["campaign_id"] == campaign["campaign_id"]
    ]

    total_sent    = campaign.get("total_sent", 0)
    total_opened  = sum(1 for e in camp_events
                        if e["event_type"] == "opened")
    total_clicked = sum(1 for e in camp_events
                        if e["event_type"] == "clicked")
    total_bounced = campaign.get("total_bounced", 0)

    open_rate  = round(
        (total_opened / total_sent * 100), 2
    ) if total_sent > 0 else 0.0

    click_rate = round(
        (total_clicked / total_sent * 100), 2
    ) if total_sent > 0 else 0.0

    bounce_rate = round(
        (total_bounced / campaign.get(
            "total_targets", 1) * 100), 2
    )

    return {
        "campaign_id":   campaign["campaign_id"],
        "campaign_name": campaign["name"],
        "segment":       campaign["segment"],
        "channel":       campaign.get("channel", "email"),
        "status":        campaign["status"],
        "total_targets": campaign.get("total_targets", 0),
        "total_sent":    total_sent,
        "total_opened":  total_opened,
        "total_clicked": total_clicked,
        "total_bounced": total_bounced,
        "open_rate":     open_rate,
        "click_rate":    click_rate,
        "bounce_rate":   bounce_rate,
        "sent_at":       campaign.get("sent_at")
    }


# ─────────────────────────────────────────────
#  HEALTH CHECK
# ─────────────────────────────────────────────
@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "service": "reporting-layer",
        "status":  "healthy",
        "timestamp": datetime.utcnow().isoformat()
    }), 200


# ─────────────────────────────────────────────
#  CAMPAIGN REPORT
# ─────────────────────────────────────────────
@app.route("/reports/campaigns/<campaign_id>",
           methods=["GET"])
def campaign_report(campaign_id):
    """Get detailed report for one campaign."""
    import requests as req

    camp_resp = req.get(
        f"{DATA_LAYER_URL}/campaigns/{campaign_id}"
    )
    if camp_resp.status_code == 404:
        return jsonify({
            "error": "Campaign not found",
            "campaign_id": campaign_id
        }), 404

    campaign = camp_resp.json()
    events   = get_all_events()
    report   = calculate_rates(campaign, events)

    return jsonify(report), 200


# ─────────────────────────────────────────────
#  OPEN RATES — ALL CAMPAIGNS
# ─────────────────────────────────────────────
@app.route("/reports/open-rates", methods=["GET"])
def open_rates():
    """Get open rates for all sent campaigns."""
    campaigns = get_all_campaigns()
    events    = get_all_events()

    sent_campaigns = [
        c for c in campaigns
        if c["status"] == "SENT"
    ]

    if not sent_campaigns:
        return jsonify({
            "message": "No sent campaigns found",
            "campaigns": []
        }), 200

    reports = [
        calculate_rates(c, events)
        for c in sent_campaigns
    ]

    # sort by open rate descending
    reports.sort(
        key=lambda x: x["open_rate"],
        reverse=True
    )

    return jsonify({
        "total_campaigns": len(reports),
        "campaigns": reports
    }), 200


# ─────────────────────────────────────────────
#  CLICK RATES — ALL CAMPAIGNS
# ─────────────────────────────────────────────
@app.route("/reports/click-rates", methods=["GET"])
def click_rates():
    """Get click rates for all sent campaigns."""
    campaigns = get_all_campaigns()
    events    = get_all_events()

    sent_campaigns = [
        c for c in campaigns
        if c["status"] == "SENT"
    ]

    reports = [
        calculate_rates(c, events)
        for c in sent_campaigns
    ]

    reports.sort(
        key=lambda x: x["click_rate"],
        reverse=True
    )

    return jsonify({
        "total_campaigns": len(reports),
        "campaigns": reports
    }), 200


# ─────────────────────────────────────────────
#  TOP CAMPAIGNS — LAST 3 MONTHS
# ─────────────────────────────────────────────
@app.route("/reports/top-campaigns", methods=["GET"])
def top_campaigns():
    """
    Get top 3 performing campaigns
    in last 3 months by open rate.
    """
    campaigns = get_all_campaigns()
    events    = get_all_events()

    three_months_ago = (
        datetime.utcnow() - timedelta(days=90)
    ).isoformat()

    recent_campaigns = [
        c for c in campaigns
        if c["status"] == "SENT"
        and c.get("sent_at", "") >= three_months_ago
    ]

    if not recent_campaigns:
        return jsonify({
            "message": "No campaigns in last 3 months",
            "top_campaigns": []
        }), 200

    reports = [
        calculate_rates(c, events)
        for c in recent_campaigns
    ]

    reports.sort(
        key=lambda x: x["open_rate"],
        reverse=True
    )

    top_3 = reports[:3]

    return jsonify({
        "period": "last 3 months",
        "top_campaigns": top_3
    }), 200


# ─────────────────────────────────────────────
#  CHANNEL PERFORMANCE
# ─────────────────────────────────────────────
@app.route("/reports/channel-performance",
           methods=["GET"])
def channel_performance():
    """
    Compare performance across channels —
    email, sms, whatsapp.
    """
    campaigns = get_all_campaigns()
    events    = get_all_events()

    channel_stats = defaultdict(lambda: {
        "total_campaigns": 0,
        "total_sent":      0,
        "total_opened":    0,
        "total_clicked":   0,
        "total_bounced":   0
    })

    for campaign in campaigns:
        if campaign["status"] != "SENT":
            continue

        channel = campaign.get("channel", "email")
        report  = calculate_rates(campaign, events)

        channel_stats[channel]["total_campaigns"] += 1
        channel_stats[channel]["total_sent"]      += report["total_sent"]
        channel_stats[channel]["total_opened"]    += report["total_opened"]
        channel_stats[channel]["total_clicked"]   += report["total_clicked"]
        channel_stats[channel]["total_bounced"]   += report["total_bounced"]

    result = {}
    for channel, stats in channel_stats.items():
        sent = stats["total_sent"]
        result[channel] = {
            **stats,
            "open_rate": round(
                stats["total_opened"] / sent * 100, 2
            ) if sent > 0 else 0.0,
            "click_rate": round(
                stats["total_clicked"] / sent * 100, 2
            ) if sent > 0 else 0.0
        }

    return jsonify({
        "channel_performance": result
    }), 200


# ─────────────────────────────────────────────
#  RUN
# ─────────────────────────────────────────────
if __name__ == "__main__":
    print("Starting Reporting Layer API on port 5003")
    app.run(host="0.0.0.0", port=5003, debug=True)