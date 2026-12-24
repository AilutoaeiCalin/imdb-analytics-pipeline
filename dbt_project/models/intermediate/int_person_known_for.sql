select distinct
    person_id,
    trim(title_id) as known_for_title_id
from {{ ref('stg_name_basics') }},
unnest(string_split(known_for_titles, ',')) as titles(title_id)
where known_for_titles is not null
  and trim(title_id) <> ''

