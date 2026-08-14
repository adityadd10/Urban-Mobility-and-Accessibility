-- Ported from sql/staging/08_stg_udise_schools.sql.
-- Attribute-only — UDISE+ has no coordinates (docs/data_inventory.md).

SELECT
    p.pseudocode,
    p.district,
    p.lgd_urban_local_body_name          AS ulb_name,
    p.lgd_ward_name                      AS ward_name,
    p.pincode,
    p.school_category,
    p.school_type,
    p.managment                          AS management,
    p.lowclass,
    p.highclass,
    f.building_status,
    f.total_class_rooms,
    f.electricity_availability,
    f.playground_available,
    t.total_tch                          AS total_teachers
FROM {{ source('raw', 'udise_profile_1') }} p
LEFT JOIN {{ source('raw', 'udise_facilities') }} f USING (pseudocode)
LEFT JOIN {{ source('raw', 'udise_teachers') }}   t USING (pseudocode)
WHERE p.pseudocode IS NOT NULL
QUALIFY ROW_NUMBER() OVER (PARTITION BY p.pseudocode ORDER BY p.loaded_at DESC) = 1
