with known_for as (
    select person_id, count(*) as known_for_title_count
    from {{ ref('int_person_known_for') }}
    group by person_id
)

select
    md5(n.person_id) as person_sk,
    n.person_id,
    n.primary_name,
    n.birth_year,
    n.death_year,
    n.primary_profession,
    coalesce(k.known_for_title_count, 0) as known_for_title_count
from {{ ref('stg_name_basics') }} n
left join known_for k using (person_id)
where n.primary_name is not null
