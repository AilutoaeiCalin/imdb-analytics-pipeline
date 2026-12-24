select
    md5(lower(genre_name)) as genre_sk,
    genre_name
from (
    select distinct genre_name
    from {{ ref('stg_title_genres') }}
)

