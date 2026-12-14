"""Offline V3 position-evidence adapter. The application never imports it."""
import gzip
import json

from sqlalchemy import text
from sqlalchemy.orm import Session

from scoutiq_api.analysis_roles import RoleEvidence, resolve_role, select_role
from scoutiq_db.config import database_engine
from scoutiq_ingest.metrics import TEMPLATES

from scripts.audit_lineup_profiles import load_profile_rows
from scripts.audit_lineup_source import OUT
from scripts.similarity_experiment import evaluate, fingerprint, v1


def historical_role(profile, evidence):
    original = resolve_role(profile)
    quality = evidence.get("confidence")
    if quality == "conflicting" or quality == "insufficient" and evidence.get("sample",0) >= 5:
        return original.model_copy(update={
            "basis": "broad_fallback", "roles": [],
            "explanation": "The recorded starts do not establish a compatible historical position.",
        })
    if quality != "recorded_starts":
        explanation = f"Historical starts: {quality or 'unavailable'}. Statistical fallback."
        fallback_roles = [role.model_copy(update={"explanation": role.explanation+" "+explanation})
                          for role in original.roles]
        return original.model_copy(update={"roles":fallback_roles,
                                           "explanation":original.explanation+" "+explanation})
    supported = evidence["compatible"]
    goalkeeper = "goalkeeper" in original.recorded_positions
    if ("gk" in supported) != goalkeeper:
        return original.model_copy(update={
            "basis":"broad_fallback","roles":[],
            "explanation":"Recorded starter evidence conflicts with goalkeeper classification.",
        })
    observations = ", ".join(f"{name} {count}" for name,count in sorted(evidence["starts"].items()))
    roles = [RoleEvidence(template=role,label=TEMPLATES[role][0],basis="verified",
                          source="Matched domestic starting listings and positive-minute appearances",
                          explanation=f"Recorded starts include {observations}.") for role in supported]
    primary = next(item for item in roles if item.template==evidence["primary_family"])
    return select_role(original.recorded_positions,roles,primary)


def main():
    evidence=json.loads((OUT/"player-positions.json").read_text(encoding="utf8"))
    with gzip.open(".phase2/similarity-v1.jsonl.gz","rt",encoding="utf8") as baseline:
        metadata = json.loads(next(baseline))["metadata"]
    with Session(database_engine()) as db:
        db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        rows=load_profile_rows(db)
    assert fingerprint(rows)==evidence["snapshot"]==metadata["snapshot"]
    metadata["version"]="v3"
    with gzip.open(OUT/"similarity-v3.jsonl.gz","wt",encoding="utf8") as output:
        output.write(json.dumps({"metadata":metadata})+"\n")
        for entry in evaluate(rows,v1,role_resolver=lambda p:historical_role(p,evidence["profiles"][str(p.id)])):
            output.write(json.dumps(entry,allow_nan=False,ensure_ascii=False)+"\n")


if __name__=="__main__":
    main()
