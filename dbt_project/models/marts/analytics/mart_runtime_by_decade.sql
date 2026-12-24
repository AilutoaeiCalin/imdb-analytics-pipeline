select
    y.decade_start,
    y.decade_label,
    count(*) as title_count,
    round(avg(t.runtime_minutes), 2) as average_runtime_minutes,
    round(median(t.runtime_minutes), 2) as median_runtime_minutes,
    round(corr(t.runtime_minutes, f.average_rating), 4) as runtime_rating_correlation
from {{ ref('fct_title_ratings') }} f
inner join {{ ref('dim_title') }} t using (title_sk)
inner join {{ ref('dim_year') }} y on f.year_key = y.year_key
where t.title_type in ('movie', 'tvMovie')
  and t.runtime_minutes between 1 and 600
group by y.decade_start, y.decade_label
order by y.decade_start

