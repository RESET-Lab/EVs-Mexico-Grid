"""
Pydantic models for EV Load Profile Analysis configuration and data structures.

Note on Energy Efficiency approaches:
  Two distinct implementations exist in this codebase:

  1. Pre-processed baselines (R1, R2): Load profiles with EE measures already applied
     at the input data level, derived from SENER projections and sector-level efficiency
     estimates (Ramirez-Sanchez et al. 2022). R1 = moderate EE, R2 = aggressive EE.
     This is the approach used in the published paper (Maldonado et al., Energy Policy 2024).

  2. EnergyEfficiency policy (runtime): Applies an efficiency coefficient directly to a
     load profile at runtime via policy_utils.efficiency_improvement(). This is fully
     implemented and wired in scenario_processing.py but not used in any published scenario.
     It can be activated by adding energy_efficiency to a scenario's energy_policies config.
"""
from typing import Optional, List, Union, Literal, Dict
from pydantic import BaseModel, Field, ConfigDict


class InputConfig(BaseModel):
    """Configuration model for input settings."""
    ev_projections: List[str] = Field(
        default=["usa", "row", "cfe", "inecc"],
        description="List of EV projection names"
    )
    baseline_load_profiles: List[str] = Field(
        default=["BAU", "R1", "R2"],
        description="List of baseline load profile cases"
    )
    input_directory: str = Field(
        default="inputs_full_lp_case/all_mexico_example",
        description="Path to input directory"
    )
    output_directory: str = Field(
        default="outputs",
        description="Path to output directory"
    )
    aggregate_national: bool = Field(
        default=False,
        description="Sum per-city load profiles into a national total and save alongside city-level outputs"
    )
    reference_timezone: str = Field(
        default="UTC-6",
        description=(
            "Reference timezone used to normalize all city load profiles. "
            "Default is 'UTC-6' (Mexico City CST). Set to 'UTC-5' for CDT-adjusted runs. "
            "Paper (Maldonado et al. 2024) uses UTC-6; the 'UTC-5' in the paper is a typo."
        )
    )

    model_config = ConfigDict(extra="allow")  # Allow extra fields for backward compatibility


class EnergyEfficiencyParams(BaseModel):
    """
    Parameters for the runtime Energy Efficiency policy.

    This is approach #2 (see module docstring). Applies a multiplicative coefficient
    to reduce a load profile during specified hours. Not used in published scenarios —
    published paper uses R1/R2 pre-processed baselines instead.
    """
    energy_efficiency_hours: List[int] = Field(
        default_factory=lambda: list(range(24)),
        description="Hours during which energy efficiency is applied"
    )
    energy_efficiency_coeff: float = Field(
        default=0.95,
        ge=0.0,
        le=1.0,
        description="Energy efficiency coefficient (0.0 to 1.0)"
    )
    target: Literal["base_load_profile", "ev_load_profile", "total_load_profile"] = Field(
        default="base_load_profile",
        description="Target load profile for energy efficiency"
    )


class DemandResponseParams(BaseModel):
    """Parameters for Demand Response policy."""
    dr_n_to_transfer: int = Field(
        default=4,
        ge=0,
        description="Number of hours to transfer in demand response"
    )
    dr_window_size: int = Field(
        default=24,
        ge=1,
        description="Window size for demand response in hours"
    )
    target: Literal["base_load_profile", "ev_load_profile", "total_load_profile"] = Field(
        default="base_load_profile",
        description="Target load profile for demand response"
    )


class LMPOptimizationParams(BaseModel):
    """Parameters for Local Marginal Price Optimization policy."""
    pct_evs_charging: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Percentage of EVs participating in charging optimization"
    )
    l2_reg_coeff: float = Field(
        default=0.5,
        ge=0.0,
        description="L2 regularization coefficient"
    )
    target: Literal["base_load_profile", "ev_load_profile", "total_load_profile"] = Field(
        default="ev_load_profile",
        description="Target load profile for LMP optimization"
    )
    lmp_energy_floor: Optional[float] = Field(
        default=None,
        description="Minimum energy price floor for LMP optimization"
    )
    lmp_energy_ceiling: Optional[float] = Field(
        default=None,
        description="Maximum energy price ceiling for LMP optimization"
    )
    lmp_relevant_hours: Dict[str, List[int]] = Field(
        default_factory=lambda: {
            "home": [0, 1, 2, 3, 4, 5, 6, 20, 21, 22, 23],
            "work": [11, 12, 13, 14, 15],
            "social": []
        },
        description="Hours per charger type included in LMP optimization"
    )


class ScenarioParameters(BaseModel):
    """Parameters for a scenario."""
    baseline_load_profile: str = Field(
        description="Baseline load profile case matching a key in baseline_load_profiles of inputs_config.yaml"
    )
    energy_policies: Optional[Union[
        str,
        List[str],
        dict
    ]] = Field(
        default=None,
        description="Energy policies to apply. Can be a string, list of strings, or dict with policy parameters"
    )
    ev_charging_hours: Optional[str] = Field(
        default=None,
        description=(
            "Fixed EV charging start time (e.g., '19:00'). "
            "NOTE: not yet implemented — setting this field currently has no effect."
        )
    )

    model_config = ConfigDict(extra="allow")


class ScenarioConfig(BaseModel):
    """Configuration for a single scenario."""
    name: str = Field(description="Name of the scenario")
    parameters: ScenarioParameters = Field(description="Scenario parameters")

    @classmethod
    def from_dict(cls, scenario_key: str, scenario_data: dict) -> 'ScenarioConfig':
        """Create ScenarioConfig from dictionary (YAML structure)."""
        name = scenario_data.get('name', scenario_key)
        parameters = scenario_data.get('parameters', {})
        return cls(name=name, parameters=ScenarioParameters(**parameters))


class ScenarioConfigDict(BaseModel):
    """Container for multiple scenario configurations."""
    scenarios: dict[str, ScenarioConfig] = Field(
        default_factory=dict,
        description="Dictionary of scenario configurations"
    )

    @classmethod
    def from_yaml_dict(cls, yaml_data: dict) -> 'ScenarioConfigDict':
        """Create ScenarioConfigDict from YAML dictionary."""
        scenarios = {}
        for key, value in yaml_data.items():
            if isinstance(value, dict) and 'name' in value and 'parameters' in value:
                scenarios[key] = ScenarioConfig.from_dict(key, value)
        return cls(scenarios=scenarios)
