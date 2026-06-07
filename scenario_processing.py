from abc import ABC, abstractmethod
from typing import Union, Dict, Any
import lmp_utils as lu
import policy_utils as pu
import pickle
import os
import pandas as pd
import logging
from models import (
    EnergyEfficiencyParams,
    DemandResponseParams,
    LMPOptimizationParams,
    ScenarioParameters
)


def _series_stats(series):
    """Return a compact one-line stats string for a pd.Series at DEBUG boundaries."""
    return (
        f"n={len(series)}, "
        f"dates=[{series.index[0]} .. {series.index[-1]}], "
        f"min={series.min():.3f}, max={series.max():.3f}, mean={series.mean():.3f}"
    )

class EnergyPolicy(ABC):
    """
    Returns load after energy efficiency policy.
    """
    def __init__(self, scenario, params=None):
        self.scenario = scenario
        self._params = params or {}
        self.logger = logging.getLogger(f"Scenario.{scenario.name}.{self.__class__.__name__}")

    @property
    @abstractmethod
    def policy_type(self):
        """Return the type of the energy policy."""
        pass

    @property
    def params(self):
        return self._params

    @abstractmethod
    def apply_policy(self):
        """Define how the policy is applied to the scenario."""
        pass

class EnergyEfficiency(EnergyPolicy):
    @property
    def policy_type(self):
        return "Energy Efficiency"

    @property
    def params(self):
        if self._params is None:
            return EnergyEfficiencyParams().model_dump()
        return EnergyEfficiencyParams(**self._params).model_dump()

    def apply_policy(self):
        """
        Applied by default in base
        """
        energy_efficiency_coeff = self.params['energy_efficiency_coeff']
        energy_efficiency_hours = self.params['energy_efficiency_hours']
        target = self.params['target']

        if target == 'total_load_profile':
            load_profile_series = self.scenario.dict_current_total_load_profile_series[self.scenario.city_name]
        elif target == 'ev_load_profile':
            load_profile_series = self.scenario.dict_current_ev_load_profile_series[self.scenario.city_name]
        else:
            load_profile_series = self.scenario.dict_current_base_load_profile_series[self.scenario.city_name]

        self.logger.debug(f"Applying Energy Efficiency Policy with efficiency of {energy_efficiency_coeff*100}%")
        self.logger.debug(f"Using {target} parameter on window: {energy_efficiency_hours}")

        total_before = load_profile_series.sum()
        peak_before = load_profile_series.max()

        res_load = pu.efficiency_improvement(load_profile_series, energy_efficiency_hours, energy_efficiency_coeff)

        self.logger.debug(
            f"  EE result [{self.scenario.city_name}]: "
            f"total {total_before:.2f} -> {res_load.sum():.2f} "
            f"({(res_load.sum()/total_before - 1)*100:+.1f}%), "
            f"peak {peak_before:.2f} -> {res_load.max():.2f} "
            f"({(res_load.max()/peak_before - 1)*100:+.1f}%)"
        )

        city_name = self.scenario.city_name
        if target == 'base_load_profile':
            self.scenario.dict_current_base_load_profile_series[city_name] = res_load
            self.scenario.dict_current_total_load_profile_series[city_name] = res_load + self.scenario.dict_current_ev_load_profile_series[city_name]
        elif target == 'ev_load_profile':
            self.scenario.dict_current_ev_load_profile_series[city_name] = res_load
            self.scenario.dict_current_total_load_profile_series[city_name] = self.scenario.dict_current_base_load_profile_series[city_name] + res_load
        else:
            original_total = self.scenario.dict_current_total_load_profile_series[city_name]
            ratio = (res_load / original_total).fillna(1.0)
            self.scenario.dict_current_total_load_profile_series[city_name] = res_load
            self.scenario.dict_current_base_load_profile_series[city_name] *= ratio
            self.scenario.dict_current_ev_load_profile_series[city_name] *= ratio

class DemandResponse(EnergyPolicy):
    @property
    def policy_type(self):
        return "Demand Response"

    @property
    def params(self):
        if self._params is None:
            return DemandResponseParams().model_dump()
        return DemandResponseParams(**self._params).model_dump()

    def apply_policy(self):
        """
        Applied by default in base
        """

        dr_n_to_transfer = self.params['dr_n_to_transfer']
        dr_window_size = self.params['dr_window_size']
        target = self.params['target']

        if target == 'total_load_profile':
            load_profile_series = self.scenario.dict_current_total_load_profile_series[self.scenario.city_name]
        elif target == 'ev_load_profile':
            load_profile_series = self.scenario.dict_current_ev_load_profile_series[self.scenario.city_name]
        else:
            load_profile_series = self.scenario.dict_current_base_load_profile_series[self.scenario.city_name]

        self.logger.debug("Applying Demand Response Policy")
        self.logger.debug(f"Using {target} parameter. Transferring {dr_n_to_transfer}h on a window size {dr_window_size}")

        total_before = load_profile_series.sum()
        peak_before = load_profile_series.max()

        res_load = pu.flexibility_with_max_charging(load_profile_series, dr_window_size, dr_n_to_transfer)

        self.logger.debug(
            f"  DR result [{self.scenario.city_name}]: "
            f"total {total_before:.2f} -> {res_load.sum():.2f} "
            f"({(res_load.sum()/total_before - 1)*100:+.1f}%), "
            f"peak {peak_before:.2f} -> {res_load.max():.2f} "
            f"({(res_load.max()/peak_before - 1)*100:+.1f}%)"
        )

        city_name = self.scenario.city_name
        if target == 'base_load_profile':
            self.scenario.dict_current_base_load_profile_series[city_name] = res_load
            self.scenario.dict_current_total_load_profile_series[city_name] = res_load + self.scenario.dict_current_ev_load_profile_series[city_name]
        elif target == 'ev_load_profile':
            self.scenario.dict_current_ev_load_profile_series[city_name] = res_load
            self.scenario.dict_current_total_load_profile_series[city_name] = self.scenario.dict_current_base_load_profile_series[city_name] + res_load
        else:
            original_total = self.scenario.dict_current_total_load_profile_series[city_name]
            ratio = (res_load / original_total).fillna(1.0)
            self.scenario.dict_current_total_load_profile_series[city_name] = res_load
            self.scenario.dict_current_base_load_profile_series[city_name] *= ratio
            self.scenario.dict_current_ev_load_profile_series[city_name] *= ratio


class LMPOptimization(EnergyPolicy):
    @property
    def policy_type(self):
        return "Local Marginal Price Optimization"

    @property
    def params(self):
        if self._params is None:
            return LMPOptimizationParams().model_dump()
        return LMPOptimizationParams(**self._params).model_dump()

    def apply_policy(self):
        """
        Apply LMP to all EV load or to a fraction. 
        """

        pct_evs_charging = self.params['pct_evs_charging']
        l2_reg_coeff = self.params['l2_reg_coeff']
        target = self.params['target']
        lmp_energy_floor = self.params['lmp_energy_floor']
        lmp_energy_ceiling = self.params['lmp_energy_ceiling']
        lmp_relevant_hours = self.params['lmp_relevant_hours']
        city_name = self.scenario.city_name


        if target == 'total_load_profile':
            load_profile_series = self.scenario.dict_current_total_load_profile_series[self.scenario.city_name]
        elif target == 'base_load_profile':
            load_profile_series = self.scenario.dict_current_base_load_profile_series[self.scenario.city_name]
        else:
            load_profile_series = self.scenario.dict_current_ev_load_profile_series[self.scenario.city_name]

        self.logger.debug("Applying LMP Optimization Policy")
        self.logger.debug(f"Using {target} parameter")
        self.logger.debug(f"EV Pool Share: {pct_evs_charging*100}%")
        self.logger.debug(f"L2 regularization coefficient: {l2_reg_coeff}")

        total_before = load_profile_series.sum()
        peak_before = load_profile_series.max()

        # Prefer charger LPs already loaded in memory (set by worker to avoid
        # concurrent pickle reads/writes across parallel workers).
        if hasattr(self.scenario, '_charger_lps'):
            charger_lps = self.scenario._charger_lps
            self.logger.debug("Using in-memory charger LPs (worker context)")
        else:
            charger_lps_path = f"{self.scenario.output_directory}/chr_lps_{self.scenario.projection}.pkl"
            try:
                with open(charger_lps_path, 'rb') as f:
                    charger_lps = pickle.load(f)
            except Exception as e:
                self.logger.exception(f"Error loading charger load profiles: {e}")
                raise

        lmp_dir = (
            os.path.join(self.scenario.input_directory, "lmp")
            if self.scenario.input_directory
            else None
        )
        res_load = lu.optimal_energy_use_to_series(load_profile_series, pct_evs_charging,
                                        charger_lps, city_name,
                                        lmp_energy_floor, lmp_energy_ceiling,
                                        l2_reg_coeff,
                                        output_dir=self.scenario.output_directory,
                                        lmp_dir=lmp_dir,
                                        lmp_relevant_hours_dict=lmp_relevant_hours)

        self.logger.debug(
            f"  LMP result [{city_name}]: "
            f"total {total_before:.2f} -> {res_load.sum():.2f} "
            f"({(res_load.sum()/total_before - 1)*100:+.1f}%), "
            f"peak {peak_before:.2f} -> {res_load.max():.2f} "
            f"({(res_load.max()/peak_before - 1)*100:+.1f}%)"
        )

        if target == 'base_load_profile':
            self.scenario.dict_current_base_load_profile_series[city_name] = res_load
            self.scenario.dict_current_total_load_profile_series[city_name] = res_load + self.scenario.dict_current_ev_load_profile_series[city_name]
        elif target == 'ev_load_profile':
            self.scenario.dict_current_ev_load_profile_series[city_name] = res_load
            self.scenario.dict_current_total_load_profile_series[city_name] = self.scenario.dict_current_base_load_profile_series[city_name] + res_load
        else:
            original_total = self.scenario.dict_current_total_load_profile_series[city_name]
            ratio = (res_load / original_total).fillna(1.0)
            self.scenario.dict_current_total_load_profile_series[city_name] = res_load
            self.scenario.dict_current_base_load_profile_series[city_name] *= ratio
            self.scenario.dict_current_ev_load_profile_series[city_name] *= ratio




class Scenario:
    def __init__(self, name, parameters: Union[Dict[str, Any], ScenarioParameters], output_directory, projection, input_directory=None):
        self.name = name
        self.output_directory = output_directory
        self.input_directory = input_directory
        self.projection = projection
        self.logger = logging.getLogger(f"Scenario.{name}")

        self.df_load = None
        self.city_name = None
        
        # Convert dict to ScenarioParameters if needed (backward compatibility)
        if isinstance(parameters, dict):
            self.scenario_params = ScenarioParameters(**parameters)
        else:
            self.scenario_params = parameters
        
        self.baseline_load_profile_case = self.scenario_params.baseline_load_profile

        if self.scenario_params.ev_charging_hours is not None:
            self.logger.warning(
                f"[{self.name}] 'ev_charging_hours' is set to "
                f"'{self.scenario_params.ev_charging_hours}' but this parameter is not yet "
                "implemented and will have no effect on outputs."
            )

        self.dict_current_base_load_profile_series = dict()
        self.dict_current_ev_load_profile_series = dict()
        self.dict_current_total_load_profile_series = dict()

        # Handle energy policies if they exist
        self.energy_policies = []
        energy_policies = self.scenario_params.energy_policies
        if energy_policies is not None:
            if isinstance(energy_policies, str):
                policy_obj = self.create_policy(energy_policies, policy_params=None)
                self.energy_policies.append(policy_obj)
            elif isinstance(energy_policies, list):
                for policy in energy_policies:
                    policy_obj = self.create_policy(policy, policy_params=None)
                    self.energy_policies.append(policy_obj)
            elif isinstance(energy_policies, dict):
                for policy, policy_params in energy_policies.items():
                    policy_obj = self.create_policy(policy, policy_params)
                    self.energy_policies.append(policy_obj)

            for energy_policy in self.energy_policies:
                self.logger.debug(f"Policy: {energy_policy.policy_type}\nParams: {energy_policy.params}")

        else:
            self.logger.debug("No energy policies specified for this scenario")

        # INFO summary: one compact line per scenario showing baseline LP case
        # and all policy types with their key parameters.
        if self.energy_policies:
            policy_summaries = []
            for p in self.energy_policies:
                params_str = ", ".join(f"{k}={v}" for k, v in p.params.items() if v is not None)
                policy_summaries.append(f"{p.policy_type}({params_str})")
            self.logger.info(
                f"[{self.name}] baseline={self.baseline_load_profile_case} | "
                f"policies: {' + '.join(policy_summaries)}"
            )
        else:
            self.logger.info(
                f"[{self.name}] baseline={self.baseline_load_profile_case} | no policies"
            )


    def update_parameters(self, df_load, city_name):
        self.df_load = df_load
        self.city_name = city_name

        self.dict_current_base_load_profile_series[city_name] = self.set_baseline_load_profile()
        self.dict_current_ev_load_profile_series[city_name] = self.set_baseline_ev_load_profile()
        self.dict_current_total_load_profile_series[city_name] = self.set_baseline_total_ev_load_profile()

        self.logger.debug(
            f"[{city_name}] Input df_load: {df_load.shape[0]} rows x {df_load.shape[1]} cols"
        )
        self.logger.debug(f"[{city_name}] Base:  {_series_stats(self.dict_current_base_load_profile_series[city_name])}")
        self.logger.debug(f"[{city_name}] EV:    {_series_stats(self.dict_current_ev_load_profile_series[city_name])}")
        self.logger.debug(f"[{city_name}] Total: {_series_stats(self.dict_current_total_load_profile_series[city_name])}")


    def set_baseline_total_ev_load_profile(self):
        return self.df_load.set_index('datetime')[f"total_load_with_evs_{self.baseline_load_profile_case}"]

    def set_baseline_load_profile(self):
        return self.df_load.set_index('datetime')[f"load_{self.baseline_load_profile_case}"]

    def set_baseline_ev_load_profile(self):
        self.df_load[f"ev_load_{self.baseline_load_profile_case}"] = self.df_load[f"total_load_with_evs_{self.baseline_load_profile_case}"] - self.df_load[f"load_{self.baseline_load_profile_case}"]
        return self.df_load.set_index('datetime')[f"ev_load_{self.baseline_load_profile_case}"]

    def create_policy(self, policy_name, policy_params=None):
        try:
            if policy_name == "energy_efficiency":
                return EnergyEfficiency(self, policy_params)
            elif policy_name == "demand_response":
                return DemandResponse(self, policy_params)
            elif policy_name == "local_marginal_price_optimization":
                return LMPOptimization(self, policy_params)
            else:
                raise ValueError(
                    f"Unknown policy '{policy_name}'. Valid options are: "
                    "'energy_efficiency', 'demand_response', 'local_marginal_price_optimization'"
                )
        except Exception as e:
            self.logger.exception(f"Error creating policy '{policy_name}': {e}")
            raise

    def apply_policies(self):
        """
        Apply all policies in sequence, allowing for policies to build upon each other's results.
        Returns a dictionary containing the results of each policy.
        """
        self.logger.debug(f"Applying {len(self.energy_policies)} policy/policies for {self.city_name}")
        for i, policy in enumerate(self.energy_policies, 1):
            self.logger.debug(f"Applying policy {i}/{len(self.energy_policies)}: {policy.policy_type}")
            try:
                policy.apply_policy()
            except Exception as e:
                self.logger.exception(f"Failed to apply policy {i} ({policy.policy_type}): {e}")
                raise

    def get_updated_load_profile(self):

        df_concatenated = pd.concat(self.dict_current_total_load_profile_series, axis=1)
        df_concatenated.columns = self.dict_current_total_load_profile_series.keys()

        self.logger.debug(
            f"Concatenated result: {df_concatenated.shape[0]} rows x {df_concatenated.shape[1]} cities, "
            f"cities={list(df_concatenated.columns)}"
        )
        return df_concatenated

    def run_scenario_city(self, df_load, city_name):

        self.update_parameters(df_load, city_name)
        self.apply_policies()
