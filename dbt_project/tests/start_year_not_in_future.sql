select title_id, start_year
from {{ ref('dim_title') }}
where start_year > year(current_date)
