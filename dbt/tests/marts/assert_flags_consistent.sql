-- Fails for postings whose derived flags disagree with the values they come from.
select id
from {{ ref('fact_postings') }}
where
    is_entry_level is distinct from (
        entry_from_experience
        or entry_from_title
        or entry_from_job_type
        or coalesce(entry_from_text, false)
    )
    or (is_data_ai and not is_tech)
    or (in_trend_scope and (source_group <> 'A' or year > 2025 or year < 2022))
