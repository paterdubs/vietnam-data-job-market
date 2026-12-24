-- One row per skill of the taxonomy, found in the data or not.
with skills as (
    select
        skill,
        skill_group,
        is_generic
    from {{ source('interim', 'skill') }}
)

select
    skill,
    skill_group,
    is_generic
from skills
order by skill
