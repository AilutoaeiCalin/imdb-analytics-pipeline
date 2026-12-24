select
    cast(nconst as varchar) as person_id,
    nullif(trim(primary_name), '') as primary_name,
    cast(birth_year as integer) as birth_year,
    cast(death_year as integer) as death_year,
    nullif(trim(primary_profession), '') as primary_profession,
    nullif(trim(known_for_titles), '') as known_for_titles
from {{ source('raw_imdb', 'name_basics') }}
