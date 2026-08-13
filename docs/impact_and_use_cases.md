# Real-World Use and Impact

This project is a **decision-support artifact**, not an automatic action-taker.
It does not change anything by existing — it changes something when a planner,
researcher, or advocate uses its output as an input to a decision. That
distinction is deliberate and should be kept in every write-up of this
project: overclaiming impact would contradict the same discipline that keeps
`docs/data_inventory.md` and `config/scoring.yaml` honest about what the data
does and doesn't support.

## Who would actually use this

### 1. Transit agencies (HMRL, TGSRTC) and GHMC planning staff
- **Candidate-stop prioritization**: "if a stop is placed at lat/lon X, how
  many currently-underserved residents fall within 500m?" (the Week 8
  scenario engine) is a real capital-allocation question, usually answered by
  intuition/politics rather than a systematic population-served calculation.
- **Service-frequency gaps**: GTFS-derived scheduled-frequency-by-zone turns
  "we think coverage is uneven" into a ranked, falsifiable list.
- **Equity reporting**: population-weighted accessibility (not raw coverage %)
  surfaces high-population/low-access zones — relevant to equitable-transit
  obligations, not just network efficiency.

### 2. HMDA / urban planning bodies
- Transit-oriented development decisions depend on *accessibility*, not
  proximity-to-a-line-on-a-map. Cross-referencing transit with healthcare and
  education access (Weeks 4–5) is exactly the layered signal TOD planning
  needs and rarely has in one place.

### 3. Civic-tech / researchers / OpenCity
- OpenCity publishes raw open data hoping someone builds derived analytics on
  top of it. A working, reproducible mobility-desert methodology built
  entirely on their datasets is a legitimate contribution to send back to
  them — modest, but real, second-order impact.
- Ward-level "how well is my neighborhood served" is the substrate for
  community advocacy (RTI requests, participatory budgeting arguments) — data
  currently locked inside a GTFS zip isn't usable by a resident's association
  today; a queryable mart is.

## What can honestly be claimed (and what can't)

**Can claim**, once Week 8 lands: "Using only public, open datasets, this
pipeline identifies the N highest-population zones in Hyderabad with the
lowest transit+healthcare+education access, and quantifies how many
additional residents a candidate stop would bring within 500m of transit."
That is already a real, defensible, non-fabricated finding.

**Cannot claim**:
- Ridership or demand forecasts — the scenario engine outputs "potential
  accessibility impact," never "predicted ridership" (see
  `docs/data_inventory.md` §7 and the master-prompt caveat it implements).
- Measured before/after impact — nothing has been deployed; the claim is "a
  defensible prioritization input," not "this improved mobility."
- Official status — the accessibility score is a project-defined analytical
  framework (`config/scoring.yaml`), not a government index.

## Impact as a portfolio project

The interview value is in the judgment calls, not the dashboard screenshot:

- Routed around HMRL's Google-Form-gated GTFS download by using OpenCity's
  CKAN mirror instead — a real data-engineering sourcing decision.
- Found WorldPop advertised `Accept-Ranges: bytes` but didn't actually honor
  Range requests — verified with a raw `curl` test rather than trusting
  GDAL's error message at face value, then adapted the ingestion design
  rather than forcing the original plan.
- Found UDISE+ had no coordinate columns and downgraded it to a ward-level
  attribute source instead of fabricating coordinates — a data-integrity
  judgment call, not a tutorial-following exercise.
- A GIS/remote-sensing/urban-planning background is the reason the
  population-weighted accessibility output can be sanity-checked against real
  spatial intuition of the city (e.g., metro corridors should show as
  high-coverage strips) — domain expertise applied to validate a data
  pipeline, not just decorate a resume.

## Path to actual (not just portfolio) impact

Once Week 8 is complete, the lowest-effort, highest-leverage next step is
writing up the mobility-desert findings as a short public post or repo
README section and sending it to OpenCity, or sharing it where Hyderabad
civic-tech people look. That's the difference between "a project that
demonstrates capability" and "a project that mildly nudges the actual data
ecosystem it's built on" — a real, if small, step up in impact for very
little additional work.
