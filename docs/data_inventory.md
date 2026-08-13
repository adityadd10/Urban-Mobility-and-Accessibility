# Data Inventory — Urban Mobility & Accessibility Intelligence Platform

Generated: 2026-08-13
Status: **Verified against live sources** (downloaded and schema-inspected, not assumed)

All URLs below were resolved programmatically via the OpenCity CKAN API
(`https://data.opencity.in/api/3/action/package_show?id=...`) and confirmed by
downloading and unzipping the actual resources. Do not hard-code these URLs into
ingestion code — the pipeline must resolve them at runtime via the CKAN API using
the dataset slugs/ids below, so it keeps working when OpenCity republishes a newer
resource (e.g. "August 2026" GTFS).

---

## 1. HMRL Metro GTFS

| Field | Value |
|---|---|
| Provider | Government of Telangana (published via HMRL) |
| Portal | OpenCity CKAN mirror |
| Dataset id | `4e72c202-4cdb-4437-a629-ffcbe9519f73` |
| Dataset page | https://data.opencity.in/dataset/hyderabad-metro-rail-gtfs (id-based) |
| Resource | `HMRL GTFS July 2026`, format ZIP |
| Resource URL | https://data.opencity.in/dataset/4e72c202-4cdb-4437-a629-ffcbe9519f73/resource/5fa250e1-3104-4ca7-ad31-4fa3321f6255/download/telangana_opendata_gtfs_hmrl_03_july_2026.zip |
| CKAN discovery endpoint | `GET /api/3/action/package_show?id=4e72c202-4cdb-4437-a629-ffcbe9519f73` |
| License | "Other (Public Domain)" (`other-pd`) on OpenCity. **Also carries HMRL's own open-data terms** (attribution required: *"Contains data provided by Hyderabad Metro Rail Ltd."*, no endorsement claim, no warranty) — apply both. |
| Last modified | 2026-07-29 |
| Feed validity | `feed_start_date=20260703`, `feed_end_date=20300101` |
| Machine-accessible? | **Yes** — direct HTTPS ZIP, no form. (HMRL's own site, hmrl.co.in, gates the same data behind a Google Form — we bypass that by sourcing from the OpenCity mirror, which satisfies the "no manual download" requirement.) |

**Actual files present** (inspected, not assumed): `agency.txt`, `calendar.txt`, `fare_attributes.txt`, `fare_rules.txt`, `stops.txt`, `routes.txt`, `trips.txt`, `stop_times.txt`, `shapes.txt`, `feed_info.txt`. No `calendar_dates.txt`.

**Record counts:** 705 stops (includes parent + platform-level `location_type` 0/1 rows), 3 routes (Red/Green/Blue lines), 2,820 trips, 61,236 stop_times rows, `shapes.txt` present (90KB) so route geometry is available.

**Schema notes:**
- `stops.txt` has `location_type` + `parent_station` (station/platform hierarchy) — must be handled in staging (don't double-count platforms as stops).
- `routes.txt` includes `route_color`/`route_text_color` — useful for Power BI/map styling.
- Coordinates present and in-range for Hyderabad (spot-checked Miyapur: 17.4965, 78.3730).

---

## 2. TGSRTC Bus GTFS (primary bus source) + bus-stop CSV/KML (fallback, not used)

| Field | Value |
|---|---|
| Provider | Telangana State Road Transport Corporation (TGSRTC) |
| Portal | OpenCity CKAN mirror, dataset `hyderabad-bus-stops` |
| Dataset id | `88e2d145-7ec6-4666-88dd-6cf18b18312e` |
| GTFS resource URL | https://data.opencity.in/dataset/88e2d145-7ec6-4666-88dd-6cf18b18312e/resource/1b0d18bb-b2fb-4a79-8ed0-1e071da5790c/download/telangana_opendata_gtfs_tgsrtc_08_february_2026.zip |
| CSV fallback resource | https://data.opencity.in/dataset/88e2d145-7ec6-4666-88dd-6cf18b18312e/resource/1f531384-0f96-4d5f-b2ec-f5a2c772d758/download/hyd_stops.csv |
| KML fallback resource | https://data.opencity.in/dataset/88e2d145-7ec6-4666-88dd-6cf18b18312e/resource/a34d31f8-0dd1-4bcf-90a8-21b634fddae6/download/hyd_bus_stops.kml |
| License | "Other (Public Domain)" |
| Last modified | GTFS 2026-02-18; CSV 2026-02-18 |
| Machine-accessible? | Yes, direct HTTPS |

**Decision:** Use the GTFS ZIP as the sole bus source. The standalone `hyd_stops.csv` was
diffed against `tgsrtc/stops.txt` and is **the same stop table** (identical columns
`stop_id,stop_name,zone_id,stop_lat,stop_lon,stop_desc` and identical sample rows) —
confirms master-prompt rule 5 ("do not duplicate the same bus-stop information from
multiple sources"). CSV/KML are registered in `sources.yaml` as `enabled: false`
fallbacks only, used if the GTFS resource ever disappears.

**Actual files present:** `agency.txt`, `feed_info.txt`, `stops.txt`, `routes.txt`,
`calendar.txt`, `trips.txt`, `stop_times.txt`. **No `shapes.txt`** (no route-line
geometry for buses — document this limitation), **no `calendar_dates.txt`**,
**no `fare_*`**.

**Record counts:** 5,028 stops, 1,031 routes, 44,892 trips, **1,132,807 stop_times
rows** (this is the largest file in the whole pipeline — ~46MB; plan chunked
loading, not a single pandas `read_csv` into memory-naive processing).

**Scope-control finding:** TGSRTC is a *state-wide* operator — stops/routes extend
outside Greater Hyderabad. The ingestion/staging layer must spatially filter stops
to a Hyderabad bounding box / GHMC boundary before they enter the grid model,
otherwise zone-level metrics will be diluted by out-of-city stops.

---

## 3. OpenStreetMap (Overpass API)

| Field | Value |
|---|---|
| Primary endpoint | `https://overpass-api.de/api/interpreter` |
| Fallback endpoint | `https://overpass.kumi.systems/api/interpreter` |
| Tested | Yes — main endpoint returned a 504-style "server too busy" HTML error on both an `area["name"=Hyderabad"]` query and a bbox query; the Kumi mirror succeeded immediately on the same bbox query (952 `amenity=hospital` nodes in bbox `17.20,78.20,17.60,78.70`). |
| License | ODbL 1.0 (attribution + share-alike on derived data) |
| Implication for pipeline | **Must implement multi-endpoint fallback + retry/backoff by default**, not as an edge case — the primary public server visibly throttles/queues during normal use. |

**Planned extraction categories** (small, separate queries per master-prompt rule 6):
`amenity=hospital`, `amenity=clinic`, `amenity=school`, `amenity=college`/`university`,
`highway=*` (major roads only: `primary,secondary,tertiary,trunk`), `railway=station`,
`public_transport=platform` (cross-check vs GTFS stops), all clipped to a Hyderabad
bounding box derived from the GHMC boundary (§5).

---

## 4. UDISE+ 2024–25 (school attributes — NOT a spatial source)

| Field | Value |
|---|---|
| Provider | Government of India (UDISE+), via OpenCity |
| Dataset id | `9d959320-f159-4805-b7b5-3d4b337be5a2` |
| Resources | Hyderabad Profile Pt.1/Pt.2, Facilities, Enrolment Pt.1/Pt.2, Teachers (all CSV), + schema PDF |
| Example resource URL | https://data.opencity.in/dataset/9d959320-f159-4805-b7b5-3d4b337be5a2/resource/1883be80-5dd9-49cd-94c4-f677c2b4aa1f/download/3622_prof1.csv |
| License | "Other (Public Domain)" |
| Record count | 3,182 schools (Hyderabad district) |

**Critical finding (schema-inspected, not assumed):** the Profile and Facilities
files contain **no latitude/longitude columns** — only `pincode`,
`lgd_urban_local_body_name`, `lgd_ward_name`, block/district identifiers. There is
**no reliable point geometry in UDISE+**.

**Decision (per master-prompt §7 fallback rule):** UDISE+ is downgraded from a
spatial source to an **attribute enrichment source**. School *locations* for the
accessibility grid come from OSM (`amenity=school`); UDISE+ is joined at ward level
only, to power a supplementary ward-level enrollment/facility mart. This is
documented as a limitation in `docs/methodology.md` and in the README — it is not
silently patched with fabricated coordinates.

---

## 5. Administrative Boundaries / Wards

| Field | Value |
|---|---|
| Dataset | `hyderabad-wards-info` (OpenCity), dataset id `15cb7d8d-eed1-4aad-8cd7-f281cbf4f94f` |
| Resources | GHMC Wards Map 2022 (KML), GHMC Zones Map 2022 (KML), GHMC Boundary Map (KML) |
| Boundary resource URL | https://data.opencity.in/dataset/15cb7d8d-eed1-4aad-8cd7-f281cbf4f94f/resource/bc818c3d-9c7c-4047-a451-ba463d9710b2/download/fc191d52-4b8a-4e2f-8fb8-0359746037d7.kml |
| License | Public Domain |
| Coverage | GHMC only, 2022 delimitation (145 wards). Note: a 2025 delimitation reportedly increased ward count to ~300 GHMC-wide, but no machine-readable updated boundary file was found on OpenCity/data.telangana.gov.in at inspection time — using the 2022 KML and documenting it as the boundary vintage. |

This boundary defines the Hyderabad bounding box used to spatially clip TGSRTC
stops, OSM extracts, and the WorldPop raster.

---

## 6. Population — WorldPop

| Field | Value |
|---|---|
| Dataset | WorldPop India, unconstrained individual countries, 2020, 100m |
| Direct GeoTIFF URL | https://data.worldpop.org/GIS/Population/Global_2000_2020/2020/IND/ind_ppp_2020.tif |
| Format / size | GeoTIFF, ~1.72 GB (whole India) |
| License | CC BY 4.0 |
| Resolution | ~100m (3 arc-seconds) |
| Year | 2020 (most recent full-India raster from this WorldPop series at inspection time — no 2024/2025 India raster found; documented as a data-vintage limitation, not fabricated as current) |

**Handling plan:** never download 1.72GB just to use a Hyderabad-sized subset.
Ingestion opens the raster with `rasterio` via HTTP range reads
(`/vsicurl/https://...tif`) and windows-reads only the Hyderabad bbox, writing a
small clipped GeoTIFF to `data/raw/population/`. This satisfies §8 ("pipeline
should handle it," "do not manually download/preprocess").

---

## 7. Cross-cutting findings that change the plan

1. **HMRL's own portal is form-gated; OpenCity is not.** We standardize on OpenCity
   as the resolution layer for all four government-sourced datasets (HMRL GTFS,
   TGSRTC GTFS, UDISE+, GHMC boundaries) because it's the only one of the three
   candidate registries (HMRL direct, Telangana Open Data Portal, OpenCity) that is
   both machine-readable **and** consistently returns a CKAN JSON API. The
   Telangana Open Data Portal (`data.telangana.gov.in`) page rendered as a
   JS-driven SPA shell when fetched headlessly — not reliably scrapable without a
   browser — so it's recorded as a secondary/manual-fallback registry only.
2. **UDISE+ has no coordinates.** Confirmed by direct inspection, not assumed. This
   removes "school points from UDISE" from the MUST-HAVE spatial pipeline; OSM
   becomes the sole spatial source for education facilities, UDISE+ becomes a
   should-have ward-level attribute mart.
3. **TGSRTC `stop_times.txt` is 1.13M rows / 46MB** — the single biggest data-volume
   risk to the 2–3 day timeline. Plan chunked/streaming load into
   Snowflake (or DuckDB in local mode), not full in-memory pandas processing.
4. **TGSRTC has no `shapes.txt`.** Bus route lines cannot be drawn on the map from
   GTFS alone; only stop points and scheduled trip/stop-time data are available for
   buses. Metro (HMRL) does have `shapes.txt`. Document this asymmetry in the
   dashboard (bus routes shown as stop clusters + schedule, not polylines).
5. **Overpass's public main endpoint is flaky under normal load** (confirmed live,
   not hypothetical) — the fallback-mirror + retry/backoff requirement in the
   master prompt is validated as necessary, not precautionary.
6. **WorldPop's newest full-India raster available is 2020.** Any 2024-era
   population claim in dashboard copy must be phrased as "2020 WorldPop
   modelled population," not implied as current.
