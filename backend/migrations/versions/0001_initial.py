"""Initial schema

Revision ID: 0001
Revises:
Create Date: 2024-01-01 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "tenants",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("tms_key_encrypted", sa.Text, nullable=True),
        sa.Column("tms_tenant_id", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )

    op.create_table(
        "brands",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("tone", sa.String(64), nullable=False, server_default="professional"),
        sa.Column("supported_languages", sa.JSON, nullable=True),
        sa.Column("allowed_actions", sa.JSON, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_brands_tenant_id", "brands", ["tenant_id"])

    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("role", sa.String(32), nullable=False, server_default="agent"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_users_tenant_id", "users", ["tenant_id"])

    op.create_table(
        "shipments",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("awb", sa.String(64), nullable=False),
        sa.Column("brand", sa.String(255), nullable=True),
        sa.Column("status", sa.String(64), nullable=False, server_default="NDR"),
        sa.Column("payment_mode", sa.String(32), nullable=True),
        sa.Column("cod_amount", sa.Float, nullable=True),
        sa.Column("address_json", sa.JSON, nullable=True),
        sa.Column("next_attempt_json", sa.JSON, nullable=True),
        sa.Column("opted_out", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("customer_name_enc", sa.Text, nullable=True),
        sa.Column("customer_phone_enc", sa.Text, nullable=True),
        sa.Column("customer_phone_hash", sa.String(64), nullable=True),
        sa.Column("preferred_language", sa.String(16), nullable=True),
        sa.Column("items_json", sa.JSON, nullable=True),
        sa.Column("tms_updated_at", sa.DateTime, nullable=True),
        sa.Column("imported_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("tenant_id", "awb", name="uq_tenant_awb"),
    )
    op.create_index("ix_shipments_tenant_id", "shipments", ["tenant_id"])
    op.create_index("ix_shipments_awb", "shipments", ["awb"])
    op.create_index("ix_shipments_customer_phone_hash", "shipments", ["customer_phone_hash"])

    op.create_table(
        "ndr_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("shipment_id", sa.String(36), sa.ForeignKey("shipments.id"), nullable=False),
        sa.Column("ndr_id", sa.String(64), nullable=False),
        sa.Column("awb", sa.String(64), nullable=False),
        sa.Column("reason_code", sa.String(64), nullable=False),
        sa.Column("courier_remark", sa.Text, nullable=True),
        sa.Column("attempt_no", sa.Integer, nullable=False, server_default="1"),
        sa.Column("attempted_at", sa.DateTime, nullable=True),
        sa.Column("brand", sa.String(255), nullable=True),
        sa.Column("outreach_status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("outreach_dispatched_at", sa.DateTime, nullable=True),
        sa.Column("first_reply_at", sa.DateTime, nullable=True),
        sa.Column("resolved_at", sa.DateTime, nullable=True),
        sa.Column("is_stale", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("ingested_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("tenant_id", "ndr_id", name="uq_tenant_ndr"),
    )
    op.create_index("ix_ndr_events_tenant_id", "ndr_events", ["tenant_id"])
    op.create_index("ix_ndr_events_shipment_id", "ndr_events", ["shipment_id"])

    op.create_table(
        "conversations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("ndr_event_id", sa.String(36), sa.ForeignKey("ndr_events.id"), nullable=False),
        sa.Column("awb", sa.String(64), nullable=False),
        sa.Column("state", sa.String(32), nullable=False, server_default="contacted"),
        sa.Column("language", sa.String(16), nullable=False, server_default="en"),
        sa.Column("owner", sa.String(16), nullable=False, server_default="bot"),
        sa.Column("owner_user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("proposal_revision", sa.Integer, nullable=False, server_default="0"),
        sa.Column("customer_token", sa.String(64), nullable=False, unique=True),
        sa.Column("is_eval", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_conversations_tenant_id", "conversations", ["tenant_id"])
    op.create_index("ix_conversations_ndr_event_id", "conversations", ["ndr_event_id"])
    op.create_index("ix_conversations_awb", "conversations", ["awb"])
    op.create_index("ix_conversations_customer_token", "conversations", ["customer_token"])

    op.create_table(
        "messages",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("conversation_id", sa.String(36), sa.ForeignKey("conversations.id"), nullable=False),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("seq", sa.Integer, nullable=False),
        sa.Column("sender", sa.String(16), nullable=False),
        sa.Column("text_enc", sa.Text, nullable=False),
        sa.Column("language", sa.String(16), nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_messages_conversation_id", "messages", ["conversation_id"])
    op.create_index("ix_messages_tenant_id", "messages", ["tenant_id"])

    op.create_table(
        "proposed_actions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("conversation_id", sa.String(36), sa.ForeignKey("conversations.id"), nullable=False),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("awb", sa.String(64), nullable=False),
        sa.Column("revision", sa.Integer, nullable=False),
        sa.Column("action_type", sa.String(32), nullable=False),
        sa.Column("payload_json", sa.JSON, nullable=False),
        sa.Column("idempotency_key", sa.String(64), nullable=False, unique=True),
        sa.Column("confirmation_message_id", sa.String(36), sa.ForeignKey("messages.id"), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("confirmed_at", sa.DateTime, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("conversation_id", "revision", name="uq_conv_revision"),
    )
    op.create_index("ix_proposed_actions_conversation_id", "proposed_actions", ["conversation_id"])
    op.create_index("ix_proposed_actions_tenant_id", "proposed_actions", ["tenant_id"])

    op.create_table(
        "tms_actions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("proposed_action_id", sa.String(36), sa.ForeignKey("proposed_actions.id"), nullable=False, unique=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("awb", sa.String(64), nullable=False),
        sa.Column("action_type", sa.String(32), nullable=False),
        sa.Column("idempotency_key", sa.String(64), nullable=False),
        sa.Column("attempts", sa.Integer, nullable=False, server_default="0"),
        sa.Column("last_attempted_at", sa.DateTime, nullable=True),
        sa.Column("result", sa.String(32), nullable=False, server_default="unknown"),
        sa.Column("response_json", sa.JSON, nullable=True),
        sa.Column("verified_at", sa.DateTime, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_tms_actions_tenant_id", "tms_actions", ["tenant_id"])

    op.create_table(
        "timeline_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("ndr_event_id", sa.String(36), sa.ForeignKey("ndr_events.id"), nullable=True),
        sa.Column("conversation_id", sa.String(36), sa.ForeignKey("conversations.id"), nullable=True),
        sa.Column("actor", sa.String(32), nullable=False),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("correlation_id", sa.String(64), nullable=True),
        sa.Column("details_json", sa.JSON, nullable=True),
        sa.Column("occurred_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_timeline_events_tenant_id", "timeline_events", ["tenant_id"])
    op.create_index("ix_timeline_events_ndr_event_id", "timeline_events", ["ndr_event_id"])
    op.create_index("ix_timeline_events_conversation_id", "timeline_events", ["conversation_id"])

    op.create_table(
        "scheduled_jobs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("purpose", sa.String(32), nullable=False),
        sa.Column("episode_id", sa.String(64), nullable=False),
        sa.Column("due_at", sa.DateTime, nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("attempts", sa.Integer, nullable=False, server_default="0"),
        sa.Column("lease_until", sa.DateTime, nullable=True),
        sa.Column("payload_json", sa.JSON, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("completed_at", sa.DateTime, nullable=True),
        sa.UniqueConstraint("tenant_id", "purpose", "episode_id", name="uq_job_purpose_episode"),
    )
    op.create_index("ix_scheduled_jobs_tenant_id", "scheduled_jobs", ["tenant_id"])
    op.create_index("ix_scheduled_jobs_due_at", "scheduled_jobs", ["due_at"])

    op.create_table(
        "rate_reservations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("credential_fingerprint", sa.String(64), nullable=False),
        sa.Column("reserved_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_rate_reservations_fingerprint", "rate_reservations", ["credential_fingerprint"])
    op.create_index("ix_rate_reservations_reserved_at", "rate_reservations", ["reserved_at"])

    op.create_table(
        "opt_outs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("phone_hash", sa.String(64), nullable=False),
        sa.Column("awb", sa.String(64), nullable=True),
        sa.Column("suppressed_at", sa.DateTime, nullable=False),
        sa.Column("tms_synced", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("tms_synced_at", sa.DateTime, nullable=True),
        sa.UniqueConstraint("tenant_id", "phone_hash", name="uq_optout_tenant_phone"),
    )
    op.create_index("ix_opt_outs_tenant_id", "opt_outs", ["tenant_id"])

    op.create_table(
        "usage_records",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("conversation_id", sa.String(36), nullable=True),
        sa.Column("model", sa.String(64), nullable=False),
        sa.Column("input_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("output_tokens", sa.Integer, nullable=False, server_default="0"),
        sa.Column("input_cost_usd", sa.Float, nullable=False, server_default="0"),
        sa.Column("output_cost_usd", sa.Float, nullable=False, server_default="0"),
        sa.Column("recorded_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_usage_records_tenant_id", "usage_records", ["tenant_id"])

    op.create_table(
        "eval_runs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("conversation_id_external", sa.String(64), nullable=False, unique=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("internal_conversation_id", sa.String(36), sa.ForeignKey("conversations.id"), nullable=True),
        sa.Column("awb", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_eval_runs_tenant_id", "eval_runs", ["tenant_id"])


def downgrade() -> None:
    op.drop_table("eval_runs")
    op.drop_table("usage_records")
    op.drop_table("opt_outs")
    op.drop_table("rate_reservations")
    op.drop_table("scheduled_jobs")
    op.drop_table("timeline_events")
    op.drop_table("tms_actions")
    op.drop_table("proposed_actions")
    op.drop_table("messages")
    op.drop_table("conversations")
    op.drop_table("ndr_events")
    op.drop_table("shipments")
    op.drop_table("users")
    op.drop_table("brands")
    op.drop_table("tenants")
