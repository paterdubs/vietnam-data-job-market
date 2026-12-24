-- Fails for postings whose salary columns contradict each other. Implausible salaries are left
-- out of the min <= max rule: a reversed range is one of the reasons they are flagged, and the
-- values are kept as written.
select id
from {{ ref('fact_postings') }}
where
    (salary_status <> 'implausible' and salary_min > salary_max)
    or has_comparable_salary is distinct from coalesce(
        salary_status = 'ok' and salary_period = 'month' and not is_one_sided, false
    )
    or (has_comparable_salary and coalesce(monthly_salary_million_vnd <= 0, true))
    or (year = 2026 and real_monthly_salary_million_vnd is not null)
