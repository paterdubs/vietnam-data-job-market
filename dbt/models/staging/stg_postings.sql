-- One row per posting after removing reposts within a year. The lowest id of each group
-- supplies every attribute.
with posting_keys as (
    select * from {{ ref('stg_posting_keys') }}
),

repost_groups as (
    select
        min(id) as id,
        count(*) as repost_count
    from posting_keys
    group by year, company_hash, title_hash, content_md5
),

kept as (
    select
        posting_keys.id,
        posting_keys.year,
        posting_keys.source_group,
        repost_groups.repost_count,
        -- A missing company is not one company, so it must not become a shared group.
        nullif(posting_keys.company_hash, md5('')) as company_key,
        posting_keys.content_md5,
        posting_keys.has_requirements
    from repost_groups
    inner join posting_keys on repost_groups.id = posting_keys.id
),

short_columns as (
    select
        id,
        job_title,
        salary,
        location,
        job_type,
        job_industry,
        experience_level,
        education_level,
        job_position
    from {{ source('raw', 'tinix') }}
),

normalized as (
    select
        short_columns.*,
        lower(nfc_normalize(coalesce(job_title, ''))) as title_text,
        lower(nfc_normalize(coalesce(job_industry, ''))) as industry_text
    from short_columns
),

-- Deliberately wide: it only decides whose long text is kept for later steps. The role
-- classifier makes the actual Data/AI decision.
hinted as (
    select
        * exclude (title_text, industry_text),
        regexp_matches(
            industry_text, 'công nghệ thông tin|cntt|it phần mềm|it phần cứng'
        ) as is_it_industry,
        -- Words and phrases, also when typed without Vietnamese accents.
        regexp_matches(
            replace(strip_accents(title_text), 'đ', 'd'),
            'data|du ?lieu|analy|phan tich|business intelligence|power ?bi|tableau'
            || '|machine ?learning|deep ?learning|artificial intel|computer vision'
            || '|gen ?ai|aiot|mlops|prompt|chatbot'
        )
        -- Matched with accents: stripped, these would also hit unrelated words (sewing).
        or regexp_matches(
            title_text,
            'học máy|hoc may\b|học sâu|trí tuệ nhân tạo|tri tue nhan tao'
            || '|thị giác máy|xử lý ngôn ngữ'
        )
        -- Abbreviations standing alone. \b is ASCII-only and would split Vietnamese words.
        or regexp_matches(
            title_text,
            '(^|[^\p{L}\p{N}])(da|ds|de|bi|dba|ai|a\.i|ml|nlp|llm|sql|etl|dwh)($|[^\p{L}\p{N}])'
        ) as has_data_ai_title_hint
    from normalized
)

select
    kept.id,
    kept.year,
    kept.source_group,
    kept.repost_count,
    kept.company_key,
    hinted.job_title,
    hinted.salary,
    hinted.location,
    hinted.job_type,
    hinted.job_industry,
    hinted.experience_level,
    hinted.education_level,
    hinted.job_position,
    kept.content_md5,
    kept.has_requirements,
    hinted.is_it_industry,
    hinted.has_data_ai_title_hint,
    hinted.is_it_industry or hinted.has_data_ai_title_hint as is_tech_candidate
from kept
inner join hinted on kept.id = hinted.id
