select
    p.person_id,
    p.primary_name as director_name,
    count(*) as title_count,
    sum(f.num_votes) as combined_votes,
    round(avg(f.average_rating), 3) as average_rating,
    round(sum(f.average_rating * f.num_votes) / nullif(sum(f.num_votes), 0), 3) as vote_weighted_rating
from {{ ref('fct_title_ratings') }} f
inner join {{ ref('bridge_title_crew') }} c
    on f.title_sk = c.title_sk and c.role = 'director'
inner join {{ ref('dim_person') }} p using (person_sk)
group by p.person_id, p.primary_name
having count(*) >= 5 and sum(f.num_votes) >= 1000
order by average_rating desc, combined_votes desc
limit 10

