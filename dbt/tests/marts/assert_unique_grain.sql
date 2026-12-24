-- Fails for every key that appears twice in a table whose key spans several columns.
select 'bridge_posting_skill' as model
from {{ ref('bridge_posting_skill') }}
group by id, skill
having count(*) > 1

union all

select 'bridge_posting_province'
from {{ ref('bridge_posting_province') }}
group by id, province
having count(*) > 1

union all

select 'mart_trend'
from {{ ref('mart_trend') }}
group by year, source_group, role
having count(*) > 1

union all

select 'mart_role_skill'
from {{ ref('mart_role_skill') }}
group by scope, audience, role, skill
having count(*) > 1

union all

select 'mart_salary'
from {{ ref('mart_salary') }}
group by scope, breakdown, year, role, experience_band, industry_group
having count(*) > 1
