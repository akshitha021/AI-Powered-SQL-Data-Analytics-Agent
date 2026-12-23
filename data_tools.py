import pandas as pd
import os
import matplotlib.pyplot as plt


# ============================================================
# 1. LOAD DATASET
# ============================================================

def load_dataset(file_path):
    """
    Load CSV or Excel dataset.
    """

    if file_path.lower().endswith(".csv"):

        return pd.read_csv(file_path)

    elif file_path.lower().endswith(".xlsx"):

        return pd.read_excel(file_path)

    else:

        raise ValueError(
            "Unsupported file format. "
            "Please use CSV or Excel."
        )


# ============================================================
# 2. DATASET INFORMATION
# ============================================================

def get_dataset_info(
    file_path="data/sales.csv"
):

    df = load_dataset(file_path)

    return {

        "file": file_path,

        "rows": int(df.shape[0]),

        "columns": int(df.shape[1]),

        "column_names":
            df.columns.tolist(),

        "data_types": {

            column: str(dtype)

            for column, dtype
            in df.dtypes.items()

        },

        "missing_values": {

            column: int(value)

            for column, value
            in df.isnull().sum().items()

        },

        "sample_rows":
            df.head(5).to_dict(
                orient="records"
            )

    }


# ============================================================
# 3. ANALYZE DATA
# ============================================================

def analyze_data(
    question,
    file_path="data/sales.csv"
):

    df = load_dataset(file_path)

    result = {

        "question": question,

        "rows": int(df.shape[0]),

        "columns": int(df.shape[1])

    }


    # ------------------------------------------
    # Revenue
    # ------------------------------------------

    if "Revenue" in df.columns:

        result["total_revenue"] = float(
            df["Revenue"].sum()
        )

        result["average_transaction_revenue"] = float(
            df["Revenue"].mean()
        )


    # ------------------------------------------
    # Quantity
    # ------------------------------------------

    if "Quantity" in df.columns:

        result["total_quantity"] = int(
            df["Quantity"].sum()
        )


    # ------------------------------------------
    # Product analysis
    # ------------------------------------------

    if (
        "Product" in df.columns
        and
        "Revenue" in df.columns
    ):

        product_revenue = (
            df.groupby("Product")["Revenue"]
            .sum()
            .sort_values(
                ascending=False
            )
        )

        result["revenue_by_product"] = {

            str(k): float(v)

            for k, v
            in product_revenue.items()

        }


    if (
        "Product" in df.columns
        and
        "Quantity" in df.columns
    ):

        product_quantity = (
            df.groupby("Product")["Quantity"]
            .sum()
            .sort_values(
                ascending=False
            )
        )

        result["quantity_by_product"] = {

            str(k): int(v)

            for k, v
            in product_quantity.items()

        }


    # ------------------------------------------
    # Region analysis
    # ------------------------------------------

    if (
        "Region" in df.columns
        and
        "Revenue" in df.columns
    ):

        region_revenue = (
            df.groupby("Region")["Revenue"]
            .sum()
            .sort_values(
                ascending=False
            )
        )

        result["revenue_by_region"] = {

            str(k): float(v)

            for k, v
            in region_revenue.items()

        }


    if (
        "Region" in df.columns
        and
        "Quantity" in df.columns
    ):

        region_quantity = (
            df.groupby("Region")["Quantity"]
            .sum()
            .sort_values(
                ascending=False
            )
        )

        result["quantity_by_region"] = {

            str(k): int(v)

            for k, v
            in region_quantity.items()

        }


    return result


# ============================================================
# 4. QUERY DATA
# ============================================================

def query_data(
    operation,
    column=None,
    group_by=None,
    file_path="data/sales.csv"
):

    df = load_dataset(file_path)


    # ------------------------------------------
    # Validate column
    # ------------------------------------------

    if column is not None:

        if column not in df.columns:

            return {

                "success": False,

                "message":
                    f"Column '{column}' "
                    f"does not exist."

            }


    # ------------------------------------------
    # Basic operations
    # ------------------------------------------

    if operation == "sum":

        result = df[column].sum()


    elif operation == "average":

        result = df[column].mean()


    elif operation == "minimum":

        result = df[column].min()


    elif operation == "maximum":

        result = df[column].max()


    elif operation == "count":

        result = df[column].count()


    elif operation == "unique":

        result = df[column].unique().tolist()


    # ------------------------------------------
    # Group operations
    # ------------------------------------------

    elif operation == "group_sum":

        if group_by not in df.columns:

            return {

                "success": False,

                "message":
                    f"Group column "
                    f"'{group_by}' does not exist."

            }

        result = (
            df.groupby(group_by)[column]
            .sum()
            .sort_values(
                ascending=False
            )
            .to_dict()
        )


    elif operation == "group_average":

        if group_by not in df.columns:

            return {

                "success": False,

                "message":
                    f"Group column "
                    f"'{group_by}' does not exist."

            }

        result = (
            df.groupby(group_by)[column]
            .mean()
            .sort_values(
                ascending=False
            )
            .to_dict()
        )


    else:

        return {

            "success": False,

            "message":
                f"Unknown operation: {operation}"

        }


    # ------------------------------------------
    # Convert Pandas / NumPy values
    # ------------------------------------------

    if hasattr(result, "item"):

        try:

            result = result.item()

        except Exception:

            pass


    if isinstance(result, dict):

        result = {

            str(k):
            float(v)
            if isinstance(
                v,
                (int, float)
            )
            else v

            for k, v in result.items()

        }


    return {

        "success": True,

        "operation": operation,

        "result": result

    }


# ============================================================
# 5. CREATE CHART
# ============================================================

def create_chart(
    chart_type,
    category,
    value,
    file_path="data/sales.csv"
):

    df = load_dataset(file_path)


    # ------------------------------------------
    # Select data
    # ------------------------------------------

    if (
        category == "Product"
        and
        value == "Revenue"
    ):

        data = (
            df.groupby("Product")["Revenue"]
            .sum()
        )


    elif (
        category == "Region"
        and
        value == "Revenue"
    ):

        data = (
            df.groupby("Region")["Revenue"]
            .sum()
        )


    elif (
        category == "Product"
        and
        value == "Quantity"
    ):

        data = (
            df.groupby("Product")["Quantity"]
            .sum()
        )


    elif (
        category == "Region"
        and
        value == "Quantity"
    ):

        data = (
            df.groupby("Region")["Quantity"]
            .sum()
        )


    else:

        return {

            "success": False,

            "message":
                "Unsupported category/value combination."

        }


    # ------------------------------------------
    # Create folder
    # ------------------------------------------

    os.makedirs(
        "charts",
        exist_ok=True
    )


    # ------------------------------------------
    # File name
    # ------------------------------------------

    file_name = (

        f"{category.lower()}_"

        f"{value.lower()}_"

        f"{chart_type}.png"

    )


    output_path = os.path.join(
        "charts",
        file_name
    )


    # ------------------------------------------
    # Create chart
    # ------------------------------------------

    plt.figure(
        figsize=(10, 6)
    )


    if chart_type == "bar":

        data.sort_values(
            ascending=False
        ).plot(
            kind="bar"
        )

        plt.xlabel(
            category
        )

        plt.ylabel(
            value
        )

        plt.title(
            f"{value} by {category}"
        )


    elif chart_type == "pie":

        data.plot(
            kind="pie",
            autopct="%1.1f%%"
        )

        plt.ylabel("")

        plt.title(
            f"{value} by {category}"
        )


    else:

        plt.close()

        return {

            "success": False,

            "message":
                "Supported chart types: "
                "bar, pie."

        }


    plt.tight_layout()

    plt.savefig(
        output_path,
        dpi=150
    )

    plt.close()


    return {

        "success": True,

        "chart_file":
            output_path,

        "message":
            f"Chart created successfully "
            f"at {output_path}"

    }


# ============================================================
# 6. BUSINESS SUMMARY
# ============================================================

def generate_business_summary(
    file_path="data/sales.csv"
):

    df = load_dataset(file_path)

    summary = {}


    # ------------------------------------------
    # Basic metrics
    # ------------------------------------------

    summary["rows"] = int(
        len(df)
    )

    summary["columns"] = int(
        len(df.columns)
    )


    # ------------------------------------------
    # Revenue
    # ------------------------------------------

    if "Revenue" in df.columns:

        summary["total_revenue"] = float(
            df["Revenue"].sum()
        )

        summary["average_revenue"] = float(
            df["Revenue"].mean()
        )


    # ------------------------------------------
    # Quantity
    # ------------------------------------------

    if "Quantity" in df.columns:

        summary["total_quantity"] = int(
            df["Quantity"].sum()
        )


    # ------------------------------------------
    # Product analysis
    # ------------------------------------------

    if (
        "Product" in df.columns
        and
        "Revenue" in df.columns
    ):

        product_revenue = (
            df.groupby("Product")["Revenue"]
            .sum()
            .sort_values(
                ascending=False
            )
        )

        summary["revenue_by_product"] = {

            str(k): float(v)

            for k, v
            in product_revenue.items()

        }


        if len(product_revenue) > 0:

            summary["top_product"] = str(
                product_revenue.index[0]
            )

            summary["top_product_revenue"] = float(
                product_revenue.iloc[0]
            )

            summary["lowest_product"] = str(
                product_revenue.index[-1]
            )

            summary["lowest_product_revenue"] = float(
                product_revenue.iloc[-1]
            )


            total_revenue = (
                product_revenue.sum()
            )

            if total_revenue != 0:

                summary[
                    "top_product_revenue_percentage"
                ] = float(

                    (
                        product_revenue.iloc[0]
                        / total_revenue
                    ) * 100

                )


    # ------------------------------------------
    # Region analysis
    # ------------------------------------------

    if (
        "Region" in df.columns
        and
        "Revenue" in df.columns
    ):

        region_revenue = (
            df.groupby("Region")["Revenue"]
            .sum()
            .sort_values(
                ascending=False
            )
        )

        summary["revenue_by_region"] = {

            str(k): float(v)

            for k, v
            in region_revenue.items()

        }


        if len(region_revenue) > 0:

            summary["top_region"] = str(
                region_revenue.index[0]
            )

            summary["top_region_revenue"] = float(
                region_revenue.iloc[0]
            )

            summary["lowest_region"] = str(
                region_revenue.index[-1]
            )

            summary["lowest_region_revenue"] = float(
                region_revenue.iloc[-1]
            )


    # ------------------------------------------
    # Missing values
    # ------------------------------------------

    summary["missing_values"] = int(
        df.isnull().sum().sum()
    )


    return summary