with current_ratings as (
    select *
    from {{ ref('ratings_snapshot') }}
    where dbt_valid_to is null
),

current_titles as (
    select *
    from {{ ref('dim_title') }}
    where is_current
)

select
    r.title_id,
    t.title_sk,
    t.start_year as year_key,
    r.average_rating,
    r.num_votes,
    cast(r.dbt_valid_from as timestamp) as rating_valid_from
from current_ratings r
inner join current_titles t using (title_id)

