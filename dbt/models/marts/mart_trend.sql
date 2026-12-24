-- Posting counts per year, source group and role, with the pooled figures of all groups. All
-- years and groups are here on purpose, to show what pooling does; only rows flagged
-- in_trend_scope (group A, 2022-2025) may be compared across years.
with postings as (
    select
        year,
        source_group,
        role,
        entry_from_experience,
        is_entry_level
    from {{ ref('fact_postings') }}
),

roles as (
    select
        role,
        is_data_ai
    from {{ ref('dim_role') }}
),

-- Each posting counts in its own source group and in the pooled group "all".
by_group as (
    select
        year,
        source_group,
        role,
        entry_from_experience,
        is_entry_level
    from postings

    union all

    select
        year,
        'all' as source_group,
        role,
        entry_from_experience,
        is_entry_level
    from postings
),

-- Each posting also counts in the two role totals.
role_members as (
    select
        role as role_label,
        'role' as role_level,
        role
    from roles

    union all

    select
        'Data/AI' as role_label,
        'data_ai_total' as role_level,
        role
    from roles
    where is_data_ai

    union all

    select
        'Tất cả' as role_label,
        'all_postings' as role_level,
        role
    from roles
),

totals as (
    select
        year,
        source_group,
        count(*) as n_total
    from by_group
    group by year, source_group
),

year_totals as (
    select
        year,
        n_total as n_year
    from totals
    where source_group = 'all'
),

counts as (
    select
        by_group.year,
        by_group.source_group,
        role_members.role_label,
        count(*) as n,
        count(*) filter (where by_group.entry_from_experience) as n_entry_by_experience_field,
        count(*) filter (where by_group.is_entry_level) as n_entry_level
    from by_group
    inner join role_members on by_group.role = role_members.role
    group by by_group.year, by_group.source_group, role_members.role_label
),

-- Cells without postings are kept as zeros, so that shares can be decomposed.
grid as (
    select
        totals.year,
        totals.source_group,
        labels.role_label,
        labels.role_level,
        totals.n_total,
        year_totals.n_year
    from totals
    inner join year_totals on totals.year = year_totals.year
    cross join (select distinct role_label, role_level from role_members) as labels
)

select
    grid.year,
    grid.source_group,
    grid.role_label as role,
    grid.role_level,
    grid.source_group = 'A' and grid.year between 2022 and 2025 as in_trend_scope,
    coalesce(counts.n, 0) as n,
    grid.n_total,
    grid.n_total / grid.n_year as group_share_of_year,
    10000 * coalesce(counts.n, 0) / grid.n_total as per_10k,
    coalesce(counts.n_entry_by_experience_field, 0) as n_entry_by_experience_field,
    coalesce(counts.n_entry_level, 0) as n_entry_level,
    counts.n_entry_by_experience_field / counts.n as entry_share_by_experience_field,
    counts.n_entry_level / counts.n as entry_share
from grid
left join counts
    on
        grid.year = counts.year
        and grid.source_group = counts.source_group
        and grid.role_label = counts.role_label
order by grid.year, grid.source_group, grid.role_label
