"""
hr/insights.py

Module for generating domain-specific HR insights based on cleaned data and KPIs.
Contains business logic for identifying trends, anomalies, and actionable points.
"""
from typing import List, Dict, Any
import pandas as pd
import numpy as np
from datetime import timedelta


class HRInsightEngine:
    """
    Generates HR-specific insights based on cleaned data and computed KPIs.

    This class evaluates business rules against the canonical HR DataFrame
    and KPI dictionary to produce structured, human-readable insights.
    """

    def __init__(self, config: Dict[str, Any] = None):
        """
        Initializes the HRInsightEngine with configurable parameters.

        Args:
            config: Optional dictionary containing HR-specific settings
                    (e.g., 'turnover_alert_threshold', 'salary_outlier_multiplier').
                    If None, default values are used.
        """
        # Use config if provided, otherwise set defaults
        if config is None:
            config = {}
        # Define thresholds and parameters for rules using config values or defaults
        self.turnover_threshold_pct_critical = config.get("turnover_alert_threshold_critical", 0.30)  # 30% for critical
        self.turnover_threshold_pct_warning = config.get("turnover_alert_threshold_warning", 0.20)   # 20% for warning
        self.salary_outlier_factor = config.get("salary_outlier_multiplier", 2.0)    # >2x median is an outlier
        self.long_tenure_years = config.get("long_tenure_years", 5.0)        # Long-tenured is >5 years
        self.recent_hire_days = config.get("recent_hire_window_days", 30)          # Recent hires within 30 days
        self.top_salary_percentile = config.get("high_impact_salary_percentile", 75)     # Top 75th percentile for high-impact
        self.recent_hire_count_threshold = config.get("recent_hire_count_threshold", 10) # Threshold for hiring spree


    def generate_insights(self, df: pd.DataFrame, kpis: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Generates a list of insights from the canonical HR DataFrame and KPIs.

        Args:
            df: A pandas DataFrame conforming to HR_CANONICAL_SCHEMA.
            kpis: A dictionary of KPIs computed by HRKPIEngine.

        Returns:
            A list of insight dictionaries.
        """
        insights = []
        if df.empty:
            return insights

        today = pd.Timestamp.today()
        df_eval = df.copy()
        # Ensure necessary date columns are datetime
        if 'hire_date' in df_eval.columns:
            df_eval['hire_date'] = pd.to_datetime(df_eval['hire_date'], errors='coerce')
        if 'termination_date' in df_eval.columns:
            df_eval['termination_date'] = pd.to_datetime(df_eval['termination_date'], errors='coerce')

        # --- 1. High Turnover Alert (Department Level) ---
        # Calculate department-level turnover based on KPIs or re-calculate if needed from raw data
        # Using raw data for department-specific calculation as KPIs might be overall or pre-aggregated
        # Filter for employees terminated in the last 12 months
        start_date_12m = today - timedelta(days=365.25) # Use 365.25 for leap year
        terminated_recently = df_eval[
            (pd.notna(df_eval['termination_date'])) &
            (df_eval['termination_date'] >= start_date_12m) &
            (df_eval['termination_date'] <= today)
        ]

        if not terminated_recently.empty and 'department' in terminated_recently.columns:
            # Group terminated employees by department
            dept_terminations = terminated_recently.groupby('department').size().rename('num_terminated_12m')

            # Calculate active headcount per department
            active_condition = pd.isna(df_eval['termination_date']) | (df_eval['termination_date'] > today)
            active_df = df_eval[active_condition]
            dept_active = active_df.groupby('department').size().rename('active_headcount')

            # Combine termination and active counts
            dept_stats = pd.concat([dept_active, dept_terminations], axis=1, sort=True).fillna(0)

            # Calculate department turnover rate
            # Using the same formula as KPIs: Terminated / (Active + Terminated/2)
            dept_stats['turnover_rate'] = dept_stats['num_terminated_12m'] / (dept_stats['active_headcount'] + (dept_stats['num_terminated_12m'] / 2))

            # Identify departments with high turnover
            high_turnover_critical = dept_stats[dept_stats['turnover_rate'] > self.turnover_threshold_pct_critical]
            high_turnover_warning = dept_stats[(dept_stats['turnover_rate'] > self.turnover_threshold_pct_warning) & (dept_stats['turnover_rate'] <= self.turnover_threshold_pct_critical)]

            # Generate insights for critical turnover
            for dept_name, row in high_turnover_critical.iterrows():
                 message = f"Critical turnover detected in '{dept_name}': {row['turnover_rate']:.2%} in the last 12 months."
                 insight = {
                     "insight_type": "high_turnover",
                     "severity": "critical",
                     "context": {
                         "department": dept_name,
                         "turnover_rate": float(row['turnover_rate']),
                         "terminated_count": int(row['num_terminated_12m']),
                         "active_headcount": int(row['active_headcount'])
                     },
                     "message": message
                 }
                 insights.append(insight)

            # Generate insights for warning turnover
            for dept_name, row in high_turnover_warning.iterrows():
                 message = f"High turnover detected in '{dept_name}': {row['turnover_rate']:.2%} in the last 12 months."
                 insight = {
                     "insight_type": "high_turnover",
                     "severity": "warning",
                     "context": {
                         "department": dept_name,
                         "turnover_rate": float(row['turnover_rate']),
                         "terminated_count": int(row['num_terminated_12m']),
                         "active_headcount": int(row['active_headcount'])
                     },
                     "message": message
                 }
                 insights.append(insight)


        # --- 2. Salary Outliers (Department Level) ---
        if 'salary' in df_eval.columns and 'department' in df_eval.columns:
            # Calculate median salary per department
            dept_medians = df_eval.groupby('department')['salary'].median().rename('median_salary')
            # Merge median salary back to the main dataframe
            df_with_median = df_eval.merge(dept_medians, left_on='department', right_index=True)

            # Identify employees with salary > factor * department median
            outlier_condition = (
                pd.notna(df_with_median['salary']) &
                pd.notna(df_with_median['median_salary']) &
                (df_with_median['salary'] > self.salary_outlier_factor * df_with_median['median_salary'])
            )

            outlier_employees = df_with_median[outlier_condition]
            for _, row in outlier_employees.iterrows():
                 message = f"Potential salary outlier: {row.get('employee_id', 'N/A')} in '{row['department']}' earns {row['salary']:.2f}, which is >{self.salary_outlier_factor}x the department median ({row['median_salary']:.2f})."
                 insight = {
                     "insight_type": "salary_outlier",
                     "severity": "warning",
                     "context": {
                         "employee_id": row.get('employee_id', 'N/A'),
                         "department": row['department'],
                         "salary": float(row['salary']),
                         "median_department_salary": float(row['median_salary'])
                     },
                     "message": message
                 }
                 insights.append(insight)

        # --- 3. Long-Tenured High-Impact Employees ---
        if 'hire_date' in df_eval.columns and 'salary' in df_eval.columns:
            # Calculate tenure in years for *active* employees
            # Use termination_date if exists and is in the past, otherwise use today
            effective_end_date = df_eval['termination_date'].where(
                pd.notna(df_eval['termination_date']) & (df_eval['termination_date'] < today),
                today
            )
            # Fallback to 'today' if termination_date is NaT or future
            effective_end_date = effective_end_date.fillna(today)
            df_eval['tenure_years'] = (effective_end_date - df_eval['hire_date']).dt.days / 365.25

            # Calculate the salary threshold for 'high-impact' (75th percentile) from *all* employees with salary data
            valid_salaries = df_eval['salary'].dropna()
            if not valid_salaries.empty:
                salary_threshold = valid_salaries.quantile(self.top_salary_percentile / 100.0)
                # Identify long-tenured and high-salary *active* employees
                active_condition = pd.isna(df_eval['termination_date']) | (df_eval['termination_date'] > today)
                key_staff_condition = (
                    active_condition & # Must be active
                    pd.notna(df_eval['tenure_years']) &
                    (df_eval['tenure_years'] > self.long_tenure_years) &
                    pd.notna(df_eval['salary']) &
                    (df_eval['salary'] >= salary_threshold)
                )
                key_staff = df_eval[key_staff_condition]

                for _, row in key_staff.iterrows():
                     message = f"Long-tenured key staff identified: {row.get('employee_id', 'N/A')} ({row.get('job_title', 'N/A')}) has been with the company for {row['tenure_years']:.1f} years and earns above the {self.top_salary_percentile}th percentile."
                     insight = {
                         "insight_type": "long_tenured_key_staff",
                         "severity": "info",
                         "context": {
                             "employee_id": row.get('employee_id', 'N/A'),
                             "job_title": row.get('job_title', 'N/A'),
                             "tenure_years": float(row['tenure_years']),
                             "salary": float(row.get('salary', np.nan)),
                             "salary_percentile_threshold": self.top_salary_percentile
                         },
                         "message": message
                     }
                     insights.append(insight)

        # --- 4. Recent Hiring Spree ---
        if 'hire_date' in df_eval.columns:
            # Count hires in the last N days
            hire_start_date = today - timedelta(days=self.recent_hire_days)
            recent_hires = df_eval[
                (pd.notna(df_eval['hire_date'])) &
                (df_eval['hire_date'] >= hire_start_date) &
                (df_eval['hire_date'] <= today)
            ]

            if len(recent_hires) > self.recent_hire_count_threshold: # Threshold for "spree"
                 message = f"Potential hiring spree detected: {len(recent_hires)} new hires in the last {self.recent_hire_days} days."
                 insight = {
                     "insight_type": "hiring_spree",
                     "severity": "info",
                     "context": {
                         "new_hire_count": int(len(recent_hires)),
                         "timeframe_days": self.recent_hire_days
                     },
                     "message": message
                 }
                 insights.append(insight)

        return insights
