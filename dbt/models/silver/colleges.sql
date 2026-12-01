WITH c AS (
  SELECT
    payload:id::STRING                                 AS college_id,
    payload['school.name']::STRING                     AS college_name,
    payload['school.city']::STRING                     AS city,
    LEFT(payload['school.zip']::STRING, 5)             AS zip_code,
    payload['location.lat']::DOUBLE                    AS lat,
    payload['location.lon']::DOUBLE                    AS lon,
    COALESCE(payload['latest.student.size']::NUMBER, 0)          AS undergrad_students,
    COALESCE(payload['latest.student.grad_students']::NUMBER, 0) AS grad_students
  FROM {{ source('bronze', 'RAW_COLLEGES') }}
)
SELECT c.*, c.undergrad_students + c.grad_students AS total_students, n.neighborhood_name
FROM c
LEFT JOIN {{ ref('neighborhoods') }} n ON ST_CONTAINS(n.geog, ST_MAKEPOINT(c.lon, c.lat))
QUALIFY ROW_NUMBER() OVER (PARTITION BY c.college_id ORDER BY n.neighborhood_name) = 1
