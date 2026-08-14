-- STAGING.STG_UDISE_SCHOOLS
--
-- UDISE+ has NO coordinate columns (verified in Phase 1 — docs/data_inventory.md).
-- This view is attribute-only, joined on `pseudocode` (UDISE's school ID),
-- and will only ever support a WARD-level mart (via lgd_ward_name), never a
-- point-on-the-grid join like OSM schools/hospitals do. Kept as a separate,
-- clearly-scoped model rather than silently pretending it's spatial.
--
-- UDISE_ENROLMENT_1/2 are intentionally excluded here — they're in a
-- long/item-coded format (item_group, item_id + one column per class/gender)
-- that needs an unpivot to be useful, which is more than a Week 3 staging
-- view should take on for a nice_to_have source. Revisit only if a specific
-- business question needs enrollment counts.

CREATE OR REPLACE VIEW URBAN_MOBILITY_DB.STAGING.STG_UDISE_SCHOOLS AS
SELECT
    p.pseudocode,
    p.district,
    p.lgd_urban_local_body_name          AS ulb_name,
    p.lgd_ward_name                      AS ward_name,
    p.pincode,
    p.school_category,
    p.school_type,
    p.managment                          AS management,   -- misspelled in the real UDISE+ schema, kept as-is
    p.lowclass,
    p.highclass,
    f.building_status,
    f.total_class_rooms,
    f.electricity_availability,
    f.playground_available,
    t.total_tch                          AS total_teachers
FROM URBAN_MOBILITY_DB.RAW.UDISE_PROFILE_1 p
LEFT JOIN URBAN_MOBILITY_DB.RAW.UDISE_FACILITIES f USING (pseudocode)
LEFT JOIN URBAN_MOBILITY_DB.RAW.UDISE_TEACHERS t   USING (pseudocode)
WHERE p.pseudocode IS NOT NULL
QUALIFY ROW_NUMBER() OVER (PARTITION BY p.pseudocode ORDER BY p.loaded_at DESC) = 1;
