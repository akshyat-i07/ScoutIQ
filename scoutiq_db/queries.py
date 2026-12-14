"""Read market observations with an inclusive historical cutoff."""

from datetime import date

from sqlalchemy import select

from .models import DatasetProvider, ExternalPlayerIdentity, MarketValuation


def valuation_as_of(session, player_id: int, provider_code: str, cutoff: date):
    return session.scalar(
        select(MarketValuation)
        .join(ExternalPlayerIdentity, MarketValuation.identity_id == ExternalPlayerIdentity.id)
        .join(DatasetProvider, ExternalPlayerIdentity.provider_id == DatasetProvider.id)
        .where(ExternalPlayerIdentity.player_id == player_id,
               DatasetProvider.code == provider_code, MarketValuation.observed_on <= cutoff)
        .order_by(MarketValuation.observed_on.desc(), MarketValuation.id.desc())
        .limit(1)
    )
