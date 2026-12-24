-- Long text of the postings that may be technology jobs. Candidates, not a classification.
with candidates as (
    select id from {{ ref('stg_postings') }}
    where is_tech_candidate
)

select
    raw_postings.id,
    raw_postings.job_description,
    raw_postings.requirements
from {{ source('raw', 'tinix') }} as raw_postings
semi join candidates on raw_postings.id = candidates.id
