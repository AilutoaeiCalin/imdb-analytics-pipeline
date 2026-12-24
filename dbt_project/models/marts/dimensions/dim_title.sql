select
    cast(dbt_scd_id as varchar) as title_sk,
    title_id,
    title_type,
    primary_title,
    original_title,
    is_adult,
    start_year,
    end_year,
    runtime_minutes,
    genres,
    cast(dbt_valid_from as timestamp) as valid_from,
    cast(dbt_valid_to as timestamp) as valid_to,
    dbt_valid_to is null as is_current
from {{ ref('dim_title_snapshot') }}
where start_year <= year(current_date)
