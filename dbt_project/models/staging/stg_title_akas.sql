select
    cast(title_id as varchar) as title_id,
    cast(ordering as integer) as ordering,
    nullif(trim(title), '') as localized_title,
    nullif(trim(region), '') as region,
    nullif(trim(language), '') as language,
    nullif(trim(types), '') as types,
    nullif(trim(attributes), '') as attributes,
    cast(is_original_title as boolean) as is_original_title
from {{ source('raw_imdb', 'title_akas') }}

