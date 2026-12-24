-- Fails with one row per year and measure that differs from the control numbers, including
-- years present on only one side.
with expected as (
    {% for year, counts in var('control_counts').items() %}
        {% for measure in ['raw', 'deduplicated', 'group_a', 'group_b', 'group_c'] %}
            select {{ year }} as year, '{{ measure }}' as measure, {{ counts[measure] }} as n
            {% if not loop.last %} union all {% endif %}
        {% endfor %}
        {% if not loop.last %} union all {% endif %}
    {% endfor %}
),

raw_counts as (
    select
        year,
        count(*) as "raw",
        count(*) filter (where source_group = 'A') as group_a,
        count(*) filter (where source_group = 'B') as group_b,
        count(*) filter (where source_group = 'C') as group_c
    from {{ ref('stg_posting_keys') }}
    group by year
),

deduplicated_counts as (
    select
        year,
        count(*) as deduplicated
    from {{ ref('stg_postings') }}
    group by year
),

actual as (
    unpivot (
        select *
        from raw_counts
        full join deduplicated_counts using (year)
    )
    on "raw", deduplicated, group_a, group_b, group_c
    into name measure value n
)

select
    year,
    measure,
    expected.n as expected_n,
    actual.n as actual_n
from expected
full join actual using (year, measure)
where expected.n is distinct from actual.n
order by year, measure
