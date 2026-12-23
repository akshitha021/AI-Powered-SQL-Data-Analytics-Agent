import pandas as pd
import os


# ============================================================
# 1. LOAD DATASET
# ============================================================

def load_dataset(file_path):

    if file_path.lower().endswith(".csv"):

        return pd.read_csv(file_path)

    elif file_path.lower().endswith(".xlsx"):

        return pd.read_excel(file_path)

    else:

        raise ValueError(
            "Unsupported file format. Use CSV or Excel."
        )


# ============================================================
# 2. DATA QUALITY REPORT
# ============================================================

def get_data_quality_report(file_path):

    df = load_dataset(file_path)

    # Missing values
    missing_values = df.isnull().sum()

    missing_table = pd.DataFrame({
        "Column": df.columns,
        "Missing Values": [
            int(value)
            for value in missing_values
        ]
    })

    missing_table = missing_table[
        missing_table["Missing Values"] > 0
    ]


    # Duplicate rows
    duplicate_count = int(
        df.duplicated().sum()
    )


    return {

        "rows": int(len(df)),

        "columns": int(len(df.columns)),

        "missing_total": int(
            df.isnull().sum().sum()
        ),

        "duplicate_rows": duplicate_count,

        "missing_by_column":
            missing_table.to_dict(
                orient="records"
            ),

        "has_issues":
            (
                df.isnull().sum().sum() > 0
                or
                duplicate_count > 0
            )

    }


# ============================================================
# 3. CLEAN MISSING VALUES
# ============================================================

def clean_missing_values(df):

    df = df.copy()


    for column in df.columns:

        # ----------------------------------------------------
        # Numeric columns
        # ----------------------------------------------------

        if pd.api.types.is_numeric_dtype(
            df[column]
        ):

            if df[column].isnull().any():

                median_value = (
                    df[column].median()
                )

                df[column] = (
                    df[column]
                    .fillna(median_value)
                )


        # ----------------------------------------------------
        # Categorical / text columns
        # ----------------------------------------------------

        else:

            if df[column].isnull().any():

                df[column] = (
                    df[column]
                    .fillna("Unknown")
                )


    return df


# ============================================================
# 4. REMOVE DUPLICATES
# ============================================================

def remove_duplicates(df):

    df = df.copy()

    before = len(df)

    df = df.drop_duplicates()

    after = len(df)

    removed = before - after

    return df, removed


# ============================================================
# 5. CLEAN DATASET
# ============================================================

def clean_dataset(
    file_path,
    output_path=None
):

    df = load_dataset(file_path)


    # Original statistics
    original_rows = len(df)

    original_missing = int(
        df.isnull().sum().sum()
    )

    original_duplicates = int(
        df.duplicated().sum()
    )


    # --------------------------------------------------------
    # Remove duplicates
    # --------------------------------------------------------

    df, duplicates_removed = (
        remove_duplicates(df)
    )


    # --------------------------------------------------------
    # Fill missing values
    # --------------------------------------------------------

    df = clean_missing_values(df)


    # --------------------------------------------------------
    # Save cleaned dataset
    # --------------------------------------------------------

    if output_path is None:

        os.makedirs(
            "cleaned_data",
            exist_ok=True
        )

        file_name = os.path.basename(
            file_path
        )

        output_path = os.path.join(
            "cleaned_data",
            f"cleaned_{file_name}"
        )


    if output_path.lower().endswith(".csv"):

        df.to_csv(
            output_path,
            index=False
        )

    elif output_path.lower().endswith(".xlsx"):

        df.to_excel(
            output_path,
            index=False
        )

    else:

        raise ValueError(
            "Output must be CSV or Excel."
        )


    # --------------------------------------------------------
    # Final statistics
    # --------------------------------------------------------

    final_rows = len(df)

    final_missing = int(
        df.isnull().sum().sum()
    )

    final_duplicates = int(
        df.duplicated().sum()
    )


    return {

        "success": True,

        "original_rows":
            original_rows,

        "cleaned_rows":
            final_rows,

        "original_missing_values":
            original_missing,

        "remaining_missing_values":
            final_missing,

        "original_duplicate_rows":
            original_duplicates,

        "duplicates_removed":
            duplicates_removed,

        "remaining_duplicate_rows":
            final_duplicates,

        "output_file":
            output_path

    }