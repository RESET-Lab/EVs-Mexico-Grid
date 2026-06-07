"""
Integration test for EV Load Profile Analysis pipeline.

Runs the full EVLPA pipeline on minimal synthetic fixtures (1 city, 1 projection,
1 scenario) and validates that output CSVs are produced with the expected structure.
Should complete in < 30 seconds.

Run with:
    pytest tests/integration_test.py -v
"""

import os
import shutil
import textwrap
from pathlib import Path

import pandas as pd
import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "mini_inputs"


@pytest.fixture()
def mini_run_dir(tmp_path):
    """
    Set up a temporary run directory with mini fixtures and config files.
    Returns the tmp_path so tests can monkeypatch.chdir to it.
    """
    # Copy fixtures into tmp_path
    inputs_dest = tmp_path / "mini_inputs"
    shutil.copytree(FIXTURES_DIR, inputs_dest)

    # outputs directory
    (tmp_path / "outputs").mkdir()

    # inputs_config.yaml — points to the mini fixtures
    (tmp_path / "inputs_config.yaml").write_text(textwrap.dedent("""\
        ev_projections:
          - mini
        baseline_load_profiles:
          - BAU
        input_directory: mini_inputs
        output_directory: outputs
        aggregate_national: false
        reference_timezone: "UTC-6"
    """))

    # scenario_config.yaml — scenario_1 only (no policies = fastest path)
    (tmp_path / "scenario_config.yaml").write_text(textwrap.dedent("""\
        scenario_1:
          name: scenario_1
          parameters:
            baseline_load_profile: BAU
    """))

    return tmp_path


class TestFullPipelineMini:
    """End-to-end pipeline tests using minimal synthetic fixtures."""

    def test_pipeline_produces_output_csv(self, mini_run_dir, monkeypatch):
        """
        Running EVLPA on mini fixtures should complete without error and write
        an output CSV for the mini projection / scenario_1.
        """
        monkeypatch.chdir(mini_run_dir)

        # Import here so the module picks up the monkeypatched cwd
        from ev_load_profile_analysis import EVLPA

        evlpa = EVLPA(n_workers=1)
        evlpa.run()

        output_csv = mini_run_dir / "outputs" / "mini" / "load_profiles_scenario_1.csv"
        assert output_csv.exists(), f"Expected output CSV not found: {output_csv}"

    def test_output_has_expected_columns(self, mini_run_dir, monkeypatch):
        """Output CSV should contain the city 'alpha' as a column."""
        monkeypatch.chdir(mini_run_dir)

        from ev_load_profile_analysis import EVLPA

        evlpa = EVLPA(n_workers=1)
        evlpa.run()

        df = pd.read_csv(
            mini_run_dir / "outputs" / "mini" / "load_profiles_scenario_1.csv",
            index_col=0,
        )
        assert "alpha" in df.columns, f"Expected 'alpha' column, got: {list(df.columns)}"

    def test_output_has_rows_and_numeric_values(self, mini_run_dir, monkeypatch):
        """Output CSV should have rows with finite float values (no NaN/Inf)."""
        monkeypatch.chdir(mini_run_dir)

        from ev_load_profile_analysis import EVLPA

        evlpa = EVLPA(n_workers=1)
        evlpa.run()

        df = pd.read_csv(
            mini_run_dir / "outputs" / "mini" / "load_profiles_scenario_1.csv",
            index_col=0,
        )
        assert len(df) > 0, "Output CSV is empty"
        assert pd.api.types.is_float_dtype(df["alpha"]), "alpha column is not float"
        assert df["alpha"].notna().all(), "alpha column contains NaN values"

    def test_reference_timezone_config_applied(self, mini_run_dir, monkeypatch):
        """EVLPA should store the reference_timezone from inputs_config.yaml as an instance attribute."""
        monkeypatch.chdir(mini_run_dir)

        from ev_load_profile_analysis import EVLPA

        evlpa = EVLPA(n_workers=1)
        assert evlpa.reference_timezone == "UTC-6", (
            f"Expected evlpa.reference_timezone='UTC-6', got '{evlpa.reference_timezone}'"
        )

    def test_cache_created_on_first_run(self, mini_run_dir, monkeypatch):
        """Running the pipeline should create pickle cache files in outputs/."""
        monkeypatch.chdir(mini_run_dir)

        from ev_load_profile_analysis import EVLPA

        evlpa = EVLPA(n_workers=1)
        evlpa.run()

        pkl = mini_run_dir / "outputs" / "chr_lps_mini.pkl"
        pkl_hash = mini_run_dir / "outputs" / "chr_lps_mini.pkl.hash"
        assert pkl.exists(), "Charger LP pickle not created"
        assert pkl_hash.exists(), "Cache hash file not created"
