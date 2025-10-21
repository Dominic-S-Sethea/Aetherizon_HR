"""
hr/kpis.py

Module for computing standard HR Key Performance Indicators (KPIs)
from canonical HR data conforming to HR_CANONICAL_SCHEMA.
"""
from typing import Dict, Any
import pandas as pd
from datetime import timedelta


class HRKPIEngine:
    """
    Computes standard HR KPIs from a canonical HR DataFrame.

    This class assumes the input DataFrame to `compute_kpis` has been cleaned
    and conforms to the HR_CANONICAL_SCHEMA (employee_id, hire_date, etc.).
    All calculations are vectorized for performance.
    """

    def __init__(self):
        # Define the lookback period for turnover calculation (12 months)
        self.lookback_days = 365 # Use 365 days for simplicity, can be 365.25 if needed

    def compute_kpis(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Computes a dictionary of HR KPIs from the input DataFrame.

        Args:
            df: A pandas DataFrame conforming to HR_CANONICAL_SCHEMA.

        Returns:
            A dictionary containing the computed KPIs.
        """
        if df.empty:
            return {
                "active_headcount": 0,
                "turnover_rate_12m": 0.0,
                "average_salary": 0.0,
                "average_salary_by_department": {},
                "median_tenure_years": 0.0
            }

        # Ensure necessary date columns are datetime
        today = pd.Timestamp.today()
        df_eval = df.copy()
        if 'hire_date' in df_eval.columns:
            df_eval['hire_date'] = pd.to_datetime(df_eval['hire_date'], errors='coerce')
        if 'termination_date' in df_eval.columns:
            df_eval['termination_date'] = pd.to_datetime(df_eval['termination_date'], errors='coerce')

        # --- 1. Active Headcount ---
        # Active employees: those without a termination date or with a future termination date
        active_condition = pd.isna(df_eval['termination_date']) | (df_eval['termination_date'] > today)
        active_df = df_eval[active_condition]
        active_headcount = len(active_df)

        # --- 2. Turnover Rate (Last 12 Months) ---
        # Define the start date for the 12-month period
        start_date_12m = today - timedelta(days=self.lookback_days)
        # Terminated employees in the last 12 months
        terminated_in_period = df_eval[
            (pd.notna(df_eval['termination_date'])) &
            (df_eval['termination_date'] >= start_date_12m) &
            (df_eval['termination_date'] <= today)
        ]
        num_terminated_12m = len(terminated_in_period)

        # Standard calculation for turnover rate: Terminated / Average Headcount during period
        # Average Headcount Proxy = Active Headcount at end of period + (Terminated in Period / 2)
        avg_headcount_period = active_headcount + (num_terminated_12m / 2.0)
        turnover_rate_12m = (num_terminated_12m / avg_headcount_period) if avg_headcount_period > 0 else 0.0


        # --- 3. Average Salary (Overall) ---
        valid_salary_df = df_eval[pd.notna(df_eval['salary'])]
        average_salary = valid_salary_df['salary'].mean() if len(valid_salary_df) > 0 else 0.0

        # --- 4. Average Salary by Department ---
        # Filter for non-null salaries and departments for this calculation
        salary_dept_df = valid_salary_df[pd.notna(valid_salary_df['department'])]
        avg_sal_by_dept = {}
        if not salary_dept_df.empty:
            # Group by department and calculate mean salary
            grouped_sal = salary_dept_df.groupby('department')['salary'].mean()
            # Convert pandas Series to dictionary
            avg_sal_by_dept = grouped_sal.to_dict()

        # --- 5. Median Tenure (in years) ---
        # Calculate tenure in days first
        # For active employees, tenure = today - hire_date
        # For terminated employees, tenure = termination_date - hire_date (if relevant, but median typically uses active)
        # Using active employees for tenure calculation as per requirement "for active employees"
        active_df_for_tenure = active_df.copy()
        # Calculate tenure in years using vectorized operations
        tenure_timedelta = today - active_df_for_tenure['hire_date']
        tenure_years_series = tenure_timedelta.dt.days / 365.25
        # Calculate median, handling potential NaT values resulting from invalid hire dates
        median_tenure_years = tenure_years_series.median()
        # Handle case where median might be NaN (e.g., all hire dates are NaT or no active employees after calculation)
        median_tenure_years = median_tenure_years if pd.notna(median_tenure_years) else 0.0

        # --- Prepare Results ---
        results = {
            "active_headcount": int(active_headcount),
            "turnover_rate_12m": float(turnover_rate_12m),
            "average_salary": float(average_salary),
            "average_salary_by_department": {dept: float(sal) for dept, sal in avg_sal_by_dept.items()}, # Ensure float values
            "median_tenure_years": float(median_tenure_years)
        }

        return results
