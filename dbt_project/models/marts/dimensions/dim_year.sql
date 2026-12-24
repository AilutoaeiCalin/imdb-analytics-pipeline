select distinct
    start_year as year_key,
    start_year,
    cast(floor(start_year / 10.0) * 10 as integer) as decade_start,
    cast(cast(floor(start_year / 10.0) * 10 as integer) as varchar) || 's' as decade_label
from {{ ref('dim_title') }}
where is_current and start_year is not null
