import pandas as pd
import numpy as np
import os


# ============================================================
# 1. SETTINGS
# ============================================================

np.random.seed(42)

ROWS = 500

OUTPUT_FOLDER = "data"

OUTPUT_FILE = os.path.join(
    OUTPUT_FOLDER,
    "dirty_sales.csv"
)


# ============================================================
# 2. CREATE DATASET
# ============================================================

products = [
    "Laptop",
    "Monitor",
    "Keyboard",
    "Mouse",
    "Headphones",
    "Webcam"
]


regions = [
    "North",
    "South",
    "East",
    "West"
]


dates = pd.date_range(
    start="2025-01-01",
    end="2025-12-31"
)


df = pd.DataFrame({

    "Date": np.random.choice(
        dates,
        ROWS
    ),

    "Product": np.random.choice(
        products,
        ROWS
    ),

    "Region": np.random.choice(
        regions,
        ROWS
    ),

    "Quantity": np.random.randint(
        1,
        20,
        ROWS
    ),

    "Price": np.round(
        np.random.uniform(
            500,
            100000,
            ROWS
        ),
        2
    )

})


# ============================================================
# 3. CALCULATE REVENUE
# ============================================================

df["Revenue"] = (
    df["Quantity"]
    *
    df["Price"]
)


# ============================================================
# 4. ADD MISSING VALUES
# ============================================================

# Missing Product
missing_product_rows = np.random.choice(
    df.index,
    8,
    replace=False
)

df.loc[
    missing_product_rows,
    "Product"
] = np.nan


# Missing Region
missing_region_rows = np.random.choice(
    df.index,
    6,
    replace=False
)

df.loc[
    missing_region_rows,
    "Region"
] = np.nan


# Missing Quantity
missing_quantity_rows = np.random.choice(
    df.index,
    5,
    replace=False
)

df.loc[
    missing_quantity_rows,
    "Quantity"
] = np.nan


# Missing Price
missing_price_rows = np.random.choice(
    df.index,
    5,
    replace=False
)

df.loc[
    missing_price_rows,
    "Price"
] = np.nan


# Missing Revenue
missing_revenue_rows = np.random.choice(
    df.index,
    5,
    replace=False
)

df.loc[
    missing_revenue_rows,
    "Revenue"
] = np.nan


# ============================================================
# 5. ADD DUPLICATE ROWS
# ============================================================

# Select 10 existing rows
duplicate_rows = df.sample(
    10,
    random_state=42
)


# Add duplicates
df = pd.concat(
    [
        df,
        duplicate_rows
    ],
    ignore_index=True
)


# ============================================================
# 6. SHUFFLE DATA
# ============================================================

df = df.sample(
    frac=1,
    random_state=42
).reset_index(
    drop=True
)


# ============================================================
# 7. CREATE DATA FOLDER
# ============================================================

os.makedirs(
    OUTPUT_FOLDER,
    exist_ok=True
)


# ============================================================
# 8. SAVE DATASET
# ============================================================

df.to_csv(
    OUTPUT_FILE,
    index=False
)


# ============================================================
# 9. DATA QUALITY SUMMARY
# ============================================================

print()
print("=" * 60)
print("DIRTY DATASET CREATED")
print("=" * 60)

print()

print(
    f"File: {OUTPUT_FILE}"
)

print(
    f"Rows: {len(df)}"
)

print(
    f"Columns: {len(df.columns)}"
)

print(
    f"Missing values: "
    f"{int(df.isnull().sum().sum())}"
)

print(
    f"Duplicate rows: "
    f"{int(df.duplicated().sum())}"
)

print()

print("Missing values by column:")
print(
    df.isnull().sum()
)

print()

print(
    "Duplicate rows:"
)

print(
    df.duplicated().sum()
)

print()

print("=" * 60)
print("DONE")
print("=" * 60)