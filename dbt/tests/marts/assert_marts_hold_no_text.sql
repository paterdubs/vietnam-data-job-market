-- Fails for any column of these tables named like posting text, a title or a company name.
{% set models = [
    ref('fact_postings'), ref('bridge_posting_skill'), ref('bridge_posting_province'),
    ref('dim_role'), ref('dim_skill'), ref('dim_province'), ref('dim_year'),
    ref('mart_trend'), ref('mart_role_skill'), ref('mart_salary'),
] %}

select
    table_name,
    column_name
from information_schema.columns
where
    table_name in (
        {% for model in models %}'{{ model.identifier }}'{% if not loop.last %}, {% endif %}{% endfor %}
    )
    and regexp_matches(column_name, 'title|company_name|description|requirements$|benefit|location')
    and column_name not in ('has_requirements', 'in_requirements', 'in_description', 'entry_from_title')
