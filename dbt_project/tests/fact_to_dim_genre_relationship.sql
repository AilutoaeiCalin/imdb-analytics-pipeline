select f.title_id, b.genre_sk
from {{ ref('fct_title_ratings') }} f
inner join {{ ref('bridge_title_genres') }} b using (title_sk)
left join {{ ref('dim_genre') }} g using (genre_sk)
where g.genre_sk is null
