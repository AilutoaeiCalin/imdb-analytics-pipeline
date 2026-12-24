select
    md5(p.person_sk || '|' || t.title_sk) as person_known_for_sk,
    p.person_sk,
    p.person_id,
    t.title_sk as known_for_title_sk,
    t.title_id as known_for_title_id
from {{ ref('int_person_known_for') }} k
inner join {{ ref('dim_person') }} p using (person_id)
inner join {{ ref('dim_title') }} t
    on k.known_for_title_id = t.title_id and t.is_current

