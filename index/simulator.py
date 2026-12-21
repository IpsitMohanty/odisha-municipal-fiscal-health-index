import math
from pathlib import Path

import pandas as pd

INDICATORS_FILE = Path(__file__).parent / "indicators_final.csv"

def gap(city, year, target_share, years=5):
    df = pd.read_csv(INDICATORS_FILE)
    row = df[(df["city"] == city) & (df["year"] == year)]
    if row.empty:
        return {"city": city, "year": year, "error": "No usable city-year"}
    r = row.iloc[0]
    own = r["own_source_revenue_crore"]
    revenue = r["total_revenue_crore"]
    transfers = r["transfers_combined"]
    if pd.isna(own) or pd.isna(revenue) or pd.isna(transfers) or revenue <= 0 or target_share <= 0 or target_share >= 1:
        return {"city": city, "year": year, "error": "Missing or invalid inputs"}
    extra = (target_share * revenue - own) / (1 - target_share)
    multiple = extra / own if own else None
    required_growth = ((own + extra) / own) ** (1 / years) - 1 if own and own > 0 else None
    hist = df[(df["city"] == city) & df["own_source_revenue_crore"].notna()].sort_values("year")
    hist = hist.drop_duplicates("year")
    historical_cagr = None
    if len(hist) >= 2 and hist.iloc[0]["own_source_revenue_crore"] > 0:
        n = int(hist.iloc[-1]["year"][:4]) - int(hist.iloc[0]["year"][:4])
        if n > 0:
            historical_cagr = (hist.iloc[-1]["own_source_revenue_crore"] / hist.iloc[0]["own_source_revenue_crore"]) ** (1 / n) - 1
    return {"city": city, "year": year, "current_own_source_revenue_crore": own, "total_revenue_crore": revenue,
            "transfers_crore": transfers, "target_share": target_share, "extra_own_source_revenue_crore": extra,
            "extra_as_multiple_of_current_own_source": multiple, "annual_growth_needed_pct": None if required_growth is None else required_growth * 100,
            "historical_own_source_cagr_pct": None if historical_cagr is None else historical_cagr * 100}

if __name__ == "__main__":
    for city, year in [("Rourkela", "2022-23"), ("Sambalpur", "2021-22"), ("Berhampur", "2019-20"), ("Bhubaneswar", "2023-24")]:
        print(gap(city, year, 0.52, 5))
