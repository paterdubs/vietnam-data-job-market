-- Quartiles of monthly salary (million VND, linear interpolation between order statistics) of
-- the postings with a comparable salary. Scope "trend": every job of group A, 2022-2025, always
-- within one year. Scope "current": Data/AI jobs of all groups, 2025 and 2026 pooled, nominal
-- only. A NULL dimension means the row is not split by it.
with salaries as (
    select
        year,
        role,
        experience_band,
        industry_group,
        is_data_ai,
        in_trend_scope,
        in_current_scope,
        monthly_salary_million_vnd as nominal,
        real_monthly_salary_million_vnd as real_value
    from {{ ref('fact_postings') }}
    where has_comparable_salary
),

trend as (
    select
        'trend' as scope,
        case
            when grouping(experience_band) = 0 and grouping(industry_group) = 0
                then 'year_experience_industry'
            when grouping(experience_band) = 0 then 'year_experience'
            when grouping(industry_group) = 0 then 'year_industry'
            else 'year'
        end as breakdown,
        year,
        cast(null as varchar) as role,
        experience_band,
        industry_group,
        count(*) as n,
        quantile_cont(nominal, [0.25, 0.5, 0.75]) as nominal_quartiles,
        quantile_cont(real_value, [0.25, 0.5, 0.75]) as real_quartiles
    from salaries
    where in_trend_scope
    group by grouping sets (
        (year),
        (year, experience_band),
        (year, industry_group),
        (year, experience_band, industry_group)
    )
),

current_data_ai as (
    select
        'current' as scope,
        case
            when grouping(role) = 0 and grouping(experience_band) = 0 then 'role_experience'
            when grouping(role) = 0 then 'role'
            when grouping(experience_band) = 0 then 'experience'
            else 'all'
        end as breakdown,
        cast(null as bigint) as year,
        role,
        experience_band,
        cast(null as varchar) as industry_group,
        count(*) as n,
        quantile_cont(nominal, [0.25, 0.5, 0.75]) as nominal_quartiles,
        -- 2026 has no price index, so a pooled real figure would silently cover 2025 only.
        cast(null as double[]) as real_quartiles
    from salaries
    where in_current_scope and is_data_ai
    group by grouping sets ((), (role), (experience_band), (role, experience_band))
),

combined as (
    select
        scope,
        breakdown,
        year,
        role,
        experience_band,
        industry_group,
        n,
        nominal_quartiles,
        real_quartiles
    from trend

    union all by name

    select
        scope,
        breakdown,
        year,
        role,
        experience_band,
        industry_group,
        n,
        nominal_quartiles,
        real_quartiles
    from current_data_ai
)

select
    scope,
    breakdown,
    year,
    role,
    experience_band,
    industry_group,
    n,
    nominal_quartiles[1] as p25,
    nominal_quartiles[2] as median,
    nominal_quartiles[3] as p75,
    real_quartiles[1] as real_p25,
    real_quartiles[2] as real_median,
    real_quartiles[3] as real_p75,
    n >= {{ var('min_reportable_n') }} as is_reportable
from combined
-- An aggregate over no rows still returns one row for the empty grouping set.
where n > 0
order by scope, breakdown, year, role, experience_band, industry_group
