"""Store optional provider observations on existing performance profiles."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("player_season_stats", sa.Column("metric_observations", JSONB()))


def downgrade():
    op.drop_column("player_season_stats", "metric_observations")
