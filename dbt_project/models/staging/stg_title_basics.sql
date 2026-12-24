select
    cast(tconst as varchar) as title_id,
    cast(title_type as varchar) as title_type,
    nullif(trim(primary_title), '') as primary_title,
    nullif(trim(original_title), '') as original_title,
    cast(is_adult as boolean) as is_adult,
    cast(start_year as integer) as start_year,
    cast(end_year as integer) as end_year,
    cast(runtime_minutes as integer) as runtime_minutes,
    nullif(trim(genres), '') as genres
from {{ source('raw_imdb', 'title_basics') }}

