-- =============================================================================
-- AI Personal Assistant – PostgreSQL Schema (Fresh / Drop & Recreate)
-- All 12 tables per SRS specification
-- =============================================================================

-- Drop all tables in reverse-dependency order
DROP TABLE IF EXISTS audit_logs       CASCADE;
DROP TABLE IF EXISTS ai_feedback      CASCADE;
DROP TABLE IF EXISTS payments         CASCADE;
DROP TABLE IF EXISTS subscriptions    CASCADE;
DROP TABLE IF EXISTS notifications    CASCADE;
DROP TABLE IF EXISTS memory           CASCADE;
DROP TABLE IF EXISTS messages         CASCADE;
DROP TABLE IF EXISTS tasks            CASCADE;
DROP TABLE IF EXISTS integrations     CASCADE;
DROP TABLE IF EXISTS conversations    CASCADE;
DROP TABLE IF EXISTS sessions         CASCADE;
DROP TABLE IF EXISTS users            CASCADE;

-- =============================================================================
-- 1. USERS
-- =============================================================================
CREATE TABLE users (
    user_id             SERIAL          PRIMARY KEY,
    name                VARCHAR(100)    NOT NULL,
    email               VARCHAR(100)    NOT NULL UNIQUE,
    phone               VARCHAR(15),
    password_hash       VARCHAR(255)    NOT NULL,
    role                VARCHAR(20)     NOT NULL DEFAULT 'user'
                            CHECK (role IN ('admin','user')),
    subscription_type   VARCHAR(20),
    is_verified         BOOLEAN         NOT NULL DEFAULT FALSE,
    created_at          TIMESTAMP       NOT NULL DEFAULT NOW(),
    last_login          TIMESTAMP,
    failed_attempts     INT             NOT NULL DEFAULT 0,
    user_type           VARCHAR(20)     NOT NULL DEFAULT 'user'
                            CHECK (user_type IN ('admin','user')),
    oauth_provider      VARCHAR(50),
    oauth_provider_id   VARCHAR(255),
    locked_until        TIMESTAMP,
    two_fa_secret       VARCHAR(64),
    two_fa_enabled      BOOLEAN         NOT NULL DEFAULT FALSE,
    password_changed_at TIMESTAMP
);

CREATE INDEX ix_users_email ON users (email);

-- =============================================================================
-- 2. SESSIONS
-- =============================================================================
CREATE TABLE sessions (
    session_id      SERIAL          PRIMARY KEY,
    user_id         INT             NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    token           VARCHAR(512)    NOT NULL UNIQUE,
    login_time      TIMESTAMP       NOT NULL DEFAULT NOW(),
    expiry_time     TIMESTAMP       NOT NULL,
    is_active       BOOLEAN         NOT NULL DEFAULT TRUE,
    device_info     VARCHAR(255),
    twofa_verified  BOOLEAN         NOT NULL DEFAULT FALSE,
    ip_address      VARCHAR(45)
);

CREATE INDEX ix_sessions_user_id ON sessions (user_id);

-- =============================================================================
-- 3. CONVERSATIONS  (must exist before tasks references it)
-- =============================================================================
CREATE TABLE conversations (
    conversation_id SERIAL      PRIMARY KEY,
    user_id         INT         NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    start_time      TIMESTAMP   NOT NULL DEFAULT NOW(),
    end_time        TIMESTAMP,
    status          VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
                        CHECK (status IN ('ACTIVE','COMPLETED','ABANDONED')),
    channel         VARCHAR(20) NOT NULL DEFAULT 'WEB'
                        CHECK (channel IN ('WEB','MOBILE','VOICE'))
);

CREATE INDEX ix_conversations_user_id ON conversations (user_id);

-- =============================================================================
-- 4. INTEGRATIONS  (must exist before tasks references it)
-- =============================================================================
CREATE TABLE integrations (
    integration_id  SERIAL          PRIMARY KEY,
    user_id         INT             NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    app_name        VARCHAR(50)     NOT NULL
                        CHECK (app_name IN ('outlook','exchange','jira','trello','google_calendar','gmail')),
    access_token    VARCHAR(2048)   NOT NULL,
    refresh_token   VARCHAR(2048),
    connected_at    TIMESTAMP       NOT NULL DEFAULT NOW(),
    status          VARCHAR(20)     NOT NULL DEFAULT 'active'
                        CHECK (status IN ('active','inactive')),
    token_expires_at TIMESTAMP
);

CREATE INDEX ix_integrations_user_id ON integrations (user_id);

-- =============================================================================
-- 5. TASKS
-- =============================================================================
CREATE TABLE tasks (
    task_id         SERIAL          PRIMARY KEY,
    user_id         INT             NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    title           VARCHAR(255)    NOT NULL,
    description     VARCHAR(1000)   NOT NULL,
    task_type       VARCHAR(20),
    priority        VARCHAR(10)
                        CHECK (priority IN ('LOW','MEDIUM','HIGH','CRITICAL')),
    status          VARCHAR(15)     NOT NULL DEFAULT 'PENDING'
                        CHECK (status IN ('PENDING','IN_PROGRESS','COMPLETED')),
    due_date        TIMESTAMP,
    created_at      TIMESTAMP       NOT NULL DEFAULT NOW(),
    conversation_id INT             REFERENCES conversations(conversation_id) ON DELETE SET NULL,
    integration_id  INT             REFERENCES integrations(integration_id)  ON DELETE SET NULL,
    external_task_id VARCHAR(100),
    completed_at    TIMESTAMP
);

CREATE INDEX ix_tasks_user_id   ON tasks (user_id);
CREATE INDEX ix_tasks_status    ON tasks (status);
CREATE INDEX ix_tasks_due_date  ON tasks (due_date);

-- =============================================================================
-- 6. MESSAGES
-- =============================================================================
CREATE TABLE messages (
    message_id      SERIAL          PRIMARY KEY,
    conversation_id INT             NOT NULL REFERENCES conversations(conversation_id) ON DELETE CASCADE,
    sender          VARCHAR(10)     NOT NULL
                        CHECK (sender IN ('user','system','assistant')),
    message_text    VARCHAR(1000)   NOT NULL,
    timestamp       TIMESTAMP       NOT NULL DEFAULT NOW(),
    intent          VARCHAR(100),
    entities        TEXT
);

CREATE INDEX ix_messages_conversation_id ON messages (conversation_id);

-- =============================================================================
-- 7. MEMORY
-- =============================================================================
CREATE TABLE memory (
    memory_id           SERIAL          PRIMARY KEY,
    user_id             INT             NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    key                 VARCHAR(100)    NOT NULL,
    value               TEXT,
    source              VARCHAR(50),
    created_at          TIMESTAMP       NOT NULL DEFAULT NOW(),
    vector_embedding_id VARCHAR(255),
    consent_given       BOOLEAN         NOT NULL DEFAULT FALSE
);

CREATE INDEX ix_memory_user_id ON memory (user_id);

-- =============================================================================
-- 8. NOTIFICATIONS
-- =============================================================================
CREATE TABLE notifications (
    notification_id SERIAL          PRIMARY KEY,
    user_id         INT             NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    message         VARCHAR(500)    NOT NULL,
    type            VARCHAR(50),
    scheduled_time  TIMESTAMP,
    status          VARCHAR(20)     NOT NULL DEFAULT 'UNREAD'
                        CHECK (status IN ('READ','UNREAD')),
    delivery_status VARCHAR(10)     NOT NULL DEFAULT 'PENDING'
                        CHECK (delivery_status IN ('PENDING','SENT','FAILED')),
    task_id         INT             REFERENCES tasks(task_id) ON DELETE SET NULL
);

CREATE INDEX ix_notifications_user_id ON notifications (user_id);

-- =============================================================================
-- 9. SUBSCRIPTIONS
-- =============================================================================
CREATE TABLE subscriptions (
    subscription_id         SERIAL          PRIMARY KEY,
    user_id                 INT             NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    plan_type               VARCHAR(20)     NOT NULL
                                CHECK (plan_type IN ('monthly','annual')),
    status                  VARCHAR(20)     NOT NULL DEFAULT 'active'
                                CHECK (status IN ('active','expired','cancelled','past_due')),
    auto_renew              BOOLEAN         NOT NULL DEFAULT TRUE,
    start_date              TIMESTAMP       NOT NULL,
    end_date                TIMESTAMP       NOT NULL,
    stripe_subscription_id  VARCHAR(100)
);

CREATE INDEX ix_subscriptions_user_id ON subscriptions (user_id);

-- =============================================================================
-- 10. PAYMENTS
-- =============================================================================
CREATE TABLE payments (
    payment_id      SERIAL          PRIMARY KEY,
    user_id         INT             NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    amount          NUMERIC(10,2)   NOT NULL,
    payment_status  VARCHAR(20)     NOT NULL DEFAULT 'pending'
                        CHECK (payment_status IN ('pending','completed','failed','refunded')),
    payment_method  VARCHAR(50),
    transaction_id  VARCHAR(100)    UNIQUE,
    created_at      TIMESTAMP       NOT NULL DEFAULT NOW(),
    subscription_id INT             REFERENCES subscriptions(subscription_id) ON DELETE SET NULL
);

CREATE INDEX ix_payments_user_id ON payments (user_id);

-- =============================================================================
-- 11. AI FEEDBACK
-- =============================================================================
CREATE TABLE ai_feedback (
    feedback_id     SERIAL      PRIMARY KEY,
    user_id         INT         NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    conversation_id INT         NOT NULL REFERENCES conversations(conversation_id) ON DELETE CASCADE,
    rating          INT         NOT NULL CHECK (rating BETWEEN 1 AND 5),
    feedback        VARCHAR(500),
    created_at      TIMESTAMP   NOT NULL DEFAULT NOW()
);

CREATE INDEX ix_ai_feedback_user_id ON ai_feedback (user_id);

-- =============================================================================
-- 12. AUDIT LOGS
-- =============================================================================
CREATE TABLE audit_logs (
    log_id      SERIAL          PRIMARY KEY,
    user_id     INT             REFERENCES users(user_id) ON DELETE SET NULL,
    admin_id    INT             REFERENCES users(user_id) ON DELETE SET NULL,
    action_type VARCHAR(100)    NOT NULL,
    entity_type VARCHAR(50),
    entity_id   VARCHAR(50),
    old_value   TEXT,
    new_value   TEXT,
    ip_address  VARCHAR(45),
    created_at  TIMESTAMP       NOT NULL DEFAULT NOW()
);

CREATE INDEX ix_audit_logs_action_type ON audit_logs (action_type);
CREATE INDEX ix_audit_logs_created_at  ON audit_logs (created_at);
CREATE INDEX ix_audit_logs_user_id     ON audit_logs (user_id);

-- =============================================================================
-- Seed: default admin user  (password: Admin@12345)
-- bcrypt hash of 'Admin@12345'
-- =============================================================================
INSERT INTO users (name, email, password_hash, role, user_type, is_verified, subscription_type)
VALUES (
    'System Admin',
    'admin@aiassistant.com',
    '$2b$12$EixZaYVK1fsbw1ZfbX3OXePaWxn96p36WQoeG6Lruj3vjPGga31lW',
    'admin',
    'admin',
    TRUE,
    NULL
);

-- =============================================================================
-- Useful views for admin dashboard
-- =============================================================================
CREATE OR REPLACE VIEW v_user_summary AS
SELECT
    u.user_id,
    u.name,
    u.email,
    u.role,
    u.subscription_type,
    u.is_verified,
    u.created_at,
    u.last_login,
    COUNT(DISTINCT t.task_id)  AS total_tasks,
    COUNT(DISTINCT c.conversation_id) AS total_conversations,
    s.status AS subscription_status
FROM users u
LEFT JOIN tasks         t ON t.user_id = u.user_id
LEFT JOIN conversations c ON c.user_id = u.user_id
LEFT JOIN subscriptions s ON s.user_id = u.user_id AND s.status = 'active'
GROUP BY u.user_id, s.status;

CREATE OR REPLACE VIEW v_task_stats AS
SELECT
    status,
    priority,
    COUNT(*) AS count,
    AVG(EXTRACT(EPOCH FROM (completed_at - created_at))/3600) AS avg_completion_hours
FROM tasks
WHERE completed_at IS NOT NULL
GROUP BY status, priority;

CREATE OR REPLACE VIEW v_revenue_summary AS
SELECT
    DATE_TRUNC('month', created_at) AS month,
    SUM(amount) AS total_revenue,
    COUNT(*) AS payment_count
FROM payments
WHERE payment_status = 'completed'
GROUP BY DATE_TRUNC('month', created_at)
ORDER BY month DESC;
