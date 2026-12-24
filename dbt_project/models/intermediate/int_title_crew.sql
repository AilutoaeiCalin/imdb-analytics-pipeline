with from_crew as (
    select title_id, trim(person_id) as person_id, 'director' as role, 'title.crew' as source_name
    from {{ ref('stg_title_crew') }},
    unnest(string_split(directors, ',')) as people(person_id)
    where directors is not null

    union all

    select title_id, trim(person_id) as person_id, 'writer' as role, 'title.crew' as source_name
    from {{ ref('stg_title_crew') }},
    unnest(string_split(writers, ',')) as people(person_id)
    where writers is not null
),

from_principals as (
    select
        title_id,
        person_id,
        case
            when category in ('actor', 'actress') then 'actor'
            when category in ('director', 'writer') then category
        end as role,
        'title.principals' as source_name
    from {{ ref('stg_title_principals') }}
    where category in ('actor', 'actress', 'director', 'writer')
),

combined as (
    select * from from_crew
    union all
    select * from from_principals
)

select title_id, person_id, role, source_name
from combined
where person_id is not null and person_id <> ''
qualify row_number() over (
    partition by title_id, person_id, role
    order by case when source_name = 'title.crew' then 1 else 2 end
) = 1

