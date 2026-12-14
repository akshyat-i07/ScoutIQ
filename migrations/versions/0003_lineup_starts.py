"""Record appearance-supported historical starting positions."""

from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "lineup_starts",
        sa.Column("profile_id", sa.Integer(), sa.ForeignKey("player_season_stats.id"), primary_key=True),
        sa.Column("external_game_id", sa.BigInteger(), primary_key=True),
        sa.Column("match_date", sa.Date(), nullable=False),
        sa.Column("position", sa.String(32), nullable=False),
        sa.Column("match_minutes", sa.Integer(), nullable=False),
        sa.Column("source_digest", sa.String(64), nullable=False),
        sa.CheckConstraint("match_minutes > 0", name="positive_match_minutes"),
        sa.CheckConstraint("external_game_id > 0", name="positive_game_id"),
    )


def downgrade():
    op.drop_table("lineup_starts")
