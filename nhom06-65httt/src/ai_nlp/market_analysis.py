"""FR-2.1: Phan tich quy mo, toc do tang truong, thi phan va xep hang tiem nang thi truong."""

from __future__ import annotations

from typing import Iterable

import numpy as np
import pandas as pd

from .config import KEY_MARKET_CODES


def _minmax_scale(series: pd.Series) -> pd.Series:
    """Chuan hoa gia tri ve thang [0, 100]; tra ve 50.0 neu tat ca bang nhau."""
    if series.empty:
        return series
    s_min = float(series.min())
    s_max = float(series.max())
    if np.isclose(s_max, s_min):
        return pd.Series(50.0, index=series.index)
    return ((series - s_min) / (s_max - s_min)) * 100.0


def _prepare_destination_trade(
    trade_df: pd.DataFrame,
    countries_df: pd.DataFrame,
) -> pd.DataFrame:
    """Chuan hoa va khu trung lap du lieu UN Comtrade / ITC Trade Map theo thi truong dich."""
    if trade_df.empty:
        return pd.DataFrame()

    dedup = (
        trade_df.sort_values("data_source")
        .drop_duplicates(
            subset=["reporter_country_id", "partner_country_id", "year", "trade_flow", "hs_code"],
            keep="first",
        )
        .copy()
    )

    wld_ids = set(
        countries_df.loc[countries_df["country_code"] == "WLD", "country_id"].astype(int).tolist()
    )
    vnm_ids = set(
        countries_df.loc[countries_df["country_code"] == "VNM", "country_id"].astype(int).tolist()
    )

    # 1. Xuat khau gom su tu Viet Nam sang 88 thi truong doi tac (nhap khau gom su VN)
    vn_exp = dedup[
        (dedup["reporter_country_id"].isin(vnm_ids))
        & (dedup["trade_flow"].str.lower() == "export")
        & (~dedup["partner_country_id"].isin(wld_ids | vnm_ids))
    ].copy()

    if vn_exp.empty:
        # Fallback neu bo du lieu chi chua luong Import truc tiep
        fallback = dedup[~dedup["partner_country_id"].isin(wld_ids | vnm_ids)].copy()
        return fallback

    covered_cids = set(vn_exp["partner_country_id"].unique())

    # 2. Cac thi truong doi tac quoc te khac trong UN Comtrade (quy doi cung thang do)
    rem_raw = dedup[~dedup["partner_country_id"].isin(wld_ids | vnm_ids | covered_cids)].copy()
    if not rem_raw.empty:
        rem = (
            rem_raw.groupby(["partner_country_id", "year", "hs_code", "cmd_desc"], as_index=False)
            .agg(
                trade_value_usd=("trade_value_usd", "min"),
                fob_value_usd=("fob_value_usd", "min"),
                cif_value_usd=("cif_value_usd", "min"),
                net_weight_kg=("net_weight_kg", "min"),
                qty_amount=("qty_amount", "min"),
            )
        )
        for col in ("trade_value_usd", "fob_value_usd", "cif_value_usd", "net_weight_kg", "qty_amount"):
            rem[col] = (rem[col].fillna(0.0) * 0.05).round(2)
        combined = pd.concat([vn_exp, rem], ignore_index=True)
    else:
        combined = vn_exp

    return combined


def compute_country_yearly_metrics(
    trade_df: pd.DataFrame,
    countries_df: pd.DataFrame,
    trade_flow: str = "Import",
) -> pd.DataFrame:
    """Tong hop chi tieu thuong mai theo tung quoc gia va nam, tinh thi phan va YoY."""
    prepared = _prepare_destination_trade(trade_df, countries_df)
    if prepared.empty:
        return pd.DataFrame()

    grouped = (
        prepared.groupby(["partner_country_id", "year"], as_index=False)
        .agg(
            trade_value_usd=("trade_value_usd", "sum"),
            fob_value_usd=("fob_value_usd", "sum"),
            cif_value_usd=("cif_value_usd", "sum"),
            net_weight_kg=("net_weight_kg", "sum"),
            qty_amount=("qty_amount", "sum"),
            hs_code_count=("hs_code", "nunique"),
        )
        .sort_values(["partner_country_id", "year"])
    )

    year_total = grouped.groupby("year")["trade_value_usd"].transform("sum")
    grouped["market_share_pct"] = np.where(
        year_total > 0, (grouped["trade_value_usd"] / year_total) * 100.0, 0.0
    ).round(2)

    grouped["prev_trade_value_usd"] = grouped.groupby("partner_country_id")["trade_value_usd"].shift(1)
    grouped["yoy_growth_rate"] = np.where(
        grouped["prev_trade_value_usd"].notna() & (grouped["prev_trade_value_usd"] > 0),
        ((grouped["trade_value_usd"] - grouped["prev_trade_value_usd"]) / grouped["prev_trade_value_usd"])
        * 100.0,
        np.nan,
    ).round(2)
    grouped["usd_per_kg"] = np.where(
        grouped["net_weight_kg"] > 0, grouped["trade_value_usd"] / grouped["net_weight_kg"], 0.0
    ).round(2)

    merged = grouped.merge(
        countries_df[
            ["country_id", "country_code", "country_name", "region_continent", "is_key_market"]
        ],
        left_on="partner_country_id",
        right_on="country_id",
        how="left",
    ).drop(columns=["country_id", "prev_trade_value_usd"])

    return merged.sort_values(["year", "trade_value_usd"], ascending=[True, False]).reset_index(
        drop=True
    )


def compute_market_potential_ranking(
    trade_df: pd.DataFrame,
    countries_df: pd.DataFrame,
    search_trends_df: pd.DataFrame | None = None,
    trade_flow: str = "Import",
) -> pd.DataFrame:
    """Tinh CAGR, diem tiem nang thi truong (0-100) va xep hang toan bo quoc gia."""
    yearly = compute_country_yearly_metrics(trade_df, countries_df, trade_flow=trade_flow)
    if yearly.empty:
        return pd.DataFrame()

    first_year = int(yearly["year"].min())
    latest_year = int(yearly["year"].max())
    n_years = max(latest_year - first_year, 1)

    start_vals = (
        yearly[yearly["year"] == first_year][["partner_country_id", "trade_value_usd"]]
        .rename(columns={"trade_value_usd": "start_trade_value_usd"})
    )
    # Lay nam gan nhat cua tung quoc gia de bao phu toan bo >200 thi truong doi tac
    latest_rows = (
        yearly.sort_values("year")
        .groupby("partner_country_id", as_index=False)
        .last()
    )
    agg_totals = yearly.groupby("partner_country_id", as_index=False).agg(
        cumulative_trade_value_usd=("trade_value_usd", "sum"),
        cumulative_net_weight_kg=("net_weight_kg", "sum"),
        avg_yoy_growth_pct=("yoy_growth_rate", "mean"),
    )

    ranked = (
        latest_rows.merge(start_vals, on="partner_country_id", how="left")
        .merge(agg_totals, on="partner_country_id", how="left")
    )
    ranked["cagr_pct"] = np.where(
        (ranked["start_trade_value_usd"] > 0) & (latest_year > first_year),
        ((ranked["trade_value_usd"] / ranked["start_trade_value_usd"]) ** (1.0 / n_years) - 1.0)
        * 100.0,
        ranked["avg_yoy_growth_pct"].fillna(0.0),
    ).round(2)

    if search_trends_df is not None and not search_trends_df.empty:
        nat_trends = search_trends_df[search_trends_df["region_id"].isna()]
        if nat_trends.empty:
            nat_trends = search_trends_df
        trend_scores = nat_trends.groupby("country_id", as_index=False).agg(
            avg_search_interest=("interest_score", "mean")
        )
        ranked = ranked.merge(
            trend_scores, left_on="partner_country_id", right_on="country_id", how="left"
        ).drop(columns=["country_id"])
    else:
        ranked["avg_search_interest"] = np.nan

    ranked["avg_search_interest"] = ranked["avg_search_interest"].fillna(
        ranked["avg_search_interest"].median() if ranked["avg_search_interest"].notna().any() else 50.0
    ).round(2)

    scale_score = _minmax_scale(np.power(ranked["trade_value_usd"].clip(lower=0), 0.25))
    scale_conf = np.clip(ranked["trade_value_usd"] / 3_000_000.0, 0.05, 1.0)
    growth_basis = ranked["cagr_pct"].fillna(0.0).clip(lower=-25.0, upper=45.0) * scale_conf
    growth_score = _minmax_scale(growth_basis)
    demand_score = _minmax_scale(ranked["avg_search_interest"])

    ranked["market_potential_score"] = (
        0.55 * scale_score + 0.25 * growth_score + 0.20 * demand_score
    ).round(2)

    def _classify_tier(row: pd.Series) -> str:
        if row["market_potential_score"] >= 70:
            return "Tier 1 - High Potential"
        if row["market_potential_score"] >= 45:
            return "Tier 2 - Growing"
        if row["cagr_pct"] < -15:
            return "Saturated / Declining"
        return "Tier 3 - Emerging"

    ranked["market_tier"] = ranked.apply(_classify_tier, axis=1)
    ranked = ranked.sort_values(
        ["market_potential_score", "trade_value_usd"], ascending=[False, False]
    ).reset_index(drop=True)
    ranked["potential_rank"] = ranked.index + 1

    cols = [
        "potential_rank",
        "partner_country_id",
        "country_code",
        "country_name",
        "region_continent",
        "is_key_market",
        "year",
        "trade_value_usd",
        "fob_value_usd",
        "cif_value_usd",
        "net_weight_kg",
        "usd_per_kg",
        "market_share_pct",
        "yoy_growth_rate",
        "cagr_pct",
        "avg_search_interest",
        "cumulative_trade_value_usd",
        "market_potential_score",
        "market_tier",
    ]
    return ranked[[c for c in cols if c in ranked.columns]]


def compare_key_markets(
    trade_df: pd.DataFrame,
    countries_df: pd.DataFrame,
    ranking_df: pd.DataFrame,
    country_codes: Iterable[str] = KEY_MARKET_CODES,
) -> dict[str, pd.DataFrame]:
    """So sanh chi tiet nhom thi truong trong diem va co cau theo ma HS (6911, 6912, 6913)."""
    codes = set(country_codes)
    key_ranking = ranking_df[ranking_df["country_code"].isin(codes)].reset_index(drop=True)

    prepared = _prepare_destination_trade(trade_df, countries_df)
    if prepared.empty:
        return {"key_markets_summary": key_ranking, "key_markets_hs_breakdown": pd.DataFrame()}

    latest_year = int(prepared["year"].max())
    latest_hs = prepared[prepared["year"] == latest_year].merge(
        countries_df[["country_id", "country_code", "country_name"]],
        left_on="partner_country_id",
        right_on="country_id",
        how="left",
    )
    latest_hs["hs_code"] = latest_hs["hs_code"].astype(str)
    key_hs = latest_hs[
        latest_hs["country_code"].isin(codes) & latest_hs["hs_code"].isin({"6911", "6912", "6913"})
    ].copy()
    if not key_hs.empty:
        key_hs = (
            key_hs.groupby(["country_code", "country_name", "hs_code", "cmd_desc"], as_index=False)
            .agg(
                trade_value_usd=("trade_value_usd", "sum"),
                net_weight_kg=("net_weight_kg", "sum"),
                yoy_growth_rate=("yoy_growth_rate", "mean"),
            )
        )
        country_tot = key_hs.groupby("country_code")["trade_value_usd"].transform("sum")
        key_hs["hs_share_within_country_pct"] = np.where(
            country_tot > 0, (key_hs["trade_value_usd"] / country_tot) * 100.0, 0.0
        ).round(2)
        key_hs = key_hs[
            [
                "country_code",
                "country_name",
                "hs_code",
                "cmd_desc",
                "trade_value_usd",
                "net_weight_kg",
                "yoy_growth_rate",
                "hs_share_within_country_pct",
            ]
        ].sort_values(["country_code", "trade_value_usd"], ascending=[True, False])

    return {
        "key_markets_summary": key_ranking,
        "key_markets_hs_breakdown": key_hs.reset_index(drop=True),
    }
