select
    cast(tconst as varchar) as title_id,
    cast(average_rating as double) as average_rating,
    cast(num_votes as bigint) as num_votes
from {{ source('raw_imdb', 'title_ratings') }}

