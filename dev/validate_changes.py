"""
validate_changes.py — Change validation framework for EVs-Mexico pipeline.

Philosophy:
  Every change to an existing pipeline must be validated. Before running the
  pipeline after a code change, create a backup. After running, compare outputs.
  The comparison report is stored for agent review at the next session start.

Modes:
  backup    — snapshot current outputs + logs + git state
  compare   — diff current outputs against latest backup, write report
  status    — show pending (unreviewed) validation reports

Usage:
    python validate_changes.py backup [--label "description of change"]
    python validate_changes.py compare [--backup-id TIMESTAMP]
    python validate_changes.py status
"""

import os
import json
import shutil
import argparse
import subprocess
from datetime import datetime, timezone

import numpy as np
import pandas as pd

# ─── Config ───────────────────────────────────────────────────────────────────

OUTPUTS_DIR = "outputs"
BACKUPS_DIR = "validation_backups"
REPORTS_DIR = "validation_reports"

PROJECTIONS = ["usa", "row", "cfe", "inecc"]
CITIES = [
    "cancun", "celaya", "chihuahua", "guadalajara", "hermosillo",
    "juarez", "laguna", "leon", "mexicali", "mexico_city",
    "monterrey", "morelia", "puebla", "reynosa", "saltillo",
    "tampico", "tijuana", "veracruz",
]

REP_YEAR, REP_MONTH, REP_DAY = 2040, 6, 11
CHANGE_THRESHOLD_PCT = 0.5  # flag if any metric changes > 0.5%


# ─── Helpers ──────────────────────────────────────────────────────────────────

def git_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], stderr=subprocess.DEVNULL
        ).decode().strip()
    except Exception:
        return "unknown"


def git_log_oneline(n=3) -> str:
    try:
        return subprocess.check_output(
            ["git", "log", f"-{n}", "--oneline"], stderr=subprocess.DEVNULL
        ).decode().strip()
    except Exception:
        return ""


def now_ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def list_scenarios(output_dir: str) -> list[str]:
    """Return sorted list of scenario numbers present across all projections."""
    scenarios = set()
    for proj in PROJECTIONS:
        d = os.path.join(output_dir, proj)
        if not os.path.isdir(d):
            continue
        for f in os.listdir(d):
            if f.startswith("load_profiles_scenario_") and f.endswith(".csv"):
                n = f.replace("load_profiles_scenario_", "").replace(".csv", "")
                scenarios.add(n)
    return sorted(scenarios, key=lambda x: int(x))


def load_csv(output_dir: str, projection: str, scenario_n: str) -> pd.DataFrame | None:
    path = os.path.join(output_dir, projection, f"load_profiles_scenario_{scenario_n}.csv")
    if not os.path.exists(path):
        return None
    return pd.read_csv(path, parse_dates=["datetime"])


def compute_metrics(df: pd.DataFrame) -> dict:
    """Compute summary metrics for a single scenario CSV."""
    national = df[CITIES].sum(axis=1) / 1000.0  # GW

    # Representative day
    mask = (
        (df["datetime"].dt.year == REP_YEAR) &
        (df["datetime"].dt.month == REP_MONTH) &
        (df["datetime"].dt.day == REP_DAY)
    )
    rep = df[mask]
    rep_national = rep[CITIES].sum(axis=1) / 1000.0

    rep_peak_hour = int(rep_national.idxmax()) if len(rep_national) > 0 else -1
    # Convert positional index to hour-of-day
    if len(rep) > 0:
        rep_peak_hour = int(pd.to_datetime(rep["datetime"].iloc[rep_national.values.argmax()]).hour)

    city_peaks = {}
    for city in CITIES:
        if city in rep.columns and len(rep) > 0:
            city_peaks[city] = float(rep[city].max())

    return {
        "total_energy_gwh": float(national.sum()),
        "peak_load_gw": float(national.max()),
        "mean_load_gw": float(national.mean()),
        "rep_day_peak_gw": float(rep_national.max()) if len(rep_national) > 0 else None,
        "rep_day_mean_gw": float(rep_national.mean()) if len(rep_national) > 0 else None,
        "rep_day_peak_hour": rep_peak_hour,
        "city_rep_day_peak_mw": city_peaks,
    }


def pct_change(before: float | None, after: float | None) -> float | None:
    if before is None or after is None or before == 0:
        return None
    return round((after - before) / abs(before) * 100, 4)


def diff_metrics(before: dict, after: dict) -> dict:
    """Compute before/after/pct_change for all scalar metrics."""
    result = {}
    scalar_keys = ["total_energy_gwh", "peak_load_gw", "mean_load_gw",
                   "rep_day_peak_gw", "rep_day_mean_gw"]
    for k in scalar_keys:
        b, a = before.get(k), after.get(k)
        result[k] = {
            "before": round(b, 6) if b is not None else None,
            "after":  round(a, 6) if a is not None else None,
            "pct_change": pct_change(b, a),
        }

    result["rep_day_peak_hour"] = {
        "before": before.get("rep_day_peak_hour"),
        "after":  after.get("rep_day_peak_hour"),
        "shifted": before.get("rep_day_peak_hour") != after.get("rep_day_peak_hour"),
    }

    city_diffs = {}
    for city in CITIES:
        b = before.get("city_rep_day_peak_mw", {}).get(city)
        a = after.get("city_rep_day_peak_mw", {}).get(city)
        city_diffs[city] = {
            "before": round(b, 3) if b is not None else None,
            "after":  round(a, 3) if a is not None else None,
            "pct_change": pct_change(b, a),
        }
    result["city_rep_day_peak_mw"] = city_diffs

    return result


def collect_flags(scenario_diffs: dict) -> list[str]:
    """Scan all diffs and return human-readable flags for notable changes."""
    flags = []
    for key, diff in scenario_diffs.items():
        scalar_keys = ["total_energy_gwh", "peak_load_gw", "mean_load_gw",
                       "rep_day_peak_gw", "rep_day_mean_gw"]
        for k in scalar_keys:
            pct = diff.get(k, {}).get("pct_change")
            if pct is not None and abs(pct) > CHANGE_THRESHOLD_PCT:
                flags.append(f"{key} | {k}: {pct:+.2f}%")
        if diff.get("rep_day_peak_hour", {}).get("shifted"):
            h_b = diff["rep_day_peak_hour"]["before"]
            h_a = diff["rep_day_peak_hour"]["after"]
            flags.append(f"{key} | peak hour shifted: {h_b}h → {h_a}h")
        for city, cd in diff.get("city_rep_day_peak_mw", {}).items():
            pct = cd.get("pct_change")
            if pct is not None and abs(pct) > CHANGE_THRESHOLD_PCT * 2:
                flags.append(f"{key} | city {city} rep-day peak: {pct:+.2f}%")
    return flags


# ─── Commands ─────────────────────────────────────────────────────────────────

def cmd_backup(args):
    ts = now_ts()
    backup_path = os.path.join(BACKUPS_DIR, ts)
    os.makedirs(backup_path, exist_ok=True)

    # Copy outputs
    if os.path.isdir(OUTPUTS_DIR):
        shutil.copytree(OUTPUTS_DIR, os.path.join(backup_path, "outputs"))
        print(f"  Backed up outputs/ → {backup_path}/outputs/")

    # Copy run.log if present
    if os.path.exists("run.log"):
        shutil.copy2("run.log", os.path.join(backup_path, "run.log"))
        print(f"  Backed up run.log")

    # Write manifest
    manifest = {
        "timestamp": ts,
        "label": args.label or "",
        "git_commit": git_commit(),
        "git_log": git_log_oneline(5),
        "scenarios": list_scenarios(OUTPUTS_DIR),
        "projections": PROJECTIONS,
    }
    with open(os.path.join(backup_path, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)

    # Pre-compute metrics for all scenarios so compare is fast
    print("  Pre-computing output metrics...")
    metrics = {}
    for proj in PROJECTIONS:
        for sn in manifest["scenarios"]:
            df = load_csv(OUTPUTS_DIR, proj, sn)
            if df is not None:
                key = f"{proj}/scenario_{sn}"
                metrics[key] = compute_metrics(df)
    with open(os.path.join(backup_path, "metrics.json"), "w") as f:
        json.dump(metrics, f, indent=2)

    print(f"\nBackup complete: {backup_path}")
    print(f"Git commit: {manifest['git_commit']}")
    print(f"\nNow make your changes, run the pipeline, then:")
    print(f"  python validate_changes.py compare --backup-id {ts}")


def cmd_compare(args):
    # Find backup
    if args.backup_id:
        backup_path = os.path.join(BACKUPS_DIR, args.backup_id)
    else:
        # Use latest
        backups = sorted(os.listdir(BACKUPS_DIR)) if os.path.isdir(BACKUPS_DIR) else []
        if not backups:
            print("No backups found. Run: python validate_changes.py backup")
            return
        backup_path = os.path.join(BACKUPS_DIR, backups[-1])

    if not os.path.isdir(backup_path):
        print(f"Backup not found: {backup_path}")
        return

    with open(os.path.join(backup_path, "manifest.json")) as f:
        manifest = json.load(f)
    with open(os.path.join(backup_path, "metrics.json")) as f:
        before_metrics = json.load(f)

    print(f"Comparing against backup: {manifest['timestamp']} (commit: {manifest['git_commit']})")
    current_commit = git_commit()
    print(f"Current commit: {current_commit}")

    # Compute current metrics
    current_scenarios = list_scenarios(OUTPUTS_DIR)
    after_metrics = {}
    for proj in PROJECTIONS:
        for sn in current_scenarios:
            df = load_csv(OUTPUTS_DIR, proj, sn)
            if df is not None:
                key = f"{proj}/scenario_{sn}"
                after_metrics[key] = compute_metrics(df)

    # Diff
    all_keys = sorted(set(before_metrics) | set(after_metrics))
    scenario_diffs = {}
    for key in all_keys:
        b = before_metrics.get(key)
        a = after_metrics.get(key)
        if b is None:
            scenario_diffs[key] = {"status": "new"}
        elif a is None:
            scenario_diffs[key] = {"status": "removed"}
        else:
            scenario_diffs[key] = {"status": "changed", **diff_metrics(b, a)}

    flags = collect_flags(scenario_diffs)

    ts = now_ts()
    report = {
        "metadata": {
            "backup_timestamp": manifest["timestamp"],
            "backup_label": manifest.get("label", ""),
            "backup_git_commit": manifest["git_commit"],
            "compare_timestamp": ts,
            "current_git_commit": current_commit,
            "representative_day": f"{REP_YEAR}-{REP_MONTH:02d}-{REP_DAY:02d}",
            "change_threshold_pct": CHANGE_THRESHOLD_PCT,
            "reviewed": False,
        },
        "summary": {
            "total_keys": len(all_keys),
            "flagged_count": len(flags),
            "flags": flags,
            "new_scenarios": [k for k, v in scenario_diffs.items() if v.get("status") == "new"],
            "removed_scenarios": [k for k, v in scenario_diffs.items() if v.get("status") == "removed"],
        },
        "scenarios": scenario_diffs,
    }

    os.makedirs(REPORTS_DIR, exist_ok=True)
    report_path = os.path.join(REPORTS_DIR, f"validation_{ts}.json")
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)

    # Human-readable summary
    print(f"\n{'='*60}")
    print(f"VALIDATION REPORT — {ts}")
    print(f"{'='*60}")
    print(f"Backup:  {manifest['timestamp']} (commit {manifest['git_commit']})")
    print(f"Current: commit {current_commit}")
    print(f"Scenarios compared: {len(all_keys)}")
    if flags:
        print(f"\n⚠  {len(flags)} metric(s) changed beyond {CHANGE_THRESHOLD_PCT}% threshold:")
        for flag in flags:
            print(f"   • {flag}")
    else:
        print(f"\n✓  All metrics within {CHANGE_THRESHOLD_PCT}% threshold — no significant changes.")
    if report["summary"]["new_scenarios"]:
        print(f"\n+ New scenarios: {report['summary']['new_scenarios']}")
    if report["summary"]["removed_scenarios"]:
        print(f"\n- Removed scenarios: {report['summary']['removed_scenarios']}")
    print(f"\nFull report: {report_path}")


def cmd_status(args):
    if not os.path.isdir(REPORTS_DIR):
        print("No validation reports found.")
        return
    reports = sorted(
        [f for f in os.listdir(REPORTS_DIR) if f.endswith(".json")],
        reverse=True
    )
    if not reports:
        print("No validation reports found.")
        return

    pending = []
    for fname in reports:
        with open(os.path.join(REPORTS_DIR, fname)) as f:
            r = json.load(f)
        if not r["metadata"].get("reviewed", False):
            pending.append((fname, r))

    if not pending:
        print(f"All {len(reports)} reports reviewed.")
        return

    print(f"{len(pending)} unreviewed report(s):\n")
    for fname, r in pending:
        meta = r["metadata"]
        summary = r["summary"]
        print(f"  {fname}")
        print(f"    Backup:   {meta['backup_timestamp']} (commit {meta['backup_git_commit']})")
        print(f"    Compared: {meta['compare_timestamp']} (commit {meta['current_git_commit']})")
        print(f"    Label:    {meta.get('backup_label') or '(none)'}")
        if summary["flags"]:
            print(f"    ⚠  {summary['flagged_count']} flag(s):")
            for flag in summary["flags"][:5]:
                print(f"       • {flag}")
            if len(summary["flags"]) > 5:
                print(f"       … and {len(summary['flags']) - 5} more")
        else:
            print(f"    ✓  No significant changes detected")
        print()


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Validate pipeline output changes.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Workflow:
  1. python validate_changes.py backup --label "added scenario_11"
  2. python run_ev_analysis.py          (run outside this session)
  3. python validate_changes.py compare
  4. Review: python validate_changes.py status
        """
    )
    sub = parser.add_subparsers(dest="command")

    p_backup = sub.add_parser("backup", help="Snapshot current outputs and metrics")
    p_backup.add_argument("--label", default="", help="Description of the change being tested")

    p_compare = sub.add_parser("compare", help="Compare current outputs against backup")
    p_compare.add_argument("--backup-id", default=None,
                           help="Backup timestamp to compare against (default: latest)")

    sub.add_parser("status", help="Show unreviewed validation reports")

    args = parser.parse_args()

    if args.command == "backup":
        cmd_backup(args)
    elif args.command == "compare":
        cmd_compare(args)
    elif args.command == "status":
        cmd_status(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
