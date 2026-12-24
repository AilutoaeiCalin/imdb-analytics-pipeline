select * from {{ ref('mart_genre_segments') }} order by hidden_to_overrated_ratio desc nulls last;

