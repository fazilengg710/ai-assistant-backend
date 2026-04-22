"""Initial schema - all 12 tables

Revision ID: 001_initial
Revises: 
Create Date: 2026-04-21
"""
from alembic import op
import sqlalchemy as sa

revision = '001_initial'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── 1. USERS ──────────────────────────────────────────────────────────────
    op.create_table(
        'users',
        sa.Column('user_id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('email', sa.String(100), nullable=False, unique=True),
        sa.Column('phone', sa.String(15)),
        sa.Column('password_hash', sa.String(255), nullable=False),
        sa.Column('role', sa.String(20), nullable=False, server_default='user'),
        sa.Column('subscription_type', sa.String(20)),
        sa.Column('is_verified', sa.Boolean(), server_default='0'),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()')),
        sa.Column('last_login', sa.DateTime()),
        sa.Column('failed_attempts', sa.Integer(), server_default='0'),
        sa.Column('user_type', sa.String(20), nullable=False, server_default='user'),
        sa.Column('oauth_provider', sa.String(50)),
        sa.Column('oauth_provider_id', sa.String(255)),
        sa.Column('locked_until', sa.DateTime()),
        sa.Column('two_fa_secret', sa.String(64)),
        sa.Column('two_fa_enabled', sa.Boolean(), server_default='0'),
        sa.Column('password_changed_at', sa.DateTime()),
        sa.CheckConstraint("user_type IN ('admin','user')", name='ck_users_user_type'),
        sa.CheckConstraint("role IN ('admin','user')", name='ck_users_role'),
    )
    op.create_index('ix_users_email', 'users', ['email'], unique=True)

    # ── 2. SESSIONS ───────────────────────────────────────────────────────────
    op.create_table(
        'sessions',
        sa.Column('session_id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.user_id', ondelete='CASCADE'), nullable=False),
        sa.Column('token', sa.String(512), nullable=False, unique=True),
        sa.Column('login_time', sa.DateTime(), server_default=sa.text('NOW()')),
        sa.Column('expiry_time', sa.DateTime(), nullable=False),
        sa.Column('is_active', sa.Boolean(), server_default='1'),
        sa.Column('device_info', sa.String(255)),
        sa.Column('twofa_verified', sa.Boolean(), server_default='0'),
        sa.Column('ip_address', sa.String(45)),
    )
    op.create_index('ix_sessions_user_id', 'sessions', ['user_id'])

    # ── 3. CONVERSATIONS ──────────────────────────────────────────────────────
    op.create_table(
        'conversations',
        sa.Column('conversation_id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.user_id', ondelete='CASCADE'), nullable=False),
        sa.Column('start_time', sa.DateTime(), server_default=sa.text('NOW()')),
        sa.Column('end_time', sa.DateTime()),
        sa.Column('status', sa.String(20), server_default='ACTIVE'),
        sa.Column('channel', sa.String(20), server_default='WEB'),
        sa.CheckConstraint("status IN ('ACTIVE','COMPLETED','ABANDONED')", name='ck_conv_status'),
        sa.CheckConstraint("channel IN ('WEB','MOBILE','VOICE')", name='ck_conv_channel'),
    )
    op.create_index('ix_conversations_user_id', 'conversations', ['user_id'])

    # ── 4. INTEGRATIONS ───────────────────────────────────────────────────────
    op.create_table(
        'integrations',
        sa.Column('integration_id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.user_id', ondelete='CASCADE'), nullable=False),
        sa.Column('app_name', sa.String(50), nullable=False),
        sa.Column('access_token', sa.String(2048), nullable=False),
        sa.Column('refresh_token', sa.String(2048)),
        sa.Column('connected_at', sa.DateTime(), server_default=sa.text('NOW()')),
        sa.Column('status', sa.String(20), server_default='active'),
        sa.Column('token_expires_at', sa.DateTime()),
        sa.CheckConstraint("status IN ('active','inactive')", name='ck_integration_status'),
    )
    op.create_index('ix_integrations_user_id', 'integrations', ['user_id'])

    # ── 5. TASKS ──────────────────────────────────────────────────────────────
    op.create_table(
        'tasks',
        sa.Column('task_id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.user_id', ondelete='CASCADE'), nullable=False),
        sa.Column('title', sa.String(255), nullable=False),
        sa.Column('description', sa.String(1000), nullable=False),
        sa.Column('task_type', sa.String(20)),
        sa.Column('priority', sa.String(10)),
        sa.Column('status', sa.String(15), server_default='PENDING'),
        sa.Column('due_date', sa.DateTime()),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()')),
        sa.Column('conversation_id', sa.Integer(), sa.ForeignKey('conversations.conversation_id', ondelete='SET NULL')),
        sa.Column('integration_id', sa.Integer(), sa.ForeignKey('integrations.integration_id', ondelete='SET NULL')),
        sa.Column('external_task_id', sa.String(100)),
        sa.Column('completed_at', sa.DateTime()),
        sa.CheckConstraint("status IN ('PENDING','IN_PROGRESS','COMPLETED')", name='ck_tasks_status'),
        sa.CheckConstraint("priority IN ('LOW','MEDIUM','HIGH','CRITICAL')", name='ck_tasks_priority'),
    )
    op.create_index('ix_tasks_user_id', 'tasks', ['user_id'])

    # ── 6. MESSAGES ───────────────────────────────────────────────────────────
    op.create_table(
        'messages',
        sa.Column('message_id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('conversation_id', sa.Integer(), sa.ForeignKey('conversations.conversation_id', ondelete='CASCADE'), nullable=False),
        sa.Column('sender', sa.String(10), nullable=False),
        sa.Column('message_text', sa.String(1000), nullable=False),
        sa.Column('timestamp', sa.DateTime(), server_default=sa.text('NOW()')),
        sa.Column('intent', sa.String(100)),
        sa.Column('entities', sa.Text()),
        sa.CheckConstraint("sender IN ('user','system','assistant')", name='ck_messages_sender'),
    )
    op.create_index('ix_messages_conversation_id', 'messages', ['conversation_id'])

    # ── 7. MEMORY ─────────────────────────────────────────────────────────────
    op.create_table(
        'memory',
        sa.Column('memory_id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.user_id', ondelete='CASCADE'), nullable=False),
        sa.Column('key', sa.String(100), nullable=False),
        sa.Column('value', sa.Text()),
        sa.Column('source', sa.String(50)),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()')),
        sa.Column('vector_embedding_id', sa.String(255)),
        sa.Column('consent_given', sa.Boolean(), server_default='0'),
    )
    op.create_index('ix_memory_user_id', 'memory', ['user_id'])

    # ── 8. NOTIFICATIONS ──────────────────────────────────────────────────────
    op.create_table(
        'notifications',
        sa.Column('notification_id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.user_id', ondelete='CASCADE'), nullable=False),
        sa.Column('message', sa.String(500), nullable=False),
        sa.Column('type', sa.String(50)),
        sa.Column('scheduled_time', sa.DateTime()),
        sa.Column('status', sa.String(20), server_default='UNREAD'),
        sa.Column('delivery_status', sa.String(10), server_default='PENDING'),
        sa.Column('task_id', sa.Integer(), sa.ForeignKey('tasks.task_id', ondelete='SET NULL')),
        sa.CheckConstraint("status IN ('READ','UNREAD')", name='ck_notif_status'),
        sa.CheckConstraint("delivery_status IN ('PENDING','SENT','FAILED')", name='ck_notif_delivery_status'),
    )
    op.create_index('ix_notifications_user_id', 'notifications', ['user_id'])

    # ── 9. SUBSCRIPTIONS ──────────────────────────────────────────────────────
    op.create_table(
        'subscriptions',
        sa.Column('subscription_id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.user_id', ondelete='CASCADE'), nullable=False),
        sa.Column('plan_type', sa.String(20), nullable=False),
        sa.Column('status', sa.String(20), nullable=False, server_default='active'),
        sa.Column('auto_renew', sa.Boolean(), server_default='1'),
        sa.Column('start_date', sa.DateTime(), nullable=False),
        sa.Column('end_date', sa.DateTime(), nullable=False),
        sa.Column('stripe_subscription_id', sa.String(100)),
        sa.CheckConstraint("plan_type IN ('monthly','annual')", name='ck_sub_plan_type'),
        sa.CheckConstraint("status IN ('active','expired','cancelled','past_due')", name='ck_sub_status'),
    )
    op.create_index('ix_subscriptions_user_id', 'subscriptions', ['user_id'])

    # ── 10. PAYMENTS ──────────────────────────────────────────────────────────
    op.create_table(
        'payments',
        sa.Column('payment_id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.user_id', ondelete='CASCADE'), nullable=False),
        sa.Column('amount', sa.Numeric(10, 2), nullable=False),
        sa.Column('payment_status', sa.String(20), nullable=False, server_default='pending'),
        sa.Column('payment_method', sa.String(50)),
        sa.Column('transaction_id', sa.String(100), unique=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()')),
        sa.Column('subscription_id', sa.Integer(), sa.ForeignKey('subscriptions.subscription_id', ondelete='SET NULL')),
        sa.CheckConstraint("payment_status IN ('pending','completed','failed','refunded')", name='ck_payment_status'),
    )
    op.create_index('ix_payments_user_id', 'payments', ['user_id'])

    # ── 11. AI FEEDBACK ───────────────────────────────────────────────────────
    op.create_table(
        'ai_feedback',
        sa.Column('feedback_id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.user_id', ondelete='CASCADE'), nullable=False),
        sa.Column('conversation_id', sa.Integer(), sa.ForeignKey('conversations.conversation_id', ondelete='CASCADE'), nullable=False),
        sa.Column('rating', sa.Integer(), nullable=False),
        sa.Column('feedback', sa.String(500)),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()')),
        sa.CheckConstraint('rating BETWEEN 1 AND 5', name='ck_feedback_rating'),
    )
    op.create_index('ix_ai_feedback_user_id', 'ai_feedback', ['user_id'])

    # ── 12. AUDIT LOGS ────────────────────────────────────────────────────────
    op.create_table(
        'audit_logs',
        sa.Column('log_id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.user_id', ondelete='SET NULL')),
        sa.Column('admin_id', sa.Integer(), sa.ForeignKey('users.user_id', ondelete='SET NULL')),
        sa.Column('action_type', sa.String(100), nullable=False),
        sa.Column('entity_type', sa.String(50)),
        sa.Column('entity_id', sa.String(50)),
        sa.Column('old_value', sa.Text()),
        sa.Column('new_value', sa.Text()),
        sa.Column('ip_address', sa.String(45)),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('NOW()')),
    )
    op.create_index('ix_audit_logs_action_type', 'audit_logs', ['action_type'])
    op.create_index('ix_audit_logs_created_at', 'audit_logs', ['created_at'])


def downgrade() -> None:
    op.drop_table('audit_logs')
    op.drop_table('ai_feedback')
    op.drop_table('payments')
    op.drop_table('subscriptions')
    op.drop_table('notifications')
    op.drop_table('memory')
    op.drop_table('messages')
    op.drop_table('tasks')
    op.drop_table('integrations')
    op.drop_table('conversations')
    op.drop_table('sessions')
    op.drop_table('users')
