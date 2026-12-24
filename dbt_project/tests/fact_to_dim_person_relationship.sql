select f.title_id, b.person_sk
from {{ ref('fct_title_ratings') }} f
inner join {{ ref('bridge_title_crew') }} b using (title_sk)
left join {{ ref('dim_person') }} p using (person_sk)
where p.person_sk is null
