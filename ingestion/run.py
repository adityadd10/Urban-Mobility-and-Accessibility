"""Ingestion pipeline entrypoint.

    python -m ingestion.run                # run everything
    python -m ingestion.run --only gtfs     # run one step
    python -m ingestion.run --force         # ignore cache, re-download everything

Order matters: boundaries must run before OSM and population, because both
depend on the real Hyderabad bbox derived from the GHMC boundary KML. GTFS and
UDISE are independent of the boundary and of each other, so they run in
parallel via a thread pool (they're I/O-bound network calls).

Criticality (config/sources.yaml `criticality`) decides whether a failed
source aborts the whole run:
  critical      -> pipeline fails (raise / non-zero exit)
  should_have / nice_to_have / non_critical -> logged as unavailable, pipeline continues
"""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any, Callable

from ingestion.gtfs.gtfs_downloader import ingest_gtfs
from ingestion.opencity.boundary_downloader import ingest_boundaries
from ingestion.osm.extract_osm import ingest_osm
from ingestion.population.worldpop_downloader import ingest_population
from ingestion.udise.udise_downloader import ingest_udise
from src.utilities.config import load_sources, metadata_dir
from src.utilities.logging_config import configure_logging, get_logger

logger = get_logger(__name__, source="orchestrator")


def check_sources() -> dict[str, Any]:
    sources = load_sources()
    report = {}
    for name, cfg in sources.items():
        report[name] = {"enabled": cfg.get("enabled", False), "criticality": cfg.get("criticality", "unknown")}
    logger.info("Source registry: %d sources declared, %d enabled",
                len(sources), sum(1 for v in report.values() if v["enabled"]))
    return report


def _run_step(name: str, fn: Callable[[], Any], criticality: str) -> dict[str, Any]:
    try:
        result = fn()
        return {"name": name, "status": "success", "result": result}
    except Exception as exc:  # noqa: BLE001
        logger.error("Step %s failed: %s", name, exc)
        if criticality == "critical":
            return {"name": name, "status": "failed_critical", "error": str(exc)}
        return {"name": name, "status": "failed_non_critical", "error": str(exc)}


def run_pipeline(only: list[str] | None = None, force: bool = False) -> dict[str, Any]:
    pipeline_run_id = str(uuid.uuid4())
    configure_logging(pipeline_run_id=pipeline_run_id)
    started = datetime.now(timezone.utc)
    logger.info("=== Ingestion pipeline run %s starting ===", pipeline_run_id)

    sources = load_sources()
    steps: dict[str, Any] = {}

    def crit(name: str) -> str:
        return sources.get(name, {}).get("criticality", "should_have")

    want = lambda step: only is None or step in only  # noqa: E731

    # Step 1: boundaries (needed by OSM + population) — always first if requested at all.
    if want("boundaries"):
        steps["boundaries"] = _run_step(
            "boundaries", lambda: ingest_boundaries(pipeline_run_id, force=force), crit("ghmc_boundaries")
        )

    if "boundaries" in steps:
        boundary_ok = steps["boundaries"]["status"] == "success"
    else:
        # Boundary step wasn't requested this run (--only excluded it) — fall back
        # to checking whether a prior run already derived the bbox on disk.
        from src.utilities.config import raw_dir
        boundary_ok = (raw_dir("boundaries") / "hyderabad_bbox.json").exists()

    # Step 2: independent network sources in parallel.
    parallel_jobs: dict[str, Callable[[], Any]] = {}
    if want("gtfs_hmrl"):
        parallel_jobs["gtfs_hmrl"] = lambda: ingest_gtfs("hmrl_gtfs", pipeline_run_id, force=force)
    if want("gtfs_tgsrtc"):
        parallel_jobs["gtfs_tgsrtc"] = lambda: ingest_gtfs("tgsrtc_gtfs", pipeline_run_id, force=force)
    if want("udise"):
        parallel_jobs["udise"] = lambda: ingest_udise(pipeline_run_id, force=force)

    if parallel_jobs:
        with ThreadPoolExecutor(max_workers=len(parallel_jobs)) as pool:
            future_to_name = {pool.submit(fn): name for name, fn in parallel_jobs.items()}
            for future in as_completed(future_to_name):
                name = future_to_name[future]
                source_key = {"gtfs_hmrl": "hmrl_gtfs", "gtfs_tgsrtc": "tgsrtc_gtfs", "udise": "udise_schools"}[name]
                try:
                    result = future.result()
                    steps[name] = {"name": name, "status": "success", "result": result}
                except Exception as exc:  # noqa: BLE001
                    logger.error("Step %s failed: %s", name, exc)
                    status = "failed_critical" if crit(source_key) == "critical" else "failed_non_critical"
                    steps[name] = {"name": name, "status": status, "error": str(exc)}

    # Step 3: OSM + population depend on the bbox from step 1.
    if want("osm"):
        if boundary_ok:
            try:
                osm_result = ingest_osm(pipeline_run_id, force=force)
                cats = osm_result["categories"]
                n_ok = sum(1 for c in cats.values() if "error" not in c)
                n_total = len(cats)
                if n_ok == 0:
                    status = "failed_critical" if crit("osm_overpass") == "critical" else "failed_non_critical"
                elif n_ok < n_total:
                    status = "partial_success"
                else:
                    status = "success"
                steps["osm"] = {"name": "osm", "status": status, "result": osm_result,
                                 "categories_succeeded": f"{n_ok}/{n_total}"}
            except Exception as exc:  # noqa: BLE001
                logger.error("Step osm failed: %s", exc)
                status = "failed_critical" if crit("osm_overpass") == "critical" else "failed_non_critical"
                steps["osm"] = {"name": "osm", "status": status, "error": str(exc)}
        else:
            steps["osm"] = {"name": "osm", "status": "skipped_dependency_failed"}

    if want("population"):
        if boundary_ok:
            steps["population"] = _run_step(
                "population", lambda: ingest_population(pipeline_run_id), crit("population_worldpop")
            )
        else:
            steps["population"] = {"name": "population", "status": "skipped_dependency_failed"}

    finished = datetime.now(timezone.utc)
    any_critical_failure = any(s.get("status") in ("failed_critical",) for s in steps.values()) or (
        steps.get("osm", {}).get("status") == "skipped_dependency_failed" and crit("osm_overpass") == "critical"
    )

    summary = {
        "pipeline_run_id": pipeline_run_id,
        "started": started.isoformat(),
        "finished": finished.isoformat(),
        "duration_seconds": (finished - started).total_seconds(),
        "steps": steps,
        "overall_status": "FAILED" if any_critical_failure else "SUCCESS",
    }

    summary_path = metadata_dir() / f"run_summary_{pipeline_run_id}.json"
    summary_path.write_text(json.dumps(summary, indent=2, default=str))
    logger.info("=== Pipeline run %s finished: %s (summary: %s) ===",
                pipeline_run_id, summary["overall_status"], summary_path)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Urban Mobility ingestion pipeline")
    parser.add_argument("--only", nargs="*", choices=["boundaries", "gtfs_hmrl", "gtfs_tgsrtc", "udise", "osm", "population"],
                         help="Run only these steps (default: all)")
    parser.add_argument("--force", action="store_true", help="Ignore cache, re-download everything")
    parser.add_argument("--check-sources", action="store_true", help="Just print the source registry and exit")
    args = parser.parse_args()

    if args.check_sources:
        configure_logging()
        print(json.dumps(check_sources(), indent=2))
        return 0

    summary = run_pipeline(only=args.only, force=args.force)
    print(json.dumps({k: v for k, v in summary.items() if k != "steps"}, indent=2))
    for name, step in summary["steps"].items():
        print(f"  {name}: {step['status']}")
    return 0 if summary["overall_status"] == "SUCCESS" else 1


if __name__ == "__main__":
    sys.exit(main())
