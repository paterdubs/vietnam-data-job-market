-- Fails where a count in a summary table differs from the same count taken from fact_postings.
with fact as (
    select year, source_group, is_data_ai, in_trend_scope, has_comparable_salary
    from {{ ref('fact_postings') }}
),

trend as (
    select year, source_group, role_level, n, n_total
    from {{ ref('mart_trend') }}
),

expected as (
    select 'trend ' || role_level as check_name, year, source_group, n
    from (
        select 'role' as role_level, year, source_group, count(*) as n
        from fact
        group by year, source_group
        union all
        select 'role', year, 'all', count(*)
        from fact
        group by year
        union all
        select 'data_ai_total', year, source_group, count(*) filter (where is_data_ai)
        from fact
        group by year, source_group
        union all
        select 'data_ai_total', year, 'all', count(*) filter (where is_data_ai)
        from fact
        group by year
    )

    union all

    select
        'salary ' || breakdowns.breakdown,
        fact.year,
        'A',
        count(*)
    from fact
    cross join (
        values ('year'), ('year_experience'), ('year_industry'), ('year_experience_industry')
    ) as breakdowns (breakdown)
    where fact.in_trend_scope and fact.has_comparable_salary
    group by breakdowns.breakdown, fact.year
),

actual as (
    select 'trend ' || role_level as check_name, year, source_group, sum(n) as n
    from trend
    where role_level <> 'all_postings'
    group by role_level, year, source_group

    union all

    select 'salary ' || breakdown, year, 'A', sum(n)
    from {{ ref('mart_salary') }}
    where scope = 'trend'
    group by breakdown, year
)

select
    check_name,
    year,
    source_group,
    expected.n as expected_n,
    actual.n as actual_n
from expected
full join actual using (check_name, year, source_group)
where expected.n is distinct from actual.n
