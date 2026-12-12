"""Add Google identities and verified email recovery."""
from alembic import op
import sqlalchemy as sa

revision = "c7a0158a0002"
down_revision = "c7a0158a0001"
branch_labels = None
depends_on = None

def upgrade():
    op.alter_column("user_accounts", "password_hash", nullable=True)
    op.add_column("user_accounts", sa.Column("email", sa.String(254)))
    op.add_column("user_accounts", sa.Column("email_verified", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("user_accounts", sa.Column("google_sub", sa.String(255)))
    op.create_unique_constraint("uq_user_accounts_google_sub", "user_accounts", ["google_sub"])
    op.create_table("account_actions", sa.Column("token_hash", sa.String(64), primary_key=True), sa.Column("user_id", sa.Integer(), sa.ForeignKey("user_accounts.id", ondelete="CASCADE"), nullable=False), sa.Column("purpose", sa.String(16), nullable=False), sa.Column("email", sa.String(254), nullable=False), sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_account_actions_user_id", "account_actions", ["user_id"])
    op.create_table("account_rate_limits", sa.Column("key", sa.String(64), primary_key=True), sa.Column("window_start", sa.DateTime(timezone=True), nullable=False), sa.Column("count", sa.Integer(), nullable=False))

def downgrade():
    raise RuntimeError("Downgrade requires a plan for Google-only accounts and recovery data.")
