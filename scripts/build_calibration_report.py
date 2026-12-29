#!/usr/bin/env python3
"""
Seattle Weather Forecast Calibration & Verification Report Generator
====================================================================
Reads a seattle-forecast-verifier CSV file, computes comprehensive
meteorological calibration statistics (MAE, RMSE, ubRMSE, Mean Bias,
OLS Slope & Intercept, Raw R, Anomaly R / ACC, MSSS vs. Climatology,
Murphy MSE Decomposition, Hit Rates, Wilcoxon Signed-Rank tests,
Ensemble Mean, Persistence baseline, and Monthly Regime Drift), and
outputs a completely self-contained interactive HTML report.
"""

import argparse
import json
import os
from datetime import datetime
import numpy as np
import pandas as pd
from scipy import stats

DEFAULT_CSV = (
    "/Users/tboats/Library/CloudStorage/GoogleDrive-tboats@gmail.com/"
    "My Drive/DS, ML, coding/data/seattle weather/Weather through 2026-12-28/"
    "seattle-forecast-verifier-2026-12-28.csv"
)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_OUT = os.path.join(
    BASE_DIR, "reports", "seattle-forecast-calibration-report-2026-12-28.html"
)

PROVIDERS = ["nws", "weather_com", "weather_tool", "accuweather"]
PROVIDER_META = {
    "nws": {
        "label": "NWS",
        "fullName": "National Weather Service",
        "color": "#10b981",
        "bg": "rgba(16, 185, 129, 0.55)",
        "lightBg": "rgba(16, 185, 129, 0.14)",
    },
    "weather_com": {
        "label": "Weather.com",
        "fullName": "The Weather Channel (weather.com)",
        "color": "#8b5cf6",
        "bg": "rgba(139, 92, 246, 0.55)",
        "lightBg": "rgba(139, 92, 246, 0.14)",
    },
    "weather_tool": {
        "label": "Weather Tool",
        "fullName": "Automated Weather Tool",
        "color": "#06b6d4",
        "bg": "rgba(6, 182, 212, 0.55)",
        "lightBg": "rgba(6, 182, 212, 0.14)",
    },
    "accuweather": {
        "label": "AccuWeather",
        "fullName": "AccuWeather",
        "color": "#f59e0b",
        "bg": "rgba(245, 158, 11, 0.55)",
        "lightBg": "rgba(245, 158, 11, 0.14)",
    },
}


def safe_round(val, digits=3):
    if val is None or (isinstance(val, float) and (np.isnan(val) or np.isinf(val))):
        return None
    return round(float(val), digits)


def compute_full_metrics(f, a, c=None):
    """Compute comprehensive calibration and verification metrics."""
    f = np.asarray(f, dtype=float)
    a = np.asarray(a, dtype=float)
    mask = (~np.isnan(f)) & (~np.isnan(a))
    if c is not None:
        c = np.asarray(c, dtype=float)
        mask = mask & (~np.isnan(c))
        c = c[mask]
    f, a = f[mask], a[mask]
    n = len(f)
    if n < 3:
        return None

    err = f - a
    abs_err = np.abs(err)
    mse = float(np.mean(err ** 2))
    rmse = float(np.sqrt(mse))
    mae = float(np.mean(abs_err))
    bias = float(np.mean(err))
    ubrmse = float(np.sqrt(np.mean((err - bias) ** 2)))
    median_err = float(np.median(err))
    q25, q75 = np.percentile(err, [25, 75])
    p90_ae = float(np.percentile(abs_err, 90))
    max_ae = float(np.max(abs_err))
    hit_2 = float(np.mean(abs_err <= 2.0) * 100.0)
    hit_5 = float(np.mean(abs_err <= 5.0) * 100.0)

    # Raw regression: Actual = slope * Forecast + intercept
    std_f = float(np.std(f))
    std_a = float(np.std(a))
    if std_f > 1e-6 and std_a > 1e-6:
        lr_raw = stats.linregress(f, a)
        r_raw = float(lr_raw.rvalue)
        slope_raw = float(lr_raw.slope)
        int_raw = float(lr_raw.intercept)
        r2_raw = r_raw ** 2
    else:
        r_raw = slope_raw = int_raw = r2_raw = None

    # Anomaly metrics & Murphy MSE decomposition (in anomaly space if c provided, else raw)
    r_anom = slope_anom = int_anom = r2_anom = msss = None
    mse_bias = bias ** 2
    mse_slope = None
    mse_noise = None
    dir_acc = None

    if c is not None:
        fa = f - c
        aa = a - c
        std_fa = float(np.std(fa))
        std_aa = float(np.std(aa))
        if std_fa > 1e-6 and std_aa > 1e-6:
            lr_an = stats.linregress(fa, aa)
            r_anom = float(lr_an.rvalue)
            slope_anom = float(lr_an.slope)
            int_anom = float(lr_an.intercept)
            r2_anom = r_anom ** 2
            # Exact Murphy / Potvin MSE decomposition:
            # MSE = Bias^2 + (std_fa - r_anom * std_aa)^2 + std_aa^2 * (1 - r_anom^2)
            mse_slope = float((std_fa - r_anom * std_aa) ** 2)
            mse_noise = float((std_aa ** 2) * (1.0 - r_anom ** 2))
        mse_c = float(np.mean((c - a) ** 2))
        if mse_c > 1e-6:
            msss = float(1.0 - mse / mse_c)
        # Directional accuracy (same sign of anomaly vs climatology)
        dir_acc = float(np.mean((fa * aa) >= 0) * 100.0)
    elif r_raw is not None:
        mse_slope = float((std_f - r_raw * std_a) ** 2)
        mse_noise = float((std_a ** 2) * (1.0 - r_raw ** 2))

    return {
        "n": int(n),
        "mae": safe_round(mae, 2),
        "rmse": safe_round(rmse, 2),
        "ubrmse": safe_round(ubrmse, 2),
        "bias": safe_round(bias, 2),
        "median_err": safe_round(median_err, 2),
        "q25_err": safe_round(q25, 2),
        "q75_err": safe_round(q75, 2),
        "p90_ae": safe_round(p90_ae, 2),
        "max_ae": safe_round(max_ae, 2),
        "hit_2": safe_round(hit_2, 1),
        "hit_5": safe_round(hit_5, 1),
        "r_raw": safe_round(r_raw, 3),
        "r2_raw": safe_round(r2_raw, 3),
        "slope_raw": safe_round(slope_raw, 3),
        "int_raw": safe_round(int_raw, 2),
        "r_anom": safe_round(r_anom, 3),
        "r2_anom": safe_round(r2_anom, 3),
        "slope_anom": safe_round(slope_anom, 3),
        "int_anom": safe_round(int_anom, 2),
        "msss": safe_round(msss, 3),
        "dir_acc": safe_round(dir_acc, 1),
        "mse": safe_round(mse, 3),
        "mse_bias": safe_round(mse_bias, 3),
        "mse_slope": safe_round(mse_slope, 3),
        "mse_noise": safe_round(mse_noise, 3),
        "bias_share": safe_round((mse_bias / mse) * 100.0, 1) if mse > 1e-6 else 0.0,
    }


def prepare_dataset(csv_path):
    df = pd.read_csv(csv_path)
    pv = df[df["record_type"] == "paired_verification"].copy()
    pv["lead_days"] = pv["lead_days"].astype(int)
    pv["month"] = pd.to_datetime(pv["target_date"]).dt.to_period("M").astype(str)

    act = (
        df[df["record_type"] == "actual"][["date", "high", "low"]]
        .drop_duplicates("date")
        .set_index("date")
    )
    clim = (
        df[df["record_type"] == "climatology"][["mmdd", "avg_high", "avg_low"]]
        .drop_duplicates("mmdd")
        .set_index("mmdd")
    )

    # Overnight-aligned low: commercial providers & NWS days >= 1 forecast night(t) -> morning(t+1)
    # NWS day 0 aligns with morning(t) because it's pulled ~5-6 AM Pacific.
    pv["next_date"] = (
        pd.to_datetime(pv["target_date"]) + pd.Timedelta(days=1)
    ).dt.strftime("%Y-%m-%d")
    pv["next_mmdd"] = pv["next_date"].str.slice(5, 10)
    pv["actual_low_next"] = pv["next_date"].map(act["low"])
    pv["clim_low_next"] = pv["next_mmdd"].map(clim["avg_low"])

    # Aligned low: use target_date for NWS lead 0, and target_date+1 for all others
    use_next = ~((pv["source"] == "nws") & (pv["lead_days"] == 0))
    pv["actual_low_aligned"] = np.where(
        use_next, pv["actual_low_next"], pv["actual_low"]
    )
    pv["clim_low_aligned"] = np.where(use_next, pv["clim_low_next"], pv["clim_low"])

    # Persistence baseline: actual temperature on captured_date (day forecast was issued)
    pv["persist_high"] = pv["captured_date"].map(act["high"])
    pv["persist_low"] = pv["captured_date"].map(act["low"])

    # Common date sets per lead day
    # For lead 0-5: all 4 providers present
    # For lead 6: all 4 for high; 3 (no NWS) for low
    # For lead 7-10: 3 providers (accuweather, weather_com, weather_tool)
    common_high_keys = set()
    common_low_keys = set()
    for ld in range(11):
        sub_h = pv[(pv["lead_days"] == ld) & pv["forecast_high"].notna()]
        req_h = PROVIDERS if ld <= 6 else ["accuweather", "weather_com", "weather_tool"]
        sets_h = [set(sub_h[sub_h["source"] == p]["target_date"]) for p in req_h]
        if sets_h:
            for td in set.intersection(*sets_h):
                common_high_keys.add((td, ld))

        sub_l = pv[(pv["lead_days"] == ld) & pv["forecast_low"].notna()]
        req_l = PROVIDERS if ld <= 5 else ["accuweather", "weather_com", "weather_tool"]
        sets_l = [set(sub_l[sub_l["source"] == p]["target_date"]) for p in req_l]
        if sets_l:
            for td in set.intersection(*sets_l):
                common_low_keys.add((td, ld))

    pv["is_common_high"] = [
        (r.target_date, r.lead_days) in common_high_keys for r in pv.itertuples()
    ]
    pv["is_common_low"] = [
        (r.target_date, r.lead_days) in common_low_keys for r in pv.itertuples()
    ]

    # 1. Points list for interactive scatterplot (compact keys)
    points = []
    for r in pv.itertuples():
        points.append(
            {
                "s": r.source,
                "td": r.target_date,
                "cd": r.captured_date,
                "ld": int(r.lead_days),
                "fh": safe_round(r.forecast_high, 1),
                "ah": safe_round(r.actual_high, 1),
                "ch": safe_round(r.clim_high, 1),
                "fl": safe_round(r.forecast_low, 1),
                "al": safe_round(r.actual_low, 1),
                "cl": safe_round(r.clim_low, 1),
                "ala": safe_round(r.actual_low_aligned, 1),
                "cla": safe_round(r.clim_low_aligned, 1),
                "cmh": bool(r.is_common_high),
                "cml": bool(r.is_common_low),
            }
        )

    # 2. Metrics by lead day (0..10 and pooled '0-5') for high, low_aligned, low_raw,
    #    in both 'all' and 'common' cohorts
    metric_specs = {
        "high": ("forecast_high", "actual_high", "clim_high", "is_common_high"),
        "low_aligned": (
            "forecast_low",
            "actual_low_aligned",
            "clim_low_aligned",
            "is_common_low",
        ),
        "low_raw": ("forecast_low", "actual_low", "clim_low", "is_common_low"),
    }

    by_lead = {m: {"all": {}, "common": {}} for m in metric_specs}
    persistence_by_lead = {m: {} for m in metric_specs}

    for m_key, (fcol, acol, ccol, cmcol) in metric_specs.items():
        for cohort in ["all", "common"]:
            df_c = pv if cohort == "all" else pv[pv[cmcol]]
            for prov in PROVIDERS:
                by_lead[m_key][cohort][prov] = {}
                sp = df_c[df_c["source"] == prov]
                for ld in range(11):
                    g = sp[sp["lead_days"] == ld]
                    res = compute_full_metrics(g[fcol], g[acol], g[ccol])
                    if res:
                        by_lead[m_key][cohort][prov][str(ld)] = res
                # Pooled 0-5
                g05 = sp[sp["lead_days"] <= 5]
                res05 = compute_full_metrics(g05[fcol], g05[acol], g05[ccol])
                if res05:
                    by_lead[m_key][cohort][prov]["0-5"] = res05
                # Pooled 6-10
                g610 = sp[sp["lead_days"] >= 6]
                res610 = compute_full_metrics(g610[fcol], g610[acol], g610[ccol])
                if res610:
                    by_lead[m_key][cohort][prov]["6-10"] = res610

        # Persistence baseline per lead day (deduplicated by target_date, lead_days)
        pcol = "persist_high" if m_key == "high" else "persist_low"
        dedup = pv[["target_date", "lead_days", pcol, acol, ccol]].drop_duplicates(
            ["target_date", "lead_days"]
        )
        for ld in range(11):
            g = dedup[dedup["lead_days"] == ld]
            res = compute_full_metrics(g[pcol], g[acol], g[ccol])
            if res:
                persistence_by_lead[m_key][str(ld)] = res

    # 3. Balanced Executive Summary Tables with Wilcoxon p-values & Ensemble Mean
    def build_summary_block(m_key, ld_min, ld_max, req_provs):
        fcol, acol, ccol, _ = metric_specs[m_key]
        sub = pv[
            (pv["lead_days"] >= ld_min)
            & (pv["lead_days"] <= ld_max)
            & (pv["source"].isin(req_provs))
            & pv[fcol].notna()
            & pv[acol].notna()
            & pv[ccol].notna()
        ].copy()
        counts = sub.groupby(["target_date", "lead_days"])["source"].nunique()
        common_idx = counts[counts == len(req_provs)].index
        sub_c = sub.set_index(["target_date", "lead_days"]).loc[common_idx].reset_index()

        rows = []
        err_map = {}
        for p in req_provs:
            g = sub_c[sub_c["source"] == p].sort_values(["target_date", "lead_days"])
            res = compute_full_metrics(g[fcol], g[acol], g[ccol])
            if res:
                res["source"] = p
                res["label"] = PROVIDER_META[p]["label"]
                res["color"] = PROVIDER_META[p]["color"]
                res["is_baseline"] = False
                rows.append(res)
                err_map[p] = np.abs(g[fcol].values - g[acol].values)

        # Determine leader by lowest MAE
        rows.sort(key=lambda x: x["mae"])
        leader_src = rows[0]["source"] if rows else None

        # Compute Wilcoxon signed-rank p-value vs leader
        for r in rows:
            if r["source"] == leader_src:
                r["p_vs_leader"] = None
                r["sig_label"] = "Leader"
            else:
                diff = err_map[r["source"]] - err_map[leader_src]
                if np.all(diff == 0):
                    pval = 1.0
                else:
                    _, pval = stats.wilcoxon(err_map[r["source"]], err_map[leader_src])
                r["p_vs_leader"] = safe_round(pval, 5)
                if pval < 0.001:
                    r["sig_label"] = "p < 0.001 ***"
                elif pval < 0.01:
                    r["sig_label"] = f"p = {pval:.3f} **"
                elif pval < 0.05:
                    r["sig_label"] = f"p = {pval:.3f} *"
                else:
                    r["sig_label"] = f"p = {pval:.2f} (ns)"

        # Ensemble Mean baseline
        ens = (
            sub_c.groupby(["target_date", "lead_days"])
            .agg(f=(fcol, "mean"), a=(acol, "first"), c=(ccol, "first"))
            .reset_index()
        )
        ens_res = compute_full_metrics(ens["f"], ens["a"], ens["c"])
        if ens_res:
            ens_res["source"] = "ensemble"
            ens_res["label"] = f"{len(req_provs)}-Provider Ensemble"
            ens_res["color"] = "#e2e8f0"
            ens_res["is_baseline"] = True
            ens_res["sig_label"] = "Reference"
            rows.append(ens_res)

        # Climatology baseline
        clim_res = compute_full_metrics(ens["c"], ens["a"], ens["c"])
        if clim_res:
            clim_res["source"] = "climatology"
            clim_res["label"] = "30-Yr Climatology"
            clim_res["color"] = "#94a3b8"
            clim_res["is_baseline"] = True
            clim_res["msss"] = 0.0
            clim_res["sig_label"] = "Baseline"
            rows.append(clim_res)

        return {"n_pairs": int(len(common_idx)), "leader": leader_src, "rows": rows}

    summary_tables = {
        "high_0_5": build_summary_block("high", 0, 5, PROVIDERS),
        "high_6_10": build_summary_block(
            "high", 6, 10, ["accuweather", "weather_com", "weather_tool"]
        ),
        "low_aligned_0_5": build_summary_block("low_aligned", 0, 5, PROVIDERS),
        "low_aligned_6_10": build_summary_block(
            "low_aligned", 6, 10, ["accuweather", "weather_com", "weather_tool"]
        ),
        "low_raw_0_5": build_summary_block("low_raw", 0, 5, PROVIDERS),
    }

    # 4. Monthly Regime Drift (High Temp, Lead Days 0-3 pooled)
    months = sorted(pv["month"].unique().tolist())
    monthly_drift = {"months": months, "mae": {}, "bias": {}, "n": {}}
    sub03 = pv[(pv["lead_days"] <= 3) & pv["forecast_high"].notna()]
    for p in PROVIDERS:
        monthly_drift["mae"][p] = []
        monthly_drift["bias"][p] = []
        monthly_drift["n"][p] = []
        for m in months:
            g = sub03[(sub03["source"] == p) & (sub03["month"] == m)]
            if len(g) >= 3:
                e = g["forecast_high"].values - g["actual_high"].values
                monthly_drift["mae"][p].append(safe_round(np.mean(np.abs(e)), 2))
                monthly_drift["bias"][p].append(safe_round(np.mean(e), 2))
                monthly_drift["n"][p].append(int(len(g)))
            else:
                monthly_drift["mae"][p].append(None)
                monthly_drift["bias"][p].append(None)
                monthly_drift["n"][p].append(int(len(g)))

    # 5. Overnight Low Alignment Diagnostic Table (Lead Days 0-3)
    low_diag = []
    for ld in [0, 1, 2, 3]:
        row = {"lead_day": ld, "providers": {}}
        for p in PROVIDERS:
            g = pv[(pv["lead_days"] == ld) & (pv["source"] == p)].dropna(
                subset=["forecast_low", "actual_low", "actual_low_next"]
            )
            if len(g) >= 5:
                m_t = float(np.mean(np.abs(g["forecast_low"] - g["actual_low"])))
                m_t1 = float(np.mean(np.abs(g["forecast_low"] - g["actual_low_next"])))
                row["providers"][p] = {
                    "mae_t": round(m_t, 2),
                    "mae_t1": round(m_t1, 2),
                    "shifted": bool(m_t1 < m_t - 0.15),
                }
        low_diag.append(row)

    return {
        "meta": {
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "csv_name": os.path.basename(csv_path),
            "total_pairs": int(len(pv)),
            "unique_days": int(pv["target_date"].nunique()),
            "date_start": str(pv["target_date"].min()),
            "date_end": str(pv["target_date"].max()),
            "providers": PROVIDERS,
            "provider_meta": PROVIDER_META,
        },
        "summary_tables": summary_tables,
        "by_lead": by_lead,
        "persistence_by_lead": persistence_by_lead,
        "monthly_drift": monthly_drift,
        "low_diag": low_diag,
        "points": points,
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Seattle Weather Forecast Calibration Report (Aug–Dec 2026)</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Outfit:wght@500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet" />
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
  <style>
    :root {
      --bg: #080c14;
      --bg-elev: #101726;
      --bg-card: #131c2e;
      --bg-card-hover: #19243b;
      --border: rgba(148, 163, 184, 0.14);
      --border-strong: rgba(148, 163, 184, 0.28);
      --text: #f1f5f9;
      --text-muted: #94a3b8;
      --text-dim: #64748b;
      --accent: #38bdf8;
      --nws: #10b981;
      --wcom: #8b5cf6;
      --wtool: #06b6d4;
      --accu: #f59e0b;
      --danger: #f43f5e;
      --radius: 14px;
      --radius-sm: 8px;
    }

    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.55;
      padding: 2rem 1.5rem 4rem;
      background-image:
        radial-gradient(circle at 12% 8%, rgba(16, 185, 129, 0.07) 0%, transparent 38%),
        radial-gradient(circle at 88% 15%, rgba(139, 92, 246, 0.08) 0%, transparent 40%),
        radial-gradient(circle at 50% 90%, rgba(6, 182, 212, 0.05) 0%, transparent 45%);
      background-attachment: fixed;
    }

    .container {
      max-width: 1380px;
      margin: 0 auto;
      display: flex;
      flex-direction: column;
      gap: 1.75rem;
    }

    /* Header */
    .report-header {
      display: flex;
      justify-content: space-between;
      align-items: flex-end;
      flex-wrap: wrap;
      gap: 1.25rem;
      padding-bottom: 1.25rem;
      border-bottom: 1px solid var(--border);
    }
    .report-header h1 {
      font-family: 'Outfit', sans-serif;
      font-size: 2rem;
      font-weight: 800;
      letter-spacing: -0.02em;
      background: linear-gradient(120deg, #f8fafc 10%, #38bdf8 55%, #10b981 100%);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }
    .report-header .subtitle {
      color: var(--text-muted);
      font-size: 0.95rem;
      margin-top: 0.3rem;
    }
    .meta-pills {
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
    }
    .meta-pill {
      background: rgba(255, 255, 255, 0.04);
      border: 1px solid var(--border);
      padding: 0.35rem 0.75rem;
      border-radius: 999px;
      font-size: 0.78rem;
      color: var(--text-muted);
      font-family: 'JetBrains Mono', monospace;
    }
    .meta-pill strong { color: var(--text); }

    /* KPI Grid */
    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
      gap: 1rem;
    }
    .kpi-card {
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 1.15rem 1.3rem;
      position: relative;
      overflow: hidden;
    }
    .kpi-card::before {
      content: "";
      position: absolute;
      top: 0; left: 0; right: 0;
      height: 3px;
      background: var(--card-accent, var(--accent));
    }
    .kpi-label {
      font-size: 0.75rem;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--text-muted);
      font-weight: 600;
    }
    .kpi-value {
      font-family: 'Outfit', sans-serif;
      font-size: 1.55rem;
      font-weight: 700;
      margin: 0.25rem 0;
      color: var(--text);
    }
    .kpi-sub {
      font-size: 0.82rem;
      color: var(--text-muted);
    }

    /* Cards & Sections */
    .card {
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 1.5rem;
      box-shadow: 0 12px 32px -12px rgba(0, 0, 0, 0.55);
    }
    .section-head {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      flex-wrap: wrap;
      gap: 1rem;
      margin-bottom: 1.15rem;
    }
    .section-head h2 {
      font-family: 'Outfit', sans-serif;
      font-size: 1.35rem;
      font-weight: 700;
      color: var(--text);
    }
    .section-head p {
      color: var(--text-muted);
      font-size: 0.88rem;
      max-width: 780px;
      margin-top: 0.2rem;
    }

    /* Controls & Pills */
    .controls-stack {
      display: flex;
      flex-direction: column;
      gap: 0.9rem;
      background: rgba(8, 12, 20, 0.55);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 1rem 1.15rem;
      margin-bottom: 1.25rem;
    }
    .controls-row {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.75rem 1.25rem;
    }
    .ctrl-group {
      display: flex;
      align-items: center;
      gap: 0.5rem;
      flex-wrap: wrap;
    }
    .ctrl-label {
      font-size: 0.74rem;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      font-weight: 700;
      color: var(--text-dim);
      margin-right: 0.15rem;
    }
    .pill-group {
      display: inline-flex;
      flex-wrap: wrap;
      gap: 0.35rem;
    }
    .pill {
      background: rgba(255, 255, 255, 0.04);
      border: 1px solid var(--border);
      color: var(--text-muted);
      padding: 0.42rem 0.8rem;
      border-radius: 8px;
      font-size: 0.82rem;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.16s ease;
      font-family: 'Inter', sans-serif;
    }
    .pill:hover {
      background: rgba(255, 255, 255, 0.09);
      color: var(--text);
      border-color: var(--border-strong);
    }
    .pill.active {
      background: rgba(56, 189, 248, 0.18);
      border-color: var(--accent);
      color: #ffffff;
      box-shadow: 0 0 14px rgba(56, 189, 248, 0.22);
    }
    .day-pill {
      min-width: 44px;
      text-align: center;
      font-family: 'JetBrains Mono', monospace;
      padding: 0.42rem 0.6rem;
    }
    .day-pill.active {
      background: linear-gradient(135deg, rgba(56, 189, 248, 0.28), rgba(16, 185, 129, 0.24));
      border-color: #38bdf8;
    }

    .provider-chip {
      display: inline-flex;
      align-items: center;
      gap: 0.42rem;
      padding: 0.38rem 0.78rem;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: rgba(255, 255, 255, 0.03);
      color: var(--text-dim);
      font-size: 0.8rem;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.16s ease;
    }
    .provider-chip.active {
      color: var(--text);
      background: rgba(255, 255, 255, 0.07);
    }
    .dot {
      width: 9px;
      height: 9px;
      border-radius: 50%;
      display: inline-block;
    }

    .check-label {
      display: inline-flex;
      align-items: center;
      gap: 0.45rem;
      font-size: 0.82rem;
      color: var(--text-muted);
      cursor: pointer;
      user-select: none;
    }
    .check-label input { accent-color: var(--accent); cursor: pointer; }

    /* Scatter Layout: Plot + Side Stats */
    .scatter-layout {
      display: grid;
      grid-template-columns: minmax(0, 1.55fr) minmax(320px, 1fr);
      gap: 1.25rem;
      align-items: stretch;
    }
    .scatter-box {
      position: relative;
      min-height: 520px;
      background: rgba(8, 12, 20, 0.45);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 0.85rem;
    }
    .stats-sidebar {
      display: flex;
      flex-direction: column;
      gap: 0.75rem;
    }
    .prov-stat-card {
      background: rgba(8, 12, 20, 0.55);
      border: 1px solid var(--border);
      border-left: 4px solid var(--accent);
      border-radius: 10px;
      padding: 0.85rem 1rem;
    }
    .prov-stat-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 0.55rem;
    }
    .prov-stat-title {
      font-family: 'Outfit', sans-serif;
      font-weight: 700;
      font-size: 0.98rem;
      display: flex;
      align-items: center;
      gap: 0.45rem;
    }
    .prov-n {
      font-family: 'JetBrains Mono', monospace;
      font-size: 0.74rem;
      color: var(--text-muted);
      background: rgba(255, 255, 255, 0.05);
      padding: 0.12rem 0.45rem;
      border-radius: 6px;
    }
    .stat-mini-grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 0.45rem 0.6rem;
    }
    .stat-cell {
      background: rgba(255, 255, 255, 0.025);
      border-radius: 6px;
      padding: 0.35rem 0.5rem;
    }
    .stat-cell .k {
      display: block;
      font-size: 0.67rem;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--text-dim);
    }
    .stat-cell .v {
      font-family: 'JetBrains Mono', monospace;
      font-size: 0.86rem;
      font-weight: 600;
      color: var(--text);
    }
    .stat-cell.hi .v { color: #38bdf8; }
    .stat-cell.good .v { color: #34d399; }
    .stat-cell.warn .v { color: #fbbf24; }
    .stat-cell.bad .v { color: #fb7185; }

    /* Tables */
    .table-wrap {
      overflow-x: auto;
      border: 1px solid var(--border);
      border-radius: 10px;
      background: rgba(8, 12, 20, 0.45);
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.86rem;
    }
    th {
      background: rgba(15, 23, 42, 0.95);
      color: var(--text-muted);
      font-size: 0.72rem;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      font-weight: 700;
      padding: 0.8rem 0.85rem;
      text-align: right;
      border-bottom: 1px solid var(--border);
      white-space: nowrap;
    }
    th:first-child, td:first-child { text-align: left; }
    td {
      padding: 0.75rem 0.85rem;
      border-bottom: 1px solid rgba(148, 163, 184, 0.08);
      text-align: right;
      font-family: 'JetBrains Mono', monospace;
      font-size: 0.83rem;
      white-space: nowrap;
    }
    td:first-child, td.text-col {
      font-family: 'Inter', sans-serif;
      font-size: 0.86rem;
    }
    tr.leader-row td {
      background: rgba(16, 185, 129, 0.08);
    }
    tr.baseline-row td {
      background: rgba(148, 163, 184, 0.05);
      color: var(--text-muted);
      font-style: italic;
    }
    .badge {
      display: inline-flex;
      align-items: center;
      gap: 0.25rem;
      padding: 0.18rem 0.55rem;
      border-radius: 999px;
      font-size: 0.73rem;
      font-weight: 600;
      font-family: 'Inter', sans-serif;
    }
    .badge-win { background: rgba(16, 185, 129, 0.2); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.4); }
    .badge-sig { background: rgba(244, 63, 94, 0.15); color: #fda4af; border: 1px solid rgba(244, 63, 94, 0.3); }
    .badge-ns  { background: rgba(148, 163, 184, 0.15); color: #cbd5e1; border: 1px solid rgba(148, 163, 184, 0.3); }
    .badge-ref { background: rgba(56, 189, 248, 0.15); color: #7dd3fc; border: 1px solid rgba(56, 189, 248, 0.3); }

    /* Charts Grid */
    .charts-2col {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 1.5rem;
    }
    .chart-box {
      position: relative;
      height: 360px;
      width: 100%;
    }

    /* Callouts & Insights */
    .insights-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
      gap: 1rem;
    }
    .insight-card {
      background: rgba(8, 12, 20, 0.55);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 1.05rem 1.2rem;
    }
    .insight-card h4 {
      font-family: 'Outfit', sans-serif;
      font-size: 1rem;
      margin-bottom: 0.45rem;
      color: #f8fafc;
    }
    .insight-card p {
      font-size: 0.85rem;
      color: var(--text-muted);
      line-height: 1.6;
    }
    .insight-card strong { color: var(--text); }

    .callout-warn {
      background: rgba(245, 158, 11, 0.08);
      border: 1px solid rgba(245, 158, 11, 0.35);
      border-left: 4px solid #f59e0b;
      border-radius: 10px;
      padding: 1rem 1.2rem;
      margin-top: 1rem;
      font-size: 0.86rem;
      color: #fde68a;
    }
    .callout-warn strong { color: #ffffff; }

    @media (max-width: 1050px) {
      .scatter-layout { grid-template-columns: 1fr; }
      .charts-2col { grid-template-columns: 1fr; }
    }
    @media (max-width: 640px) {
      body { padding: 1rem 0.75rem 3rem; }
      .stat-mini-grid { grid-template-columns: repeat(2, 1fr); }
    }
  </style>
</head>
<body>
  <div class="container">
    <!-- HEADER -->
    <header class="report-header">
      <div>
        <h1>Seattle Weather Forecast Calibration Report</h1>
        <p class="subtitle">Comprehensive multi-provider accuracy, calibration slope, bias decomposition &amp; skill analysis</p>
      </div>
      <div class="meta-pills" id="meta-pills"></div>
    </header>

    <!-- EXECUTIVE KPI CARDS -->
    <section class="kpi-grid">
      <div class="kpi-card" style="--card-accent: #10b981;">
        <div class="kpi-label">Short–Medium Range Winner (Days 0–5)</div>
        <div class="kpi-value" style="color: #34d399;">NWS</div>
        <div class="kpi-sub">Balanced High MAE <strong>1.93°F</strong> · RMSE 2.40°F · MSSS 0.732 (statistically significant vs. all 3 rivals, p &lt; 0.05)</div>
      </div>
      <div class="kpi-card" style="--card-accent: #06b6d4;">
        <div class="kpi-label">Extended Range Winner (Days 6–10)</div>
        <div class="kpi-value" style="color: #22d3ee;">Weather Tool</div>
        <div class="kpi-sub">Balanced High MAE <strong>2.88°F</strong> (vs. Weather.com 2.96°F, p = 0.002; AccuWeather 3.37°F). NWS stops at Day 6.</div>
      </div>
      <div class="kpi-card" style="--card-accent: #f59e0b;">
        <div class="kpi-label">AccuWeather Calibration Paradox</div>
        <div class="kpi-value" style="color: #fbbf24;">36.6% Bias² Share</div>
        <div class="kpi-sub">Raw RMSE 2.89°F drops to <strong>2.30°F</strong> if its +1.75°F warm bias is subtracted — beating Weather.com (2.36°F)!</div>
      </div>
      <div class="kpi-card" style="--card-accent: #8b5cf6;">
        <div class="kpi-label">Best Overall Skill (Days 0–5)</div>
        <div class="kpi-value" style="color: #c4b5fd;">4-Provider Ensemble</div>
        <div class="kpi-sub">Simple average achieves lowest RMSE (<strong>2.39°F</strong>), highest Anomaly R (<strong>0.885</strong>) &amp; highest MSSS (<strong>0.734</strong>).</div>
      </div>
    </section>

    <!-- SECTION 1: EXECUTIVE SUMMARY & WINNER TABLE -->
    <section class="card">
      <div class="section-head">
        <div>
          <h2>1. Executive Summary Table — Which Predictor Performs Best?</h2>
          <p>
            Strict apples-to-apples comparison restricted to <strong>balanced common dates</strong> where all providers issued forecasts simultaneously.
            Paired Wilcoxon signed-rank tests evaluate whether each provider's absolute error differs significantly from the category leader.
          </p>
        </div>
        <div class="pill-group" id="summary-tab-pills">
          <button class="pill active" data-key="high_0_5">☀️ Highs · Days 0–5 (All 4)</button>
          <button class="pill" data-key="high_6_10">☀️ Highs · Days 6–10 (No NWS)</button>
          <button class="pill" data-key="low_aligned_0_5">🌙 Lows (Aligned +1d) · Days 0–5</button>
          <button class="pill" data-key="low_aligned_6_10">🌙 Lows (Aligned +1d) · Days 6–10</button>
          <button class="pill" data-key="low_raw_0_5">🌙 Lows (Raw Date) · Days 0–5</button>
        </div>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Predictor</th>
              <th>Pairs (N)</th>
              <th>MAE (°F)</th>
              <th>RMSE (°F)</th>
              <th>Unbiased RMSE</th>
              <th>Mean Bias</th>
              <th>Slope (β)</th>
              <th>Anom R (ACC)</th>
              <th>Raw R</th>
              <th>MSSS Skill</th>
              <th>≤ 2°F Hit</th>
              <th>Bias² % MSE</th>
              <th>vs. Leader</th>
            </tr>
          </thead>
          <tbody id="summary-tbody"></tbody>
        </table>
      </div>
      <div class="callout-warn" id="summary-note"></div>
    </section>

    <!-- SECTION 2: INTERACTIVE CALIBRATION SCATTERPLOT -->
    <section class="card">
      <div class="section-head">
        <div>
          <h2>2. Interactive Calibration Scatterplot by Lead Day (0–10 Days Out)</h2>
          <p>
            Click any prediction lead day below to inspect how tightly each predictor tracks reality.
            The dashed white diagonal is <strong>perfect calibration (y = x, slope β = 1.0)</strong>. Solid colored lines show each provider's OLS calibration fit.
            In <strong>Anomaly Mode</strong>, seasonal drift is removed so (0, 0) is the 30-year climatological normal.
          </p>
        </div>
      </div>

      <div class="controls-stack">
        <!-- Row 1: Clickable Lead Day Pills -->
        <div class="controls-row">
          <div class="ctrl-group">
            <span class="ctrl-label">Lead Time:</span>
            <div class="pill-group" id="lead-day-pills"></div>
          </div>
        </div>

        <!-- Row 2: Metric, Space, Cohort -->
        <div class="controls-row">
          <div class="ctrl-group">
            <span class="ctrl-label">Space:</span>
            <div class="pill-group" id="space-pills">
              <button class="pill active" data-space="anomaly">📈 Anomaly vs. Normal (ACC)</button>
              <button class="pill" data-space="absolute">🌡️ Absolute Temp (°F)</button>
            </div>
          </div>
          <div class="ctrl-group">
            <span class="ctrl-label">Metric:</span>
            <div class="pill-group" id="metric-pills">
              <button class="pill active" data-metric="high">☀️ High Temp</button>
              <button class="pill" data-metric="low_aligned">🌙 Low (Overnight-Aligned)</button>
              <button class="pill" data-metric="low_raw">🌙 Low (Raw Calendar Day)</button>
            </div>
          </div>
          <div class="ctrl-group">
            <span class="ctrl-label">Sample:</span>
            <div class="pill-group" id="cohort-pills">
              <button class="pill active" data-cohort="all">All Available</button>
              <button class="pill" data-cohort="common">Balanced Common Dates</button>
            </div>
          </div>
        </div>

        <!-- Row 3: Providers & Overlays -->
        <div class="controls-row">
          <div class="ctrl-group">
            <span class="ctrl-label">Predictors:</span>
            <div class="pill-group" id="provider-chips"></div>
          </div>
          <div class="ctrl-group" style="margin-left: auto;">
            <label class="check-label">
              <input type="checkbox" id="chk-trendlines" checked />
              <span>OLS Calibration Fit Lines (β)</span>
            </label>
            <label class="check-label">
              <input type="checkbox" id="chk-bands" checked />
              <span>±3°F Tolerance Band</span>
            </label>
          </div>
        </div>
      </div>

      <div class="scatter-layout">
        <div class="scatter-box">
          <canvas id="scatter-canvas"></canvas>
        </div>
        <div class="stats-sidebar" id="scatter-stats-sidebar"></div>
      </div>
    </section>

    <!-- SECTION 3: DEGRADATION & CALIBRATION CURVES -->
    <section class="charts-2col">
      <div class="card">
        <div class="section-head">
          <div>
            <h2>3. Skill &amp; Error Degradation (0–10 Days)</h2>
            <p>Track how accuracy and skill decay with forecast horizon. Notice how <strong>Raw R</strong> stays deceptively high (~0.85–0.90) at Day 10 even as <strong>Anomaly R</strong> and <strong>MSSS</strong> collapse.</p>
          </div>
          <div class="pill-group" id="deg-metric-pills">
            <button class="pill active" data-deg="mae">MAE</button>
            <button class="pill" data-deg="rmse">RMSE</button>
            <button class="pill" data-deg="msss">MSSS Skill</button>
            <button class="pill" data-deg="r_anom">Anomaly R</button>
            <button class="pill" data-deg="r_raw">Raw R</button>
          </div>
        </div>
        <div class="chart-box"><canvas id="degradation-canvas"></canvas></div>
      </div>

      <div class="card">
        <div class="section-head">
          <div>
            <h2>4. Calibration Slope (β) &amp; Mean Bias vs. Lead Day</h2>
            <p>Toggle between <strong>Calibration Slope</strong> (ideal = 1.0; &lt; 1.0 signals overconfident swings) and <strong>Mean Directional Bias</strong> (ideal = 0.0°F; positive = too warm).</p>
          </div>
          <div class="pill-group" id="cal-curve-pills">
            <button class="pill active" data-cal="slope_anom">Anomaly Slope (β)</button>
            <button class="pill" data-cal="bias">Mean Bias (°F)</button>
            <button class="pill" data-cal="ubrmse">Unbiased RMSE</button>
          </div>
        </div>
        <div class="chart-box"><canvas id="cal-curve-canvas"></canvas></div>
      </div>
    </section>

    <!-- SECTION 4: MURPHY MSE DECOMPOSITION & MONTHLY DRIFT -->
    <section class="charts-2col">
      <div class="card">
        <div class="section-head">
          <div>
            <h2>5. Murphy MSE Decomposition (Days 0–5 Balanced Highs)</h2>
            <p>Splits Mean Squared Error into <strong>Fixable Bias²</strong>, <strong>Calibration Slope Error</strong>, and <strong>Irreducible Random Variance</strong>. Reveals why AccuWeather lags solely due to a fixable warm offset.</p>
          </div>
        </div>
        <div class="chart-box"><canvas id="murphy-canvas"></canvas></div>
      </div>

      <div class="card">
        <div class="section-head">
          <div>
            <h2>6. Seasonal Regime Drift (Aug → Dec 2026)</h2>
            <p>Pooled Days 0–3 High temperature accuracy &amp; bias by month. Seattle's overcast winter cuts MAE nearly in half (NWS hits <strong>1.00°F MAE</strong> in December!).</p>
          </div>
          <div class="pill-group" id="monthly-pills">
            <button class="pill active" data-monthly="mae">Monthly MAE</button>
            <button class="pill" data-monthly="bias">Monthly Bias</button>
          </div>
        </div>
        <div class="chart-box"><canvas id="monthly-canvas"></canvas></div>
      </div>
    </section>

    <!-- SECTION 5: KEY FINDINGS & DATA QUALITY DIAGNOSTICS -->
    <section class="card">
      <div class="section-head">
        <div>
          <h2>7. Key Analytical Takeaways &amp; Data Quality Forensic Notes</h2>
          <p>Critical statistical and methodological findings from auditing all 4,685 verified forecast-actual pairs.</p>
        </div>
      </div>
      <div class="insights-grid">
        <div class="insight-card">
          <h4>1. Why NWS Wins Short-to-Medium Range (Days 0–5)</h4>
          <p>
            On balanced Days 0–5 highs (N = 504 pairs), <strong>NWS leads with 1.93°F MAE and 0.732 MSSS</strong>, beating Weather.com (2.03°F, p = 0.035), Weather Tool (2.03°F, p = 0.043), and AccuWeather (2.32°F, p &lt; 10⁻⁸). Its anomaly calibration slope is nearly textbook-perfect at Day 0–2 (β = 0.998–1.007). However, NWS does not issue Days 7–10 outlooks.
          </p>
        </div>
        <div class="insight-card">
          <h4>2. The AccuWeather Calibration Paradox</h4>
          <p>
            AccuWeather ranks 4th in raw accuracy on Days 0–5 highs (RMSE 2.89°F), but <strong>36.6% of its squared error is pure constant warm bias (+1.75°F)</strong>. Removing that fixed offset drops its unbiased RMSE to <strong>2.30°F</strong> — outperforming Weather.com (2.36°F) and Weather Tool (2.33°F). AccuWeather tracks weather changes well; its baseline is just ~1.8°F too hot.
          </p>
        </div>
        <div class="insight-card">
          <h4>3. Raw R vs. Anomaly R (The Seasonal Drift Trap)</h4>
          <p>
            Across Aug–Dec, Seattle highs fall from 86°F to 37°F. Because every model knows winter is colder than August, <strong>Day 10 Raw R still looks impressive (0.85–0.90)</strong>! Yet Day 10 <strong>Anomaly R drops to 0.27–0.31</strong>, Anomaly Slope collapses to <strong>0.50–0.56</strong> (extreme overconfidence), and AccuWeather's MSSS turns negative (<strong>−0.084</strong>, worse than 30-year climatology).
          </p>
        </div>
        <div class="insight-card">
          <h4>4. Forensic Discovery: The Overnight Low (+1d) Shift</h4>
          <p>
            Commercial apps (Weather.com, Weather Tool, AccuWeather) and NWS Days 1+ report <strong>"Tonight's Low"</strong> (occurring before dawn on <em>target_date + 1</em>), whereas Open-Meteo's actual low is the calendar-day minimum (morning of <em>target_date</em>). Aligning to <em>t+1</em> slashes Day 0 commercial Low MAE from <strong>2.63–2.96°F down to 1.59–1.67°F</strong>! Use the Low toggle above to compare both.
          </p>
        </div>
      </div>

      <div style="margin-top: 1.25rem;">
        <h3 style="font-family:'Outfit',sans-serif; font-size:1rem; margin-bottom:0.6rem; color:#cbd5e1;">Forensic Proof: Overnight Low MAE vs. Calendar Day (t) vs. Next Morning (t+1)</h3>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Lead Day</th>
                <th>NWS MAE(t) → MAE(t+1)</th>
                <th>Weather.com MAE(t) → MAE(t+1)</th>
                <th>Weather Tool MAE(t) → MAE(t+1)</th>
                <th>AccuWeather MAE(t) → MAE(t+1)</th>
              </tr>
            </thead>
            <tbody id="low-diag-tbody"></tbody>
          </table>
        </div>
      </div>
    </section>
  </div>

  <script>
    const REPORT_DATA = __REPORT_DATA_JSON__;
  </script>
  <script>
    const state = {
      summaryKey: 'high_0_5',
      leadDay: '0',          // '0'..'10' or '0-5'
      space: 'anomaly',      // 'anomaly' | 'absolute'
      metric: 'high',        // 'high' | 'low_aligned' | 'low_raw'
      cohort: 'all',         // 'all' | 'common'
      showTrendlines: true,
      showBands: true,
      degMetric: 'mae',
      calMetric: 'slope_anom',
      monthlyMetric: 'mae',
      activeProviders: {
        nws: true,
        weather_com: true,
        weather_tool: true,
        accuweather: true
      }
    };

    const charts = {
      scatter: null,
      degradation: null,
      calCurve: null,
      murphy: null,
      monthly: null
    };

    const P_META = REPORT_DATA.meta.provider_meta;
    const PROVIDERS = REPORT_DATA.meta.providers;

    function fmt(v, d = 2, sign = false) {
      if (v === null || v === undefined || Number.isNaN(v)) return '—';
      const s = sign && v > 0 ? '+' : '';
      return s + Number(v).toFixed(d);
    }

    function initHeader() {
      const m = REPORT_DATA.meta;
      document.getElementById('meta-pills').innerHTML = `
        <span class="meta-pill">Window: <strong>${m.date_start} → ${m.date_end}</strong> (${m.unique_days}d)</span>
        <span class="meta-pill">Verified Pairs: <strong>${m.total_pairs.toLocaleString()}</strong></span>
        <span class="meta-pill">Providers: <strong>4</strong></span>
      `;
    }

    function initControls() {
      // Lead day pills: 0..10 + 0-5 pooled
      const dayContainer = document.getElementById('lead-day-pills');
      const dayOptions = [...Array(11).keys()].map(i => ({ val: String(i), label: `${i}d` }));
      dayOptions.push({ val: '0-5', label: '0–5d' });
      dayContainer.innerHTML = dayOptions.map(o =>
        `<button class="pill day-pill ${o.val === state.leadDay ? 'active' : ''}" data-day="${o.val}">${o.label}</button>`
      ).join('');
      dayContainer.querySelectorAll('.pill').forEach(btn => {
        btn.addEventListener('click', () => {
          dayContainer.querySelectorAll('.pill').forEach(b => b.classList.remove('active'));
          btn.classList.add('active');
          state.leadDay = btn.dataset.day;
          renderScatter();
        });
      });

      // Provider chips
      const chipContainer = document.getElementById('provider-chips');
      chipContainer.innerHTML = PROVIDERS.map(p => {
        const pm = P_META[p];
        return `<button class="provider-chip active" data-prov="${p}" style="border-color:${pm.color};">
          <span class="dot" style="background:${pm.color};"></span>${pm.label}
        </button>`;
      }).join('');
      chipContainer.querySelectorAll('.provider-chip').forEach(btn => {
        btn.addEventListener('click', () => {
          const p = btn.dataset.prov;
          state.activeProviders[p] = !state.activeProviders[p];
          btn.classList.toggle('active', state.activeProviders[p]);
          btn.style.borderColor = state.activeProviders[p] ? P_META[p].color : 'var(--border)';
          renderScatter();
          renderDegradation();
          renderCalCurve();
        });
      });

      // Summary tabs
      document.querySelectorAll('#summary-tab-pills .pill').forEach(btn => {
        btn.addEventListener('click', () => {
          document.querySelectorAll('#summary-tab-pills .pill').forEach(b => b.classList.remove('active'));
          btn.classList.add('active');
          state.summaryKey = btn.dataset.key;
          renderSummaryTable();
        });
      });

      // Space pills
      document.querySelectorAll('#space-pills .pill').forEach(btn => {
        btn.addEventListener('click', () => {
          document.querySelectorAll('#space-pills .pill').forEach(b => b.classList.remove('active'));
          btn.classList.add('active');
          state.space = btn.dataset.space;
          renderScatter();
        });
      });

      // Metric pills
      document.querySelectorAll('#metric-pills .pill').forEach(btn => {
        btn.addEventListener('click', () => {
          document.querySelectorAll('#metric-pills .pill').forEach(b => b.classList.remove('active'));
          btn.classList.add('active');
          state.metric = btn.dataset.metric;
          renderScatter();
          renderDegradation();
          renderCalCurve();
        });
      });

      // Cohort pills
      document.querySelectorAll('#cohort-pills .pill').forEach(btn => {
        btn.addEventListener('click', () => {
          document.querySelectorAll('#cohort-pills .pill').forEach(b => b.classList.remove('active'));
          btn.classList.add('active');
          state.cohort = btn.dataset.cohort;
          renderScatter();
          renderDegradation();
          renderCalCurve();
        });
      });

      // Checkboxes
      document.getElementById('chk-trendlines').addEventListener('change', e => {
        state.showTrendlines = e.target.checked;
        renderScatter();
      });
      document.getElementById('chk-bands').addEventListener('change', e => {
        state.showBands = e.target.checked;
        renderScatter();
      });

      // Degradation metric pills
      document.querySelectorAll('#deg-metric-pills .pill').forEach(btn => {
        btn.addEventListener('click', () => {
          document.querySelectorAll('#deg-metric-pills .pill').forEach(b => b.classList.remove('active'));
          btn.classList.add('active');
          state.degMetric = btn.dataset.deg;
          renderDegradation();
        });
      });

      // Calibration curve pills
      document.querySelectorAll('#cal-curve-pills .pill').forEach(btn => {
        btn.addEventListener('click', () => {
          document.querySelectorAll('#cal-curve-pills .pill').forEach(b => b.classList.remove('active'));
          btn.classList.add('active');
          state.calMetric = btn.dataset.cal;
          renderCalCurve();
        });
      });

      // Monthly pills
      document.querySelectorAll('#monthly-pills .pill').forEach(btn => {
        btn.addEventListener('click', () => {
          document.querySelectorAll('#monthly-pills .pill').forEach(b => b.classList.remove('active'));
          btn.classList.add('active');
          state.monthlyMetric = btn.dataset.monthly;
          renderMonthly();
        });
      });
    }

    function renderSummaryTable() {
      const block = REPORT_DATA.summary_tables[state.summaryKey];
      const tbody = document.getElementById('summary-tbody');
      const noteEl = document.getElementById('summary-note');
      if (!block) return;

      tbody.innerHTML = block.rows.map(r => {
        const isLeader = !r.is_baseline && r.source === block.leader;
        const rowCls = isLeader ? 'leader-row' : (r.is_baseline ? 'baseline-row' : '');
        let badge = '';
        if (isLeader) {
          badge = `<span class="badge badge-win">🏆 Best Performer</span>`;
        } else if (r.is_baseline) {
          badge = `<span class="badge badge-ref">${r.sig_label}</span>`;
        } else if (r.p_vs_leader !== null && r.p_vs_leader < 0.05) {
          badge = `<span class="badge badge-sig">${r.sig_label}</span>`;
        } else {
          badge = `<span class="badge badge-ns">${r.sig_label}</span>`;
        }

        const msssColor = r.msss !== null && r.msss < 0 ? 'color:#fb7185;' : (r.msss >= 0.7 ? 'color:#34d399;' : '');
        const biasColor = Math.abs(r.bias) >= 1.2 ? 'color:#fbbf24;' : '';
        return `
          <tr class="${rowCls}">
            <td><span class="dot" style="background:${r.color}; margin-right:8px;"></span><strong>${r.label}</strong></td>
            <td>${r.n}</td>
            <td><strong>${fmt(r.mae, 2)}</strong></td>
            <td>${fmt(r.rmse, 2)}</td>
            <td>${fmt(r.ubrmse, 2)}</td>
            <td style="${biasColor}">${fmt(r.bias, 2, true)}°</td>
            <td>${fmt(r.slope_anom, 3)}</td>
            <td>${fmt(r.r_anom, 3)}</td>
            <td>${fmt(r.r_raw, 3)}</td>
            <td style="${msssColor}">${fmt(r.msss, 3)}</td>
            <td>${fmt(r.hit_2, 1)}%</td>
            <td>${fmt(r.bias_share, 1)}%</td>
            <td class="text-col">${badge}</td>
          </tr>
        `;
      }).join('');

      const notes = {
        high_0_5: `<strong>Verdict (Days 0–5 Highs, N = ${block.n_pairs} balanced pairs):</strong> <strong>NWS</strong> is the statistically significant #1 individual predictor (MAE 1.93°F, MSSS 0.732). Averaging all 4 providers (<strong>Ensemble</strong>) matches/edges NWS in RMSE (2.39°F) and achieves the highest Anomaly R (0.885).`,
        high_6_10: `<strong>Verdict (Days 6–10 Highs, N = ${block.n_pairs} balanced pairs):</strong> NWS does not publish beyond Day 6. Among the 10-day providers, <strong>Weather Tool</strong> (MAE 2.88°F) edges Weather.com (2.96°F, p = 0.002), while both clearly outperform AccuWeather (3.37°F, p &lt; 0.001).`,
        low_aligned_0_5: `<strong>Verdict (Days 0–5 Overnight-Aligned Lows, N = ${block.n_pairs} balanced pairs):</strong> Once commercial "tonight's low" forecasts are properly aligned to next-morning actual minimums, all 4 providers tighten dramatically (~1.6–1.9°F MAE), with <strong>Weather Tool / Weather.com / NWS</strong> neck-and-neck.`,
        low_aligned_6_10: `<strong>Verdict (Days 6–10 Overnight-Aligned Lows, N = ${block.n_pairs} balanced pairs):</strong> <strong>Weather Tool</strong> leads extended-range overnight lows, closely followed by Weather.com, with AccuWeather trailing due to a cool bias.`,
        low_raw_0_5: `<strong>Caveat (Raw Calendar-Day Lows):</strong> Comparing raw same-date lows penalizes commercial apps because they forecast tonight's low (which occurs tomorrow morning), whereas NWS Day 0 reflects this morning's low. Use the <em>Overnight-Aligned</em> tab for a fair comparison.`
      };
      noteEl.innerHTML = notes[state.summaryKey] || '';
    }

    function getPointCoords(p) {
      let f, a, c, isCommon;
      if (state.metric === 'high') {
        f = p.fh; a = p.ah; c = p.ch; isCommon = p.cmh;
      } else if (state.metric === 'low_aligned') {
        f = p.fl; a = p.ala; c = p.cla; isCommon = p.cml;
      } else {
        f = p.fl; a = p.al; c = p.cl; isCommon = p.cml;
      }
      if (f === null || a === null || c === null) return null;
      if (state.cohort === 'common' && !isCommon) return null;
      const x = state.space === 'anomaly' ? +(f - c).toFixed(2) : f;
      const y = state.space === 'anomaly' ? +(a - c).toFixed(2) : a;
      return { x, y, f, a, c, td: p.td, cd: p.cd, ld: p.ld, s: p.s };
    }

    function renderScatter() {
      const isAnom = state.space === 'anomaly';
      const filtered = [];
      for (const p of REPORT_DATA.points) {
        if (!state.activeProviders[p.s]) continue;
        if (state.leadDay === '0-5') {
          if (p.ld > 5) continue;
        } else {
          if (String(p.ld) !== state.leadDay) continue;
        }
        const pt = getPointCoords(p);
        if (pt) filtered.push(pt);
      }

      // Compute square bounds
      let minV, maxV;
      if (isAnom) {
        let maxAbs = 8;
        for (const pt of filtered) {
          maxAbs = Math.max(maxAbs, Math.abs(pt.x), Math.abs(pt.y));
        }
        const b = Math.ceil(maxAbs + 2);
        minV = -b; maxV = b;
      } else {
        if (filtered.length > 0) {
          let lo = Infinity, hi = -Infinity;
          for (const pt of filtered) {
            lo = Math.min(lo, pt.x, pt.y);
            hi = Math.max(hi, pt.x, pt.y);
          }
          minV = Math.floor(lo - 4);
          maxV = Math.ceil(hi + 4);
        } else {
          minV = 30; maxV = 90;
        }
      }

      const datasets = [];
      // Perfect calibration y = x
      datasets.push({
        type: 'line',
        label: 'Perfect Forecast (y = x)',
        data: [{ x: minV, y: minV }, { x: maxV, y: maxV }],
        borderColor: 'rgba(241, 245, 249, 0.55)',
        borderDash: [6, 6],
        borderWidth: 2,
        pointRadius: 0,
        order: 20
      });

      if (state.showBands) {
        for (const offset of [3, -3]) {
          datasets.push({
            type: 'line',
            label: `±3°F Band`,
            data: [{ x: minV, y: minV + offset }, { x: maxV, y: maxV + offset }],
            borderColor: 'rgba(148, 163, 184, 0.16)',
            borderDash: [3, 4],
            borderWidth: 1,
            pointRadius: 0,
            order: 21
          });
        }
      }

      if (isAnom) {
        datasets.push({
          type: 'line', label: 'Normal (0)',
          data: [{ x: minV, y: 0 }, { x: maxV, y: 0 }],
          borderColor: 'rgba(251, 191, 36, 0.28)', borderDash: [3, 3], borderWidth: 1.2, pointRadius: 0, order: 22
        });
        datasets.push({
          type: 'line', label: 'Normal (0) V',
          data: [{ x: 0, y: minV }, { x: 0, y: maxV }],
          borderColor: 'rgba(251, 191, 36, 0.28)', borderDash: [3, 3], borderWidth: 1.2, pointRadius: 0, order: 22
        });
      }

      // Per-provider points + OLS trendline
      const mByLead = REPORT_DATA.by_lead[state.metric][state.cohort];
      for (const prov of PROVIDERS) {
        if (!state.activeProviders[prov]) continue;
        const pm = P_META[prov];
        const pts = filtered.filter(pt => pt.s === prov);
        datasets.push({
          type: 'scatter',
          label: pm.label,
          data: pts,
          backgroundColor: pm.bg,
          borderColor: pm.color,
          borderWidth: 1.2,
          pointRadius: state.leadDay === '0-5' ? 3.2 : 5,
          pointHoverRadius: 7.5,
          order: 5
        });

        const st = mByLead[prov]?.[state.leadDay];
        if (state.showTrendlines && st && pts.length >= 3) {
          const slope = isAnom ? st.slope_anom : st.slope_raw;
          const intercept = isAnom ? st.int_anom : st.int_raw;
          if (slope !== null && intercept !== null) {
            const xs = pts.map(q => q.x);
            const x1 = Math.min(...xs);
            const x2 = Math.max(...xs);
            datasets.push({
              type: 'line',
              label: `${pm.label} Fit`,
              data: [
                { x: x1, y: slope * x1 + intercept },
                { x: x2, y: slope * x2 + intercept }
              ],
              borderColor: pm.color,
              borderWidth: 2.5,
              pointRadius: 0,
              order: 2
            });
          }
        }
      }

      const metricLabel = state.metric === 'high' ? 'High' : (state.metric === 'low_aligned' ? 'Low (Aligned)' : 'Low (Raw)');
      const xTitle = isAnom ? `Predicted ${metricLabel} Anomaly vs. Normal (°F)` : `Predicted ${metricLabel} Temperature (°F)`;
      const yTitle = isAnom ? `Actual ${metricLabel} Anomaly vs. Normal (°F)` : `Actual ${metricLabel} Temperature (°F)`;

      const ctx = document.getElementById('scatter-canvas').getContext('2d');
      if (charts.scatter) charts.scatter.destroy();
      charts.scatter = new Chart(ctx, {
        type: 'scatter',
        data: { datasets },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          animation: { duration: 220 },
          plugins: {
            legend: {
              labels: {
                color: '#cbd5e1',
                font: { family: 'Inter', size: 12 },
                filter: item => !item.text.includes('Band') && !item.text.includes('Normal (0)') && !item.text.includes('Fit')
              }
            },
            tooltip: {
              backgroundColor: '#0f172a',
              borderColor: 'rgba(148,163,184,0.3)',
              borderWidth: 1,
              padding: 11,
              callbacks: {
                label: (ctx) => {
                  const pt = ctx.raw;
                  if (!pt || !pt.td) return ctx.dataset.label;
                  const err = pt.f - pt.a;
                  return [
                    `${P_META[pt.s].label} · ${pt.ld}d lead · Target ${pt.td}`,
                    `Predicted: ${pt.f.toFixed(1)}°F  (Anom: ${fmt(pt.f - pt.c, 1, true)}°F)`,
                    `Actual:    ${pt.a.toFixed(1)}°F  (Anom: ${fmt(pt.a - pt.c, 1, true)}°F)`,
                    `Error:     ${fmt(err, 1, true)}°F  (Clim Normal: ${pt.c.toFixed(1)}°F)`
                  ];
                }
              }
            }
          },
          scales: {
            x: {
              type: 'linear', min: minV, max: maxV,
              title: { display: true, text: xTitle, color: '#94a3b8', font: { family: 'Outfit', size: 13, weight: 600 } },
              grid: { color: 'rgba(148,163,184,0.08)' },
              ticks: { color: '#64748b', callback: v => isAnom ? `${v > 0 ? '+' : ''}${v}°` : `${v}°` }
            },
            y: {
              type: 'linear', min: minV, max: maxV,
              title: { display: true, text: yTitle, color: '#94a3b8', font: { family: 'Outfit', size: 13, weight: 600 } },
              grid: { color: 'rgba(148,163,184,0.08)' },
              ticks: { color: '#64748b', callback: v => isAnom ? `${v > 0 ? '+' : ''}${v}°` : `${v}°` }
            }
          }
        }
      });

      renderScatterSidebar();
    }

    function renderScatterSidebar() {
      const box = document.getElementById('scatter-stats-sidebar');
      const mByLead = REPORT_DATA.by_lead[state.metric][state.cohort];
      const isAnom = state.space === 'anomaly';

      box.innerHTML = PROVIDERS.map(prov => {
        const pm = P_META[prov];
        const st = mByLead[prov]?.[state.leadDay];
        const active = state.activeProviders[prov];
        if (!st) {
          return `
            <div class="prov-stat-card" style="border-left-color:${pm.color}; opacity:0.45;">
              <div class="prov-stat-head">
                <span class="prov-stat-title"><span class="dot" style="background:${pm.color};"></span>${pm.label}</span>
                <span class="prov-n">No data at ${state.leadDay}d</span>
              </div>
              <div style="font-size:0.78rem; color:var(--text-dim);">Provider does not issue ${state.metric.includes('low') ? 'low' : 'high'} forecasts at this lead time.</div>
            </div>`;
        }

        const slope = isAnom ? st.slope_anom : st.slope_raw;
        const rVal = isAnom ? st.r_anom : st.r_raw;
        const slopeCls = slope !== null && Math.abs(slope - 1) <= 0.1 ? 'good' : (slope !== null && slope < 0.7 ? 'warn' : '');
        const biasCls = Math.abs(st.bias) <= 0.6 ? 'good' : (Math.abs(st.bias) >= 1.5 ? 'warn' : '');
        const msssCls = st.msss !== null && st.msss < 0 ? 'bad' : (st.msss >= 0.65 ? 'good' : '');

        return `
          <div class="prov-stat-card" style="border-left-color:${pm.color}; ${active ? '' : 'opacity:0.35;'}">
            <div class="prov-stat-head">
              <span class="prov-stat-title"><span class="dot" style="background:${pm.color};"></span>${pm.label}</span>
              <span class="prov-n">N = ${st.n} · ${state.leadDay}d</span>
            </div>
            <div class="stat-mini-grid">
              <div class="stat-cell ${slopeCls}"><span class="k">Slope (β)</span><span class="v">${fmt(slope, 3)}</span></div>
              <div class="stat-cell hi"><span class="k">${isAnom ? 'Anom R' : 'Raw R'}</span><span class="v">${fmt(rVal, 3)}</span></div>
              <div class="stat-cell ${biasCls}"><span class="k">Bias</span><span class="v">${fmt(st.bias, 2, true)}°</span></div>
              <div class="stat-cell"><span class="k">MAE</span><span class="v">${fmt(st.mae, 2)}°</span></div>
              <div class="stat-cell"><span class="k">RMSE / ub</span><span class="v">${fmt(st.rmse, 1)} / ${fmt(st.ubrmse, 1)}</span></div>
              <div class="stat-cell ${msssCls}"><span class="k">MSSS</span><span class="v">${fmt(st.msss, 3)}</span></div>
            </div>
          </div>`;
      }).join('');
    }

    function renderDegradation() {
      const mByLead = REPORT_DATA.by_lead[state.metric][state.cohort];
      const pers = REPORT_DATA.persistence_by_lead[state.metric];
      const labels = [...Array(11).keys()].map(d => `${d}d`);
      const k = state.degMetric;

      const datasets = [];
      for (const prov of PROVIDERS) {
        if (!state.activeProviders[prov]) continue;
        const pm = P_META[prov];
        const data = [...Array(11).keys()].map(d => mByLead[prov]?.[String(d)]?.[k] ?? null);
        datasets.push({
          label: pm.label,
          data,
          borderColor: pm.color,
          backgroundColor: pm.bg,
          borderWidth: 2.5,
          pointRadius: 3.5,
          tension: 0.22
        });
      }

      // Add Persistence baseline
      const persData = [...Array(11).keys()].map(d => pers?.[String(d)]?.[k] ?? null);
      datasets.push({
        label: 'Persistence (Today = Target)',
        data: persData,
        borderColor: 'rgba(148, 163, 184, 0.55)',
        borderDash: [5, 5],
        borderWidth: 1.8,
        pointRadius: 0,
        tension: 0.22
      });

      if (k === 'msss') {
        datasets.push({
          label: 'Climatology Zero-Skill (0.0)',
          data: Array(11).fill(0),
          borderColor: '#f43f5e',
          borderDash: [6, 4],
          borderWidth: 2,
          pointRadius: 0
        });
      }

      const yTitles = {
        mae: 'Mean Absolute Error (°F)',
        rmse: 'Root Mean Squared Error (°F)',
        msss: 'Mean Squared Skill Score (MSSS vs. Climatology)',
        r_anom: 'Anomaly Correlation Coefficient (ACC)',
        r_raw: 'Raw Pearson Correlation (R)'
      };

      const ctx = document.getElementById('degradation-canvas').getContext('2d');
      if (charts.degradation) charts.degradation.destroy();
      charts.degradation = new Chart(ctx, {
        type: 'line',
        data: { labels, datasets },
        options: {
          responsive: true, maintainAspectRatio: false,
          interaction: { mode: 'index', intersect: false },
          plugins: { legend: { labels: { color: '#cbd5e1', font: { size: 11 } } } },
          scales: {
            x: { grid: { color: 'rgba(148,163,184,0.06)' }, ticks: { color: '#94a3b8' } },
            y: {
              title: { display: true, text: yTitles[k], color: '#94a3b8' },
              grid: { color: 'rgba(148,163,184,0.08)' },
              ticks: { color: '#94a3b8' }
            }
          }
        }
      });
    }

    function renderCalCurve() {
      const mByLead = REPORT_DATA.by_lead[state.metric][state.cohort];
      const labels = [...Array(11).keys()].map(d => `${d}d`);
      const k = state.calMetric;

      const datasets = [];
      for (const prov of PROVIDERS) {
        if (!state.activeProviders[prov]) continue;
        const pm = P_META[prov];
        const data = [...Array(11).keys()].map(d => mByLead[prov]?.[String(d)]?.[k] ?? null);
        datasets.push({
          label: pm.label,
          data,
          borderColor: pm.color,
          backgroundColor: pm.bg,
          borderWidth: 2.5,
          pointRadius: 3.5,
          tension: 0.22
        });
      }

      if (k === 'slope_anom') {
        datasets.push({
          label: 'Ideal Calibration (β = 1.0)',
          data: Array(11).fill(1.0),
          borderColor: 'rgba(241,245,249,0.5)',
          borderDash: [6, 5], borderWidth: 1.8, pointRadius: 0
        });
      } else if (k === 'bias') {
        datasets.push({
          label: 'Zero Bias (0.0°F)',
          data: Array(11).fill(0.0),
          borderColor: 'rgba(241,245,249,0.5)',
          borderDash: [6, 5], borderWidth: 1.8, pointRadius: 0
        });
      }

      const yTitles = {
        slope_anom: 'OLS Anomaly Calibration Slope (β)',
        bias: 'Mean Error / Bias (°F, + Warm / − Cold)',
        ubrmse: 'Unbiased RMSE (°F, Bias Removed)'
      };

      const ctx = document.getElementById('cal-curve-canvas').getContext('2d');
      if (charts.calCurve) charts.calCurve.destroy();
      charts.calCurve = new Chart(ctx, {
        type: 'line',
        data: { labels, datasets },
        options: {
          responsive: true, maintainAspectRatio: false,
          interaction: { mode: 'index', intersect: false },
          plugins: { legend: { labels: { color: '#cbd5e1', font: { size: 11 } } } },
          scales: {
            x: { grid: { color: 'rgba(148,163,184,0.06)' }, ticks: { color: '#94a3b8' } },
            y: {
              title: { display: true, text: yTitles[k], color: '#94a3b8' },
              grid: { color: 'rgba(148,163,184,0.08)' },
              ticks: { color: '#94a3b8' }
            }
          }
        }
      });
    }

    function renderMurphy() {
      const rows = REPORT_DATA.summary_tables.high_0_5.rows.filter(r => !r.is_baseline);
      const labels = rows.map(r => r.label);
      const ctx = document.getElementById('murphy-canvas').getContext('2d');
      if (charts.murphy) charts.murphy.destroy();
      charts.murphy = new Chart(ctx, {
        type: 'bar',
        data: {
          labels,
          datasets: [
            {
              label: 'Fixable Bias² (°F²)',
              data: rows.map(r => r.mse_bias),
              backgroundColor: 'rgba(245, 158, 11, 0.82)',
              borderColor: '#f59e0b', borderWidth: 1
            },
            {
              label: 'Calibration Slope Error (°F²)',
              data: rows.map(r => r.mse_slope),
              backgroundColor: 'rgba(139, 92, 246, 0.82)',
              borderColor: '#8b5cf6', borderWidth: 1
            },
            {
              label: 'Irreducible Random Variance (°F²)',
              data: rows.map(r => r.mse_noise),
              backgroundColor: 'rgba(56, 189, 248, 0.55)',
              borderColor: '#38bdf8', borderWidth: 1
            }
          ]
        },
        options: {
          responsive: true, maintainAspectRatio: false,
          plugins: { legend: { labels: { color: '#cbd5e1', font: { size: 11 } } } },
          scales: {
            x: { stacked: true, grid: { display: false }, ticks: { color: '#cbd5e1' } },
            y: {
              stacked: true,
              title: { display: true, text: 'Mean Squared Error (°F²)', color: '#94a3b8' },
              grid: { color: 'rgba(148,163,184,0.08)' },
              ticks: { color: '#94a3b8' }
            }
          }
        }
      });
    }

    function renderMonthly() {
      const md = REPORT_DATA.monthly_drift;
      const k = state.monthlyMetric;
      const datasets = PROVIDERS.map(p => ({
        label: P_META[p].label,
        data: md[k][p],
        borderColor: P_META[p].color,
        backgroundColor: P_META[p].bg,
        borderWidth: 2.5,
        pointRadius: 4,
        tension: 0.25
      }));

      const ctx = document.getElementById('monthly-canvas').getContext('2d');
      if (charts.monthly) charts.monthly.destroy();
      charts.monthly = new Chart(ctx, {
        type: 'line',
        data: { labels: md.months, datasets },
        options: {
          responsive: true, maintainAspectRatio: false,
          interaction: { mode: 'index', intersect: false },
          plugins: { legend: { labels: { color: '#cbd5e1', font: { size: 11 } } } },
          scales: {
            x: { grid: { color: 'rgba(148,163,184,0.06)' }, ticks: { color: '#94a3b8' } },
            y: {
              title: { display: true, text: k === 'mae' ? 'Monthly High MAE (°F, Days 0–3)' : 'Monthly High Bias (°F, Days 0–3)', color: '#94a3b8' },
              grid: { color: 'rgba(148,163,184,0.08)' },
              ticks: { color: '#94a3b8' }
            }
          }
        }
      });
    }

    function renderLowDiag() {
      const tbody = document.getElementById('low-diag-tbody');
      tbody.innerHTML = REPORT_DATA.low_diag.map(row => {
        const cells = PROVIDERS.map(p => {
          const d = row.providers[p];
          if (!d) return '<td>—</td>';
          const tag = d.shifted
            ? `<span style="color:#fbbf24; font-weight:700;">${d.mae_t.toFixed(2)}° → ${d.mae_t1.toFixed(2)}° (+1d)</span>`
            : `<span style="color:#34d399; font-weight:700;">${d.mae_t.toFixed(2)}° ✓</span> <span style="color:#64748b;">(${d.mae_t1.toFixed(2)}°)</span>`;
          return `<td>${tag}</td>`;
        }).join('');
        return `<tr><td><strong>Lead Day ${row.lead_day}</strong></td>${cells}</tr>`;
      }).join('');
    }

    document.addEventListener('DOMContentLoaded', () => {
      initHeader();
      initControls();
      renderSummaryTable();
      renderScatter();
      renderDegradation();
      renderCalCurve();
      renderMurphy();
      renderMonthly();
      renderLowDiag();
    });
  </script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description="Build Seattle Forecast Calibration HTML Report")
    parser.add_argument("--csv", default=DEFAULT_CSV, help="Path to verifier CSV")
    parser.add_argument("--out", default=DEFAULT_OUT, help="Path to output HTML report")
    args = parser.parse_args()

    print(f"Loading dataset: {args.csv}")
    data = prepare_dataset(args.csv)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    html = HTML_TEMPLATE.replace("__REPORT_DATA_JSON__", json.dumps(data, separators=(",", ":")))
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(html)
    size_kb = os.path.getsize(args.out) / 1024
    print(f"Generated interactive HTML report: {args.out} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
