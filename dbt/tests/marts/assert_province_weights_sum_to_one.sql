-- Fails for every posting whose province weights are missing or do not add up to 1.
with weights as (
    select id, sum(weight) as total_weight
    from {{ ref('bridge_posting_province') }}
    group by id
)

select
    fact.id,
    weights.total_weight
from {{ ref('fact_postings') }} as fact
left join weights on fact.id = weights.id
where weights.total_weight is null or abs(weights.total_weight - 1) > 1e-9
