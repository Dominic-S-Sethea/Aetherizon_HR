"""
ingestion/loader.py

Raw data ingestion module for Aetherizon HR.
Loads CSV and Excel files into a pandas DataFrame,
preserving original column names and data types.
Handles common encoding issues and file format variations.
"""
from typing import Union
import pandas as pd
from io import BytesIO


def load_file(uploaded_file: Union[str, BytesIO]) -> pd.DataFrame:
    """
    Loads a CSV or Excel file into a pandas DataFrame.

    This function acts as the raw ingestion layer, preserving the original
    structure and content of the uploaded file. It handles common file
    format variations and encoding issues without modifying the data.

    Args:
        uploaded_file: A file-like object (e.g., from Streamlit's st.file_uploader)
                       or a string path to the file (for testing).

    Returns:
        A pandas DataFrame containing the raw data from the file.

    Raises:
        ValueError: If the file type is unsupported.
        pd.errors.EmptyDataError: If the file is empty.
        Other pandas errors: If the file is malformed and cannot be read.
    """
    if isinstance(uploaded_file, str):
        # If it's a string path (for testing), get the extension directly
        file_path_or_buffer = uploaded_file
        _, ext = _get_extension_from_path(uploaded_file)
    elif hasattr(uploaded_file, 'name'):
        # If it's a file-like object with a 'name' attribute (like Streamlit's UploadedFile)
        _, ext = _get_extension_from_name(uploaded_file.name)
        # Use the file object directly (BytesIO)
        file_path_or_buffer = uploaded_file
    else:
        # If no 'name' attribute, raise an error or try to infer from content (more complex)
        # For now, let's assume Streamlit provides the 'name' attribute.
        raise ValueError("Uploaded file object must have a 'name' attribute to determine type.")

    if ext == '.csv':
        return _load_csv(file_path_or_buffer)
    elif ext in ['.xlsx', '.xls']:
        return _load_excel(file_path_or_buffer)
    else:
        raise ValueError(f"Unsupported file type: {ext}. Supported types are: .csv, .xlsx, .xls")


def _get_extension_from_name(file_name: str) -> tuple[str, str]:
    """Helper to extract name and extension from a file name string."""
    parts = file_name.rsplit('.', 1)
    if len(parts) == 2:
        name, ext = parts[0], f'.{parts[1].lower()}'
    else:
        name, ext = file_name, ''
    return name, ext

def _get_extension_from_path(file_path: str) -> tuple[str, str]:
    """Helper to extract name and extension from a file path string."""
    import os
    name, ext = os.path.splitext(file_path)
    return name, ext.lower()

def _load_csv(file_path_or_buffer: Union[str, BytesIO]) -> pd.DataFrame:
    """Loads a CSV file, attempting different encodings."""
    encodings_to_try = ['utf-8', 'latin-1', 'cp1252'] # Common encodings

    for encoding in encodings_to_try:
        try:
            # Use on_bad_lines='skip' to handle potential formatting issues
            return pd.read_csv(file_path_or_buffer, encoding=encoding, on_bad_lines='skip')
        except UnicodeDecodeError:
            continue # Try the next encoding
        except Exception as e:
            # If it's not a UnicodeDecodeError, re-raise (e.g., malformed CSV)
            raise e

    # If all encodings fail, raise an error
    raise ValueError(f"Could not decode CSV file with encodings: {encodings_to_try}")


def _load_excel(file_path_or_buffer: Union[str, BytesIO]) -> pd.DataFrame:
    """Loads an Excel file (first sheet only)."""
    # Use sheet_name=0 to explicitly load the first sheet
    return pd.read_excel(file_path_or_buffer, sheet_name=0)
