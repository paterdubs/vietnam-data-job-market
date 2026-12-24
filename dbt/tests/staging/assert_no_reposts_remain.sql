-- No two kept postings may share the deduplication key.
select
    posting_keys.year,
    posting_keys.company_hash,
    posting_keys.title_hash,
    posting_keys.content_md5,
    count(*) as n
from {{ ref('stg_postings') }} as postings
inner join {{ ref('stg_posting_keys') }} as posting_keys on postings.id = posting_keys.id
group by all
having count(*) > 1
