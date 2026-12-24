select
    p.person_id,
    p.primary_name,
    c.role,
    g.genre_name,
    count(distinct f.title_id) as title_count,
    sum(f.num_votes) as combined_votes,
    round(avg(f.average_rating), 3) as average_rating
from {{ ref('fct_title_ratings') }} f
inner join {{ ref('dim_title') }} t using (title_sk)
inner join {{ ref('bridge_title_crew') }} c using (title_sk)
inner join {{ ref('dim_person') }} p using (person_sk)
inner join {{ ref('bridge_title_genres') }} g using (title_sk)
where c.role in ('director', 'actor')
  and t.start_year >= year(current_date) - 20
group by p.person_id, p.primary_name, c.role, g.genre_name
having count(distinct f.title_id) >= 5 and sum(f.num_votes) >= 1000
order by average_rating desc, title_count desc, combined_votes desc

