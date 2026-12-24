-- One row per posting and hard skill. Only technology postings have skills.
with posting_skill as (
    select
        id,
        skill,
        in_description,
        in_requirements
    from {{ source('interim', 'posting_skill') }}
)

select
    id,
    skill,
    in_description,
    in_requirements
from posting_skill
order by id, skill
