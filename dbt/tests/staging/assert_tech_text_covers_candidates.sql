-- Every candidate has its text and nothing else does.
with candidates as (
    select id from {{ ref('stg_postings') }} where is_tech_candidate
),

texts as (
    select id from {{ ref('stg_tech_text') }}
)

select
    candidates.id as candidate_id,
    texts.id as text_id
from candidates
full join texts on candidates.id = texts.id
where candidates.id is null or texts.id is null
