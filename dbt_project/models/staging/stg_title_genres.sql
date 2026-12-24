
select distinct
    title_id,
    trim(genre_name) as genre_name
from {{ ref('stg_title_basics') }},
unnest(string_split(genres, ',')) as genre_values(genre_name)
where genres is not null
  and trim(genre_name) <> ''

