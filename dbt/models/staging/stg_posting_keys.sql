-- One row per raw posting: the source group and the hashed deduplication key.
-- Long text is reduced to hashes and flags in this single pass, so that the later grouping
-- never has to hold it in memory.
with raw_postings as (
    select * from {{ source('raw', 'tinix') }}
)

select
    id,
    year,
    case
        -- regexp_matches also succeeds on a substring, hence the anchors.
        when
            regexp_matches(salary, '^\d{1,3}(\.\d{3})+ - \d{1,3}(\.\d{3})+ VND$')
            or salary = '0 VND'
            then 'A'
        when contains(salary, 'VND MONTH') then 'B'
        else 'C'
    end as source_group,
    md5(lower(trim(coalesce(company_name, '')))) as company_hash,
    md5(lower(trim(coalesce(job_title, '')))) as title_hash,
    md5(coalesce(job_description, '')) as content_md5,
    regexp_matches(coalesce(requirements, ''), '[\p{L}\p{N}]') as has_requirements,
    job_position
from raw_postings
