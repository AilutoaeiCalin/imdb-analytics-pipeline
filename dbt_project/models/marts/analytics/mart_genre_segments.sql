with classified as (
    select
        g.genre_name,
        f.title_id,
        f.average_rating,
        f.num_votes,
        f.average_rating >= 7.5 and f.num_votes between 100 and 4999 as is_hidden_gem,
        f.average_rating <= 5.5 and f.num_votes >= 50000 as is_overrated
    from {{ ref('fct_title_ratings') }} f
    inner join {{ ref('bridge_title_genres') }} g using (title_sk)
)

select
    genre_name,
    count(*) as rated_title_count,
    count(*) filter (where is_hidden_gem) as hidden_gem_count,
    count(*) filter (where is_overrated) as overrated_count,
    round(count(*) filter (where is_hidden_gem) * 1.0 / nullif(count(*), 0), 4) as hidden_gem_share,
    round(count(*) filter (where is_overrated) * 1.0 / nullif(count(*), 0), 4) as overrated_share,
    round(
        count(*) filter (where is_hidden_gem) * 1.0 /
        nullif(count(*) filter (where is_overrated), 0),
        3
    ) as hidden_to_overrated_ratio
from classified
group by genre_name
order by hidden_to_overrated_ratio desc nulls last, hidden_gem_share desc

