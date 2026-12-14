from sqlalchemy import (
    BigInteger, CheckConstraint, Date, DateTime, ForeignKey, ForeignKeyConstraint,
    Identity, Index, Integer, MetaData, Numeric, String, UniqueConstraint, func,
)
from sqlalchemy.orm import DeclarativeBase, mapped_column
from sqlalchemy.dialects.postgresql import JSONB


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention={
        "pk": "pk_%(table_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "ix": "ix_%(column_0_label)s",
    })


class DatasetProvider(Base):
    __tablename__ = "dataset_providers"

    id = mapped_column(Integer, Identity(), primary_key=True)
    code = mapped_column(String(64), unique=True, nullable=False)
    name = mapped_column(String(200), nullable=False)


class DatasetImport(Base):
    __tablename__ = "dataset_imports"
    __table_args__ = (
        UniqueConstraint("provider_id", "release", "fingerprint"),
        UniqueConstraint("id", "provider_id", name="uq_import_id_provider"),
    )

    id = mapped_column(Integer, Identity(), primary_key=True)
    provider_id = mapped_column(ForeignKey("dataset_providers.id"), nullable=False)
    release = mapped_column(String(100), nullable=False)
    fingerprint = mapped_column(String(64), nullable=False)
    imported_at = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Player(Base):
    __tablename__ = "players"

    id = mapped_column(Integer, Identity(), primary_key=True)
    display_name = mapped_column(String(200), nullable=False)
    birth_year = mapped_column(Integer)
    nationality = mapped_column(String(80))


class ExternalPlayerIdentity(Base):
    __tablename__ = "external_player_identities"
    __table_args__ = (
        UniqueConstraint("provider_id", "external_id"),
        UniqueConstraint("id", "provider_id", name="uq_identity_id_provider"),
    )

    id = mapped_column(Integer, Identity(), primary_key=True)
    provider_id = mapped_column(ForeignKey("dataset_providers.id"), nullable=False)
    external_id = mapped_column(String(150), nullable=False)
    player_id = mapped_column(ForeignKey("players.id"), nullable=False, index=True)


class Club(Base):
    __tablename__ = "clubs"

    id = mapped_column(Integer, Identity(), primary_key=True)
    code = mapped_column(String(100), unique=True, nullable=False)
    name = mapped_column(String(200), nullable=False)


class Competition(Base):
    __tablename__ = "competitions"

    id = mapped_column(Integer, Identity(), primary_key=True)
    code = mapped_column(String(100), unique=True, nullable=False)
    name = mapped_column(String(200), nullable=False)


class Season(Base):
    __tablename__ = "seasons"
    __table_args__ = (
        UniqueConstraint("competition_id", "label"),
        CheckConstraint("ends_on >= starts_on", name="dates"),
    )

    id = mapped_column(Integer, Identity(), primary_key=True)
    competition_id = mapped_column(ForeignKey("competitions.id"), nullable=False)
    label = mapped_column(String(30), nullable=False)
    starts_on = mapped_column(Date, nullable=False)
    ends_on = mapped_column(Date, nullable=False)


class ClubMembership(Base):
    """A dated, source-backed club observation. End dates may be unknown."""

    __tablename__ = "club_memberships"
    __table_args__ = (
        UniqueConstraint("provider_id", "player_id", "club_id", "starts_on"),
        ForeignKeyConstraint(["import_id", "provider_id"],
                             ["dataset_imports.id", "dataset_imports.provider_id"]),
        CheckConstraint("ends_on IS NULL OR ends_on >= starts_on", name="dates"),
    )

    id = mapped_column(Integer, Identity(), primary_key=True)
    provider_id = mapped_column(Integer, nullable=False)
    import_id = mapped_column(Integer, nullable=False, index=True)
    player_id = mapped_column(ForeignKey("players.id"), nullable=False, index=True)
    club_id = mapped_column(ForeignKey("clubs.id"), nullable=False, index=True)
    starts_on = mapped_column(Date, nullable=False)
    ends_on = mapped_column(Date)


class PlayerSeasonStats(Base):
    """One provider's versioned club-season aggregate."""

    __tablename__ = "player_season_stats"
    __table_args__ = (
        UniqueConstraint("import_id", "player_id", "club_id", "season_id"),
        ForeignKeyConstraint(["import_id", "provider_id"],
                             ["dataset_imports.id", "dataset_imports.provider_id"]),
        Index("ix_stats_season_position_minutes", "season_id", "position", "minutes"),
        CheckConstraint("minutes >= 0 AND (goals IS NULL OR goals >= 0)", name="nonnegative"),
    )

    id = mapped_column(Integer, Identity(), primary_key=True)
    provider_id = mapped_column(Integer, nullable=False)
    import_id = mapped_column(Integer, nullable=False)
    player_id = mapped_column(ForeignKey("players.id"), nullable=False, index=True)
    club_id = mapped_column(ForeignKey("clubs.id"), nullable=False, index=True)
    season_id = mapped_column(ForeignKey("seasons.id"), nullable=False)
    position = mapped_column(String(16), nullable=False)
    minutes = mapped_column(Integer, nullable=False)
    goals = mapped_column(Integer)
    assists = mapped_column(Integer)
    expected_goals = mapped_column(Numeric(9, 3))
    metric_observations = mapped_column(JSONB(none_as_null=True))


class MarketValuation(Base):
    __tablename__ = "market_valuations"
    __table_args__ = (
        UniqueConstraint("identity_id", "observed_on"),
        ForeignKeyConstraint(["identity_id", "provider_id"],
                             ["external_player_identities.id", "external_player_identities.provider_id"]),
        ForeignKeyConstraint(["import_id", "provider_id"],
                             ["dataset_imports.id", "dataset_imports.provider_id"]),
        CheckConstraint("amount_eur > 0", name="positive_eur"),
    )

    id = mapped_column(Integer, Identity(), primary_key=True)
    provider_id = mapped_column(Integer, nullable=False)
    identity_id = mapped_column(Integer, nullable=False)
    import_id = mapped_column(Integer, nullable=False, index=True)
    observed_on = mapped_column(Date, nullable=False)
    amount_eur = mapped_column(BigInteger, nullable=False)


class Shortlist(Base):
    __tablename__ = "shortlists"

    id = mapped_column(Integer, Identity(), primary_key=True)
    name = mapped_column(String(100), unique=True, nullable=False)


class ShortlistEntry(Base):
    __tablename__ = "shortlist_entries"

    shortlist_id = mapped_column(ForeignKey("shortlists.id"), primary_key=True)
    player_id = mapped_column(ForeignKey("players.id"), primary_key=True, index=True)
    created_at = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

class LineupStart(Base):
    """Appearance-supported recorded starting position for a historical stint."""
    __tablename__ = "lineup_starts"
    __table_args__ = (
        CheckConstraint("match_minutes > 0", name="positive_match_minutes"),
        CheckConstraint("external_game_id > 0", name="positive_game_id"),
    )

    profile_id = mapped_column(ForeignKey("player_season_stats.id"), primary_key=True)
    external_game_id = mapped_column(BigInteger, primary_key=True)
    match_date = mapped_column(Date, nullable=False)
    position = mapped_column(String(32), nullable=False)
    match_minutes = mapped_column(Integer, nullable=False)
    source_digest = mapped_column(String(64), nullable=False)
