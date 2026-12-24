-- The roles in display order.
with roles (role, role_order) as (
    values
        ('Data Analyst', 1),
        ('BI', 2),
        ('Data Engineer', 3),
        ('Data Scientist', 4),
        ('AI/ML Engineer', 5),
        ('Database Administrator', 6),
        ('Khác', 7)
)

select
    role,
    role_order,
    role <> 'Khác' as is_data_ai
from roles
order by role_order
