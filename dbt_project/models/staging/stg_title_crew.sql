select
    cast(tconst as varchar) as title_id,
    nullif(trim(directors), '') as directors,
    nullif(trim(writers), '') as writers
from {{ source('raw_imdb', 'title_crew') }}

