-- One row per deduplicated posting: typed values, classifications and analysis scope flags.
-- No title, company name or posting text.
with postings as (
    select
        id,
        year,
        source_group,
        repost_count,
        company_key,
        has_requirements,
        is_it_industry,
        -- The first listed industry and the job level as written, ready for keyword rules.
        lower(nfc_normalize(trim(regexp_split_to_array(job_industry, ' / |,')[1]))) as industry_text,
        lower(nfc_normalize(trim(coalesce(job_position, '')))) as position_text
    from {{ ref('stg_postings') }}
),

enrichment as (
    select
        id,
        role,
        experience_status,
        experience_min,
        experience_max,
        salary_status,
        salary_min,
        salary_max,
        salary_currency,
        salary_period,
        is_one_sided,
        monthly_million_vnd,
        is_tech,
        is_entry_level,
        entry_from_experience,
        entry_from_title,
        entry_from_job_type,
        entry_from_text
    from {{ source('interim', 'posting_enrichment') }}
),

price_index as (
    select
        year,
        price_index
    from {{ ref('dim_year') }}
),

-- Industry strings may list several industries; the first one decides the group. Rules are
-- tried top to bottom, so a narrower wording must come before a broader one.
classified as (
    select
        id,
        year,
        source_group,
        repost_count,
        company_key,
        has_requirements,
        is_it_industry,
        case
            when regexp_matches(
                industry_text, 'công nghệ thông tin|cntt|it phần mềm|it phần cứng|^it($| )|software'
            ) then 'Công nghệ thông tin'
            when regexp_matches(
                industry_text,
                'chưa xác định|nghề nghiệp khác|lao động phổ thông|^thực tập|mới tốt nghiệp'
                || '|việc làm cấp cao|^khác($| )'
            ) then 'Khác hoặc chưa xác định'
            when regexp_matches(industry_text, 'giáo dục|đào tạo|phiên dịch|biên dịch')
                then 'Giáo dục và biên phiên dịch'
            when regexp_matches(
                industry_text, 'kế toán|kiểm toán|tài chính|ngân hàng|đầu tư|chứng khoán|bảo hiểm'
            ) then 'Tài chính, kế toán và ngân hàng'
            when regexp_matches(industry_text, 'xây dựng|kiến trúc|bất động sản|nội thất')
                then 'Xây dựng và bất động sản'
            when regexp_matches(
                industry_text, 'marketing|quảng cáo|truyền thông|tiếp thị|thiết kế|mỹ thuật'
            ) then 'Marketing, truyền thông và thiết kế'
            when regexp_matches(
                industry_text,
                'vận tải|vận chuyển|giao nhận|kho vận|kho bãi|thu mua|mua hàng|nhập khẩu'
                || '|chuỗi cung ứng|lái xe'
            ) then 'Kho vận và thu mua'
            when regexp_matches(industry_text, 'khách sạn|nhà hàng|du lịch')
                then 'Khách sạn, nhà hàng và du lịch'
            when regexp_matches(
                industry_text, 'y tế|dược|sức khỏe|thực phẩm|nông|lâm nghiệp|sinh học'
            ) then 'Y tế, dược, thực phẩm và nông nghiệp'
            when regexp_matches(
                industry_text,
                'bán hàng|kinh doanh|khách hàng|bán lẻ|bán sỉ|phát triển thị trường|tư vấn|thương mại'
            ) then 'Kinh doanh và chăm sóc khách hàng'
            when regexp_matches(
                industry_text,
                'hành chính|thư ký|trợ lý|nhân sự|luật|pháp lý|an ninh|đối ngoại|quản lý dự án'
            ) then 'Hành chính, nhân sự và pháp lý'
            when regexp_matches(
                industry_text,
                'sản xuất|cơ khí|ô tô|tự động hóa|điện|vận hành|bảo trì|kỹ thuật|chất lượng|qa|qc'
                || '|dệt may|da giày|hóa|công nghiệp'
            ) then 'Sản xuất và kỹ thuật'
            else 'Khác hoặc chưa xác định'
        end as industry_group,
        case
            when regexp_matches(
                position_text, 'thực tập|học việc|mới tốt nghiệp|mới đi làm|sinh viên|fresher|tập sự'
            ) then 'Thực tập hoặc mới đi làm'
            when regexp_matches(position_text, 'giám đốc|điều hành|lãnh đạo|cấp cao')
                then 'Giám đốc trở lên'
            when regexp_matches(
                position_text, 'trưởng phòng|phó phòng|quản lý|quản đốc|manager|trưởng chi nhánh'
            ) then 'Quản lý hoặc trưởng phòng'
            when regexp_matches(position_text, 'trưởng nhóm|giám sát|trưởng ca|tổ trưởng')
                then 'Trưởng nhóm hoặc giám sát'
            when regexp_matches(position_text, 'cộng tác viên') then 'Cộng tác viên'
            when regexp_matches(position_text, 'chuyên gia') then 'Chuyên gia'
            when regexp_matches(
                position_text,
                'nhân viên|chuyên viên|kỹ sư|kỹ thuật viên|công nhân|lao động|senior|junior'
                || '|trợ lý|thư ký|đào tạo viên'
            ) then 'Nhân viên'
            else 'Không rõ'
        end as job_level
    from postings
),

-- A left join keeps every posting; a posting without enrichment then fails the not-null tests.
joined as (
    select
        classified.id,
        classified.year,
        classified.source_group,
        classified.repost_count,
        classified.company_key,
        classified.has_requirements,
        classified.is_it_industry,
        classified.industry_group,
        classified.job_level,
        enrichment.role,
        enrichment.experience_status,
        enrichment.experience_min,
        enrichment.experience_max,
        enrichment.salary_status,
        enrichment.salary_min,
        enrichment.salary_max,
        enrichment.salary_currency,
        enrichment.salary_period,
        enrichment.is_one_sided,
        enrichment.monthly_million_vnd,
        enrichment.is_tech,
        enrichment.is_entry_level,
        enrichment.entry_from_experience,
        enrichment.entry_from_title,
        enrichment.entry_from_job_type,
        enrichment.entry_from_text,
        price_index.price_index
    from classified
    left join enrichment on classified.id = enrichment.id
    left join price_index on classified.year = price_index.year
)

select
    id,
    year,
    source_group,
    role,
    role <> 'Khác' as is_data_ai,
    industry_group,
    is_it_industry,
    job_level,
    experience_status,
    experience_min,
    experience_max,
    -- Banded by the lower bound of the required years.
    case
        when experience_min is null then 'Không rõ'
        when experience_min < 1 then 'Không yêu cầu hoặc dưới 1 năm'
        when experience_min < 2 then '1 năm'
        when experience_min < 3 then '2 năm'
        when experience_min < 5 then '3-4 năm'
        else '5 năm trở lên'
    end as experience_band,
    salary_status,
    salary_min,
    salary_max,
    salary_currency,
    salary_period,
    is_one_sided,
    monthly_million_vnd as monthly_salary_million_vnd,
    -- The enrichment gives a monthly value only to readable, plausible, two-ended monthly pay.
    monthly_million_vnd is not null as has_comparable_salary,
    monthly_million_vnd * 100 / price_index as real_monthly_salary_million_vnd,
    is_tech,
    is_entry_level,
    entry_from_experience,
    entry_from_title,
    entry_from_job_type,
    entry_from_text,
    -- Year-over-year comparison is only sound within one source (the source mix changes).
    source_group = 'A' and year between 2022 and 2025 as in_trend_scope,
    year between 2025 and 2026 as in_current_scope,
    repost_count,
    has_requirements,
    company_key
from joined
order by id
