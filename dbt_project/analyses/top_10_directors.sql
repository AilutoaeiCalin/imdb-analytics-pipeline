select * from {{ ref('mart_top_directors') }} order by average_rating desc, combined_votes desc;

