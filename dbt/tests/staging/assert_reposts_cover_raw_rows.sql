-- The repost counts of each year must add up to its raw rows.
with raw_rows as (
    select year, count(*) as n from {{ ref('stg_posting_keys') }} group by year
),

represented as (
    select year, sum(repost_count) as n from {{ ref('stg_postings') }} group by year
)

select
    year,
    raw_rows.n as raw_n,
    represented.n as represented_n
from raw_rows
full join represented using (year)
where raw_rows.n is distinct from represented.n
