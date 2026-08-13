"""Tests for src.utilities.config — no network required."""
import pytest

from src.utilities.config import get_source, load_scoring, load_sources


def test_load_sources_returns_all_declared_sources():
    sources = load_sources()
    expected = {
        "hmrl_gtfs", "tgsrtc_gtfs", "hyderabad_bus_stops_csv",
        "osm_overpass", "udise_schools", "ghmc_boundaries", "population_worldpop",
    }
    assert expected.issubset(sources.keys())


@pytest.mark.parametrize("name", ["hmrl_gtfs", "tgsrtc_gtfs", "ghmc_boundaries", "population_worldpop"])
def test_critical_sources_are_enabled_and_marked_critical(name):
    cfg = get_source(name)
    assert cfg["enabled"] is True
    assert cfg["criticality"] == "critical"


def test_get_source_unknown_raises_keyerror():
    with pytest.raises(KeyError):
        get_source("does_not_exist")


def test_duplicate_bus_stops_csv_is_disabled_by_design():
    # config/sources.yaml documents this CSV as a verified duplicate of
    # tgsrtc_gtfs/stops.txt — it must stay disabled unless someone
    # deliberately re-enables it with a reason.
    cfg = get_source("hyderabad_bus_stops_csv")
    assert cfg["enabled"] is False


def test_scoring_weights_sum_to_one():
    scoring = load_scoring()
    weights = scoring["component_weights"]
    assert abs(sum(weights.values()) - 1.0) < 1e-9


def test_mobility_desert_definition_uses_both_score_and_population():
    scoring = load_scoring()
    desert = scoring["mobility_desert_definition"]
    assert "accessibility_score_below" in desert
    assert "population_percentile_above" in desert
