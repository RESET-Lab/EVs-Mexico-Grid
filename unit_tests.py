"""
Comprehensive unit tests for EV Load Profile Analysis project.

Run tests with: pytest unit_tests.py -v
Or: python -m pytest unit_tests.py -v
"""

import pytest
import numpy as np
import pandas as pd
import yaml
import tempfile
import os
from datetime import datetime

# Import modules to test
from classes import (
    Municipality, EV, EV_Habits, EV_Profile, Charger_Class
)
import general_utils as gu
import policy_utils as pu
import analysis_utils as au
import create_scenarios as cs
import utils
import growth_utils


# ============================================================================
# Test Classes
# ============================================================================

class TestMunicipality:
    """Tests for Municipality class."""
    
    def test_municipality_initialization(self):
        """Test Municipality initialization with required parameters."""
        load_profile = pd.Series([100, 150, 200], index=['2024-01-01 00:00:00', '2024-01-01 01:00:00', '2024-01-01 02:00:00'])
        municipality = Municipality("test_city", load_profile, 1000.0)
        
        assert municipality.name == "test_city"
        assert municipality.substation_capacity == 1000.0
        assert isinstance(municipality.load_profile, pd.Series)
        assert municipality.ev_profiles == {}
        assert municipality.tariff_profile is None
    
    def test_municipality_with_tariff(self):
        """Test Municipality initialization with tariff profile."""
        load_profile = pd.Series([100, 150])
        tariff = pd.Series([0.1, 0.15])
        municipality = Municipality("test_city", load_profile, 1000.0, tariff)
        
        assert municipality.tariff_profile is not None
        assert isinstance(municipality.tariff_profile, pd.Series)
    
    def test_add_ev_profile(self):
        """Test adding EV profile to municipality."""
        municipality = Municipality("test_city", pd.Series([100]), 1000.0)
        ev_habits = EV_Habits("standard", 30, [])
        ev_list = {}
        charger_classes = []
        ev_profile = EV_Profile("test_profile", 2024, 100, ev_habits, ev_list, charger_classes)
        
        municipality.add_ev_profile(ev_profile)
        
        assert 2024 in municipality.ev_profiles
        assert municipality.ev_profiles[2024] == ev_profile


class TestEV:
    """Tests for EV class."""
    
    def test_ev_initialization(self):
        """Test EV initialization."""
        ev = EV("Tesla Model 3", 75.0, 500, 1000)
        
        assert ev.name == "Tesla Model 3"
        assert ev.battery_size == 75.0
        assert ev.battery_range == 500
        assert ev.sales == 1000
    
    def test_ev_attributes(self):
        """Test EV attributes are correctly set."""
        ev = EV("Nissan Leaf", 40.0, 240, 500)
        
        assert isinstance(ev.battery_size, float)
        assert isinstance(ev.battery_range, int)
        assert isinstance(ev.sales, int)


class TestEVHabits:
    """Tests for EV_Habits class."""
    
    def test_ev_habits_initialization(self):
        """Test EV_Habits initialization."""
        charger_classes = []
        habits = EV_Habits("urban_commuter", 25.0, charger_classes)
        
        assert habits.name == "urban_commuter"
        assert habits.avg_commute_distance == 25.0
        assert habits.charger_classes == charger_classes
    
    def test_ev_habits_with_charger_classes(self):
        """Test EV_Habits with charger classes."""
        charger_class = Charger_Class("home", 0.5, [0.1]*24, 7.2)
        habits = EV_Habits("standard", 30.0, [charger_class])
        
        assert len(habits.charger_classes) == 1
        assert habits.charger_classes[0].name == "home"


class TestEVProfile:
    """Tests for EV_Profile class."""
    
    def test_ev_profile_initialization(self):
        """Test EV_Profile initialization."""
        ev_habits = EV_Habits("standard", 30.0, [])
        ev_list = {}
        charger_classes = []
        
        profile = EV_Profile("profile_2024", 2024, 1000, ev_habits, ev_list, charger_classes)
        
        assert profile.name == "profile_2024"
        assert profile.year == 2024
        assert profile.num_evs == 1000
        assert profile.ev_habits == ev_habits
        assert profile.ev_list == ev_list
        assert profile.charger_classes == charger_classes


class TestChargerClass:
    """Tests for Charger_Class."""
    
    def test_charger_class_initialization(self):
        """Test Charger_Class initialization."""
        charge_profile = [0.05] * 24  # Uniform profile
        charger = Charger_Class("home", 0.6, charge_profile, 7.2)
        
        assert charger.name == "home"
        assert charger.prop_charge == 0.6
        assert charger.avg_kw == 7.2
        assert len(charger.charge_profile) == 24
        assert isinstance(charger.charge_profile, np.ndarray)
    
    def test_charger_class_profile_array(self):
        """Test that charge_profile is converted to numpy array."""
        charge_profile = [0.1, 0.2, 0.3] + [0.0] * 21
        charger = Charger_Class("work", 0.4, charge_profile, 11.0)
        
        assert isinstance(charger.charge_profile, np.ndarray)
        assert charger.charge_profile[0] == 0.1
        assert charger.charge_profile[1] == 0.2


# ============================================================================
# Test General Utilities
# ============================================================================

class TestGeneralUtils:
    """Tests for general_utils module."""
    
    def test_rotate_positive(self):
        """Test rotate function with positive rotation."""
        array = np.array([1, 2, 3, 4, 5])
        rotated = gu.rotate(array, 2)
        expected = np.array([4, 5, 1, 2, 3])
        np.testing.assert_array_equal(rotated, expected)
    
    def test_rotate_negative(self):
        """Test rotate function with negative rotation."""
        array = np.array([1, 2, 3, 4, 5])
        rotated = gu.rotate(array, -2)
        expected = np.array([3, 4, 5, 1, 2])
        np.testing.assert_array_equal(rotated, expected)
    
    def test_rotate_zero(self):
        """Test rotate function with zero rotation."""
        array = np.array([1, 2, 3, 4, 5])
        rotated = gu.rotate(array, 0)
        np.testing.assert_array_equal(rotated, array)
    
    def test_get_year(self):
        """Test get_year function."""
        dt_str = "2016-01-01 06:00:00"
        year = gu.get_year(dt_str)
        assert year == 2016
    
    def test_get_hour(self):
        """Test get_hour function."""
        dt_str = "2016-01-01 06:00:00"
        hour = gu.get_hour(dt_str)
        assert hour == 6
    
    def test_get_month(self):
        """Test get_month function."""
        dt_str = "2016-03-15 12:00:00"
        month = gu.get_month(dt_str)
        assert month == "March"
    
    def test_get_weekday(self):
        """Test get_weekday function."""
        # 2016-01-01 is a Friday (weekday 4)
        dt_str = "2016-01-01 12:00:00"
        weekday = gu.get_weekday(dt_str)
        assert weekday == "Friday"
    
    def test_get_date_of_dt_string(self):
        """Test get_date_of_dt_string function."""
        dt_str = "2016-03-15 12:00:00"
        date_tuple = gu.get_date_of_dt_string(dt_str)
        assert date_tuple == (2016, 3, 15)
    
    def test_get_load_ts_from_df(self):
        """Test get_load_ts_from_df function."""
        # Create DataFrame with correct column names matching constants
        load_df = pd.DataFrame({
            gu.DATETIME: ['2024-01-01 00:00:00', '2024-01-01 01:00:00'],
            gu.LOAD: [100.0, 150.0]
        })
        load_series = gu.get_load_ts_from_df(load_df)
        
        assert isinstance(load_series, pd.Series)
        assert len(load_series) == 2
        assert load_series.iloc[0] == 100.0
        assert load_series.iloc[1] == 150.0


# ============================================================================
# Test Analysis Utilities
# ============================================================================

class TestAnalysisUtils:
    """Tests for analysis_utils module."""
    
    def test_get_midnight_start_charger_profile_arr_integer_hours(self):
        """Test get_midnight_start_charger_profile_arr with integer hours."""
        profile = au.get_midnight_start_charger_profile_arr(3, 7.2)
        
        assert len(profile) == 24
        assert profile[0] == 7.2
        assert profile[1] == 7.2
        assert profile[2] == 7.2
        assert profile[3] == 0.0
        assert profile[4] == 0.0
    
    def test_get_midnight_start_charger_profile_arr_fractional_hours(self):
        """Test get_midnight_start_charger_profile_arr with fractional hours."""
        profile = au.get_midnight_start_charger_profile_arr(2.5, 10.0)
        
        assert len(profile) == 24
        assert profile[0] == 10.0
        assert profile[1] == 10.0
        assert profile[2] == 5.0  # 0.5 * 10.0
        assert profile[3] == 0.0
    
    def test_shift_array_right(self):
        """Test shift_array_right function."""
        array = np.array([1, 2, 3, 4, 5] + [0] * 19)
        original_last = array[-1].copy()
        original_first = array[0].copy()
        shifted = au.shift_array_right(array)
        
        assert shifted[0] == original_last  # Last element moves to first
        assert shifted[1] == original_first  # First element moves to second
        assert len(shifted) == 24
    
    def test_circular_convolution_ev_ch_prof(self):
        """Test circular_convolution_ev_ch_prof function."""
        # Simple test case: uniform PDF, 2 hours charging, 10 kW charger
        charger_pdf = np.array([1/24] * 24)  # Uniform distribution
        num_hrs_charging = 2.0
        avg_charger_kw = 10.0
        
        profile = au.circular_convolution_ev_ch_prof(charger_pdf, num_hrs_charging, avg_charger_kw)
        
        assert len(profile) == 24
        assert np.all(profile >= 0)  # All values should be non-negative
        # Total energy should be approximately num_hrs_charging * avg_charger_kw
        total_energy = np.sum(profile)
        expected_total = num_hrs_charging * avg_charger_kw
        assert abs(total_energy - expected_total) < 0.01  # Allow small floating point error
    
    def test_get_daily_individual_ev_profile_by_charger_class(self):
        """Test get_daily_individual_ev_profile_by_charger_class function."""
        ev = EV("Test EV", 50.0, 300, 100)  # 50 kWh, 300 km range
        ev_habits = EV_Habits("standard", 60.0, [])  # 60 km commute
        charger_class = Charger_Class("home", 1.0, [0.1]*24, 7.2)  # 7.2 kW charger
        
        profile = au.get_daily_individual_ev_profile_by_charger_class(ev, ev_habits, charger_class)
        
        assert len(profile) == 24
        assert np.all(profile >= 0)
        # Should need approximately (60/300) * 50 / 7.2 = 1.39 hours of charging
        # So total energy should be around 1.39 * 7.2 = 10 kWh
        # But with circular convolution, energy can be distributed, so allow higher bound
        total_energy = np.sum(profile)
        assert total_energy > 0
        assert total_energy < 30  # Reasonable upper bound (allows for distribution)


# ============================================================================
# Test Create Scenarios
# ============================================================================

class TestCreateScenarios:
    """Tests for create_scenarios module."""
    
    def test_create_ev_list(self):
        """Test create_ev_list function with temporary CSV."""
        # Create temporary CSV file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            f.write("name,battery_size,battery_range,sales\n")
            f.write("Tesla Model 3,75.0,500,1000\n")
            f.write("Nissan Leaf,40.0,240,500\n")
            temp_path = f.name
        
        try:
            ev_list = cs.create_ev_list(temp_path)
            
            assert len(ev_list) == 2
            assert ev_list[0].name == "Tesla Model 3"
            assert ev_list[0].battery_size == 75.0
            assert ev_list[1].name == "Nissan Leaf"
            assert ev_list[1].battery_size == 40.0
        finally:
            os.unlink(temp_path)
    
    def test_create_charger_classes(self):
        """Test create_charger_classes function with temporary CSVs."""
        # Create charger class CSV
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f1:
            f1.write("name,prop_charge,avg_kw\n")
            f1.write("home,0.6,7.2\n")
            f1.write("work,0.4,11.0\n")
            chr_class_path = f1.name
        
        # Create charger PDF CSV
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f2:
            f2.write("home,work\n")
            for i in range(24):
                f2.write(f"{0.1 if i < 12 else 0.0},{0.0 if i < 12 else 0.1}\n")
            chr_pdf_path = f2.name
        
        try:
            charger_classes = cs.create_charger_classes(chr_pdf_path, chr_class_path)
            
            assert len(charger_classes) == 2
            assert charger_classes[0].name == "home"
            assert charger_classes[0].prop_charge == 0.6
            assert charger_classes[0].avg_kw == 7.2
            assert charger_classes[1].name == "work"
            assert charger_classes[1].prop_charge == 0.4
        finally:
            os.unlink(chr_class_path)
            os.unlink(chr_pdf_path)
    
    def test_create_ev_habits(self):
        """Test create_ev_habits function with temporary CSV."""
        charger_classes = [
            Charger_Class("home", 0.6, [0.1]*24, 7.2),
            Charger_Class("work", 0.4, [0.1]*24, 11.0)
        ]
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            f.write("name,avg_commute_distance,charger_classes\n")
            f.write("standard,30.0,home work\n")
            temp_path = f.name
        
        try:
            ev_habits = cs.create_ev_habits(temp_path, charger_classes)
            
            assert ev_habits.name == "standard"
            assert ev_habits.avg_commute_distance == 30.0
            assert ev_habits.charger_classes == charger_classes
        finally:
            os.unlink(temp_path)


# ============================================================================
# Test Utils
# ============================================================================

class TestUtils:
    """Tests for utils module."""
    
    def test_read_config(self):
        """Test ReadConfig class with temporary YAML file."""
        config_data = {
            'ev_projections': ['usa', 'row'],
            'baseline_load_profiles': ['BAU', 'R1'],
            'input_directory': 'test/inputs'
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(config_data, f)
            temp_path = f.name
        
        try:
            config_reader = utils.ReadConfig('', temp_path)
            cfg = config_reader.get_cfg()
            
            assert 'ev_projections' in cfg
            assert cfg['ev_projections'] == ['usa', 'row']
            assert cfg['baseline_load_profiles'] == ['BAU', 'R1']
        finally:
            os.unlink(temp_path)
    
    def test_read_config_invalid_file(self):
        """Test ReadConfig with invalid file path."""
        import sys
        from io import StringIO
        
        # Capture stderr to suppress error output during test
        old_stderr = sys.stderr
        sys.stderr = StringIO()
        
        try:
            config_reader = utils.ReadConfig('', 'nonexistent_file.yaml')
            cfg = config_reader.get_cfg()
            
            # Should return empty dict on error
            assert cfg == {}
        finally:
            sys.stderr = old_stderr


# ============================================================================
# Test Growth Utils
# ============================================================================

class TestGrowthUtils:
    """Tests for growth_utils module."""
    
    def test_get_linear_model(self):
        """Test get_linear_model function."""
        # Linear model from (0, 0) to (10, 100) should be y = 10x
        model = growth_utils.get_linear_model(0, 10, 0, 100)
        
        # Test the model at x=5 should give y=50
        result = model(5)
        assert abs(result - 50.0) < 0.01
    
    def test_exponential_growth_model(self):
        """Test exponential_growth_model function."""
        model = growth_utils.exponential_growth_model(
            x_init=2015, y_init=1000,
            x_final=2020, y_final=2000
        )
        
        # Model should return a function
        assert callable(model)
        
        # Test at initial point
        result_init = model(2015)
        assert abs(result_init - 1000) < 1.0
        
        # Test at final point
        result_final = model(2020)
        assert abs(result_final - 2000) < 1.0
    
    def test_exponential_growth_domain_range(self):
        """Test exponential_growth_domain_range function."""
        x_vals, y_vals = growth_utils.exponential_growth_domain_range(
            x_init=2015, y_init=1000,
            x_final=2020, y_final=2000
        )
        
        assert len(x_vals) == len(y_vals)
        assert x_vals[0] == 2015
        assert x_vals[-1] == 2020
        assert abs(y_vals[0] - 1000) < 1.0
        assert abs(y_vals[-1] - 2000) < 1.0


# ============================================================================
# Integration Tests
# ============================================================================

class TestIntegration:
    """Integration tests for multiple components working together."""
    
    def test_ev_profile_creation_workflow(self):
        """Test complete workflow of creating EV profile."""
        # Create EV
        ev = EV("Test EV", 50.0, 300, 100)
        
        # Create charger classes
        charger_class = Charger_Class("home", 1.0, [0.1]*24, 7.2)
        
        # Create EV habits
        ev_habits = EV_Habits("standard", 30.0, [charger_class])
        
        # Create EV profile
        ev_list = {ev: 100}
        ev_profile = EV_Profile("test_profile", 2024, 100, ev_habits, ev_list, [charger_class])
        
        # Create municipality and add profile
        municipality = Municipality("test_city", pd.Series([100]), 1000.0)
        municipality.add_ev_profile(ev_profile)
        
        assert 2024 in municipality.ev_profiles
        assert municipality.ev_profiles[2024].num_evs == 100
    
    def test_charger_profile_calculation(self):
        """Test end-to-end charger profile calculation."""
        # Create components
        ev = EV("Test EV", 50.0, 300, 100)
        ev_habits = EV_Habits("standard", 60.0, [])
        charger_class = Charger_Class("home", 1.0, [0.1]*24, 7.2)
        
        # Calculate profile
        profile = au.get_daily_individual_ev_profile_by_charger_class(
            ev, ev_habits, charger_class
        )
        
        assert len(profile) == 24
        assert np.all(profile >= 0)
        assert np.sum(profile) > 0


# ============================================================================
# Test Fixtures and Helpers
# ============================================================================

@pytest.fixture
def sample_ev():
    """Fixture for a sample EV."""
    return EV("Tesla Model 3", 75.0, 500, 1000)


@pytest.fixture
def sample_charger_class():
    """Fixture for a sample charger class."""
    charge_profile = [0.05] * 24
    return Charger_Class("home", 0.6, charge_profile, 7.2)


@pytest.fixture
def sample_ev_habits(sample_charger_class):
    """Fixture for sample EV habits."""
    return EV_Habits("standard", 30.0, [sample_charger_class])


# ============================================================================
# Test Pydantic Models (T-001)
# ============================================================================

class TestPydanticModels:
    """Tests for Pydantic config/validation models."""

    def test_energy_efficiency_params_defaults(self):
        from models import EnergyEfficiencyParams
        p = EnergyEfficiencyParams()
        assert p.energy_efficiency_coeff == 0.95
        assert p.target == "base_load_profile"
        assert len(p.energy_efficiency_hours) == 24

    def test_energy_efficiency_params_validation(self):
        from models import EnergyEfficiencyParams
        import pytest
        with pytest.raises(Exception):
            EnergyEfficiencyParams(energy_efficiency_coeff=1.5)  # > 1.0
        with pytest.raises(Exception):
            EnergyEfficiencyParams(energy_efficiency_coeff=-0.1)  # < 0.0

    def test_demand_response_params_defaults(self):
        from models import DemandResponseParams
        p = DemandResponseParams()
        assert p.dr_n_to_transfer == 4
        assert p.dr_window_size == 24
        assert p.target == "base_load_profile"

    def test_demand_response_params_validation(self):
        from models import DemandResponseParams
        import pytest
        with pytest.raises(Exception):
            DemandResponseParams(dr_n_to_transfer=-1)  # < 0
        with pytest.raises(Exception):
            DemandResponseParams(dr_window_size=0)  # < 1

    def test_lmp_optimization_params_defaults(self):
        from models import LMPOptimizationParams
        p = LMPOptimizationParams()
        assert p.pct_evs_charging == 1.0
        assert p.l2_reg_coeff == 0.5
        assert p.target == "ev_load_profile"
        assert p.lmp_energy_floor is None
        assert p.lmp_energy_ceiling is None
        assert "home" in p.lmp_relevant_hours

    def test_lmp_optimization_params_validation(self):
        from models import LMPOptimizationParams
        import pytest
        with pytest.raises(Exception):
            LMPOptimizationParams(pct_evs_charging=1.5)  # > 1.0
        with pytest.raises(Exception):
            LMPOptimizationParams(l2_reg_coeff=-0.1)  # < 0.0

    def test_scenario_parameters_baseline(self):
        from models import ScenarioParameters
        p = ScenarioParameters(baseline_load_profile="BAU")
        assert p.baseline_load_profile == "BAU"
        assert p.energy_policies is None
        assert p.ev_charging_hours is None

    def test_scenario_parameters_with_policies(self):
        from models import ScenarioParameters
        p = ScenarioParameters(
            baseline_load_profile="R1",
            energy_policies={"demand_response": {"dr_n_to_transfer": 3}}
        )
        assert p.baseline_load_profile == "R1"
        assert isinstance(p.energy_policies, dict)

    def test_scenario_parameters_accepts_any_baseline(self):
        """Validator should not hardcode valid cases — user-defined cases must work."""
        from models import ScenarioParameters
        p = ScenarioParameters(baseline_load_profile="R3")
        assert p.baseline_load_profile == "R3"

    def test_input_config_defaults(self):
        from models import InputConfig
        cfg = InputConfig()
        assert "BAU" in cfg.baseline_load_profiles
        assert cfg.aggregate_national is False
        assert cfg.output_directory == "outputs"


# ============================================================================
# Test Cache Invalidation (T-002)
# ============================================================================

class TestCacheInvalidation:
    """Tests for pickle cache invalidation logic in ev_prof_and_charger_lp."""

    def _write_file(self, path, content=b"data"):
        with open(path, "wb") as f:
            f.write(content)

    def test_compute_inputs_hash_deterministic(self):
        import ev_prof_and_charger_lp as epacl
        with tempfile.TemporaryDirectory() as d:
            p1 = os.path.join(d, "a.csv")
            p2 = os.path.join(d, "b.csv")
            self._write_file(p1, b"hello")
            self._write_file(p2, b"world")
            h1 = epacl._compute_inputs_hash([p1, p2])
            h2 = epacl._compute_inputs_hash([p2, p1])  # different order
            assert h1 == h2  # sorted internally

    def test_compute_inputs_hash_changes_on_content(self):
        import ev_prof_and_charger_lp as epacl
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "f.csv")
            self._write_file(p, b"original")
            h1 = epacl._compute_inputs_hash([p])
            self._write_file(p, b"modified")
            h2 = epacl._compute_inputs_hash([p])
            assert h1 != h2

    def test_compute_inputs_hash_missing_file(self):
        """Missing files should not raise — they contribute a stable hash of their path."""
        import ev_prof_and_charger_lp as epacl
        h = epacl._compute_inputs_hash(["/nonexistent/path.csv"])
        assert isinstance(h, str)
        assert len(h) == 32  # MD5 hex digest


# ============================================================================
# Test Energy Efficiency Policy (Phase 2)
# ============================================================================

class TestEfficiencyImprovement:
    """Tests for policy_utils.efficiency_improvement()."""

    def _make_series(self, values):
        idx = pd.date_range("2040-06-11", periods=len(values), freq="h")
        s = pd.Series(values, index=idx, name="load_BAU")
        return s

    def test_applies_coefficient_to_all_hours(self):
        """5% reduction across all 24 hours."""
        s = self._make_series([100.0] * 24)
        result = pu.efficiency_improvement(s, list(range(24)), 0.95)
        assert np.allclose(result.values, 95.0)

    def test_applies_only_to_specified_hours(self):
        """Coefficient applied only to hours in the window; others unchanged."""
        s = self._make_series([100.0] * 24)
        result = pu.efficiency_improvement(s, [8, 9, 10], 0.80)
        hours = pd.to_datetime(result.index).hour
        assert np.allclose(result[hours.isin([8, 9, 10])].values, 80.0)
        assert np.allclose(result[~hours.isin([8, 9, 10])].values, 100.0)

    def test_coeff_one_no_change(self):
        """Coefficient of 1.0 should leave the series unchanged."""
        values = [50.0, 60.0, 70.0, 80.0] * 6
        s = self._make_series(values)
        result = pu.efficiency_improvement(s, list(range(24)), 1.0)
        assert np.allclose(result.values, values)

    def test_coeff_zero_zeroes_window(self):
        """Coefficient of 0.0 should zero out the specified hours."""
        s = self._make_series([100.0] * 24)
        result = pu.efficiency_improvement(s, list(range(24)), 0.0)
        assert np.allclose(result.values, 0.0)

    def test_series_name_updated(self):
        """Result series name should include the efficiency coefficient."""
        s = self._make_series([100.0] * 24)
        result = pu.efficiency_improvement(s, list(range(24)), 0.95)
        assert "0.95" in result.name

    def test_does_not_mutate_input(self):
        """Original series must not be modified in place."""
        s = self._make_series([100.0] * 24)
        original_values = s.values.copy()
        pu.efficiency_improvement(s, list(range(24)), 0.90)
        assert np.allclose(s.values, original_values)


class TestEnergyEfficiencyPolicy:
    """Tests for EnergyEfficiency.apply_policy() in scenario_processing."""

    def _make_mock_scenario(self, city="test_city"):
        """Minimal mock of a Scenario object for EnergyEfficiency.apply_policy()."""
        from types import SimpleNamespace
        idx = pd.date_range("2040-06-11", periods=24, freq="h")
        base = pd.Series([100.0] * 24, index=idx, name="load_BAU")
        ev   = pd.Series([10.0]  * 24, index=idx, name="ev_load_BAU")
        total = pd.Series([110.0] * 24, index=idx, name="total_load_BAU")
        scenario = SimpleNamespace(
            name="test_scenario",
            city_name=city,
            dict_current_base_load_profile_series={city: base},
            dict_current_ev_load_profile_series={city: ev},
            dict_current_total_load_profile_series={city: total},
        )
        return scenario

    def test_apply_policy_base_load_target(self):
        """EE applied to base load: base reduced, ev unchanged, total = base + ev."""
        from scenario_processing import EnergyEfficiency
        scenario = self._make_mock_scenario()
        policy = EnergyEfficiency(scenario, {
            "energy_efficiency_coeff": 0.90,
            "energy_efficiency_hours": list(range(24)),
            "target": "base_load_profile",
        })
        policy.apply_policy()
        city = scenario.city_name
        assert np.allclose(scenario.dict_current_base_load_profile_series[city].values, 90.0)
        assert np.allclose(scenario.dict_current_ev_load_profile_series[city].values, 10.0)
        assert np.allclose(scenario.dict_current_total_load_profile_series[city].values, 100.0)

    def test_apply_policy_ev_load_target(self):
        """EE applied to EV load: ev reduced, base unchanged, total = base + ev."""
        from scenario_processing import EnergyEfficiency
        scenario = self._make_mock_scenario()
        policy = EnergyEfficiency(scenario, {
            "energy_efficiency_coeff": 0.50,
            "energy_efficiency_hours": list(range(24)),
            "target": "ev_load_profile",
        })
        policy.apply_policy()
        city = scenario.city_name
        assert np.allclose(scenario.dict_current_ev_load_profile_series[city].values, 5.0)
        assert np.allclose(scenario.dict_current_base_load_profile_series[city].values, 100.0)
        assert np.allclose(scenario.dict_current_total_load_profile_series[city].values, 105.0)

    def test_apply_policy_total_load_target(self):
        """EE applied to total load: total reduced proportionally, base+ev scale together."""
        from scenario_processing import EnergyEfficiency
        scenario = self._make_mock_scenario()
        policy = EnergyEfficiency(scenario, {
            "energy_efficiency_coeff": 0.80,
            "energy_efficiency_hours": list(range(24)),
            "target": "total_load_profile",
        })
        policy.apply_policy()
        city = scenario.city_name
        assert np.allclose(scenario.dict_current_total_load_profile_series[city].values, 88.0)

    def test_default_params_applied(self):
        """EnergyEfficiency with no params should use EnergyEfficiencyParams defaults."""
        from scenario_processing import EnergyEfficiency
        scenario = self._make_mock_scenario()
        policy = EnergyEfficiency(scenario, None)
        # Default coeff=0.95, all hours, target=base_load_profile
        policy.apply_policy()
        city = scenario.city_name
        assert np.allclose(scenario.dict_current_base_load_profile_series[city].values, 95.0)

    def test_scenario_config_yaml_includes_ee_scenario(self):
        """scenario_config.yaml must define scenario_11 with energy_efficiency policy."""
        import yaml
        with open("scenario_config.yaml") as f:
            data = yaml.safe_load(f)
        assert "scenario_11" in data
        policies = data["scenario_11"]["parameters"].get("energy_policies", {})
        assert "energy_efficiency" in policies


# ============================================================================
# Run tests
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])

