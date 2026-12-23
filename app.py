import streamlit as st
import pandas as pd
import os

from dotenv import load_dotenv

from data_tools import (
    generate_business_summary
)

from data_cleaner import (
    get_data_quality_report,
    clean_dataset
)

from report_generator import (
    create_pdf_report
)

from question_engine import (
    answer_question
)

from ai_analyst import (
    generate_ai_analysis
)

# --- SQL layer ---
import uuid
from sql_layer import agent as sql_agent
from sql_layer import ops as sql_ops
from sql_layer.db import warehouse_ready
from sql_layer.panel import render_sql_panel


# ============================================================
# 1. PAGE CONFIG
# ============================================================

st.set_page_config(
    page_title="Data Analyst AI Agent",
    page_icon="📊",
    layout="wide"
)


# ============================================================
# 2. LOAD ENVIRONMENT
# ============================================================

load_dotenv()


# ============================================================
# 3. HELPER FUNCTIONS
# ============================================================

def is_money_column(column_name):
    """
    Detect columns that contain money/revenue values.
    """

    money_keywords = [
        "revenue",
        "price",
        "amount",
        "sales",
        "cost",
        "profit",
        "income",
        "expense",
        "salary",
        "value"
    ]

    column_lower = str(
        column_name
    ).lower()

    return any(
        keyword in column_lower
        for keyword in money_keywords
    )


def format_money(value):
    """
    Format a number as Indian currency.
    """

    if pd.isna(value):

        return ""

    try:

        return f"₹{float(value):,.2f}"

    except (
        ValueError,
        TypeError
    ):

        return str(value)


def format_dataframe_for_display(dataframe):
    """
    Create a display copy of a dataframe
    with money columns formatted.
    """

    display_df = dataframe.copy()

    for column in display_df.columns:

        if is_money_column(column):

            display_df[column] = (
                display_df[column]
                .apply(format_money)
            )

    return display_df


# ============================================================
# 4. TITLE
# ============================================================

st.title(
    "📊 Data Analyst AI Agent"
)

st.caption(
    "Upload, clean, analyze, visualize and understand "
    "your data using Pandas and Gemini AI."
)


# ============================================================
# 5. FILE UPLOAD
# ============================================================

uploaded_file = st.file_uploader(
    "Upload CSV or Excel file",
    type=[
        "csv",
        "xlsx"
    ]
)


if uploaded_file is None:

    st.info(
        "Upload a CSV or Excel file to get started."
    )

    st.stop()


# ============================================================
# 6. SAVE ORIGINAL DATASET
# ============================================================

os.makedirs(
    "data",
    exist_ok=True
)

original_file_path = os.path.join(
    "data",
    uploaded_file.name
)


with open(
    original_file_path,
    "wb"
) as f:

    f.write(
        uploaded_file.getbuffer()
    )


# ============================================================
# 7. CLEANED DATASET PATH
# ============================================================

os.makedirs(
    "cleaned_data",
    exist_ok=True
)

cleaned_file_path = os.path.join(
    "cleaned_data",
    f"cleaned_{uploaded_file.name}"
)


# ============================================================
# 8. DATASET SELECTION
# ============================================================

st.subheader(
    "📂 Dataset Selection"
)


if os.path.exists(
    cleaned_file_path
):

    dataset_choice = st.radio(

        "Choose dataset for analysis:",

        [
            "Original Dataset",
            "Cleaned Dataset"
        ],

        index=1

    )

else:

    dataset_choice = "Original Dataset"

    st.info(
        "No cleaned dataset exists yet."
    )


# ============================================================
# 9. ACTIVE DATASET
# ============================================================

if dataset_choice == "Cleaned Dataset":

    active_file_path = (
        cleaned_file_path
    )

else:

    active_file_path = (
        original_file_path
    )


# ============================================================
# 10. LOAD DATASET
# ============================================================

try:

    if active_file_path.lower().endswith(
        ".csv"
    ):

        df = pd.read_csv(
            active_file_path
        )

    else:

        df = pd.read_excel(
            active_file_path
        )

except Exception as e:

    st.error(
        f"Could not read dataset: {e}"
    )

    st.stop()


# ============================================================
# 11. DATASET STATUS
# ============================================================

if dataset_choice == "Cleaned Dataset":

    st.success(
        "Currently analyzing the cleaned dataset."
    )

else:

    st.warning(
        "Currently analyzing the original dataset."
    )


# ============================================================
# 12. SIDEBAR
# ============================================================

with st.sidebar:

    st.header(
        "📁 Dataset"
    )

    st.write(
        f"**File:** "
        f"{os.path.basename(active_file_path)}"
    )

    st.write(
        f"**Rows:** {len(df):,}"
    )

    st.write(
        f"**Columns:** {len(df.columns):,}"
    )

    st.write(
        f"**Missing values:** "
        f"{int(df.isnull().sum().sum()):,}"
    )

    st.write(
        f"**Duplicate rows:** "
        f"{int(df.duplicated().sum()):,}"
    )

    st.divider()

    st.subheader(
        "Columns"
    )

    for column in df.columns:

        st.write(
            f"• {column}"
        )


# ============================================================
# 13. DATA QUALITY
# ============================================================

st.subheader(
    "🔍 Data Quality"
)


quality_report = get_data_quality_report(
    active_file_path
)


quality_col1, quality_col2, quality_col3 = (
    st.columns(3)
)


with quality_col1:

    st.metric(
        "Missing Values",
        f"{quality_report['missing_total']:,}"
    )


with quality_col2:

    st.metric(
        "Duplicate Rows",
        f"{quality_report['duplicate_rows']:,}"
    )


with quality_col3:

    if quality_report["has_issues"]:

        st.metric(
            "Data Quality",
            "⚠️ Issues Found"
        )

    else:

        st.metric(
            "Data Quality",
            "Good"
        )


# ============================================================
# 14. MISSING VALUE DETAILS
# ============================================================

if quality_report[
    "missing_by_column"
]:

    st.write(
        "### Missing Values by Column"
    )

    missing_df = pd.DataFrame(
        quality_report[
            "missing_by_column"
        ]
    )

    st.dataframe(
        missing_df,
        use_container_width=True,
        hide_index=True
    )


# ============================================================
# 15. CLEAN DATASET
# ============================================================

if dataset_choice == "Original Dataset":

    if quality_report[
        "has_issues"
    ]:

        st.write(
            "### 🧹 Clean Dataset"
        )

        st.write(
            "The cleaning process will:"
        )

        st.write(
            "• Fill missing numeric values with the median."
        )

        st.write(
            "• Fill missing text values with 'Unknown'."
        )

        st.write(
            "• Remove completely duplicate rows."
        )


        if st.button(
            "🧹 Clean Dataset"
        ):

            with st.spinner(
                "Cleaning dataset..."
            ):

                try:

                    cleaning_result = (
                        clean_dataset(

                            original_file_path,

                            cleaned_file_path

                        )
                    )


                    st.success(
                        "Dataset cleaned successfully."
                    )


                    result_col1, result_col2, result_col3, result_col4 = (
                        st.columns(4)
                    )


                    with result_col1:

                        st.metric(
                            "Original Rows",
                            f"{cleaning_result['original_rows']:,}"
                        )


                    with result_col2:

                        st.metric(
                            "Cleaned Rows",
                            f"{cleaning_result['cleaned_rows']:,}"
                        )


                    with result_col3:

                        st.metric(
                            "Duplicates Removed",
                            f"{cleaning_result['duplicates_removed']:,}"
                        )


                    with result_col4:

                        st.metric(
                            "Remaining Missing",
                            f"{cleaning_result['remaining_missing_values']:,}"
                        )


                    with open(
                        cleaned_file_path,
                        "rb"
                    ) as cleaned_file:

                        if cleaned_file_path.lower().endswith(
                            ".csv"
                        ):

                            mime_type = "text/csv"

                        else:

                            mime_type = (
                                "application/vnd.openxmlformats-officedocument."
                                "spreadsheetml.sheet"
                            )


                        st.download_button(

                            label=
                            "⬇️ Download Cleaned Dataset",

                            data=cleaned_file,

                            file_name=
                            os.path.basename(
                                cleaned_file_path
                            ),

                            mime=mime_type

                        )


                    st.info(
                        "The cleaned dataset is now available "
                        "in Dataset Selection."
                    )


                except Exception as e:

                    st.error(
                        f"Data cleaning failed: {e}"
                    )

    else:

        st.success(
            "Original dataset is already clean."
        )


# ============================================================
# 16. BUSINESS OVERVIEW
# ============================================================

st.subheader(
    "📈 Business Overview"
)


metric_col1, metric_col2, metric_col3, metric_col4 = (
    st.columns(4)
)


with metric_col1:

    if "Revenue" in df.columns:

        st.metric(
            "Total Revenue",
            format_money(
                df["Revenue"].sum()
            )
        )

    else:

        st.metric(
            "Total Revenue",
            "N/A"
        )


with metric_col2:

    if "Quantity" in df.columns:

        st.metric(
            "Total Quantity",
            f"{df['Quantity'].sum():,.0f}"
        )

    else:

        st.metric(
            "Total Quantity",
            "N/A"
        )


with metric_col3:

    if "Revenue" in df.columns:

        st.metric(
            "Avg Transaction",
            format_money(
                df["Revenue"].mean()
            )
        )

    else:

        st.metric(
            "Avg Transaction",
            "N/A"
        )


with metric_col4:

    st.metric(
        "Missing Values",
        f"{int(df.isnull().sum().sum()):,}"
    )


# ============================================================
# 17. DATASET PREVIEW
# ============================================================

st.subheader(
    "📋 Dataset Preview"
)


preview_df = (
    format_dataframe_for_display(
        df.head(10)
    )
)


st.dataframe(
    preview_df,
    use_container_width=True,
    hide_index=True
)


# ============================================================
# 18. COLUMN INFORMATION
# ============================================================

with st.expander(
    "Column Information"
):

    column_info = pd.DataFrame({

        "Column":
            df.columns,

        "Data Type": [
            str(dtype)
            for dtype in df.dtypes
        ],

        "Missing Values": [
            int(value)
            for value in df.isnull().sum()
        ],

        "Unique Values": [
            int(
                df[column].nunique()
            )
            for column in df.columns
        ]

    })


    st.dataframe(
        column_info,
        use_container_width=True,
        hide_index=True
    )


# ============================================================
# 19. PRODUCT REVENUE
# ============================================================

product_revenue = None


if (
    "Product" in df.columns
    and
    "Revenue" in df.columns
):

    st.subheader(
        "💰 Revenue by Product"
    )


    product_revenue = (

        df.groupby(
            "Product"
        )["Revenue"]

        .sum()

        .sort_values(
            ascending=False
        )

    )


    chart_col, table_col = (
        st.columns(2)
    )


    with chart_col:

        st.bar_chart(
            product_revenue
        )


    with table_col:

        product_table = (
            product_revenue
            .reset_index()
        )


        product_table.columns = [
            "Product",
            "Revenue"
        ]


        product_table["Revenue"] = (
            product_table["Revenue"]
            .apply(
                format_money
            )
        )


        st.dataframe(
            product_table,
            use_container_width=True,
            hide_index=True
        )


# ============================================================
# 20. REGION REVENUE
# ============================================================

region_revenue = None


if (
    "Region" in df.columns
    and
    "Revenue" in df.columns
):

    st.subheader(
        "🌎 Revenue by Region"
    )


    region_revenue = (

        df.groupby(
            "Region"
        )["Revenue"]

        .sum()

        .sort_values(
            ascending=False
        )

    )


    chart_col, table_col = (
        st.columns(2)
    )


    with chart_col:

        st.bar_chart(
            region_revenue
        )


    with table_col:

        region_table = (
            region_revenue
            .reset_index()
        )


        region_table.columns = [
            "Region",
            "Revenue"
        ]


        region_table["Revenue"] = (
            region_table["Revenue"]
            .apply(
                format_money
            )
        )


        st.dataframe(
            region_table,
            use_container_width=True,
            hide_index=True
        )


# ============================================================
# 21. BUSINESS INSIGHTS
# ============================================================

st.subheader(
    "💡 Business Insights"
)


if product_revenue is not None:

    top_product = (
        product_revenue.index[0]
    )

    top_product_revenue = (
        product_revenue.iloc[0]
    )

    total_product_revenue = (
        product_revenue.sum()
    )

    top_product_percentage = (

        top_product_revenue
        /
        total_product_revenue

    ) * 100


    insight_col1, insight_col2 = (
        st.columns(2)
    )


    with insight_col1:

        st.info(
            f"""
            **Top Product**

            {top_product}

            Revenue:

            {format_money(top_product_revenue)}
            """
        )


    with insight_col2:

        st.info(
            f"""
            **Revenue Concentration**

            {top_product} contributes

            **{top_product_percentage:.1f}%**

            of total revenue.
            """
        )


if region_revenue is not None:

    top_region = (
        region_revenue.index[0]
    )

    top_region_revenue = (
        region_revenue.iloc[0]
    )


    st.success(
        f"""
        **Top Region:** {top_region}

        Revenue:

        {format_money(top_region_revenue)}
        """
    )


if product_revenue is not None:

    lowest_product = (
        product_revenue.index[-1]
    )

    lowest_product_revenue = (
        product_revenue.iloc[-1]
    )


    st.warning(
        f"""
        **Lowest Revenue Product:** {lowest_product}

        Revenue:

        {format_money(lowest_product_revenue)}
        """
    )


# ============================================================
# 22. PDF REPORT
# ============================================================

st.subheader(
    "📄 Generate Report"
)


if st.button(
    "Generate PDF Report"
):

    with st.spinner(
        "Generating PDF report..."
    ):

        try:

            report_path = (
                create_pdf_report(
                    active_file_path
                )
            )


            st.success(
                "PDF report generated successfully."
            )


            with open(
                report_path,
                "rb"
            ) as pdf_file:

                st.download_button(

                    label=
                    "⬇️ Download PDF Report",

                    data=pdf_file,

                    file_name=
                    "data_analysis_report.pdf",

                    mime=
                    "application/pdf"

                )


        except Exception as e:

            st.error(
                f"Report generation failed: {e}"
            )


# ============================================================
# 23. AI CHAT
# ============================================================

st.subheader(
    "🤖 Ask Your AI Data Analyst"
)


st.caption(
    "Simple questions are answered locally with Pandas. "
    "Business and reasoning questions use Gemini."
)


# ============================================================
# 24. CHAT HISTORY
# ============================================================

if "messages" not in st.session_state:

    st.session_state.messages = []

if "sql_chat_session" not in st.session_state:

    st.session_state.sql_chat_session = uuid.uuid4().hex[:8]


# ============================================================
# 25. DISPLAY CHAT HISTORY
# ============================================================

for message in st.session_state.messages:

    with st.chat_message(
        message["role"]
    ):

        st.markdown(
            message["content"]
        )


# ============================================================
# 26. CHAT INPUT
# ============================================================

user_question = st.chat_input(
    "Ask something about your data..."
)


if user_question:

    # --------------------------------------------------------
    # USER MESSAGE
    # --------------------------------------------------------

    with st.chat_message(
        "user"
    ):

        st.markdown(
            user_question
        )


    st.session_state.messages.append({

        "role":
        "user",

        "content":
        user_question

    })


    # --------------------------------------------------------
    # ASSISTANT
    # --------------------------------------------------------

    with st.chat_message(
        "assistant"
    ):

        try:

            # ==================================================
            # FIRST: LOCAL PANDAS ENGINE
            # ==================================================

            local_result = answer_question(

                user_question,

                active_file_path

            )


            if local_result["handled"]:

                final_response = (
                    local_result["answer"]
                )

                sql_ops.log_chat(
                    user_question,
                    "local_pandas",
                    final_response,
                    "resolved",
                    session_id=st.session_state.sql_chat_session
                )


                st.markdown(
                    final_response
                )


                st.caption(
                    "Analysis performed locally with Pandas."
                )


            # ==================================================
            # SECOND: GEMINI
            # ==================================================

            else:

                with st.spinner(
                    "AI is analyzing your data..."
                ):

                    generated_sql = None

                    if warehouse_ready():

                        sql_result = sql_agent.ask(
                            user_question,
                            session_id=st.session_state.sql_chat_session
                        )

                        generated_sql = sql_result["sql"]

                        ai_result = {
                            "success":
                                sql_result["status"] == "resolved",
                            "answer":
                                sql_result["answer"],
                            "quota_exceeded":
                                "quota" in sql_result["answer"].lower()
                        }

                    else:

                        ai_result = (
                            generate_ai_analysis(

                                user_question,

                                active_file_path

                            )
                        )


                if ai_result.get(
                    "quota_exceeded",
                    False
                ):

                    final_response = (
                        "Gemini API quota exceeded.\n\n"
                        "Your local Pandas analysis is still "
                        "available for supported questions."
                    )

                    st.error(
                        final_response
                    )


                elif not ai_result.get(
                    "success",
                    False
                ):

                    final_response = (
                        ai_result.get(
                            "answer",
                            "AI analysis failed."
                        )
                    )

                    st.error(
                        final_response
                    )


                else:

                    final_response = (
                        ai_result["answer"]
                    )

                    st.markdown(
                        final_response
                    )

                    if generated_sql:

                        with st.expander("Generated SQL"):

                            st.code(
                                generated_sql,
                                language="sql"
                            )

                    st.caption(
                        "Answer produced with SQL on the data warehouse."
                        if generated_sql else
                        "Answer generated by the AI model."
                    )


            # ------------------------------------------------
            # SAVE ASSISTANT MESSAGE
            # ------------------------------------------------

            st.session_state.messages.append({

                "role":
                "assistant",

                "content":
                final_response

            })


        except Exception as e:

            final_response = (
                f"Error: {e}"
            )

            st.error(
                final_response
            )

            st.session_state.messages.append({

                "role":
                "assistant",

                "content":
                final_response

            })


# ============================================================
# 26B. SQL DATA WAREHOUSE PANEL
# ============================================================

render_sql_panel(active_file_path)


# ============================================================
# 27. FOOTER
# ============================================================

st.divider()

st.caption(
    "Data Analyst AI Agent V2 | "
    "Python | Pandas | SQL (SQLite star schema) | Text-to-SQL | Streamlit"
)
