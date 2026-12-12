"""Add registered users and their login sessions."""
from alembic import op
import sqlalchemy as sa

revision = "c7a0158a0001"
down_revision = "badd11070001"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("user_accounts", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("username", sa.String(64), nullable=False, unique=True), sa.Column("display_name", sa.String(100), nullable=False), sa.Column("password_hash", sa.String(256), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_table("user_sessions", sa.Column("token_hash", sa.String(64), primary_key=True), sa.Column("user_id", sa.Integer(), sa.ForeignKey("user_accounts.id", ondelete="CASCADE"), nullable=False), sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False))

def downgrade():
    op.drop_table("user_sessions")
    op.drop_table("user_accounts")
