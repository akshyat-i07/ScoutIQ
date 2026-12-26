"""ScoutIQ's loopback-only application entry point."""

from contextlib import asynccontextmanager
import logging
from time import perf_counter
from uuid import uuid4
from datetime import date
from pathlib import Path as FilePath
from typing import Annotated

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Path, Query, Request, Response
from fastapi.exception_handlers import http_exception_handler
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.routing import Match
from fastapi.responses import JSONResponse
from sqlalchemy import delete, func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from scoutiq_db.config import database_engine
from scoutiq_db.models import Club, Competition, DatasetProvider, ExternalPlayerIdentity, MarketValuation, Player, PlayerSeasonStats, Shortlist, ShortlistEntry
from scoutiq_ingest.metrics import DEFAULT_MINUTES, TEMPLATES
from .comparison import analyse, profile_metrics
from .gemini import api_key, configuration_status, safe_model
from .observability import logger, request_id
from .dependencies import DB, get_session

from .queries import (
    filtered_performances, performance_query, serialize_performance, summarize, valuation_provider_code, valuation_query,
)
from .schemas import (
    ComparisonAnalysis, ComparisonTemplate, DatasetMetadata, Performance, PlayerProfile, ScoutingClub, SearchFilters, SearchPage, ShortlistItem, Valuation, ValuationHistory,
)
from .similarity_routes import router as similarity_router
from .recruitment import router as recruitment_router
from .ai_recruitment import router as ai_recruitment_router

LOCAL_SHORTLIST = "Local shortlist"
PROJECT_ROOT = FilePath(__file__).resolve().parents[1]
ASSETS = PROJECT_ROOT / ".phase2" / "node_modules" / "swagger-ui-dist"
PlayerId = Annotated[int, Path(gt=0, le=2_147_483_647)]


def require_player(session, player_id):
    player = session.get(Player, player_id)
    if player is None:
        raise HTTPException(404, "Player not found.")
    return player


@asynccontextmanager
async def lifespan(app: FastAPI):
    load_dotenv(PROJECT_ROOT / ".env", override=False, interpolate=False, encoding="utf-8-sig")
    logging.getLogger("uvicorn.access").disabled = True
    logger.info("CONFIG root_env_present=%s; Gemini API key configured: %s; model=%s",
                (PROJECT_ROOT / ".env").is_file(), "yes" if api_key() else "no", safe_model())
    engine = database_engine()
    app.state.sessions = sessionmaker(bind=engine)
    try:
        yield
    finally:
        engine.dispose()


app = FastAPI(
    title="ScoutIQ Local API", version="0.2.0",
    description="Historical scouting and one local shortlist. Valuations are dated EUR estimates.",
    lifespan=lifespan,
    docs_url=None, redoc_url=None,
)


app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]"])
app.include_router(similarity_router)
app.include_router(recruitment_router)
app.include_router(ai_recruitment_router)


@app.middleware("http")
async def log_http(request: Request, call_next):
    correlation = uuid4().hex
    token = request_id.set(correlation)
    started = perf_counter()
    try:
        response = await call_next(request)
        route = getattr(request.scope.get("route"), "path", "unmatched")
        response.headers["X-ScoutIQ-Request-ID"] = correlation
        logger.info("HTTP method=%s endpoint=%s status=%d duration_ms=%d",
                    request.method, route, response.status_code, (perf_counter() - started) * 1000)
        return response
    finally:
        request_id.reset(token)


@app.get("/api/v1/ai/status", tags=["AI recruitment"])
def ai_status():
    return configuration_status()


app.mount("/swagger-assets", StaticFiles(directory=ASSETS, check_dir=False), name="swagger-assets")


@app.head("/docs", include_in_schema=False)
@app.get("/docs", include_in_schema=False)
def swagger():
    if not (ASSETS / "swagger-ui-bundle.js").is_file():
        raise HTTPException(503, "Install local Swagger assets using the backend setup guide.")
    return get_swagger_ui_html(
        openapi_url=app.openapi_url, title="ScoutIQ API documentation",
        swagger_js_url="/swagger-assets/swagger-ui-bundle.js",
        swagger_css_url="/swagger-assets/swagger-ui.css",
        swagger_favicon_url="/swagger-assets/favicon-32x32.png",
        swagger_ui_parameters={"persistAuthorization": False, "validatorUrl": None},
    )


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, error: StarletteHTTPException):
    if error.status_code == 405 and (
        request.url.path.startswith("/api/v1/") or request.url.path == "/health"
    ):
        methods = {
            method
            for route in request.app.routes
            if route.matches(request.scope)[0] == Match.PARTIAL
            for method in getattr(route, "methods", ())
        }
        if methods:
            allow = ", ".join(sorted(methods | {"OPTIONS"}))
            if request.method == "OPTIONS":
                return Response(status_code=204, headers={"Allow": allow})
            error = StarletteHTTPException(
                status_code=405, detail=error.detail, headers={**(error.headers or {}), "Allow": allow}
            )
    return await http_exception_handler(request, error)


@app.exception_handler(OperationalError)
async def database_unavailable(_request, _error):
    logger.warning("DATABASE connection unavailable")
    return JSONResponse(status_code=503, content={"detail": "The local database is unavailable."})


@app.head("/health", tags=["System"], include_in_schema=False)
@app.get("/health", tags=["System"])
def health(session: DB, response: Response, request: Request):
    database = session.scalar(text("SELECT current_database()"))
    response.headers["X-ScoutIQ-Database"] = database
    if request.scope.get("server"):
        response.headers["X-ScoutIQ-Backend-Port"] = str(request.scope["server"][1])
    if not getattr(request.app.state, "database_ready", False):
        request.app.state.database_ready = True
        logger.info("DATABASE readiness verified database=%r port=%s", database,
                    response.headers.get("X-ScoutIQ-Backend-Port", "-"))
    return {"status": "ok"}


@app.head("/api/v1/dataset", tags=["System"], response_model=DatasetMetadata, include_in_schema=False)
@app.get("/api/v1/dataset", tags=["System"], response_model=DatasetMetadata)
def dataset_metadata(session: DB):
    """Resolve the configured valuation provider or the database's sole valuation source."""
    clubs = session.execute(performance_query().with_only_columns(
        Club.id, Club.name, Competition.id, Competition.name, maintain_column_froms=True
    ).distinct().order_by(Competition.name, Club.name, Club.id))
    return DatasetMetadata(valuation_provider=valuation_provider_code(session),
                           valuation_as_of=date(2025, 5, 30), comparison_min_minutes=DEFAULT_MINUTES,
                           comparison_templates=[ComparisonTemplate(id=id_, name=name, position=position)
                                                 for id_, (name, position, _) in TEMPLATES.items()],
                           scouting_clubs=[ScoutingClub(id=id_, name=name, competition_id=competition_id,
                                                       competition=competition)
                                           for id_, name, competition_id, competition in clubs])


@app.head("/api/v1/players", tags=["Players"], response_model=SearchPage, include_in_schema=False)
@app.get("/api/v1/players", tags=["Players"], response_model=SearchPage)
def search_players(filters: Annotated[SearchFilters, Query()], session: DB):
    """Search current import versions of historical player-club-season profiles."""
    statement, ordering = filtered_performances(filters)
    total = session.scalar(select(func.count()).select_from(statement.subquery()))
    rows = session.execute(statement.order_by(*ordering).limit(filters.limit).offset(filters.offset))
    return SearchPage(total=total, limit=filters.limit, offset=filters.offset,
                      results=[serialize_performance(row) for row in rows])


@app.head("/api/v1/players/{player_id}", tags=["Players"], response_model=PlayerProfile, include_in_schema=False)
@app.get("/api/v1/players/{player_id}", tags=["Players"], response_model=PlayerProfile)
def player_profile(player_id: PlayerId, session: DB):
    player = require_player(session, player_id)
    rows = session.execute(performance_query().where(
        PlayerSeasonStats.player_id == player_id
    ).order_by(PlayerSeasonStats.season_id.desc(), PlayerSeasonStats.id)).all()
    return PlayerProfile(player=summarize(player), performances=[
        serialize_performance(row) for row in rows
    ], profile_metrics={row[0].id: profile_metrics(row[0]) for row in rows})


@app.head("/api/v1/players/{player_id}/valuations", tags=["Players"], response_model=ValuationHistory, include_in_schema=False)
@app.get("/api/v1/players/{player_id}/valuations", tags=["Players"], response_model=ValuationHistory)
def valuation_history(
    player_id: PlayerId, session: DB, as_of: date | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
):
    require_player(session, player_id)
    statement = valuation_query().where(ExternalPlayerIdentity.player_id == player_id)
    if as_of is not None:
        statement = statement.where(MarketValuation.observed_on <= as_of)
    rows = session.execute(statement.order_by(
        MarketValuation.observed_on.desc(), MarketValuation.id.desc()
    ).limit(limit).offset(offset))
    return ValuationHistory(player_id=player_id, observations=[
        Valuation(provider=provider.code, release=batch.release,
                  observed_on=item.observed_on, amount_eur=item.amount_eur)
        for item, provider, batch in rows
    ])


@app.head("/api/v1/comparisons", tags=["Comparison"], response_model=list[Performance], include_in_schema=False)
@app.get("/api/v1/comparisons", tags=["Comparison"], response_model=list[Performance])
def compare_profiles(profile_id: Annotated[list[int], Query(min_length=2, max_length=3)], session: DB):
    """Return two or three profiles from the same season label and provider."""
    return [serialize_performance(row) for row in comparison_rows(profile_id, session)]


def comparison_rows(profile_id, session):
    if any(identifier < 1 or identifier > 2_147_483_647 for identifier in profile_id):
        raise HTTPException(422, "Comparison profile IDs must be positive database IDs.")
    if len(set(profile_id)) != len(profile_id):
        raise HTTPException(422, "Comparison profile IDs must be distinct.")
    rows = session.execute(performance_query().where(PlayerSeasonStats.id.in_(profile_id)))
    profiles = {row[0].id: row for row in rows}
    if len(profiles) != len(profile_id):
        raise HTTPException(404, "At least one active profile was not found.")
    if len({(row[4].label, row[5].id) for row in profiles.values()}) != 1:
        raise HTTPException(422, "Compare profiles from the same season and provider.")
    return [profiles[identifier] for identifier in profile_id]


@app.head("/api/v1/comparisons/metrics", tags=["Comparison"], response_model=ComparisonAnalysis, include_in_schema=False)
@app.get("/api/v1/comparisons/metrics", tags=["Comparison"], response_model=ComparisonAnalysis)
def compare_metrics(
    profile_id: Annotated[list[int], Query(min_length=1, max_length=3)],
    template: Annotated[str, Query(min_length=1, max_length=8)],
    session: DB,
    competition_id: Annotated[int | None, Query(gt=0, le=2_147_483_647)] = None,
    min_minutes: Annotated[int, Query(ge=90, le=5000)] = DEFAULT_MINUTES,
):
    """Benchmark one to three profiles against the existing comparison cohort."""
    if template not in TEMPLATES:
        raise HTTPException(422, "Choose a supported comparison template.")
    rows = comparison_rows(profile_id, session)
    if competition_id is not None and competition_id not in {row[3].id for row in rows}:
        raise HTTPException(422, "Choose one of the selected leagues or the pooled scope.")
    return analyse(session, rows, template, competition_id, min_minutes)


@app.head("/api/v1/shortlist", tags=["Shortlist"], response_model=list[ShortlistItem], include_in_schema=False)
@app.get("/api/v1/shortlist", tags=["Shortlist"], response_model=list[ShortlistItem])
def list_shortlist(session: DB):
    rows = session.execute(select(Player, ShortlistEntry.created_at)
                           .join(ShortlistEntry, ShortlistEntry.player_id == Player.id)
                           .join(Shortlist, ShortlistEntry.shortlist_id == Shortlist.id)
                           .where(Shortlist.name == LOCAL_SHORTLIST)
                           .order_by(ShortlistEntry.created_at.desc(), Player.id))
    return [ShortlistItem(player=summarize(player), added_at=added_at) for player, added_at in rows]


@app.put("/api/v1/shortlist/{player_id}", tags=["Shortlist"], status_code=204)
def add_shortlist(player_id: PlayerId, session: DB):
    require_player(session, player_id)
    session.execute(insert(Shortlist).values(name=LOCAL_SHORTLIST).on_conflict_do_nothing(
        index_elements=[Shortlist.name]
    ))
    shortlist_id = session.scalar(select(Shortlist.id).where(Shortlist.name == LOCAL_SHORTLIST))
    session.execute(insert(ShortlistEntry).values(
        shortlist_id=shortlist_id, player_id=player_id
    ).on_conflict_do_nothing(index_elements=[ShortlistEntry.shortlist_id, ShortlistEntry.player_id]))
    session.commit()
    return Response(status_code=204)


@app.delete("/api/v1/shortlist/{player_id}", tags=["Shortlist"], status_code=204)
def remove_shortlist(player_id: PlayerId, session: DB):
    require_player(session, player_id)
    session.execute(delete(ShortlistEntry).where(
        ShortlistEntry.shortlist_id == select(Shortlist.id).where(
            Shortlist.name == LOCAL_SHORTLIST
        ).scalar_subquery(), ShortlistEntry.player_id == player_id,
    ))
    session.commit()
    return Response(status_code=204)


