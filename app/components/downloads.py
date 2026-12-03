"""Working CSV, Markdown, and Excel Report Download Helpers for FinSight."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.components.data_loader import get_excel_bytes


def render_csv_download(
    df: pd.DataFrame,
    label: str,
    file_name: str,
    *,
    key: str,
    width: str = "content",
) -> None:
    """Render a working CSV download button for any filtered analytical dataframe."""
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label=label,
        data=csv_bytes,
        file_name=file_name,
        mime="text/csv",
        icon=":material/download:",
        key=key,
        width=width,
    )


def render_excel_workbook_download(*, key: str, width: str = "stretch") -> None:
    """Render a working download button for the verified FinSight Excel workbook."""
    st.download_button(
        label="Download Excel workbook (.xlsx)",
        data=get_excel_bytes(),
        file_name="FinSight_Financial_Intelligence_Workbook.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        icon=":material/table_view:",
        key=key,
        width=width,
    )
