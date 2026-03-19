from flask import Flask, jsonify, request
from datetime import datetime
import sys
import os
import json
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

sys.path.insert(0, os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../..")))

from src.api_server.models import CampaignEvent
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

# ── In-memory event store ──────────────────────
events_db = {}

# ── Config from .env ───────────────────────────
KAFKA_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS",
                           "localhost:9092")
MAILHOG_HOST  = os.getenv("MAILHOG_SMTP_HOST",
                           "localhost")
MAILHOG_PORT  = int(os.getenv("MAILHOG_SMTP_PORT",
                               "1025"))
DATA_LAYER_URL = os.getenv("DATA_LAYER_URL",
                            "http://localhost:5001")


def publish_to_kafka(topic: str, message: dict):
    """
    Publish event to Kafka topic.
    Falls back gracefully if Kafka not running.
    """
    try:
        from confluent_kafka import Producer
        producer = Producer({
            "bootstrap.servers": KAFKA_SERVERS
        })
        producer.produce(
            topic,
            value=json.dumps(message).encode("utf-8")
        )
        producer.flush()
        print(f"Published to Kafka topic {topic}: "
              f"{message}")
        return True
    except Exception as e:
        print(f"Kafka not available — skipping: {e}")
        return False


def send_email_via_mailhog(to_email: str,
                            subject: str,
                            content: str):
    """
    Send email via MailHog mock SMTP server.
    Falls back gracefully if MailHog not running.
    """
    try:
        msg = MIMEMultipart()
        msg["From"]    = "campaigns@helixqa.com"
        msg["To"]      = to_email
        msg["Subject"] = subject

        msg.attach(MIMEText(content, "html"))

        with smtplib.SMTP(MAILHOG_HOST,
                          MAILHOG_PORT) as server:
            server.sendmail(
                "campaigns@helixqa.com",
                to_email,
                msg.as_string()
            )
        print(f"Email sent to {to_email}")
        return True
    except Exception as e:
        print(f"MailHog not available — skipping: {e}")
        return False


# ─────────────────────────────────────────────
#  HEALTH CHECK
# ─────────────────────────────────────────────
@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "service": "backend-layer",
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat()
    }), 200


# ─────────────────────────────────────────────
#  CAMPAIGN EXECUTION
# ─────────────────────────────────────────────
@app.route("/campaigns/<campaign_id>/send",
           methods=["POST"])
def send_campaign(campaign_id):
    """
    Main endpoint — triggers campaign send.
    1. Gets campaign from Data Layer
    2. Gets target users by segment
    3. Sends email to each user via MailHog
    4. Publishes Kafka event per user
    5. Stores events in memory
    """
    import requests as req

    # get campaign from data layer
    camp_resp = req.get(
        f"{DATA_LAYER_URL}/campaigns/{campaign_id}"
    )
    if camp_resp.status_code == 404:
        return jsonify({
            "error": "Campaign not found",
            "campaign_id": campaign_id
        }), 404

    campaign = camp_resp.json()

    # check campaign is not already sent
    if campaign["status"] == "SENT":
        return jsonify({
            "error": "Campaign already sent",
            "campaign_id": campaign_id
        }), 409

    # get target users by segment
    users_resp = req.get(
        f"{DATA_LAYER_URL}/users",
        params={"segment": campaign["segment"]}
    )
    users = users_resp.json().get("users", [])

    if not users:
        return jsonify({
            "error": "No users found for segment",
            "segment": campaign["segment"]
        }), 404

    sent_count    = 0
    bounced_count = 0
    campaign_events = []

    for user in users:
        try:
            # send email via MailHog
            email_sent = send_email_via_mailhog(
                to_email=user["email"],
                subject=campaign["subject"],
                content=f"""
                <html>
                <body>
                <h2>{campaign['subject']}</h2>
                <p>Dear {user['first_name']},</p>
                <p>This is your personalised health 
                   campaign message.</p>
                <p>Segment: {campaign['segment']}</p>
                </body>
                </html>
                """
            )

            event_type = "sent" if email_sent \
                         else "bounced"
            if email_sent:
                sent_count += 1
            else:
                bounced_count += 1

            # create campaign event
            event = CampaignEvent(
                campaign_id=campaign_id,
                user_id=user["user_id"],
                email=user["email"],
                event_type=event_type,
                channel=campaign.get("channel", "email")
            )

            events_db[event.event_id] = event
            campaign_events.append(event.to_dict())

            # publish to Kafka
            publish_to_kafka(
                topic=f"campaign.email.{event_type}",
                message=event.to_dict()
            )

        except Exception as e:
            print(f"Error processing user "
                  f"{user['user_id']}: {e}")
            bounced_count += 1

    # update campaign status in data layer
    req.put(
        f"{DATA_LAYER_URL}/campaigns/{campaign_id}",
        json={
            "status": "SENT",
            "total_targets": len(users),
            "total_sent": sent_count,
            "total_bounced": bounced_count,
            "sent_at": datetime.utcnow().isoformat()
        }
    )

    return jsonify({
        "campaign_id": campaign_id,
        "status": "SENT",
        "total_targets": len(users),
        "total_sent": sent_count,
        "total_bounced": bounced_count,
        "events": campaign_events
    }), 200


# ─────────────────────────────────────────────
#  SCHEDULE CAMPAIGN
# ─────────────────────────────────────────────
@app.route("/campaigns/<campaign_id>/schedule",
           methods=["POST"])
def schedule_campaign(campaign_id):
    import requests as req

    data = request.get_json()
    scheduled_at = data.get("scheduled_at")

    if not scheduled_at:
        return jsonify({
            "error": "scheduled_at is required"
        }), 422

    camp_resp = req.get(
        f"{DATA_LAYER_URL}/campaigns/{campaign_id}"
    )
    if camp_resp.status_code == 404:
        return jsonify({
            "error": "Campaign not found"
        }), 404

    req.put(
        f"{DATA_LAYER_URL}/campaigns/{campaign_id}",
        json={"status": "SCHEDULED"}
    )

    return jsonify({
        "campaign_id": campaign_id,
        "status": "SCHEDULED",
        "scheduled_at": scheduled_at
    }), 200


# ─────────────────────────────────────────────
#  GET EVENTS
# ─────────────────────────────────────────────
@app.route("/events", methods=["GET"])
def get_events():
    campaign_id = request.args.get("campaign_id")
    event_type  = request.args.get("event_type")

    events = list(events_db.values())

    if campaign_id:
        events = [e for e in events
                  if e.campaign_id == campaign_id]
    if event_type:
        events = [e for e in events
                  if e.event_type == event_type]

    return jsonify({
        "events": [e.to_dict() for e in events],
        "total": len(events)
    }), 200


# ─────────────────────────────────────────────
#  PUBLISH SINGLE EVENT
# ─────────────────────────────────────────────
@app.route("/events/publish", methods=["POST"])
def publish_event():
    data = request.get_json()

    required = ["campaign_id", "user_id",
                "email", "event_type"]
    missing = [f for f in required if f not in data]
    if missing:
        return jsonify({
            "error": "Missing required fields",
            "missing": missing
        }), 422

    event = CampaignEvent(
        campaign_id=data["campaign_id"],
        user_id=data["user_id"],
        email=data["email"],
        event_type=data["event_type"],
        channel=data.get("channel", "email")
    )

    events_db[event.event_id] = event

    publish_to_kafka(
        topic=f"campaign.email.{event.event_type}",
        message=event.to_dict()
    )

    return jsonify(event.to_dict()), 201


# ─────────────────────────────────────────────
#  RUN
# ─────────────────────────────────────────────
if __name__ == "__main__":
    print("Starting Backend Layer API on port 5002")
    app.run(host="0.0.0.0", port=5002, debug=True)