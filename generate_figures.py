"""
generate_figures.py — Reproduce publication figures from Maldonado et al.,
Energy Policy 2024.

Usage:
    python generate_figures.py [--output-dir figures] [--input-dir inputs_full_lp_case/all_mexico_example]

Outputs (saved to --output-dir):
    fig3_ev_growth_projections.png
    fig4_charging_fractions.png
    fig5_city_baseline_profiles.png
    fig6_scenario1_national_demand.png
    fig7_scenario2_national_demand.png
    fig8_scenario3_national_demand.png
    fig9_scenario4_national_demand.png
    fig10_scenario5_national_demand.png
    fig11_scenario6_national_demand.png
    fig12_scenario7_national_demand.png
"""

import os
import argparse
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

# ─── Constants ────────────────────────────────────────────────────────────────

PROJECTIONS = {
    "usa":  {"label": "Mexico-USA",      "color": "#7B2D8B"},  # purple
    "row":  {"label": "Global Relation", "color": "#C8A800"},  # yellow/gold
    "cfe":  {"label": "CFE",             "color": "#2E7D32"},  # green
    "inecc":{"label": "INECC",           "color": "#1565C0"},  # blue
}

CITIES = [
    "cancun", "celaya", "chihuahua", "guadalajara", "hermosillo",
    "juarez", "laguna", "leon", "mexicali", "mexico_city",
    "monterrey", "morelia", "puebla", "reynosa", "saltillo",
    "tampico", "tijuana", "veracruz",
]

CITY_LABELS = {
    "cancun": "Cancún", "celaya": "Celaya", "chihuahua": "Chihuahua",
    "guadalajara": "Guadalajara", "hermosillo": "Hermosillo", "juarez": "Juárez",
    "laguna": "Laguna", "leon": "León", "mexicali": "Mexicali",
    "mexico_city": "CDMX", "monterrey": "Monterrey", "morelia": "Morelia",
    "puebla": "Puebla", "reynosa": "Reynosa", "saltillo": "Saltillo",
    "tampico": "Tampico", "tijuana": "Tijuana", "veracruz": "Veracruz",
}

# Representative day from the paper: June 11, 2040
REP_YEAR, REP_MONTH, REP_DAY = 2040, 6, 11

HOURS = list(range(24))


# ─── Data loaders ─────────────────────────────────────────────────────────────

def load_scenario(output_dir: str, projection: str, scenario_n: int) -> pd.DataFrame:
    """Load a scenario CSV and return parsed DataFrame."""
    path = os.path.join(output_dir, projection, f"load_profiles_scenario_{scenario_n}.csv")
    df = pd.read_csv(path, parse_dates=["datetime"])
    return df


def filter_rep_day(df: pd.DataFrame) -> pd.DataFrame:
    """Filter to the representative day (June 11, 2040)."""
    mask = (
        (df["datetime"].dt.year == REP_YEAR) &
        (df["datetime"].dt.month == REP_MONTH) &
        (df["datetime"].dt.day == REP_DAY)
    )
    return df[mask].reset_index(drop=True)


def national_gw(df: pd.DataFrame) -> pd.Series:
    """Sum all city columns and convert MW → GW."""
    return df[CITIES].sum(axis=1) / 1000.0


def load_baseline_national(input_dir: str, case: str = "BAU") -> pd.Series:
    """
    Load per-city input load profiles for a given baseline case (BAU, R1, R2),
    filter to the representative day, sum nationally and return as GW Series.
    """
    totals = None
    lp_dir = os.path.join(input_dir, f"load_profiles_{case}")
    for city in CITIES:
        path = os.path.join(lp_dir, f"{city}_lp.csv")
        df = pd.read_csv(path, parse_dates=["datetime"])
        day = df[
            (df["datetime"].dt.year == REP_YEAR) &
            (df["datetime"].dt.month == REP_MONTH) &
            (df["datetime"].dt.day == REP_DAY)
        ]["load"].values
        if totals is None:
            totals = day.copy()
        else:
            totals += day
    return pd.Series(totals / 1000.0, name=f"baseline_{case}")


def load_ev_projections(input_dir: str) -> pd.DataFrame:
    """
    Load and combine national EV totals (sum of cities) for all projections.
    Returns a DataFrame with columns: year, usa, row, cfe, inecc (in millions).
    """
    rows = []
    for proj in PROJECTIONS:
        path = os.path.join(input_dir, f"ev_projections_{proj}.csv")
        df = pd.read_csv(path)
        national = df[CITIES].sum(axis=1)
        rows.append(pd.DataFrame({"year": df["year"], proj: national / 1e6}))
    result = rows[0]
    for r in rows[1:]:
        result = result.merge(r, on="year")
    return result.sort_values("year")


def load_charger_pdf(input_dir: str) -> pd.DataFrame:
    """Load charger PDF (fraction of EVs charging by hour and location type)."""
    path = os.path.join(input_dir, "charger_pdf.csv")
    df = pd.read_csv(path)
    df.index = HOURS
    return df


# ─── Figure helpers ───────────────────────────────────────────────────────────

def style_ax(ax, xlabel="Time [h]", ylabel="Demand [GW]"):
    ax.set_xlabel(xlabel, fontsize=9)
    ax.set_ylabel(ylabel, fontsize=9)
    ax.tick_params(labelsize=8)
    ax.grid(True, linewidth=0.4, alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def save(fig, path: str):
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path}")


# ─── Individual figures ────────────────────────────────────────────────────────

def fig3_ev_growth(input_dir: str, out_dir: str):
    """Fig. 3 — EV growth projections 2020-2040."""
    ev = load_ev_projections(input_dir)
    ev = ev[ev["year"] >= 2020]

    fig, ax = plt.subplots(figsize=(5, 4))
    for proj, meta in PROJECTIONS.items():
        ax.plot(ev["year"], ev[proj], color=meta["color"], label=meta["label"], linewidth=1.8)
    ax.set_xlabel("Year", fontsize=9)
    ax.set_ylabel("EVs (Million)", fontsize=9)
    ax.set_title("EV Growth Projections 2020–2040", fontsize=10)
    ax.legend(fontsize=8, framealpha=0.7)
    ax.tick_params(labelsize=8)
    ax.grid(True, linewidth=0.4, alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    save(fig, os.path.join(out_dir, "fig3_ev_growth_projections.png"))


def fig4_charging_fractions(input_dir: str, out_dir: str):
    """Fig. 4 — Total fraction of EV users charging by hour and location type."""
    pdf = load_charger_pdf(input_dir)

    fig, ax = plt.subplots(figsize=(5, 4))
    colors = {"home": "#FF8C00", "work": "#4CAF50", "social": "#9C27B0"}
    labels = {"home": "Home", "work": "Work + School", "social": "Public"}
    bottom = np.zeros(24)
    for col in ["social", "work", "home"]:
        if col in pdf.columns:
            ax.bar(HOURS, pdf[col], bottom=bottom, color=colors[col],
                   label=labels[col], alpha=0.85, width=0.85)
            bottom += pdf[col].values
    ax.set_xlabel("Hour", fontsize=9)
    ax.set_ylabel("Fraction of total users charging", fontsize=9)
    ax.set_title("EV Charging Profile by Location Type", fontsize=10)
    ax.legend(fontsize=8, framealpha=0.7)
    ax.set_xticks(range(0, 24, 3))
    ax.tick_params(labelsize=8)
    ax.grid(True, axis="y", linewidth=0.4, alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    save(fig, os.path.join(out_dir, "fig4_charging_fractions.png"))


def fig5_city_profiles(output_dir: str, out_dir: str):
    """Fig. 5 — Baseline load profiles for 18 cities (Mexico-USA projection, S1, rep. day)."""
    df = load_scenario(output_dir, "usa", 1)
    day = filter_rep_day(df)

    fig, axes = plt.subplots(6, 3, figsize=(10, 12), sharex=True)
    axes_flat = axes.flatten()
    for i, city in enumerate(CITIES):
        ax = axes_flat[i]
        ax.plot(HOURS, day[city].values, color=PROJECTIONS["usa"]["color"], linewidth=1.5)
        ax.set_title(CITY_LABELS[city], fontsize=8, pad=2)
        ax.tick_params(labelsize=7)
        ax.grid(True, linewidth=0.3, alpha=0.5)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        if i % 3 == 0:
            ax.set_ylabel("MW", fontsize=7)
        if i >= 15:
            ax.set_xlabel("Hour", fontsize=7)
            ax.set_xticks(range(0, 24, 6))

    fig.suptitle(
        f"Baseline Load Profiles — 18 Cities\n(Mexico-USA projection, {REP_YEAR}-{REP_MONTH:02d}-{REP_DAY:02d})",
        fontsize=10, y=1.01
    )
    fig.tight_layout()
    save(fig, os.path.join(out_dir, "fig5_city_baseline_profiles.png"))


def _scenario_panel_figure(
    output_dir: str, input_dir: str, out_dir: str,
    scenario_n: int,
    baseline_case: str,
    compare_scenario_n: int,
    fig_n: int,
    baseline_label: str,
    compare_label: str,
    title: str,
):
    """
    Generic 1×4 panel figure for a scenario comparison.

    For scenarios 6, 7, 8 in the paper (S3, S4, S7):
      - baseline is scenario_1 (baseline + EVs, no policy)
      - compare is the policy scenario

    For scenarios 2, 5, 6 (S2, S5, S6):
      - baseline is the no-EV load (input BAU or R1)
      - compare is the scenario
    """
    baseline_national = load_baseline_national(input_dir, case=baseline_case)

    fig, axes = plt.subplots(1, 4, figsize=(14, 4), sharey=True)
    for ax, (proj, meta) in zip(axes, PROJECTIONS.items()):
        compare_df = load_scenario(output_dir, proj, compare_scenario_n)
        compare_day = filter_rep_day(compare_df)
        compare_gw = national_gw(compare_day)

        ax.plot(HOURS, baseline_national.values, color="black", linewidth=1.8,
                label=baseline_label, linestyle="-")
        ax.plot(HOURS, compare_gw.values, color=meta["color"], linewidth=1.8,
                label=compare_label, linestyle="--")
        ax.set_title(meta["label"], fontsize=9)
        style_ax(ax)
        ax.set_xticks(range(0, 24, 6))
        ax.legend(fontsize=7, framealpha=0.7)

    fig.suptitle(
        f"Fig. {fig_n}: {title}\n"
        f"({REP_YEAR}-{REP_MONTH:02d}-{REP_DAY:02d})",
        fontsize=10, y=1.02
    )
    fig.tight_layout()
    save(fig, os.path.join(out_dir, f"fig{fig_n}_scenario{scenario_n}_national_demand.png"))


def _multi_projection_figure(
    output_dir: str, input_dir: str, out_dir: str,
    scenario_n: int,
    baseline_source: str,     # "input_BAU", "input_R1", "scenario_1"
    fig_n: int,
    baseline_label: str,
    scenario_label: str,
    title: str,
):
    """
    1×4 panel showing all 4 projections.
    baseline_source:
      "input_BAU"    → load BAU input profiles (no EVs)
      "input_R1"     → load R1 input profiles (moderate EE, no EVs)
      "scenario_1"   → use scenario_1 output (BAU + EVs, no policy) as reference
    """
    fig, axes = plt.subplots(1, 4, figsize=(14, 4), sharey=True)

    for ax, (proj, meta) in zip(axes, PROJECTIONS.items()):
        # Baseline
        if baseline_source == "input_BAU":
            baseline = load_baseline_national(input_dir, case="BAU")
        elif baseline_source == "input_R1":
            baseline = load_baseline_national(input_dir, case="R1")
        elif baseline_source == "scenario_1":
            s1 = load_scenario(output_dir, proj, 1)
            baseline = national_gw(filter_rep_day(s1))
        else:
            raise ValueError(f"Unknown baseline_source: {baseline_source}")

        # Scenario
        s_df = load_scenario(output_dir, proj, scenario_n)
        s_day = filter_rep_day(s_df)
        s_gw = national_gw(s_day)

        ax.plot(HOURS, baseline.values, color="black", linewidth=1.8,
                label=baseline_label, linestyle="-")
        ax.plot(HOURS, s_gw.values, color=meta["color"], linewidth=1.8,
                label=scenario_label, linestyle="--")
        ax.set_title(meta["label"], fontsize=9)
        style_ax(ax)
        ax.set_xticks(range(0, 24, 6))
        ax.legend(fontsize=7, framealpha=0.7)

    fig.suptitle(
        f"Fig. {fig_n}: {title}\n"
        f"({REP_YEAR}-{REP_MONTH:02d}-{REP_DAY:02d})",
        fontsize=10, y=1.02
    )
    fig.tight_layout()
    save(fig, os.path.join(out_dir, f"fig{fig_n}_scenario{scenario_n}_national_demand.png"))


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Generate publication figures for EVs Mexico.")
    parser.add_argument("--output-dir", default="outputs", help="Directory containing scenario output CSVs")
    parser.add_argument("--input-dir", default="inputs_full_lp_case/all_mexico_example",
                        help="Directory containing input data")
    parser.add_argument("--figures-dir", default="figures", help="Directory to save figures")
    args = parser.parse_args()

    os.makedirs(args.figures_dir, exist_ok=True)

    print("Generating figures...")

    print("Fig. 3 — EV growth projections")
    fig3_ev_growth(args.input_dir, args.figures_dir)

    print("Fig. 4 — Charging fractions")
    fig4_charging_fractions(args.input_dir, args.figures_dir)

    print("Fig. 5 — City baseline profiles")
    fig5_city_profiles(args.output_dir, args.figures_dir)

    print("Fig. 6 — Scenario 1: Baseline vs. Baseline + EVs")
    _multi_projection_figure(
        args.output_dir, args.input_dir, args.figures_dir,
        scenario_n=1,
        baseline_source="input_BAU",
        fig_n=6,
        baseline_label="Baseline",
        scenario_label="Total load w/ EVs",
        title="Scenario 1: Baseline + EVs (estimated charging patterns)",
    )

    print("Fig. 7 — Scenario 2: Moderate EE + EVs")
    _multi_projection_figure(
        args.output_dir, args.input_dir, args.figures_dir,
        scenario_n=2,
        baseline_source="input_BAU",
        fig_n=7,
        baseline_label="Baseline",
        scenario_label="Moderate EE + EVs",
        title="Scenario 2: Baseline + Moderate Energy Efficiency + EVs",
    )

    print("Fig. 8 — Scenario 3: Demand Response")
    _multi_projection_figure(
        args.output_dir, args.input_dir, args.figures_dir,
        scenario_n=3,
        baseline_source="scenario_1",
        fig_n=8,
        baseline_label="Baseline + EVs",
        scenario_label="+ Demand Response",
        title="Scenario 3: Demand Response applied to Baseline + EVs",
    )

    print("Fig. 9 — Scenario 4: LMP Smart Charging")
    _multi_projection_figure(
        args.output_dir, args.input_dir, args.figures_dir,
        scenario_n=4,
        baseline_source="scenario_1",
        fig_n=9,
        baseline_label="Baseline + EVs",
        scenario_label="EVs via LMP",
        title="Scenario 4: Smart Charging via Local Marginal Prices",
    )

    print("Fig. 10 — Scenario 5: EE + DR + 50% LMP")
    _multi_projection_figure(
        args.output_dir, args.input_dir, args.figures_dir,
        scenario_n=5,
        baseline_source="scenario_1",
        fig_n=10,
        baseline_label="Baseline + EVs",
        scenario_label="EE + DR + 50% LMP",
        title="Scenario 5: Moderate EE + DR + 50% EVs via LMP",
    )

    print("Fig. 11 — Scenario 6: Full policy combination")
    _multi_projection_figure(
        args.output_dir, args.input_dir, args.figures_dir,
        scenario_n=6,
        baseline_source="scenario_1",
        fig_n=11,
        baseline_label="Baseline + EVs",
        scenario_label="EE + DR + 100% LMP",
        title="Scenario 6: Moderate EE + DR (total load) + 100% EVs via LMP",
    )

    print("Fig. 12 — Scenario 7: Extreme case")
    _multi_projection_figure(
        args.output_dir, args.input_dir, args.figures_dir,
        scenario_n=7,
        baseline_source="scenario_1",
        fig_n=12,
        baseline_label="Baseline + EVs",
        scenario_label="All EVs charge at 19:00",
        title="Scenario 7: Extreme — All EVs Charging Simultaneously at 19:00",
    )

    print(f"\nDone. Figures saved to: {args.figures_dir}/")


if __name__ == "__main__":
    main()
