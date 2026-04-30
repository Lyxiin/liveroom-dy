"""create live room capture records

Revision ID: 20260430_0001
Revises:
Create Date: 2026-04-30
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260430_0001"
# Replace this with LexAgent/Backend's latest Alembic revision before copying.
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "live_room_capture_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("platform", sa.Text(), nullable=False),
        sa.Column("platform_room_id", sa.Text(), nullable=True),
        sa.Column("room_id", sa.Text(), nullable=False),
        sa.Column("room_url", sa.Text(), nullable=False),
        sa.Column("room_name", sa.Text(), nullable=True),
        sa.Column("account_id", sa.Text(), nullable=True),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("stop_reason", sa.Text(), nullable=True),
        sa.Column("error_code", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("screenshot_oss_bucket", sa.Text(), nullable=True),
        sa.Column("screenshot_oss_key", sa.Text(), nullable=True),
        sa.Column("screenshot_oss_url", sa.Text(), nullable=True),
        sa.Column("local_path", sa.Text(), nullable=True),
        sa.Column("screenshot_sha256", sa.Text(), nullable=True),
        sa.Column("screenshot_bytes", sa.BigInteger(), nullable=True),
        sa.Column("content_type", sa.Text(), nullable=False, server_default="image/png"),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("final_url", sa.Text(), nullable=True),
        sa.Column("page_title", sa.Text(), nullable=True),
        sa.Column("viewport_width", sa.Integer(), nullable=False),
        sa.Column("viewport_height", sa.Integer(), nullable=False),
        sa.Column("metadata_json", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "idx_live_room_capture_records_room_time",
        "live_room_capture_records",
        ["room_id", sa.text("captured_at DESC")],
    )
    op.create_index(
        "idx_live_room_capture_records_platform_time",
        "live_room_capture_records",
        ["platform", sa.text("captured_at DESC")],
    )
    op.create_index(
        "idx_live_room_capture_records_status_time",
        "live_room_capture_records",
        ["status", sa.text("captured_at DESC")],
    )
    op.create_index(
        "idx_live_room_capture_records_stop_reason_time",
        "live_room_capture_records",
        ["stop_reason", sa.text("captured_at DESC")],
    )


def downgrade() -> None:
    op.drop_index("idx_live_room_capture_records_stop_reason_time", table_name="live_room_capture_records")
    op.drop_index("idx_live_room_capture_records_status_time", table_name="live_room_capture_records")
    op.drop_index("idx_live_room_capture_records_platform_time", table_name="live_room_capture_records")
    op.drop_index("idx_live_room_capture_records_room_time", table_name="live_room_capture_records")
    op.drop_table("live_room_capture_records")
