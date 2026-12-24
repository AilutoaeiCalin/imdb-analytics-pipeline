select
    md5(t.title_sk || '|' || c.person_id || '|' || c.role) as title_crew_sk,
    t.title_sk,
    t.title_id,
    p.person_sk,
    c.person_id,
    c.role,
    c.source_name
from {{ ref('int_title_crew') }} c
inner join {{ ref('dim_title') }} t
    on c.title_id = t.title_id and t.is_current
inner join {{ ref('fct_title_ratings') }} f
    on t.title_sk = f.title_sk
inner join {{ ref('dim_person') }} p
    on c.person_id = p.person_id
