-- The provinces after the 2025 merger, plus one row for postings whose province is unknown.
with merged as (
    select
        new_province as province,
        region,
        list(old_province order by old_province) as old_provinces
    from {{ ref('province_map') }}
    group by new_province, region
),

provinces as (
    select
        province,
        region,
        old_provinces
    from merged

    union all

    select
        'unknown' as province,
        'unknown' as region,
        []::varchar[] as old_provinces
)

select
    province,
    region,
    old_provinces
from provinces
order by province
