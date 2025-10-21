"""
Canonical schema for Aetherizon HR: defines the standardized structure for cleaned human resources data.
"""
HR_CANONICAL_SCHEMA = {
    "employee_id": "str",
    "hire_date": "datetime",
    "termination_date": "datetime",
    "department": "str",
    "job_title": "str",
    "salary": "float"
}