"""
generate_synthetic_data.py

Generates a synthetic personal-injury case dataset that mirrors the shape
and schema of CaseCaster's production tables (FACT_CASES / CASE_PREDICTIONS),
without containing any real client or case data.

Usage:
    python generate_synthetic_data.py
    python generate_synthetic_data.py --n-cases 200 --seed 7 --out-dir data

Outputs:
    data/fact_cases.csv        One row per case (raw, case-level data)
    data/case_predictions.csv  Pre-aggregated tiered predictions
    data/carrier_stats.csv     Insurance-carrier-level aggregates
"""

import argparse
import random
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

CASE_TYPES = ["Auto Accident", "Slip and Fall", "Premises Liability", "Dog Bite", "Workplace Injury"]
SEVERITIES = ["Minor", "Moderate", "Severe", "Catastrophic"]
LIABILITY_STANCES = ["Clear", "Contested", "Comparative Fault", "Unclear"]
PLAINTIFF_TYPES = ["Individual Driver", "Passenger", "Pedestrian", "Employee", "Visitor"]
DEFENDANT_TYPES = ["Individual", "Commercial", "Government", "Municipal"]
INSURANCE_CARRIERS = ["State Farm", "Progressive", "GEICO", "Allstate", "Liberty Mutual", "USAA", "Other"]

# Rough base severity -> settlement multiplier, so generated numbers are at
# least directionally realistic (not meant to reflect any real firm's data).
SEVERITY_BASE_SETTLEMENT = {
    "Minor": (3_000, 15_000),
    "Moderate": (15_000, 60_000),
    "Severe": (60_000, 250_000),
    "Catastrophic": (250_000, 1_200_000),
}

SEVERITY_WIN_RATE = {
    "Minor": 0.55,
    "Moderate": 0.68,
    "Severe": 0.60,
    "Catastrophic": 0.50,
}

LIABILITY_WIN_MODIFIER = {
    "Clear": 0.20,
    "Contested": -0.10,
    "Comparative Fault": -0.05,
    "Unclear": -0.15,
}


def random_date(start: datetime, end: datetime) -> datetime:
    delta = end - start
    return start + timedelta(days=random.randint(0, delta.days))


def generate_fact_cases(n_cases: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    random.seed(seed)

    rows = []
    intake_window_start = datetime(2023, 1, 1)
    intake_window_end = datetime(2025, 12, 31)

    for i in range(1, n_cases + 1):
        case_type = rng.choice(CASE_TYPES, p=[0.40, 0.20, 0.15, 0.10, 0.15])
        severity = rng.choice(SEVERITIES, p=[0.35, 0.35, 0.20, 0.10])
        liability = rng.choice(LIABILITY_STANCES, p=[0.40, 0.25, 0.20, 0.15])
        plaintiff_type = rng.choice(PLAINTIFF_TYPES)
        defendant_type = rng.choice(DEFENDANT_TYPES, p=[0.45, 0.30, 0.15, 0.10])
        insurance_carrier = rng.choice(INSURANCE_CARRIERS, p=[0.22, 0.18, 0.16, 0.14, 0.12, 0.10, 0.08])

        intake_date = random_date(intake_window_start, intake_window_end)

        base_win_rate = SEVERITY_WIN_RATE[severity] + LIABILITY_WIN_MODIFIER[liability]
        base_win_rate = min(max(base_win_rate, 0.05), 0.95)
        won = rng.random() < base_win_rate

        days_to_resolution = int(rng.normal(loc=180, scale=60))
        days_to_resolution = max(days_to_resolution, 0)
        # Some records simulate real-world sparsity: missing resolution info
        # for cases still open or poorly logged in the source system.
        is_open_or_missing = rng.random() < 0.12

        low, high = SEVERITY_BASE_SETTLEMENT[severity]
        settlement_amount = None
        recovery_multiple = None
        medical_specials = None
        lost_wages = None
        first_offer_amount = None
        resolution_date = None
        actual_days_to_resolution = None

        if won and not is_open_or_missing:
            settlement_amount = round(rng.uniform(low, high), 2)
            medical_specials = round(settlement_amount / rng.uniform(1.5, 4.0), 2)
            recovery_multiple = round(settlement_amount / medical_specials, 2) if medical_specials else None
            lost_wages = round(medical_specials * rng.uniform(0.1, 0.6), 2)
            # First offer is typically below the eventual settlement.
            first_offer_amount = round(settlement_amount / rng.uniform(1.1, 1.6), 2)
            resolution_date = intake_date + timedelta(days=days_to_resolution)
            actual_days_to_resolution = days_to_resolution
        elif won and is_open_or_missing:
            # Won but sparsely logged — mirrors real data-entry gaps.
            settlement_amount = round(rng.uniform(low, high), 2)

        rows.append(
            {
                "CASE_ID": i,
                "CASE_TYPE": case_type,
                "INJURY_SEVERITY": severity,
                "LIABILITY_STANCE": liability,
                "PLAINTIFF_TYPE": plaintiff_type,
                "DEFENDANT_TYPE": defendant_type,
                "INSURANCE_CARRIER": insurance_carrier,
                "INTAKE_DATE": intake_date.date().isoformat(),
                "RESOLUTION_DATE": resolution_date.date().isoformat() if resolution_date else None,
                "DAYS_TO_RESOLUTION": actual_days_to_resolution,
                "WON": bool(won),
                "SETTLEMENT_AMOUNT": settlement_amount,
                "MEDICAL_SPECIALS": medical_specials,
                "LOST_WAGES": lost_wages,
                "FIRST_OFFER_AMOUNT": first_offer_amount,
                "RECOVERY_MULTIPLE": recovery_multiple,
            }
        )

    return pd.DataFrame(rows)


def generate_case_predictions(fact_cases: pd.DataFrame, min_cases_per_tier: int = 5) -> pd.DataFrame:
    """
    Builds a tiered prediction table from won cases, mirroring the four-tier
    fallback structure: specific combo -> type+severity+liability ->
    type+severity -> type only. Only groups with enough won cases to be
    statistically meaningful are kept, same as production logic.
    """
    tier_defs = [
        ("SPECIFIC", ["CASE_TYPE", "INJURY_SEVERITY", "LIABILITY_STANCE", "PLAINTIFF_TYPE"]),
        ("TYPE_SEV_LIAB", ["CASE_TYPE", "INJURY_SEVERITY", "LIABILITY_STANCE"]),
        ("TYPE_SEVERITY", ["CASE_TYPE", "INJURY_SEVERITY"]),
        ("TYPE_ONLY", ["CASE_TYPE"]),
    ]

    prediction_rows = []
    for tier_name, group_cols in tier_defs:
        grouped = fact_cases.groupby(group_cols)
        for keys, group in grouped:
            keys = keys if isinstance(keys, tuple) else (keys,)
            group_won = group[group["WON"] & group["SETTLEMENT_AMOUNT"].notna()]

            if len(group_won) < min_cases_per_tier:
                continue

            win_rate = round(len(group[group["WON"]]) / len(group), 3)
            settlement_low = round(group_won["SETTLEMENT_AMOUNT"].quantile(0.25), 2)
            settlement_high = round(group_won["SETTLEMENT_AMOUNT"].quantile(0.75), 2)
            settlement_median = round(group_won["SETTLEMENT_AMOUNT"].median(), 2)
            settlement_avg = round(group_won["SETTLEMENT_AMOUNT"].mean(), 2)
            avg_days = round(group_won["DAYS_TO_RESOLUTION"].dropna().mean(), 1) if group_won["DAYS_TO_RESOLUTION"].notna().any() else None
            days_low = round(group_won["DAYS_TO_RESOLUTION"].dropna().quantile(0.25), 1) if group_won["DAYS_TO_RESOLUTION"].notna().any() else None
            days_high = round(group_won["DAYS_TO_RESOLUTION"].dropna().quantile(0.75), 1) if group_won["DAYS_TO_RESOLUTION"].notna().any() else None
            avg_multiple = round(group_won["RECOVERY_MULTIPLE"].dropna().mean(), 2) if group_won["RECOVERY_MULTIPLE"].notna().any() else None
            avg_first_offer = round(group_won["FIRST_OFFER_AMOUNT"].dropna().mean(), 2) if group_won["FIRST_OFFER_AMOUNT"].notna().any() else None

            # Confidence scales with sample size, capped at 0.95.
            confidence = round(min(0.5 + (len(group_won) / 40), 0.95), 2)

            row = {col: val for col, val in zip(group_cols, keys)}
            row.update(
                {
                    "TIER": tier_name,
                    "CASE_COUNT": len(group),
                    "WON_COUNT": len(group_won),
                    "WIN_RATE": win_rate,
                    "SETTLEMENT_RANGE_LOW": settlement_low,
                    "SETTLEMENT_RANGE_HIGH": settlement_high,
                    "SETTLEMENT_MEDIAN": settlement_median,
                    "SETTLEMENT_AVG": settlement_avg,
                    "AVG_DAYS_TO_RESOLUTION": avg_days,
                    "DAYS_RANGE_LOW": days_low,
                    "DAYS_RANGE_HIGH": days_high,
                    "AVG_RECOVERY_MULTIPLE": avg_multiple,
                    "AVG_FIRST_OFFER": avg_first_offer,
                    "CONFIDENCE_SCORE": confidence,
                }
            )
            prediction_rows.append(row)

    predictions_df = pd.DataFrame(prediction_rows)

    ordered_cols = ["TIER", "CASE_TYPE", "INJURY_SEVERITY", "LIABILITY_STANCE", "PLAINTIFF_TYPE",
                     "CASE_COUNT", "WON_COUNT", "WIN_RATE", "SETTLEMENT_RANGE_LOW",
                     "SETTLEMENT_RANGE_HIGH", "SETTLEMENT_MEDIAN", "SETTLEMENT_AVG",
                     "AVG_DAYS_TO_RESOLUTION", "DAYS_RANGE_LOW", "DAYS_RANGE_HIGH",
                     "AVG_RECOVERY_MULTIPLE", "AVG_FIRST_OFFER", "CONFIDENCE_SCORE"]
    for col in ordered_cols:
        if col not in predictions_df.columns:
            predictions_df[col] = None
    predictions_df = predictions_df[ordered_cols]

    return predictions_df


def generate_carrier_stats(fact_cases: pd.DataFrame, min_cases: int = 5) -> pd.DataFrame:
    """
    Per-carrier aggregates: how a given insurer's cases have historically
    settled, including offer-to-settlement behavior for negotiation context.
    """
    rows = []
    for carrier, group in fact_cases.groupby("INSURANCE_CARRIER"):
        group_won = group[group["WON"] & group["SETTLEMENT_AMOUNT"].notna()]
        if len(group_won) < min_cases:
            continue

        avg_settlement = round(group_won["SETTLEMENT_AMOUNT"].mean(), 2)
        median_settlement = round(group_won["SETTLEMENT_AMOUNT"].median(), 2)
        avg_first_offer = round(group_won["FIRST_OFFER_AMOUNT"].dropna().mean(), 2) if group_won["FIRST_OFFER_AMOUNT"].notna().any() else None
        offer_to_settlement_ratio = (
            round(avg_settlement / avg_first_offer, 2) if avg_first_offer else None
        )
        avg_days = round(group_won["DAYS_TO_RESOLUTION"].dropna().mean(), 1) if group_won["DAYS_TO_RESOLUTION"].notna().any() else None
        avg_multiple = round(group_won["RECOVERY_MULTIPLE"].dropna().mean(), 2) if group_won["RECOVERY_MULTIPLE"].notna().any() else None

        rows.append(
            {
                "INSURANCE_CARRIER": carrier,
                "CASE_COUNT": len(group_won),
                "AVG_SETTLEMENT": avg_settlement,
                "MEDIAN_SETTLEMENT": median_settlement,
                "AVG_FIRST_OFFER": avg_first_offer,
                "OFFER_TO_SETTLEMENT_RATIO": offer_to_settlement_ratio,
                "AVG_DAYS_TO_RESOLUTION": avg_days,
                "AVG_RECOVERY_MULTIPLE": avg_multiple,
            }
        )

    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description="Generate synthetic CaseCaster demo data.")
    parser.add_argument("--n-cases", type=int, default=150, help="Number of synthetic cases to generate.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducibility.")
    parser.add_argument("--out-dir", type=str, default="data", help="Output directory for CSV files.")
    args = parser.parse_args()

    import os
    os.makedirs(args.out_dir, exist_ok=True)

    fact_cases = generate_fact_cases(args.n_cases, args.seed)
    fact_cases_path = os.path.join(args.out_dir, "fact_cases.csv")
    fact_cases.to_csv(fact_cases_path, index=False)

    predictions = generate_case_predictions(fact_cases)
    predictions_path = os.path.join(args.out_dir, "case_predictions.csv")
    predictions.to_csv(predictions_path, index=False)

    carrier_stats = generate_carrier_stats(fact_cases)
    carrier_stats_path = os.path.join(args.out_dir, "carrier_stats.csv")
    carrier_stats.to_csv(carrier_stats_path, index=False)

    won_count = int(fact_cases["WON"].sum())
    print(f"Generated {len(fact_cases)} synthetic cases ({won_count} won) -> {fact_cases_path}")
    print(f"Generated {len(predictions)} prediction tier rows -> {predictions_path}")
    print(f"Generated {len(carrier_stats)} carrier stat rows -> {carrier_stats_path}")


if __name__ == "__main__":
    main()
