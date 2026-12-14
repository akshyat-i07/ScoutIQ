import csv
from datetime import date

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from scoutiq_api.main import app, get_session

from scoutiq_db.models import MarketValuation, PlayerSeasonStats
from scoutiq_db.seed import REAL_STATISTICS_PROVIDER, ImportSource, fixture_tables, seed, write_batch
from scoutiq_ingest.audit_csv import audit_file
from scoutiq_ingest.csv_source import SourceFiles, prepare_csv_batch
from test_phase1b_database import migrated_db  # noqa: F401


@pytest.fixture
def fixture_exports(tmp_path):
    files = SourceFiles(tmp_path / "statistics.csv", tmp_path)
    tables = fixture_tables()
    tables["stats"].append({**tables["stats"][0], "Squad": "2 squads"})
    tables["stats"].append({**tables["stats"][0], "Comp": "es La Liga"})
    tables["games"].append({**tables["games"][0], "game_id": "old", "season": "2023"})
    for name, rows in tables.items():
        filename = "player_valuations.csv" if name == "valuations" else f"{name}.csv"
        path = files.performance if name == "stats" else tmp_path / filename
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    return files


def test_csv_permission_is_checked_before_opening_files(tmp_path):
    files = SourceFiles(tmp_path / "missing.csv", tmp_path)
    with pytest.raises(PermissionError):
        prepare_csv_batch(files, local_processing_authorized=False)


def test_adapter_validates_and_filters_documented_exports(fixture_exports):
    tables, profiles, suggestions, _ = prepare_csv_batch(fixture_exports, local_processing_authorized=True)
    assert len(tables["games"]) == 2
    assert len(profiles) == 7 and len(suggestions) == 3
    assert profiles[0]["valuation_date"] == date(2025, 5, 30)
    assert profiles[3]["identity_status"] == "unmatched"


def test_csv_audit_counts_missing_types_and_duplicates(tmp_path):
    path = tmp_path / "player_valuations.csv"
    path.write_text("player_id,date,market_value_in_eur\n1,2025-05-30,0\n"
                    "1,2025-05-30,0\n2,bad,N/A\n3,2025-06-03,1\n4,2025-06-04\n", encoding="utf-8")
    result = audit_file(path, ("player_id", "date"), encoding="utf-8")
    assert (result["rows"], result["column_count"], result["malformed_rows"]) == (5, 3, 1)
    assert result["duplicate_rows"] == result["duplicate_keys"] == 1
    assert result["columns"]["market_value_in_eur"] == {
        "types": {"integer": 3, "missing": 1}, "missing": 1, "missing_percent": 25.0,
    }
    assert result["valuation_date_range"] == (date(2025, 5, 30), date(2025, 6, 3))
    assert result["invalid_valuation_dates"] == 1


@pytest.mark.parametrize("synthetic_first", [True, False])
def test_import_rejects_mixing_dataset_families(migrated_db, fixture_exports, synthetic_first):
    connection, _, _ = migrated_db
    tables, profiles, _, _ = prepare_csv_batch(fixture_exports, local_processing_authorized=True)
    sources = ImportSource(REAL_STATISTICS_PROVIDER, "transfermarkt-kaggle", "GB1", "Premier League", "test")
    if synthetic_first:
        assert seed(connection)
        with pytest.raises(ValueError, match="separate PostgreSQL databases"):
            write_batch(connection, tables, profiles, sources)
    else:
        assert write_batch(connection, tables, profiles, sources)
        assert not write_batch(connection, tables, profiles, sources)
        with pytest.raises(ValueError, match="separate PostgreSQL databases"):
            seed(connection)
    assert connection.scalar(select(func.count()).select_from(PlayerSeasonStats)) == 7


def test_csv_derived_batch_uses_same_schema(migrated_db, fixture_exports):  # noqa: F811
    connection, _, _ = migrated_db
    tables, profiles, _, _ = prepare_csv_batch(fixture_exports, local_processing_authorized=True)
    sources = ImportSource("fixture-csv-stats", "fixture-csv-values", "CSV-PL", "Fixture league", "1")
    assert write_batch(connection, tables, profiles, sources)
    assert not write_batch(connection, tables, profiles, sources)
    assert connection.scalar(select(func.count()).select_from(PlayerSeasonStats)) == 7
    assert connection.scalar(select(func.count()).select_from(MarketValuation)) == 3


    def sessions():
        with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
            yield session

    app.dependency_overrides[get_session] = sessions
    try:
        client = TestClient(app, base_url="http://localhost")
        result = client.get("/api/v1/players?q=Ana").json()
        assert result["total"] == 2
        assert {item["provider"] for item in result["results"]} == {"fixture-csv-stats"}
        assert len({item["player"]["id"] for item in result["results"]}) == 1
    finally:
        app.dependency_overrides.pop(get_session)
