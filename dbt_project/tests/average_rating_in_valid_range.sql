select title_id, average_rating
from {{ ref('fct_title_ratings') }}
where average_rating < 0 or average_rating > 10
