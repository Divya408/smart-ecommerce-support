"""
prepare_dataset.py
------------------
Converts the Kaggle "Amazon Sales Dataset" (archive/amazon.csv) into
archive/products.csv, the file the rest of the project reads.

Unlike the old generated catalog, this one has REAL product names, real
photos (img_link), real prices, real discounts and real ratings, so nothing
about the products needs to be made up any more.

Steps:
    1. Download amazon.csv from Kaggle ("Amazon Sales Dataset") into archive/
    2. python prepare_dataset.py
    3. python knowledge_graph.py
    4. python load_users_and_orders.py
    5. python main.py

Your old products.csv and purchases.csv are copied to *_old.csv first.
"""

import os
import re
import sys
import shutil

import numpy as np
import pandas as pd

DATA = "archive"
SRC = os.path.join(DATA, "amazon.csv")
NEEDED = ["product_id", "product_name", "category", "discounted_price",
          "actual_price", "rating", "rating_count", "about_product", "img_link"]


def number(x):
    """'₹1,099' -> 1099.0 and '24,269' -> 24269.0. Bad values become NaN."""
    try:
        return float(re.sub(r"[^\d.]", "", str(x)))
    except ValueError:
        return float("nan")


def pretty(label):
    """'Computers&Accessories' -> 'Computers & Accessories', 'USBCables' -> 'USB Cables'."""
    s = str(label).replace("&", " & ")
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s)
    s = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def subcategory(path):
    """Last two levels, so the name keeps its meaning:
    'Electronics|Headphones,Earbuds&Accessories|Headphones|In-Ear' -> 'Headphones / In-Ear'."""
    levels = [pretty(x) for x in str(path).split("|")]
    leaf = levels[-1]
    return f"{levels[-2]} / {leaf}" if len(levels) > 2 and levels[-2].lower() != leaf.lower() else leaf


def backup(path):
    old = path.replace(".csv", "_old.csv")
    if os.path.exists(path) and not os.path.exists(old):
        shutil.copy(path, old)
        print(f"Backed up {path} -> {old}")


def main():
    if not os.path.exists(SRC):
        sys.exit(f"Can't find {SRC}. Download the Kaggle 'Amazon Sales Dataset' and save it there as amazon.csv.")

    df = pd.read_csv(SRC)
    missing = [c for c in NEEDED if c not in df.columns]
    if missing:
        sys.exit(f"{SRC} is missing the columns {missing}.\nColumns found: {list(df.columns)}")

    # The file can repeat a product (one row per review), so keep one row each.
    df = df.drop_duplicates(subset="product_id").copy()
    df["price"] = df["discounted_price"].map(number)
    df["actual_price"] = df["actual_price"].map(number)
    df["rating"] = pd.to_numeric(df["rating"], errors="coerce")  # one row has a stray "|"
    df["rating_count"] = df["rating_count"].map(number).fillna(0).astype(int)
    df = df[(df["price"] > 0) & (df["actual_price"] >= df["price"]) & df["img_link"].notna()].copy()
    df["discount_pct"] = ((1 - df["price"] / df["actual_price"]) * 100).round().astype(int)

    # "Electronics|Mobiles&Accessories|Smartphones&BasicMobiles|Smartphones"
    #   -> category "Electronics", subcategory "Smartphones & Basic Mobiles / Smartphones"
    parts = df["category"].astype(str).str.split("|")
    out = pd.DataFrame({
        "product_id": df["product_id"],
        "product_name": df["product_name"].astype(str).str.strip(),
        "category": parts.str[0].map(pretty),
        "subcategory": df["category"].map(subcategory),
        "brand": df["product_name"].astype(str).str.split().str[0],
        "price": df["price"],
        "actual_price": df["actual_price"],
        "discount_pct": df["discount_pct"],
        "rating": df["rating"],
        "rating_count": df["rating_count"],
        "product_description": df["about_product"].fillna("").astype(str).str.slice(0, 400),
        "image_url": df["img_link"],
    }).reset_index(drop=True)

    products_path = os.path.join(DATA, "products.csv")
    backup(products_path)
    out.to_csv(products_path, index=False)

    # The old purchases pointed at the old products, so point them at the new ones.
    purchases_path = os.path.join(DATA, "purchases.csv")
    if os.path.exists(purchases_path):
        backup(purchases_path)
        pur = pd.read_csv(purchases_path)
        rng = np.random.default_rng(42)
        picks = out.iloc[rng.integers(0, len(out), len(pur))].reset_index(drop=True)
        pur["product_id"] = picks["product_id"]
        pur["unit_price"] = picks["price"]
        pur["total_amount"] = (pur["unit_price"] * pur["quantity"]).round(2)
        pur.to_csv(purchases_path, index=False)
        print(f"Re-pointed {len(pur)} purchases at the new products (users.csv is unchanged).")

    print(f"\nWrote {products_path}: {len(out)} products, {out['category'].nunique()} categories.")
    print(out["category"].value_counts().head(10).to_string())
    print("\nSample row:")
    print(out.iloc[0].to_string())


if __name__ == "__main__":
    main()