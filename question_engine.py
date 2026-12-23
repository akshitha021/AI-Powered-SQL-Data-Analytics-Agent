import pandas as pd
import re


# ============================================================
# 1. LOAD DATASET
# ============================================================

def load_data(file_path):

    if file_path.lower().endswith(".csv"):

        return pd.read_csv(file_path)

    elif file_path.lower().endswith(".xlsx"):

        return pd.read_excel(file_path)

    else:

        raise ValueError(
            "Unsupported file format."
        )


# ============================================================
# 2. FORMAT CURRENCY
# ============================================================

def format_currency(value):

    return f"₹{value:,.2f}"


# ============================================================
# 3. NORMALIZE QUESTION
# ============================================================

def normalize_question(question):

    question = question.lower().strip()

    question = re.sub(
        r"\s+",
        " ",
        question
    )

    return question


# ============================================================
# 4. LOCAL QUESTION ENGINE
# ============================================================

def answer_question(
    question,
    file_path
):

    df = load_data(
        file_path
    )

    q = normalize_question(
        question
    )


    # ========================================================
    # DATASET SIZE
    # ========================================================

    if (
        "how many rows" in q
        or
        "number of rows" in q
        or
        "row count" in q
        or
        "how many records" in q
    ):

        return {

            "handled": True,

            "answer":
                f"The dataset contains "
                f"**{len(df):,} rows**."

        }


    # ========================================================
    # COLUMN COUNT
    # ========================================================

    if (
        "how many columns" in q
        or
        "number of columns" in q
        or
        "column count" in q
    ):

        return {

            "handled": True,

            "answer":
                f"The dataset contains "
                f"**{len(df.columns):,} columns**."

        }


    # ========================================================
    # TOTAL REVENUE
    # ========================================================

    if (
        "total revenue" in q
        or
        "revenue total" in q
        or
        "sum of revenue" in q
    ):

        if "Revenue" not in df.columns:

            return {

                "handled": True,

                "answer":
                    "The dataset does not contain "
                    "a `Revenue` column."

            }


        total_revenue = (
            df["Revenue"].sum()
        )


        return {

            "handled": True,

            "answer":
                f"The total revenue is "
                f"**{format_currency(total_revenue)}**."

        }


    # ========================================================
    # AVERAGE REVENUE
    # ========================================================

    if (
        "average revenue" in q
        or
        "avg revenue" in q
        or
        "average transaction" in q
        or
        "average transaction revenue" in q
    ):

        if "Revenue" not in df.columns:

            return {

                "handled": True,

                "answer":
                    "The dataset does not contain "
                    "a `Revenue` column."

            }


        average_revenue = (
            df["Revenue"].mean()
        )


        return {

            "handled": True,

            "answer":
                f"The average transaction revenue is "
                f"**{format_currency(average_revenue)}**."

        }


    # ========================================================
    # TOTAL QUANTITY
    # ========================================================

    if (
        "total quantity" in q
        or
        "total units" in q
        or
        "sum of quantity" in q
        or
        "how many units" in q
    ):

        if "Quantity" not in df.columns:

            return {

                "handled": True,

                "answer":
                    "The dataset does not contain "
                    "a `Quantity` column."

            }


        total_quantity = (
            df["Quantity"].sum()
        )


        return {

            "handled": True,

            "answer":
                f"The total quantity sold is "
                f"**{total_quantity:,.0f} units**."

        }


    # ========================================================
    # MISSING VALUES
    # ========================================================

    if (
        "missing values" in q
        or
        "missing data" in q
        or
        "null values" in q
        or
        "nulls" in q
        or
        "empty values" in q
    ):

        total_missing = int(
            df.isnull().sum().sum()
        )


        if total_missing == 0:

            return {

                "handled": True,

                "answer":
                    "There are **no missing values** "
                    "in the dataset."

            }


        missing = (
            df.isnull()
            .sum()
            .sort_values(
                ascending=False
            )
        )


        missing = missing[
            missing > 0
        ]


        lines = []


        for column, count in missing.items():

            lines.append(
                f"- **{column}:** {count:,}"
            )


        answer = (

            f"The dataset contains "
            f"**{total_missing:,} missing values**.\n\n"

            + "\n".join(lines)

        )


        return {

            "handled": True,

            "answer": answer

        }


    # ========================================================
    # DUPLICATE VALUES
    # ========================================================

    if (
        "duplicate" in q
        or
        "duplicates" in q
    ):

        duplicate_count = int(
            df.duplicated().sum()
        )


        if duplicate_count == 0:

            return {

                "handled": True,

                "answer":
                    "There are **no duplicate rows** "
                    "in the dataset."

            }


        return {

            "handled": True,

            "answer":
                f"The dataset contains "
                f"**{duplicate_count:,} duplicate rows**."

        }


    # ========================================================
    # UNIQUE PRODUCTS
    # ========================================================

    if (
        "products" in q
        and
        (
            "how many" in q
            or
            "list" in q
            or
            "what are" in q
        )
    ):

        if "Product" not in df.columns:

            return {

                "handled": True,

                "answer":
                    "The dataset does not contain "
                    "a `Product` column."

            }


        products = (
            df["Product"]
            .dropna()
            .unique()
            .tolist()
        )


        product_text = ", ".join(
            str(product)
            for product in products
        )


        return {

            "handled": True,

            "answer":
                f"There are **{len(products)} products**:\n\n"
                f"{product_text}"

        }


    # ========================================================
    # REVENUE BY PRODUCT
    # ========================================================

    if (
        "revenue by product" in q
        or
        "compare revenue across all products" in q
        or
        "compare revenue by product" in q
        or
        "product revenue" in q
        or
        "revenue across products" in q
    ):

        if (
            "Product" not in df.columns
            or
            "Revenue" not in df.columns
        ):

            return {

                "handled": True,

                "answer":
                    "The dataset needs both "
                    "`Product` and `Revenue` columns."

            }


        product_revenue = (

            df.groupby(
                "Product"
            )["Revenue"]

            .sum()

            .sort_values(
                ascending=False
            )

        )


        lines = []


        for product, revenue in (
            product_revenue.items()
        ):

            lines.append(

                f"- **{product}:** "
                f"{format_currency(revenue)}"

            )


        top_product = (
            product_revenue.index[0]
        )


        lowest_product = (
            product_revenue.index[-1]
        )


        answer = (

            "### Revenue by Product\n\n"

            + "\n".join(lines)

            + "\n\n"

            f"**Highest:** {top_product}\n\n"

            f"**Lowest:** {lowest_product}"

        )


        return {

            "handled": True,

            "answer": answer

        }


    # ========================================================
    # TOP PRODUCT
    # ========================================================

    if (
        (
            "highest revenue product" in q
            or
            "top product" in q
            or
            "best product" in q
            or
            "product generates the most revenue" in q
            or
            "product has the highest revenue" in q
        )
        and
        "Product" in df.columns
        and
        "Revenue" in df.columns
    ):

        product_revenue = (

            df.groupby(
                "Product"
            )["Revenue"]

            .sum()

            .sort_values(
                ascending=False
            )

        )


        product = (
            product_revenue.index[0]
        )


        revenue = (
            product_revenue.iloc[0]
        )


        return {

            "handled": True,

            "answer":
                f"**{product}** has the highest "
                f"revenue at "
                f"**{format_currency(revenue)}**."

        }


    # ========================================================
    # LOWEST PRODUCT
    # ========================================================

    if (
        (
            "lowest revenue product" in q
            or
            "worst product" in q
            or
            "lowest product" in q
            or
            "product has the lowest revenue" in q
        )
        and
        "Product" in df.columns
        and
        "Revenue" in df.columns
    ):

        product_revenue = (

            df.groupby(
                "Product"
            )["Revenue"]

            .sum()

            .sort_values(
                ascending=True
            )

        )


        product = (
            product_revenue.index[0]
        )


        revenue = (
            product_revenue.iloc[0]
        )


        return {

            "handled": True,

            "answer":
                f"**{product}** has the lowest "
                f"revenue at "
                f"**{format_currency(revenue)}**."

        }


    # ========================================================
    # REVENUE BY REGION
    # ========================================================

    if (
        "revenue by region" in q
        or
        "compare revenue across regions" in q
        or
        "compare revenue by region" in q
        or
        "region revenue" in q
        or
        "revenue across regions" in q
    ):

        if (
            "Region" not in df.columns
            or
            "Revenue" not in df.columns
        ):

            return {

                "handled": True,

                "answer":
                    "The dataset needs both "
                    "`Region` and `Revenue` columns."

            }


        region_revenue = (

            df.groupby(
                "Region"
            )["Revenue"]

            .sum()

            .sort_values(
                ascending=False
            )

        )


        lines = []


        for region, revenue in (
            region_revenue.items()
        ):

            lines.append(

                f"- **{region}:** "
                f"{format_currency(revenue)}"

            )


        top_region = (
            region_revenue.index[0]
        )


        answer = (

            "### Revenue by Region\n\n"

            + "\n".join(lines)

            + "\n\n"

            f"**Highest:** {top_region}"

        )


        return {

            "handled": True,

            "answer": answer

        }


    # ========================================================
    # TOP REGION
    # ========================================================

    if (
        (
            "top region" in q
            or
            "best region" in q
            or
            "region has the highest revenue" in q
            or
            "highest revenue region" in q
        )
        and
        "Region" in df.columns
        and
        "Revenue" in df.columns
    ):

        region_revenue = (

            df.groupby(
                "Region"
            )["Revenue"]

            .sum()

            .sort_values(
                ascending=False
            )

        )


        region = (
            region_revenue.index[0]
        )


        revenue = (
            region_revenue.iloc[0]
        )


        return {

            "handled": True,

            "answer":
                f"**{region}** has the highest "
                f"regional revenue at "
                f"**{format_currency(revenue)}**."

        }


    # ========================================================
    # UNIQUE VALUES FOR REGION
    # ========================================================

    if (
        (
            "how many regions" in q
            or
            "list regions" in q
            or
            "what are the regions" in q
        )
        and
        "Region" in df.columns
    ):

        regions = (
            df["Region"]
            .dropna()
            .unique()
            .tolist()
        )


        region_text = ", ".join(
            str(region)
            for region in regions
        )


        return {

            "handled": True,

            "answer":
                f"There are **{len(regions)} regions**:\n\n"
                f"{region_text}"

        }


    # ========================================================
    # DATA TYPES
    # ========================================================

    if (
        "data types" in q
        or
        "column types" in q
        or
        "what type of data" in q
    ):

        lines = []


        for column, dtype in df.dtypes.items():

            lines.append(
                f"- **{column}:** {dtype}"
            )


        return {

            "handled": True,

            "answer":
                "### Column Data Types\n\n"
                + "\n".join(lines)

        }


    # ========================================================
    # UNIQUE VALUES
    # ========================================================

    if (
        "unique values" in q
        and
        "Product" in df.columns
    ):

        products = (
            df["Product"]
            .dropna()
            .unique()
            .tolist()
        )


        return {

            "handled": True,

            "answer":
                "### Unique Product Values\n\n"
                + "\n".join(
                    f"- {product}"
                    for product in products
                )

        }


    # ========================================================
    # NO LOCAL MATCH
    # ========================================================

    return {

        "handled": False,

        "answer": None

    }