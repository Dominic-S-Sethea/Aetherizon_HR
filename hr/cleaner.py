"""
hr/cleaner.py

HR-specific data cleaning module for Aetherizon HR.
Implements the HR domain cleaner that transforms messy HR data
into a standardized format conforming to HR_CANONICAL_SCHEMA.
"""
from typing import Dict, Any
import pandas as pd
import numpy as np
from datetime import datetime
import re
from .schema import HR_CANONICAL_SCHEMA  # Import the canonical schema


class HRCleaner:
    """
    HR-specific data cleaner.

    This class handles cleaning tasks unique or common to HR datasets,
    such as standardizing employee IDs, parsing various date formats,
    handling salary data, and normalizing department/job titles.
    It transforms raw input into a DataFrame conforming to HR_CANONICAL_SCHEMA.
    """

    def __init__(self):
        """
        Initializes the HRCleaner.
        """
        # Store the canonical schema
        self.canonical_schema = HR_CANONICAL_SCHEMA
        # Define keyword mappings for fuzzy column name matching
        self.column_keyword_map = {
            "employee_id": ["employee", "emp", "staff", "id", "identifier", "number"],
            "hire_date": ["hire", "start", "joined", "begin", "date", "onboard"],
            "termination_date": ["termination", "end", "exit", "left", "departed", "date"],
            "department": ["department", "dept", "team", "division", "unit"],
            "job_title": ["job", "title", "role", "position", "designation"],
            "salary": ["salary", "pay", "compensation", "wage", "annual", "income"]
        }

    def _find_column_by_keywords(self, df: pd.DataFrame, canonical_name: str) -> str:
        """
        Finds a column in the DataFrame based on keyword matching.

        Args:
            df: The input DataFrame.
            canonical_name: The canonical name to search for (e.g., 'employee_id').

        Returns:
            The name of the matching column in the original DataFrame, or an empty string if not found.
        """
        keywords = self.column_keyword_map.get(canonical_name, [])
        if not keywords:
            return ""

        # Normalize all column names for comparison: lowercase, remove non-alphanumeric except spaces
        normalized_col_map = {}
        for col in df.columns:
             normalized = re.sub(r'[^a-zA-Z0-9\s]', ' ', col.lower()).strip()
             normalized_col_map[normalized] = col

        # Check for matches in the normalized names
        for norm_name, orig_name in normalized_col_map.items():
            for keyword in keywords:
                if keyword in norm_name:
                    return orig_name

        return ""

    def _parse_dates(self, series: pd.Series) -> pd.Series:
        """Parses various date formats into datetime64[ns]. Handles common issues."""
        def _safe_parse_date(val):
            if pd.isna(val):
                return pd.NaT
            if isinstance(val, (pd.Timestamp, datetime)):
                return val
            try:
                # Attempt standard pandas parsing first
                parsed_date = pd.to_datetime(val, errors='coerce')
                if pd.isna(parsed_date):
                    # Handle potential Excel serial date numbers (floats)
                    if isinstance(val, (int, float)) and val > 25569: # Excel date serials often start after 1900
                        parsed_date = pd.to_datetime('1899-12-30') + pd.Timedelta(days=val)
                return parsed_date
            except Exception:
                return pd.NaT

        return series.apply(_safe_parse_date)

    def _parse_salary(self, series: pd.Series) -> pd.Series:
        """Parses salary strings into float values (e.g., '75,000 USD' -> 75000.0)."""
        def _safe_parse_salary(val):
            if pd.isna(val):
                return np.nan
            val_str = str(val).lower().strip()
            # Remove currency symbols and common text like 'usd', 'annum', 'per year'
            val_cleaned = re.sub(r'[^\d.,-]+', '', val_str) # Keep only digits, periods, commas, hyphens
            # Replace commas used as thousands separators (assuming US format)
            val_cleaned = val_cleaned.replace(',', '')
            try:
                # Check for 'k' notation (e.g., '75k')
                if 'k' in val_str:
                    num_part = val_cleaned.replace('k', '')
                    return float(num_part) * 1000
                return float(val_cleaned)
            except ValueError:
                return np.nan

        return series.apply(_safe_parse_salary)

    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Clean and standardize raw HR input DataFrame to match HR_CANONICAL_SCHEMA.

        Args:
            df: Raw input DataFrame with potentially messy HR data.

        Returns:
            Cleaned DataFrame with canonical column names and types.
        """
        df_clean = df.copy()

        # --- 1. Map original columns to canonical names ---
        canonical_to_original_map = {}
        for canonical_name in self.canonical_schema.keys():
            found_col = self._find_column_by_keywords(df_clean, canonical_name)
            if found_col:
                canonical_to_original_map[canonical_name] = found_col

        # Rename columns based on the mapping
        rename_dict = {v: k for k, v in canonical_to_original_map.items()}
        df_clean.rename(columns=rename_dict, inplace=True)

        # --- 2. Apply field-specific cleaning logic ---
        if 'employee_id' in df_clean.columns:
            # Ensure employee_id is string, strip whitespace, handle NaN
            df_clean['employee_id'] = df_clean['employee_id'].astype(str).str.strip()
            df_clean['employee_id'] = df_clean['employee_id'].replace('nan', np.nan) # Replace string 'nan' with actual NaN
            # Optionally, replace remaining NaN with a placeholder like 'UNKNOWN'
            # df_clean['employee_id'] = df_clean['employee_id'].fillna('UNKNOWN')

        if 'hire_date' in df_clean.columns:
            df_clean['hire_date'] = self._parse_dates(df_clean['hire_date'])

        if 'termination_date' in df_clean.columns:
            df_clean['termination_date'] = self._parse_dates(df_clean['termination_date'])

        if 'department' in df_clean.columns:
            # Standardize department names (title case, strip spaces, handle NaN)
            df_clean['department'] = (
                df_clean['department'].astype(str)
                .str.title()
                .str.strip()
                .str.replace(r'\s+', ' ', regex=True) # Replace multiple spaces with single
            )
            df_clean['department'] = df_clean['department'].replace('Nan', np.nan) # Replace string 'Nan' with actual NaN

        if 'job_title' in df_clean.columns:
            # Standardize job title names (title case, strip spaces, handle NaN)
            df_clean['job_title'] = (
                df_clean['job_title'].astype(str)
                .str.title()
                .str.strip()
                .str.replace(r'\s+', ' ', regex=True) # Replace multiple spaces with single
            )
            df_clean['job_title'] = df_clean['job_title'].replace('Nan', np.nan) # Replace string 'Nan' with actual NaN

        if 'salary' in df_clean.columns:
            df_clean['salary'] = self._parse_salary(df_clean['salary'])

        # --- 3. Ensure all canonical columns exist in the output ---
        for canonical_name, expected_type in self.canonical_schema.items():
            if canonical_name not in df_clean.columns:
                # Add missing column as NaN/NaT/empty string based on type
                if expected_type == 'str':
                    df_clean[canonical_name] = np.nan
                elif expected_type == 'datetime':
                    df_clean[canonical_name] = pd.NaT
                elif expected_type == 'float':
                    df_clean[canonical_name] = np.nan
                else: # Default to object/NaN for other types if needed
                    df_clean[canonical_name] = np.nan

        # --- 4. Final Type Casting based on Schema ---
        for canonical_name, expected_type in self.canonical_schema.items():
            # Casting is generally handled by the specific cleaning functions above
            # or by pandas during DataFrame creation/assignment.
            # Explicit casting here is often redundant but can enforce types strictly if needed.
            # For datetime, ensure it's datetime64[ns]
            if expected_type == 'datetime':
                 df_clean[canonical_name] = pd.to_datetime(df_clean[canonical_name], errors='coerce')
            # For float, ensure it's float64
            elif expected_type == 'float':
                 df_clean[canonical_name] = pd.to_numeric(df_clean[canonical_name], errors='coerce')
            # For str, ensure it's string (after handling NaNs above)
            elif expected_type == 'str':
                 # Handle potential NaNs again after numeric operations if they reappear as float NaN
                 df_clean[canonical_name] = df_clean[canonical_name].apply(
                     lambda x: str(x).strip() if pd.notna(x) else x
                 )

        # Select only the canonical columns and return
        return df_clean[list(self.canonical_schema.keys())].copy()
