from flask import Flask, jsonify, request
from datetime import datetime
import sys
import os

sys.path.insert(0, os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../..")))

from src.api_server.models import User, Campaign, Template

app = Flask(__name__)

# ── In-memory stores ──────────────────────────
users_db = {}
campaigns_db = {}
templates_db = {}


# ─────────────────────────────────────────────
#  HEALTH CHECK
# ─────────────────────────────────────────────
@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "service": "data-layer",
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat()
    }), 200


# ─────────────────────────────────────────────
#  USER ENDPOINTS
# ─────────────────────────────────────────────
@app.route("/users", methods=["POST"])
def create_user():
    data = request.get_json()

    # validate required fields
    required = ["first_name", "last_name", "email",
                "phone", "city", "state",
                "interests", "health_history", "segment"]

    missing = [f for f in required if f not in data]
    if missing:
        return jsonify({
            "error": "Missing required fields",
            "missing": missing
        }), 422

    # validate email format
    if "@" not in data["email"]:
        return jsonify({
            "error": "Invalid email format"
        }), 422

    # check duplicate email
    for user in users_db.values():
        if user.email == data["email"]:
            return jsonify({
                "error": "Email already exists",
                "email": data["email"]
            }), 409

    user = User(
        first_name=data["first_name"],
        last_name=data["last_name"],
        email=data["email"],
        phone=data["phone"],
        city=data["city"],
        state=data["state"],
        interests=data.get("interests", []),
        health_history=data.get("health_history", []),
        segment=data["segment"],
        preferred_channel=data.get("preferred_channel", "email")
    )

    users_db[user.user_id] = user

    return jsonify(user.to_dict()), 201


@app.route("/users", methods=["GET"])
def get_all_users():
    segment = request.args.get("segment")
    channel = request.args.get("channel")

    users = list(users_db.values())

    if segment:
        users = [u for u in users if u.segment == segment]
    if channel:
        users = [u for u in users
                 if u.preferred_channel == channel]

    return jsonify({
        "users": [u.to_dict() for u in users],
        "total": len(users)
    }), 200


@app.route("/users/<user_id>", methods=["GET"])
def get_user(user_id):
    user = users_db.get(user_id)
    if not user:
        return jsonify({
            "error": "User not found",
            "user_id": user_id
        }), 404
    return jsonify(user.to_dict()), 200


@app.route("/users/<user_id>", methods=["DELETE"])
def delete_user(user_id):
    user = users_db.pop(user_id, None)
    if not user:
        return jsonify({
            "error": "User not found",
            "user_id": user_id
        }), 404
    return jsonify({
        "message": "User deleted",
        "user_id": user_id
    }), 200


# ─────────────────────────────────────────────
#  CAMPAIGN ENDPOINTS
# ─────────────────────────────────────────────
@app.route("/campaigns", methods=["POST"])
def create_campaign():
    data = request.get_json()

    required = ["name", "subject", "segment", "template_id"]
    missing = [f for f in required if f not in data]
    if missing:
        return jsonify({
            "error": "Missing required fields",
            "missing": missing
        }), 422

    campaign = Campaign(
        name=data["name"],
        subject=data["subject"],
        segment=data["segment"],
        template_id=data["template_id"],
        channel=data.get("channel", "email")
    )

    campaigns_db[campaign.campaign_id] = campaign

    return jsonify(campaign.to_dict()), 201


@app.route("/campaigns", methods=["GET"])
def get_all_campaigns():
    status = request.args.get("status")
    segment = request.args.get("segment")

    campaigns = list(campaigns_db.values())

    if status:
        campaigns = [c for c in campaigns
                     if c.status == status]
    if segment:
        campaigns = [c for c in campaigns
                     if c.segment == segment]

    return jsonify({
        "campaigns": [c.to_dict() for c in campaigns],
        "total": len(campaigns)
    }), 200


@app.route("/campaigns/<campaign_id>", methods=["GET"])
def get_campaign(campaign_id):
    campaign = campaigns_db.get(campaign_id)
    if not campaign:
        return jsonify({
            "error": "Campaign not found",
            "campaign_id": campaign_id
        }), 404
    return jsonify(campaign.to_dict()), 200


@app.route("/campaigns/<campaign_id>", methods=["PUT"])
def update_campaign(campaign_id):
    campaign = campaigns_db.get(campaign_id)
    if not campaign:
        return jsonify({
            "error": "Campaign not found",
            "campaign_id": campaign_id
        }), 404

    data = request.get_json()
    allowed = ["status", "total_targets", "total_sent",
               "total_opened", "total_clicked",
               "total_bounced", "sent_at"]

    for field in allowed:
        if field in data:
            setattr(campaign, field, data[field])

    return jsonify(campaign.to_dict()), 200


# ─────────────────────────────────────────────
#  TEMPLATE ENDPOINTS
# ─────────────────────────────────────────────
@app.route("/templates", methods=["POST"])
def create_template():
    data = request.get_json()

    required = ["name", "subject", "segment", "content"]
    missing = [f for f in required if f not in data]
    if missing:
        return jsonify({
            "error": "Missing required fields",
            "missing": missing
        }), 422

    template = Template(
        name=data["name"],
        subject=data["subject"],
        segment=data["segment"],
        content=data["content"],
        channel=data.get("channel", "email")
    )

    templates_db[template.template_id] = template

    return jsonify(template.to_dict()), 201


@app.route("/templates", methods=["GET"])
def get_all_templates():
    segment = request.args.get("segment")
    templates = list(templates_db.values())

    if segment:
        templates = [t for t in templates
                     if t.segment == segment]

    return jsonify({
        "templates": [t.to_dict() for t in templates],
        "total": len(templates)
    }), 200


@app.route("/templates/<template_id>", methods=["GET"])
def get_template(template_id):
    template = templates_db.get(template_id)
    if not template:
        return jsonify({
            "error": "Template not found",
            "template_id": template_id
        }), 404
    return jsonify(template.to_dict()), 200


# ─────────────────────────────────────────────
#  RUN
# ─────────────────────────────────────────────
if __name__ == "__main__":
    print("Starting Data Layer API on port 5001")
    app.run(host="0.0.0.0", port=5001, debug=True)