from dataclasses  import dataclass, field
from datetime import datetime
from typing import Optional
import uuid

def generate_id(prefix: str) -> str:
    short = str(uuid.uuid4())[:8].upper()
    return f"{prefix}-{short}"

@dataclass
class User:
    first_name: str
    last_name: str
    email: str
    phone: str
    city: str
    state: str
    interests: list
    health_history: list
    segment: str
    preferred_channel: str = "email"
    user_id: str = field(default_factory=lambda: generate_id("USR"))
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "email": self.email,
            "phone": self.phone,
            "city": self.city,
            "state": self.state,
            "interests": self.interests,
            "health_history": self.health_history,
            "segment": self.segment,
            "preferred_channel": self.preferred_channel,
            "created_at": self.created_at
        }


@dataclass
class Campaign:
    name: str
    subject: str
    segment: str
    template_id: str
    channel: str = "email"
    campaign_id: str = field(default_factory=lambda: generate_id("CMP"))
    status: str = "DRAFT"
    total_targets: int = 0
    total_sent: int = 0
    total_opened: int = 0
    total_clicked: int = 0
    total_bounced: int = 0
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    sent_at: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "campaign_id": self.campaign_id,
            "name": self.name,
            "subject": self.subject,
            "segment": self.segment,
            "template_id": self.template_id,
            "channel": self.channel,
            "status": self.status,
            "total_targets": self.total_targets,
            "total_sent": self.total_sent,
            "total_opened": self.total_opened,
            "total_clicked": self.total_clicked,
            "total_bounced": self.total_bounced,
            "created_at": self.created_at,
            "sent_at": self.sent_at
        }


@dataclass
class Template:
    name: str
    subject: str
    segment: str
    content: str
    channel: str = "email"
    template_id: str = field(default_factory=lambda: generate_id("TPL"))
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dict(self) -> dict:
        return {
            "template_id": self.template_id,
            "name": self.name,
            "subject": self.subject,
            "segment": self.segment,
            "content": self.content,
            "channel": self.channel,
            "created_at": self.created_at
        }


@dataclass
class CampaignEvent:
    campaign_id: str
    user_id: str
    email: str
    event_type: str
    channel: str = "email"
    event_id: str = field(default_factory=lambda: generate_id("EVT"))
    occurred_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "campaign_id": self.campaign_id,
            "user_id": self.user_id,
            "email": self.email,
            "event_type": self.event_type,
            "channel": self.channel,
            "occurred_at": self.occurred_at
        }