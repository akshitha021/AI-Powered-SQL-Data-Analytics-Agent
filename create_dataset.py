import pandas as pd
import random
from datetime import datetime, timedelta
import os

# Make results reproducible
random.seed(42)

# Create data folder
os.makedirs("data", exist_ok=True)

# Dataset settings
products = {
    "Laptop": 55000,
    "Monitor": 12000,
    "Keyboard": 1500,
    "Mouse": 800,
    "Headphones": 2500,
    "Webcam": 3500
}

regions = ["North", "South", "East", "West"]

start_date = datetime(2025, 1, 1)

rows = []

# Generate 500 sales transactions
for i in range(500):

    date = start_date + timedelta(days=random.randint(0, 364))

    product = random.choice(list(products.keys()))
    region = random.choice(regions)

    quantity = random.randint(1, 10)

    price = products[product]

    # Add some realistic price variation
    actual_price = round(price * random.uniform(0.9, 1.1), 2)

    revenue = round(quantity * actual_price, 2)

    rows.append({
        "Date": date.strftime("%Y-%m-%d"),
        "Product": product,
        "Region": region,
        "Quantity": quantity,
        "Price": actual_price,
        "Revenue": revenue
    })

# Create DataFrame
df = pd.DataFrame(rows)

# Sort by date
df = df.sort_values("Date")

# Save CSV
file_path = "data/sales.csv"
df.to_csv(file_path, index=False)

print("Dataset created successfully!")
print(f"File: {file_path}")
print(f"Rows: {len(df)}")
print(f"Columns: {len(df.columns)}")

print("\nFirst 5 rows:")
print(df.head())

print("\nColumns:")
print(df.columns.tolist())