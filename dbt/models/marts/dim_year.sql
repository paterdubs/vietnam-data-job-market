-- One row per posting year with its inflation rate and price index (2022 = 100).
with years as (
    select distinct year
    from {{ ref('stg_postings') }}
),

-- The World Bank answer is [page information, [one object per year]].
inflation as (
    select
        unnest(
            from_json(json_extract(content, '$[1]'), '[{"date": "VARCHAR", "value": "DOUBLE"}]'),
            recursive := true
        )
    from {{ source('world_bank', 'cpi_vnm') }}
),

rates as (
    select
        cast(date as bigint) as year,
        value as inflation_rate_pct
    from inflation
),

-- Prices of a year are the 2022 prices times the inflation of every later year up to it. A year
-- with a missing rate anywhere in that chain gets no index; nothing is extrapolated.
chained as (
    select
        years.year,
        count(rates.inflation_rate_pct) as rates_found,
        100 * exp(coalesce(sum(ln(1 + rates.inflation_rate_pct / 100)), 0)) as price_index
    from years
    left join rates on rates.year > 2022 and rates.year <= years.year
    group by years.year
)

select
    chained.year,
    rates.inflation_rate_pct,
    case
        when chained.year >= 2022 and chained.rates_found = chained.year - 2022
            then chained.price_index
    end as price_index
from chained
left join rates on chained.year = rates.year
order by chained.year
