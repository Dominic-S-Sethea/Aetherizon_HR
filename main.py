"""
main.py

Entry point for the Aetherizon HR standalone application.
Handles file upload, runs the HR-specific pipeline, and displays results.
"""
import streamlit as st
import pandas as pd
import yaml # Add import for YAML loading
import os # Add import for path operations
# Import HR-specific components directly
from ingestion.loader import load_file
from hr.cleaner import HRCleaner
from hr.kpis import HRKPIEngine
from hr.insights import HRInsightEngine
from ui.dashboard import render_hr_dashboard


def load_settings():
    """
    Loads settings from config/settings.yaml.
    """
    settings_path = os.path.join("config", "settings.yaml")
    try:
        with open(settings_path, 'r', encoding='utf-8') as file:
            return yaml.safe_load(file) or {}
    except FileNotFoundError:
        st.error(f"Settings file not found at {settings_path}. Using empty settings.")
        return {}
    except yaml.YAMLError as e:
        st.error(f"Error parsing settings file {settings_path}: {e}")
        return {}

# --- Load Configuration ---
HR_SETTINGS = load_settings()

# --- App Configuration ---
st.set_page_config(
    page_title="Aetherizon HR",
    page_icon="📊",
    layout="wide", # Use wide layout for dashboards
    initial_sidebar_state="expanded"
)

# Apply black background and red accent theme via markdown globally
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
    /* Style for dataframes */
    .stDataFrame {
        background-color: #1a1a1a;
        color: #ffffff;
    }
    /* Style for sidebar */
    .css-1d391kg, .css-1oeax3h, .css-1avcm0n {
        background-color: #1a1a1a;
    }
    </style>
    """,
    unsafe_allow_html=True
)

# --- Main Content Area ---
st.title("Aetherizon HR — Human Resources Intelligence")

# --- File Upload ---
uploaded_file = st.file_uploader("Upload HR File (CSV, Excel)", type=['csv', 'xlsx', 'xls'])

if uploaded_file is not None:
    with st.spinner("Processing HR data..."):
        try:
            # --- 1. Load Raw Data ---
            raw_df = load_file(uploaded_file)
            st.success("File loaded successfully!")

            # --- 2. Clean Data ---
            cleaner = HRCleaner() # HRCleaner doesn't currently use config directly from __init__
            cleaned_df = cleaner.clean(raw_df)
            st.success("Data cleaned successfully!")

            # --- 3. Compute KPIs ---
            kpi_engine = HRKPIEngine() # HRKPIEngine doesn't currently use config directly from __init__
            kpis = kpi_engine.compute_kpis(cleaned_df)
            st.success("KPIs computed successfully!")

            # --- 4. Generate Insights ---
            # Pass the loaded settings to the HRInsightEngine
            insight_engine = HRInsightEngine(config=HR_SETTINGS)
            insights = insight_engine.generate_insights(cleaned_df, kpis)
            st.success("Insights generated successfully!")

            # --- 5. Render HR Dashboard View ---
            render_hr_dashboard(cleaned_df, kpis, insights)

        except Exception as e:
            st.error(f"An error occurred during processing: {e}")
            st.exception(e) # Optional: Show traceback for debugging

else:
    # Show initial message prompting user to upload a file
    st.info("Please upload an HR file (e.g., employee roster, payroll export) to begin analysis.")
    st.write("Supported formats: CSV, Excel (.xlsx, .xls)")
    # Example of what the file might look like (optional)
    st.write("**Example columns:** Emp ID, Start Date, Dept, Annual Pay, Job Title, End Date")
