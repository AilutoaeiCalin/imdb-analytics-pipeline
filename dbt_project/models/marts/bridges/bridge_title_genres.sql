select
    md5(t.title_sk || '|' || lower(g.genre_name)) as title_genre_sk,
    t.title_sk,
    t.title_id,
    d.genre_sk,
    d.genre_name
from {{ ref('stg_title_genres') }} g
inner join {{ ref('dim_title') }} t
    on g.title_id = t.title_id and t.is_current
inner join {{ ref('fct_title_ratings') }} f
    on t.title_sk = f.title_sk
inner join {{ ref('dim_genre') }} d
    on lower(g.genre_name) = lower(d.genre_name)
