"""Competition-season cohort analytics for the local comparison workflow."""

from scoutiq_db.models import Competition, DatasetProvider, PlayerSeasonStats, Season
from scoutiq_ingest.metrics import METRICS, MINIMUM_SAMPLE, TEMPLATES, midrank

from .queries import performance_query
from .schemas import ComparisonAnalysis, ComparisonMetric, MetricValue


def metric_value(identifier, profile):
    metric = METRICS[identifier]
    fields = profile.metric_observations or {}
    total = None
    if metric.operation == "rate":
        total = fields.get(metric.columns[0])
    elif metric.operation == "difference" and all(column in fields for column in metric.columns):
        total = fields[metric.columns[0]] - fields[metric.columns[1]]
    return MetricValue(id=identifier, name=metric.name, unit=metric.unit, category=metric.category,
                       description=metric.description, value=metric.value(fields, profile.minutes), total=total)


def profile_metrics(profile):
    if not profile.metric_observations:
        return []
    identifiers = dict.fromkeys(identifier for _, (name, position, keys) in TEMPLATES.items()
                                if position == profile.position for identifier in keys.split())
    return [metric_value(identifier, profile) for identifier in identifiers]


def analyse(session, selected, template, competition_id, minimum_minutes):
    name, position, keys = TEMPLATES[template]
    _, _, _, _, season, provider, _ = selected[0]
    criteria = [
        Season.label == season.label, DatasetProvider.id == provider.id,
        PlayerSeasonStats.position == position, PlayerSeasonStats.minutes >= minimum_minutes,
    ]
    if competition_id is not None:
        criteria.append(Competition.id == competition_id)
    cohort = session.execute(
        performance_query().where(*criteria).with_only_columns(
            PlayerSeasonStats.minutes, PlayerSeasonStats.metric_observations, Competition.name,
            maintain_column_froms=True,
        )
    ).all()
    warnings = []
    if any(item[0].position != position for item in selected):
        warnings.append("The manual template uses one broad role as its reference. Some selected profiles have another recorded role.")
    if any(item[0].minutes < minimum_minutes for item in selected):
        warnings.append("Low playing time: selected profiles below the reference minutes threshold show raw values only.")
    if competition_id is None:
        warnings.append("Pooled league percentiles do not adjust for differences in league strength.")
    elif any(item[3].id != competition_id for item in selected):
        warnings.append("Some selected profiles are from another league and are benchmarked against the selected reference league.")
    metrics = []
    for identifier in keys.split():
        metric = METRICS[identifier]
        values = []
        reference = [value for minutes, fields, _ in cohort
                     if (value := metric.value(fields or {}, minutes)) is not None]
        valid = (metric.direction != "context" and len(reference) >= MINIMUM_SAMPLE
                 and len(set(reference)) > 1)
        for profile, *_ in selected:
            observation = metric_value(identifier, profile)
            value = metric.value(profile.metric_observations or {}, profile.minutes)
            if valid and value is not None and profile.minutes >= minimum_minutes:
                observation.percentile = float(midrank(value, reference, metric.direction))
            values.append(observation)
        metrics.append(ComparisonMetric(
            id=identifier, name=metric.name, unit=metric.unit, category=metric.category,
            description=metric.description, direction=metric.direction, reference_count=len(reference),
            radar=all(item.percentile is not None for item in values), values=values,
        ))
    if sum(metric.radar for metric in metrics) < 3:
        warnings.append("The radar needs at least three usable axes. Each needs observations for all selected profiles and at least five varied reference values.")
    return ComparisonAnalysis(template=name, position=position, competitions=sorted({item[2] for item in cohort}),
                              reference_count=len(cohort), minimum_minutes=minimum_minutes, season=season.label,
                              provider=provider.code, warnings=warnings, metrics=metrics)
