-- On data of real size the price index must cover 2022-2025; fails naming the years without it,
-- which means the inflation file is missing or incomplete.
with size as (
    select sum(repost_count) as raw_postings
    from {{ ref('fact_postings') }}
)

select years.year
from {{ ref('dim_year') }} as years
cross join size
where
    size.raw_postings >= {{ var('price_index_required_min_postings') }}
    and years.year between 2022 and 2025
    and years.price_index is null
