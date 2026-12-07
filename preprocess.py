import pandas as pd
import os

print("--- Loading E-Commerce Dataset from archive folder ---")

data_folder = 'archive'

# Load products and reviews data
products_df = pd.read_csv(os.path.join(data_folder, 'products.csv'))
reviews_df = pd.read_csv(os.path.join(data_folder, 'reviews.csv'))

# Safely fill missing values ONLY on text/object columns (avoids float64 errors)
for col in products_df.select_dtypes(include=['object']).columns:
    products_df[col] = products_df[col].fillna("")

for col in reviews_df.select_dtypes(include=['object']).columns:
    reviews_df[col] = reviews_df[col].fillna("")

# Print a quick preview to verify data is loaded correctly
print("\n[SUCCESS] Products Loaded. Total Products:", len(products_df))
print(products_df.head(2))

print("\n[SUCCESS] Reviews Loaded. Total Reviews:", len(reviews_df))
print(reviews_df.head(2))