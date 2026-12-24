-- Share of the postings of a Data/AI role that mention a skill. The denominator is the role's
-- postings with requirements text, and only those postings are counted as having the skill.
-- Two scopes that must not be mixed: "trend" (group A, 2022-2025, years pooled) and "current"
-- (all groups, 2025-2026). Audience "entry_level" keeps the postings open to newcomers.
with postings as (
    select
        id,
        role,
        is_entry_level,
        in_trend_scope,
        in_current_scope
    from {{ ref('fact_postings') }}
    where is_data_ai and has_requirements
),

scoped as (
    select
        'trend' as scope,
        id,
        role,
        is_entry_level
    from postings
    where in_trend_scope

    union all

    select
        'current' as scope,
        id,
        role,
        is_entry_level
    from postings
    where in_current_scope
),

by_audience as (
    select
        scope,
        'all' as audience,
        id,
        role
    from scoped

    union all

    select
        scope,
        'entry_level' as audience,
        id,
        role
    from scoped
    where is_entry_level
),

-- Every posting counts for its own role and for all Data/AI roles together.
members as (
    select
        scope,
        audience,
        id,
        role
    from by_audience

    union all

    select
        scope,
        audience,
        id,
        'Data/AI' as role
    from by_audience
),

denominators as (
    select
        scope,
        audience,
        role,
        count(*) as n_postings
    from members
    group by scope, audience, role
),

numerators as (
    select
        members.scope,
        members.audience,
        members.role,
        skills.skill,
        count(*) as n
    from members
    inner join {{ ref('bridge_posting_skill') }} as skills on members.id = skills.id
    group by members.scope, members.audience, members.role, skills.skill
)

select
    numerators.scope,
    numerators.audience,
    numerators.role,
    numerators.skill,
    numerators.n,
    denominators.n_postings,
    numerators.n / denominators.n_postings as share,
    denominators.n_postings >= {{ var('min_reportable_n') }} as is_reportable
from numerators
inner join denominators
    on
        numerators.scope = denominators.scope
        and numerators.audience = denominators.audience
        and numerators.role = denominators.role
order by numerators.scope, numerators.audience, numerators.role, numerators.skill
