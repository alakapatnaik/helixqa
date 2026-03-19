CREATE KEYSPACE IF NOT EXISTS helixqa
WITH replication = {
  'class': 'SimpleStrategy',
  'replication_factor': 1
};

USE helixqa;

CREATE TABLE IF NOT EXISTS users (
    user_id        TEXT PRIMARY KEY,
    first_name     TEXT,
    last_name      TEXT,
    email          TEXT,
    phone          TEXT,
    city           TEXT,
    state          TEXT,
    interests      LIST<TEXT>,
    health_history LIST<TEXT>,
    segment        TEXT,
    created_at     TIMESTAMP
);

CREATE INDEX IF NOT EXISTS users_email_idx
ON users (email);

CREATE INDEX IF NOT EXISTS users_segment_idx
ON users (segment);

CREATE TABLE IF NOT EXISTS campaigns (
    campaign_id   TEXT PRIMARY KEY,
    name          TEXT,
    subject       TEXT,
    segment       TEXT,
    template_id   TEXT,
    status        TEXT,
    total_targets INT,
    total_sent    INT,
    total_opened  INT,
    total_clicked INT,
    total_bounced INT,
    created_at    TIMESTAMP,
    sent_at       TIMESTAMP
);

CREATE INDEX IF NOT EXISTS campaigns_status_idx
ON campaigns (status);

CREATE TABLE IF NOT EXISTS campaign_events (
    campaign_id  TEXT,
    user_id      TEXT,
    event_type   TEXT,
    email        TEXT,
    occurred_at  TIMESTAMP,
    PRIMARY KEY ((campaign_id), user_id, event_type, occurred_at)
) WITH CLUSTERING ORDER BY (
    user_id ASC,
    event_type ASC,
    occurred_at DESC
);

CREATE TABLE IF NOT EXISTS content_templates (
    template_id  TEXT PRIMARY KEY,
    name         TEXT,
    segment      TEXT,
    minio_bucket TEXT,
    minio_key    TEXT,
    checksum     TEXT,
    file_size    BIGINT,
    created_at   TIMESTAMP
);