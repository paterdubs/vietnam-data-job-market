-- Fails with one row per year, and one for the total (year 0), where fact_postings does not
-- hold the expected number of deduplicated postings.
with expected_years as (
    {% for year, counts in var('control_counts').items() %}
        select {{ year }} as year, {{ counts['deduplicated'] }} as n
        {% if not loop.last %} union all {% endif %}
    {% endfor %}
),

expected as (
    select year, n from expected_years
    union all
    select 0 as year, sum(n) as n from expected_years
),

actual_years as (
    select year, count(*) as n
    from {{ ref('fact_postings') }}
    group by year
),

actual as (
    select year, n from actual_years
    union all
    select 0 as year, sum(n) as n from actual_years
)

select
    year,
    expected.n as expected_n,
    actual.n as actual_n
from expected
full join actual using (year)
where expected.n is distinct from actual.n
