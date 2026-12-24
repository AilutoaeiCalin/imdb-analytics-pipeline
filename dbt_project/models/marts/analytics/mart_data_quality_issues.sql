with issues as (
    select
        'missing_person_primary_name' as issue_key,
        'Persons with missing primaryName are excluded from dim_person.' as issue_description,
        count(*) as issue_count,
        'excluded_from_final_marts' as handling
    from {{ ref('stg_name_basics') }}
    where primary_name is null

    union all

    select
        'titles_without_rating_in_crew' as issue_key,
        'Crew/principal rows for titles without title.ratings are excluded from bridge_title_crew.' as issue_description,
        count(*) as issue_count,
        'excluded_from_final_marts' as handling
    from {{ ref('int_title_crew') }} c
    left join {{ ref('stg_title_ratings') }} r using (title_id)
    where r.title_id is null

    union all

    select
        'titles_without_rating_in_genres' as issue_key,
        'Genre rows for titles without title.ratings are excluded from bridge_title_genres.' as issue_description,
        count(*) as issue_count,
        'excluded_from_final_marts' as handling
    from {{ ref('stg_title_genres') }} g
    left join {{ ref('stg_title_ratings') }} r using (title_id)
    where r.title_id is null

    union all

    select
        'future_start_year_titles' as issue_key,
        'Titles with start_year after the current year are excluded from dim_title and downstream marts.' as issue_description,
        count(*) as issue_count,
        'excluded_from_final_marts' as handling
    from {{ ref('stg_title_basics') }}
    where start_year > year(current_date)
)

select *
from issues
where issue_count > 0
order by issue_count desc, issue_key
