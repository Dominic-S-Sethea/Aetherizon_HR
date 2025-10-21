"""
ui/dashboard.py

Streamlit UI component for displaying Aetherizon HR insights,
KPIs, and cleaned data in a black and red theme.
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
from typing import Dict, Any, List


def render_hr_dashboard(df: pd.DataFrame, kpis: Dict[str, Any], insights: List[Dict[str, Any]]):
    """
    Renders the HR-specific dashboard view in Streamlit.

    Args:
        df: The cleaned HR DataFrame conforming to HR_CANONICAL_SCHEMA.
        kpis: The dictionary of KPIs computed by HRKPIEngine.
        insights: The list of insight dictionaries from HRInsightEngine.
    """
    # Apply black background and red accent theme via markdown
    st.markdown(
        """
        <style>
        body {
            background-color: #000000;
            color: #ffffff;
        }
        .stApp {
            background-color: #000000;
            color: #ffffff;
        }
        .metric-card {
            background-color: #1a1a1a;
            padding: 10px;
            border-radius: 5px;
            border-left: 4px solid #ff2b2b; /* Red accent */
        }
        .insight-critical {
            background-color: #330000; /* Dark red */
            padding: 8px;
            border-radius: 4px;
            margin-bottom: 5px;
            border-left: 3px solid #ff2b2b;
        }
        .insight-warning {
            background-color: #331f00; /* Dark orange */
            padding: 8px;
            border-radius: 4px;
            margin-bottom: 5px;
            border-left: 3px solid #ff8c00; /* Orange */
        }
        .insight-info {
            background-color: #1a1a1a; /* Dark grey */
            padding: 8px;
            border-radius: 4px;
            margin-bottom: 5px;
            border-left: 3px solid #4a4a4a; /* Grey */
        }
        /* Style for dataframes */
        .stDataFrame {
            background-color: #1a1a1a;
        }
        </style>
        """,
        unsafe_allow_html=True
    )

    # --- 1. HR KPI Summary Cards ---
    st.header("HR Dashboard")
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(
            f"""
            <div class="metric-card">
                <h4>Active Headcount</h4>
                <h2 style="color:#ff2b2b;">{kpis.get('active_headcount', 0)}</h2>
            </div>
            """,
            unsafe_allow_html=True
        )
    with col2:
        st.markdown(
            f"""
            <div class="metric-card">
                <h4>Turnover Rate (12M)</h4>
                <h2 style="color:#ff2b2b;">{kpis.get('turnover_rate_12m', 0.0):.2%}</h2>
            </div>
            """,
            unsafe_allow_html=True
        )
    with col3:
        st.markdown(
            f"""
            <div class="metric-card">
                <h4>Avg. Salary</h4>
                <h2 style="color:#ff2b2b;">${kpis.get('average_salary', 0.0):,.2f}</h2>
            </div>
            """,
            unsafe_allow_html=True
        )
    with col4:
        st.markdown(
            f"""
            <div class="metric-card">
                <h4>Med. Tenure (Years)</h4>
                <h2 style="color:#ff2b2b;">{kpis.get('median_tenure_years', 0.0):.1f}</h2>
            </div>
            """,
            unsafe_allow_html=True
        )

    # --- 2. HR Insights ---
    st.subheader("Insights & Alerts")
    if not insights:
        st.info("No significant insights detected for this dataset.")
    else:
        for insight in insights:
            severity = insight.get('severity', 'info')
            message = insight.get('message', 'No message')
            # Apply styling based on severity
            if severity == "critical":
                st.markdown(f'<div class="insight-critical">🚨 {message}</div>', unsafe_allow_html=True)
            elif severity == "warning":
                st.markdown(f'<div class="insight-warning">⚠️ {message}</div>', unsafe_allow_html=True)
            else: # info
                st.markdown(f'<div class="insight-info">ℹ️ {message}</div>', unsafe_allow_html=True)

    # --- 3. Cleaned Data Preview ---
    st.subheader("Cleaned Data Preview")
    # Display first 20 rows of the cleaned DataFrame
    st.dataframe(df.head(20), use_container_width=True)

    # --- 4. Department Salary Distribution Chart ---
    st.subheader("Avg. Salary by Department")
    avg_sal_by_dept = kpis.get('average_salary_by_department', {})
    if avg_sal_by_dept:
        dept_df = pd.DataFrame(list(avg_sal_by_dept.items()), columns=['Department', 'Average_Salary'])
        fig_sal = px.bar(
            dept_df,
            x='Average_Salary',
            y='Department',
            orientation='h',
            title="Average Salary per Department",
            color_discrete_sequence=['#ff2b2b'] # Red bars
        )
        # Update layout for dark theme
        fig_sal.update_layout(
            plot_bgcolor="#000000",
            paper_bgcolor="#000000",
            font_color="#ffffff",
            title_font_color="#ffffff"
        )
        st.plotly_chart(fig_sal, use_container_width=True)
    else:
        st.info("Department salary data not available.")

    # --- 5. Tenure Distribution Histogram ---
    st.subheader("Employee Tenure Distribution")
    if not df.empty and 'hire_date' in df.columns:
        # Calculate tenure in years (for active employees)
        today = pd.Timestamp.today()
        # Use termination_date if exists and is in the past, otherwise use today
        effective_end_date = df['termination_date'].where(
            pd.notna(df['termination_date']) & (df['termination_date'] < today),
            today
        )
        # Fallback to 'today' if termination_date is NaT or future
        effective_end_date = effective_end_date.fillna(today)
        df['tenure_years'] = (effective_end_date - df['hire_date']).dt.days / 365.25
        # Drop NaT values for tenure calculation
        tenure_data = df['tenure_years'].dropna()

        if not tenure_data.empty:
            fig_tenure = px.histogram(
                x=tenure_data,
                nbins=20, # Number of bins for the histogram
                title="Distribution of Employee Tenure (Years)",
                labels={'x': 'Tenure (Years)', 'y': 'Count'},
                color_discrete_sequence=['#ff2b2b'] # Red bars
            )
            # Update layout for dark theme
            fig_tenure.update_layout(
                plot_bgcolor="#000000",
                paper_bgcolor="#000000",
                font_color="#ffffff",
                title_font_color="#ffffff"
            )
            st.plotly_chart(fig_tenure, use_container_width=True)
        else:
            st.info("Tenure data could not be calculated.")
    else:
        st.info("Hire date information not available for tenure calculation.")


# Example usage (if run directly for testing):
# if __name__ == "__main__":
#     import pandas as pd
#     # Sample data for testing
#     sample_kpis = {
#         "active_headcount": 150,
#         "turnover_rate_12m": 0.15,
#         "average_salary": 85000.00,
#         "median_tenure_years": 3.2,
#         "average_salary_by_department": {"Engineering": 95000, "Sales": 75000, "HR": 70000}
#     }
#     sample_insights = [
#         {"insight_type": "high_turnover", "severity": "warning", "context": {}, "message": "High turnover detected in Engineering."},
#         {"insight_type": "salary_outlier", "severity": "info", "context": {}, "message": "Potential salary outlier in Sales."}
#     ]
#     sample_df = pd.DataFrame({
#         "employee_id": ["E001", "E002"],
#         "hire_date": [pd.Timestamp("2020-01-15"), pd.Timestamp("2021-03-22")],
#         "department": ["Engineering", "Sales"],
#         "salary": [90000, 80000]
#     })
#     render_hr_dashboard(sample_df, sample_kpis, sample_insights)
