select
    cast(tconst as varchar) as title_id,
    cast(ordering as integer) as ordering,
    cast(nconst as varchar) as person_id,
    lower(trim(category)) as category,
    nullif(trim(job), '') as job,
    nullif(trim(characters), '') as characters
from {{ source('raw_imdb', 'title_principals') }}

