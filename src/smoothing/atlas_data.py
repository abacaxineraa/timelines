"""Load and validate curated event and period-name data for the atlas."""

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence


EVENT_LAYERS = {"regional", "wars_and_battles", "other"}
GLOBAL_GROUP = "global"


@dataclass(frozen=True)
class Event:
    id: str
    label: str
    start_year: int
    end_year: int
    layer: str
    region_group: str
    source_sections: tuple[str, ...]
    source_cells: tuple[str, ...]


@dataclass(frozen=True)
class PeriodName:
    lineage_id: str
    label: str
    start_year: int
    end_year: int
    source_cells: tuple[str, ...]


@dataclass(frozen=True)
class AtlasData:
    events: tuple[Event, ...]
    period_names: tuple[PeriodName, ...]


def _read_rows(path: Path, fields: tuple[str, ...]) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None or not set(fields).issubset(reader.fieldnames):
            raise ValueError(f"{path.name} is missing required columns: {', '.join(fields)}")
        return list(reader)


def _references(value: str, field: str, filename: str) -> tuple[str, ...]:
    references = tuple(dict.fromkeys(part.strip() for part in value.split(";") if part.strip()))
    if not references:
        raise ValueError(f"{filename} row is missing {field}")
    return references


def _year(value: str, field: str, filename: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{filename} has invalid {field}: {value!r}") from error


def load_atlas_data(data_dir: Path) -> AtlasData:
    data_dir = Path(data_dir)
    lineages = _read_rows(
        data_dir / "lineages.csv",
        ("id", "label", "group"),
    )
    lineages += _read_rows(
        data_dir / "lineages_extra.csv",
        ("id", "label", "group"),
    )
    lineage_ids = {row["id"] for row in lineages if row["id"]}
    groups = {row["group"] for row in lineages if row["group"]}

    section_groups: dict[str, str] = {}
    for row in _read_rows(
        data_dir / "event_region_groups.csv",
        ("source_section", "region_group"),
    ):
        section = row["source_section"].strip().upper()
        group = row["region_group"].strip()
        if not section or group not in groups | {GLOBAL_GROUP}:
            raise ValueError(f"event_region_groups.csv has invalid mapping: {row!r}")
        if section in section_groups and section_groups[section] != group:
            raise ValueError(f"event_region_groups.csv maps {section!r} more than once")
        section_groups[section] = group

    events = []
    event_ids = set()
    for row in _read_rows(
        data_dir / "events.csv",
        ("id", "layer", "label", "start_year", "end_year", "source_sections", "source_cells"),
    ):
        event_id = row["id"].strip()
        label = row["label"].strip()
        layer = row["layer"].strip()
        if not event_id or event_id in event_ids:
            raise ValueError(f"events.csv has missing or duplicate id: {event_id!r}")
        if layer not in EVENT_LAYERS:
            raise ValueError(f"events.csv has invalid layer for {event_id!r}: {layer!r}")
        if not label:
            raise ValueError(f"events.csv has empty label for {event_id!r}")
        sections = _references(row["source_sections"], "source_sections", "events.csv")
        cells = _references(row["source_cells"], "source_cells", "events.csv")
        if len(sections) != len(cells):
            raise ValueError(f"events.csv source sections/cells do not align for {event_id!r}")
        start_year = _year(row["start_year"], "start_year", "events.csv")
        end_year = _year(row["end_year"], "end_year", "events.csv")
        if end_year < start_year:
            raise ValueError(f"events.csv has reversed year interval for {event_id!r}")
        mapped_groups = {
            section_groups.get(section.upper(), GLOBAL_GROUP)
            for section in sections
        } - {GLOBAL_GROUP}
        region_group = next(iter(mapped_groups)) if len(mapped_groups) == 1 else GLOBAL_GROUP
        events.append(Event(event_id, label, start_year, end_year, layer, region_group, sections, cells))
        event_ids.add(event_id)

    period_names = []
    for row in _read_rows(
        data_dir / "period_names.csv",
        ("lineage_id", "label", "start_year", "end_year", "source_cells"),
    ):
        lineage_id = row["lineage_id"].strip()
        label = row["label"].strip()
        if lineage_id not in lineage_ids:
            raise ValueError(f"period_names.csv references unknown lineage: {lineage_id!r}")
        if not label:
            raise ValueError(f"period_names.csv has empty label for {lineage_id!r}")
        start_year = _year(row["start_year"], "start_year", "period_names.csv")
        end_year = _year(row["end_year"], "end_year", "period_names.csv")
        if end_year <= start_year:
            raise ValueError(f"period_names.csv has invalid year interval for {lineage_id!r}")
        cells = _references(row["source_cells"], "source_cells", "period_names.csv")
        period_names.append(PeriodName(lineage_id, label, start_year, end_year, cells))

    events.sort(key=lambda event: (event.region_group, event.start_year, event.label, event.id))
    period_names.sort(key=lambda name: (name.lineage_id, name.start_year, name.label))
    return AtlasData(tuple(events), tuple(period_names))


def names_at(
    lineage_id: str,
    year: float,
    base_label: str,
    periods: Sequence[PeriodName],
) -> tuple[str, ...]:
    labels = sorted({
        period.label
        for period in periods
        if period.lineage_id == lineage_id and period.start_year <= year < period.end_year
    })
    return tuple(labels) if labels else (base_label,)
