-- One row per posting and province. A posting in n provinces counts 1/n in each.
with posting_province as (
    select
        id,
        province,
        weight,
        old_provinces
    from {{ source('interim', 'posting_province') }}
)

select
    id,
    province,
    weight,
    old_provinces
from posting_province
order by id, province
