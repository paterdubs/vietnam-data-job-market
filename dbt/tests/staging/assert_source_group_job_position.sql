-- Second signal for source_group, independent of the salary text: the wording of job_position.
-- What it can show: A and B use one fixed set of seven levels almost without exception, while
-- C as a whole mostly does not. What it cannot show: A and B use the same set, so it does not
-- separate them, and part of C (mainly before 2026) uses that set too.
with flagged as (
    select
        year,
        source_group,
        coalesce(
            job_position in (
                'Nhân viên', 'Chưa cập nhật', 'Trưởng nhóm', 'Trưởng phòng',
                'Cộng tác viên', 'Giám đốc', 'Chuyên gia'
            ),
            false
        ) as uses_shared_vocabulary
    from {{ ref('stg_posting_keys') }}
),

-- A and B are judged per year, so that a new source hiding under either pattern shows up.
shares as (
    select
        year,
        source_group,
        count(*) as n,
        avg(uses_shared_vocabulary::int) as shared_share
    from flagged
    where source_group in ('A', 'B')
    group by year, source_group

    union all

    -- C is judged over all years together: its mix differs too much from year to year.
    select
        null as year,
        source_group,
        count(*) as n,
        avg(uses_shared_vocabulary::int) as shared_share
    from flagged
    where source_group = 'C'
    group by source_group
)

select *
from shares
where
    n >= {{ var('source_check_min_rows') }}
    and (
        (
            source_group in ('A', 'B')
            and shared_share < {{ var('source_shared_vocabulary_min_share') }}
        )
        or (
            source_group = 'C'
            and shared_share > {{ var('source_other_vocabulary_max_share') }}
        )
    )
