'''
This is the main function for this entire directory. 
The goal is to get all of the policies into a pd.Dataframe
to save to file. Here are the most important functions: 

(1) get_representative_week_profile: group load to get representative
    overall, weekday, and weekend profiles
(2) get_all_relevant_lps_and_policies: gets all policies relevant to this 
    publication including 'energy_efficiency_base', 'energy_efficiency_demand_response', 
    'energy_efficiency_base_lmp_ev', 'lmp_values'
(3) get_all_relevant_lps_and_policies_from_csv: takes csv files and loads items into (2)
(4) get_all_relevant_lps_and_policies_all_cities: loops through all cities and 
    performs (3) on each of them. 
'''
import os, sys
import argparse
import pandas as pd 
import numpy as np 
import pickle
import timestring
from analysis_utils import OVERALL
import policy_utils as pu
import general_utils as gu
import ev_prof_and_charger_lp as epacl
import lmp_utils as lu
from functools import reduce
import utils as u
import scenario_processing as s
import logging
from multiprocessing import Pool, cpu_count
from functools import partial

def _worker_initializer(log_level):
    """Configure logging in worker processes to match the main process level.

    The Scenario logger is silenced in workers because scenario setup details
    (policies, baseline case) are redundant there — the main process already
    logs them after pool.map() returns, and per-city stats cover everything
    meaningful.
    """
    """Configure logging in worker processes to match the main process level."""
    import logging
    import sys
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(log_level)
    handler.setFormatter(logging.Formatter('%(levelname)s [worker] - %(message)s'))
    root = logging.getLogger()
    root.setLevel(log_level)
    root.handlers = [handler]
    # Suppress Scenario-level chatter in workers (policy listing, no-policy
    # notices) — these fire once per city and add no new information.
    logging.getLogger('Scenario').setLevel(logging.WARNING)


def _process_city_worker(args):
    """
    Standalone worker function for processing a single city.
    This function is called by multiprocessing workers.
    Must be at module level for pickling.
    """
    (projection, scenario_name, scenario_parameters, city_name,
     input_directory, output_directory, lp_cases, ev_projections_paths,
     ev_csv_path, chr_pdf_path, chr_pdf_hr_offset_path,
     chr_class_path, ev_habits_path, reference_timezone) = args
    
    try:
        # Import here to avoid circular imports in multiprocessing
        import os
        import time
        import scenario_processing as s
        import general_utils as gu
        import ev_prof_and_charger_lp as epacl
        from functools import reduce
        import pandas as pd

        t_start = time.time()
        
        # Create a logger for this worker
        worker_logger = logging.getLogger(f"EVLPA.worker.{city_name}")
        worker_logger.debug(f"Worker processing city: {city_name}")
        
        # Create scenario instance
        scenario = s.Scenario(scenario_name, scenario_parameters, output_directory, projection, input_directory)

        # Get city to LP path mapping
        city_to_lp_path = gu.get_city_to_lp_dictionary(input_directory, lp_cases)
        
        # Load charger LPs (cached in pickle, so this is fast)
        ev_prof_pkl_path = os.path.join(output_directory, f"ev_profs_{projection}.pkl")
        charger_lps_pkl_path = os.path.join(output_directory, f"chr_lps_{projection}.pkl")
        _, charger_lps = epacl.get_ev_prof_and_charger_lps_into_pkl(
            ev_projections_paths[projection],
            ev_csv_path,
            chr_pdf_path,
            chr_pdf_hr_offset_path,
            chr_class_path,
            ev_habits_path,
            ev_prof_pkl_path,
            charger_lps_pkl_path,
            reference_timezone=reference_timezone,
        )
        
        # Get stacked load profile (similar to get_stacked_lp_df)
        list_lp_df = []
        for lp_case_path in city_to_lp_path[city_name]:
            city_rep_lp = charger_lps[city_name]
            normalized_path = lp_case_path.replace("\\", "/")
            path_parts = normalized_path.split("/")
            case_in_path_raw = None
            for part in path_parts:
                if part.startswith("load_profiles_"):
                    case_in_path_raw = part.replace("load_profiles_", "")
                    break
            
            if case_in_path_raw is None:
                if f"{input_directory}/load_profiles_" in normalized_path:
                    case_in_path_raw = normalized_path.split(f"{input_directory}/load_profiles_")[1].split("/")[0]
                else:
                    raise ValueError(f"Could not extract case name from path: {lp_case_path}")
            
            # Match case-insensitively
            case_in_path = None
            for config_case in lp_cases:
                if config_case.upper() == case_in_path_raw.upper():
                    case_in_path = config_case
                    break
            
            if case_in_path is None:
                raise ValueError(f"Case '{case_in_path_raw}' from path does not match any configured cases: {lp_cases}")
            
            lp_df = pd.read_csv(lp_case_path)
            if 'Unnamed: 0' in lp_df.columns:
                lp_df = lp_df.drop('Unnamed: 0', axis=1)
            
            # Stack LP with EV (simplified version)
            from analysis_utils import OVERALL
            import timestring
            
            new_col_name = "total_load_with_evs"
            lp_val_from_dt = lambda dt_str: _get_value_from_daily_rep_new_lp(dt_str, city_rep_lp)
            lp_df[f'{new_col_name}_{case_in_path}'] = lp_df['datetime'].apply(lp_val_from_dt) / 1000
            lp_df.rename(columns={'load': f'load_{case_in_path}'}, inplace=True)
            lp_df[f'{new_col_name}_{case_in_path}'] = lp_df[f'load_{case_in_path}'] + lp_df[f'{new_col_name}_{case_in_path}']
            
            list_lp_df.append(lp_df)
        
        df_load = reduce(lambda left, right: pd.merge(left, right, on=['datetime'], how='outer'), list_lp_df)
        
        # Attach already-loaded charger LPs to the scenario so LMPOptimization
        # can reuse them without re-reading the pickle file, avoiding a race
        # condition when multiple workers write/read the same file concurrently.
        scenario._charger_lps = charger_lps

        # Run scenario for this city
        scenario.run_scenario_city(df_load, city_name)
        
        elapsed = time.time() - t_start
        base_s = scenario.dict_current_base_load_profile_series.get(city_name)
        ev_s   = scenario.dict_current_ev_load_profile_series.get(city_name)
        total_s = scenario.dict_current_total_load_profile_series.get(city_name)
        worker_logger.debug(
            f"City {city_name} done in {elapsed:.1f}s — "
            f"base peak={base_s.max():.3f}, ev peak={ev_s.max():.3f}, total peak={total_s.max():.3f}"
        )
        # Return the city's load profile series
        return {
            'city_name': city_name,
            'base_series': base_s,
            'ev_series': ev_s,
            'total_series': total_s
        }
    except Exception as e:
        worker_logger = logging.getLogger(f"EVLPA.worker.{city_name}")
        worker_logger.exception(f"Failed to process city {city_name}: {e}")
        raise

def _get_value_from_daily_rep_new_lp(dt_str, daily_rep_new_lp):
    """Helper function for worker"""
    from analysis_utils import OVERALL
    import timestring
    dt_val = timestring.Date(dt_str).date
    yr = dt_val.year
    hr = dt_val.hour
    return daily_rep_new_lp[yr][OVERALL][hr]

class EVLPA():
    def __init__(self, n_workers=None):
        self.logger = logging.getLogger("EVLPA")
        self.logger.info("Initializing EV Load Profile Analysis")
        
        # Set number of workers for parallel processing
        if n_workers is None:
            # Default to number of CPU cores, but leave 1 core free
            self.n_workers = max(1, cpu_count() - 1)
        else:
            self.n_workers = max(1, n_workers)
        
        self.logger.info(f"Using {self.n_workers} worker(s) for parallel processing")
        
        # Load configuration using Pydantic models
        self.input_config = u.ReadConfig('','inputs_config.yaml').get_input_config()
        self.scenario_config = u.ReadConfig('', 'scenario_config.yaml').get_scenario_config()
        
        self.aggregate_national = self.input_config.aggregate_national

        # Store reference timezone as instance attribute and pass explicitly to all
        # functions that need it — avoids mutating module-level epacl.REFERENCE state.
        self.reference_timezone = self.input_config.reference_timezone
        self.logger.debug(f"Reference timezone: {self.reference_timezone}")

        # Backward compatibility: also provide dict access
        self.config_dict = self.input_config.model_dump()
        self.scenario_dict = {k: v.model_dump() for k, v in self.scenario_config.scenarios.items()}
        
        # Use Pydantic model attributes
        self.input_directory = self.input_config.input_directory
        self.output_directory = self.input_config.output_directory
        self.lp_cases = self.input_config.baseline_load_profiles
        self.projections = self.input_config.ev_projections
        self.ev_projections_paths = {projection: f"{self.input_directory}/ev_projections_{projection}.csv" for projection in self.projections}
        self.ev_csv_path = f"{self.input_directory}/ev.csv"
        self.chr_pdf_path = f"{self.input_directory}/charger_pdf.csv"
        self.chr_pdf_hr_offset_path = f"{self.input_directory}/city_timezones.csv"
        self.chr_class_path = f"{self.input_directory}/charger_class.csv"
        self.ev_habits_path = f"{self.input_directory}/ev_habits.csv"
        self.city_list = gu.get_city_list(self.input_directory, self.lp_cases)
        
        self.logger.info(f"Configuration loaded: {len(self.lp_cases)} load profile cases, {len(self.projections)} projections, {len(self.scenario_dict)} scenarios, {len(self.city_list)} cities")
        self.logger.debug(f"Input directory: {self.input_directory}")
        self.logger.debug(f"Output directory: {self.output_directory}")
        self.logger.debug(f"Number of cities: {len(self.city_list)}")

    def get_representative_week_profile(self, load_profile_csv):
        '''
        INPUTS
        -----------
        load_profile_csv (string): This is a csv file that has two columns ['datetime', 'load']

        OUTPUTS
        -------
        repr_day_load_lp (dictionary): load_type (string) -> representative load (size 24 np.int array)

        '''
        self.logger.debug(f"Processing representative week profile from: {load_profile_csv}")
        try:
            chr_lp = pd.read_csv(load_profile_csv)
            chr_lp = chr_lp[['datetime', 'load']]

            chr_lp["weekday"] = chr_lp['datetime'].apply(gu.get_weekday)
            chr_lp["hour"] = chr_lp['datetime'].apply(gu.get_hour)

            overall_df = chr_lp.copy()
            weekdays_df = chr_lp.copy()
            weekend_df = chr_lp.copy()

            overall = overall_df.groupby(['hour'], as_index=False).mean()['load']
            weekdays = weekdays_df[weekdays_df['weekday'].isin(gu.WEEKDAYS[:5])].groupby(['hour'], as_index=False).mean()['load']
            weekend = weekend_df[weekend_df['weekday'].isin(gu.WEEKDAYS[5:])].groupby(['hour'], as_index=False).mean()['load']

            repr_day_load_lp = {}
            repr_day_load_lp['overall'] = list(overall)
            repr_day_load_lp['weekday'] = list(weekdays)
            repr_day_load_lp['weekend'] = list(weekend)
            
            self.logger.debug(f"Generated representative profiles: {list(repr_day_load_lp.keys())}")
            return repr_day_load_lp
        except Exception as e:
            self.logger.exception(f"Error processing representative week profile from {load_profile_csv}: {e}")
            raise

    def get_value_from_daily_rep_new_lp(self, dt_str, daily_rep_new_lp):
        '''
        DESCRIPTION
        -----------
        This function converts the stringified datetime index, gets the year and hour
        out of it, and gets the actual load value from a daily representation of the
        load profile. This is useful for stacking the EV on top of your regular load profile,
        since we have daily representative loads for each category of EV charger.

        INPUTS
        ------
        dt_str (string): stringified datetime, of the form, for example, "2020-01-01 09:00:00"
        daily_rep_new_lp (dictionary): {year: {type: {hr: load}}}

        OUTPUTS
        -------
        load (float): value of electrical load at that time
        '''
        try:
            dt_val = timestring.Date(dt_str).date
            yr = dt_val.year
            hr = dt_val.hour
            return daily_rep_new_lp[yr][OVERALL][hr]
        except Exception as e:
            self.logger.error(f"Error getting value from daily rep LP for {dt_str}: {e}")
            raise

    def stack_lp_with_ev(self, original_lp_df, daily_rep_new_lp, lp_case):
        '''
        This function is mostly useful with adding the EV load to a base load.

        Here, we do the following:
        (1) Index must be datetime. If it isn't, check the columns and make it a datetime index
        (2) For each index, Look at the date. Figure out the year and hour. Construct a new column
        (3) Create an "Overall column" that adds the new LP and the equivalent LP together.
        '''
        self.logger.debug(f"Stacking load profile with EV for case: {lp_case}")

        new_col_name = "total_load_with_evs"

        lp_val_from_dt = lambda dt_str: self.get_value_from_daily_rep_new_lp(dt_str, daily_rep_new_lp)
        original_lp_df[f'{new_col_name}_{lp_case}'] = original_lp_df['datetime'].apply(lp_val_from_dt) / 1000

        original_lp_df.rename(columns={'load': f'load_{lp_case}'}, inplace=True)

        original_lp_df[f'{new_col_name}_{lp_case}'] = original_lp_df[f'load_{lp_case}'] + original_lp_df[
            f'{new_col_name}_{lp_case}']
        return original_lp_df

    def get_charger_lps(self, projection):
        ev_prof_pkl_path = os.path.join(self.output_directory, f"ev_profs_{projection}.pkl")
        charger_lps_pkl_path = os.path.join(self.output_directory, f"chr_lps_{projection}.pkl")

        ev_cached = os.path.exists(ev_prof_pkl_path)
        chr_cached = os.path.exists(charger_lps_pkl_path)
        self.logger.debug(
            f"Charger LPs [{projection}]: "
            f"ev_profs={'cache hit' if ev_cached else 'computing'}, "
            f"chr_lps={'cache hit' if chr_cached else 'computing'}"
        )
        
        try:
            _, charger_lps = epacl.get_ev_prof_and_charger_lps_into_pkl(
                self.ev_projections_paths[projection],
                self.ev_csv_path,
                self.chr_pdf_path,
                self.chr_pdf_hr_offset_path,
                self.chr_class_path,
                self.ev_habits_path,
                ev_prof_pkl_path,
                charger_lps_pkl_path,
                reference_timezone=self.reference_timezone,
            )
            self.logger.debug(f"Charger LPs ready for {len(charger_lps)} cities: {sorted(charger_lps.keys())}")
            return charger_lps
        except Exception as e:
            self.logger.exception(f"Error getting charger load profiles for {projection}: {e}")
            raise

    def get_stacked_lp_df(self, projection, city):
        self.logger.debug(f"Getting stacked load profile for {city} (projection: {projection})")
        
        try:
            city_to_lp_path = gu.get_city_to_lp_dictionary(self.input_directory, self.lp_cases)
            charger_lps = self.get_charger_lps(projection)
            list_lp_df = list()

            for lp_case_path in city_to_lp_path[city]:
                city_rep_lp = charger_lps[city]
                # Handle both Windows and Linux path separators
                normalized_path = lp_case_path.replace("\\", "/")
                # Extract case name from directory path (e.g., load_profiles_BAU/city_lp.csv -> BAU)
                path_parts = normalized_path.split("/")
                case_in_path_raw = None
                for part in path_parts:
                    if part.startswith("load_profiles_"):
                        case_in_path_raw = part.replace("load_profiles_", "")
                        break
                
                if case_in_path_raw is None:
                    # Fallback: try to extract from full path string
                    if f"{self.input_directory}/load_profiles_" in normalized_path:
                        case_in_path_raw = normalized_path.split(f"{self.input_directory}/load_profiles_")[1].split("/")[0]
                    else:
                        raise ValueError(f"Could not extract case name from path: {lp_case_path}")
                
                # Match case-insensitively to config cases and use the config case (important for Linux case-sensitivity)
                case_in_path = None
                for config_case in self.lp_cases:
                    if config_case.upper() == case_in_path_raw.upper():
                        case_in_path = config_case
                        break
                
                if case_in_path is None:
                    raise ValueError(f"Case '{case_in_path_raw}' from path does not match any configured cases: {self.lp_cases}")
                
                self.logger.debug(f"Processing load profile case: {case_in_path} for {city} (extracted from path as: {case_in_path_raw})")
                
                lp_df = pd.read_csv(lp_case_path)

                if 'Unnamed: 0' in lp_df.columns:
                    lp_df = lp_df.drop('Unnamed: 0', axis=1)

                list_lp_df.append(self.stack_lp_with_ev(lp_df, city_rep_lp, case_in_path))
            
            new_lp_df = reduce(lambda left, right: pd.merge(left, right, on=['datetime'], how='outer'), list_lp_df)
            self.logger.debug(
                f"Stacked LP [{city}]: {new_lp_df.shape[0]} rows x {new_lp_df.shape[1]} cols, "
                f"cols={list(new_lp_df.columns)}, "
                f"dates=[{new_lp_df['datetime'].iloc[0]} .. {new_lp_df['datetime'].iloc[-1]}]"
            )
            return new_lp_df
        except Exception as e:
            self.logger.exception(f"Error getting stacked load profile for {city}: {e}")
            raise

    def _sort_by_datetime(self, df):
        '''
        Sort the load profile DataFrame chronologically by its datetime index.

        Source data can arrive with hours out of order within each day
        (e.g. 01:00, 02:00, …, 23:00, 00:00). Converting the index to proper
        datetime and sorting restores the natural 00:00–23:00 daily order.

        Applied to the final concatenated DataFrame just before saving, so that
        intermediate calculations are unaffected.
        '''
        df = df.copy()
        df.index = pd.to_datetime(df.index)
        was_sorted = df.index.is_monotonic_increasing
        result = df.sort_index()
        self.logger.debug(
            f"Sort: {len(result)} rows, index was {'already sorted' if was_sorted else 'OUT OF ORDER — fixed'}, "
            f"date range=[{result.index[0]} .. {result.index[-1]}]"
        )
        return result

    def get_national_load_profile(self, df_city_profiles):
        '''
        Sum per-city load profiles into a single national aggregate series.

        INPUTS
        ------
        df_city_profiles (pd.DataFrame): datetime-indexed DataFrame with one
            column per city, as returned by Scenario.get_updated_load_profile().

        OUTPUTS
        -------
        df_national (pd.DataFrame): datetime-indexed DataFrame with a single
            "national" column containing the sum across all cities.
        '''
        self.logger.debug(
            f"Aggregating {len(df_city_profiles.columns)} cities into national profile: "
            f"{list(df_city_profiles.columns)}"
        )
        national_series = df_city_profiles.sum(axis=1)
        national_series.name = "national"
        self.logger.debug(
            f"National profile: n={len(national_series)}, "
            f"min={national_series.min():.3f}, max={national_series.max():.3f}, "
            f"mean={national_series.mean():.3f}, total={national_series.sum():.1f}"
        )
        return national_series.to_frame()

    def get_res_lp_df_iterate_cities(self, projection):
        self.logger.debug(f"Starting iteration over cities for projection: {projection}")
        self.logger.debug(f"Processing {len(self.city_list)} cities")

        # Pre-load charger LPs once per projection (shared across cities)
        self.logger.debug("Pre-loading charger load profiles...")
        _ = self.get_charger_lps(projection)

        # Use Pydantic models for scenarios
        for scenario_key, scenario_config in self.scenario_config.scenarios.items():
            scenario_name = scenario_config.name
            scenario_parameters = scenario_config.parameters.model_dump()

            self.logger.info(f"Processing scenario: {scenario_name}")
            
            try:
                # Prepare arguments for parallel processing
                if self.n_workers > 1 and len(self.city_list) > 1:
                    # Parallel processing
                    self.logger.info(f"Processing {len(self.city_list)} cities in parallel using {self.n_workers} workers")
                    
                    # Prepare arguments for each city
                    city_args = [
                        (projection, scenario_name, scenario_parameters, city_name,
                         self.input_directory, self.output_directory, self.lp_cases,
                         self.ev_projections_paths, self.ev_csv_path, self.chr_pdf_path,
                         self.chr_pdf_hr_offset_path, self.chr_class_path, self.ev_habits_path,
                         self.reference_timezone)
                        for city_name in self.city_list
                    ]
                    
                    # Process cities in parallel
                    log_level = logging.getLogger().level
                    with Pool(processes=self.n_workers,
                              initializer=_worker_initializer,
                              initargs=(log_level,)) as pool:
                        results = pool.map(_process_city_worker, city_args)
                    
                    # Reconstruct scenario with results
                    scenario = s.Scenario(scenario_name, scenario_parameters, self.output_directory, projection, self.input_directory)


                    for result in results:
                        city_name = result['city_name']
                        if result['base_series'] is not None:
                            scenario.dict_current_base_load_profile_series[city_name] = result['base_series']
                        if result['ev_series'] is not None:
                            scenario.dict_current_ev_load_profile_series[city_name] = result['ev_series']
                        if result['total_series'] is not None:
                            scenario.dict_current_total_load_profile_series[city_name] = result['total_series']
                    
                    self.logger.info(f"Completed parallel processing of {len(results)} cities")
                else:
                    # Sequential processing (fallback or single worker)
                    self.logger.info(f"Processing {len(self.city_list)} cities sequentially")
                    scenario = s.Scenario(scenario_name, scenario_parameters, self.output_directory, projection, self.input_directory)

                    for i, city_name in enumerate(self.city_list, start=1):
                        self.logger.info(f"Processing city {i}/{len(self.city_list)}: {city_name}")
                        self.logger.debug(f"Processing city: {city_name}")
                        try:
                            df_load = self.get_stacked_lp_df(projection, city_name)  
                            scenario.run_scenario_city(df_load, city_name)
                        except Exception as e:
                            self.logger.exception(f"Failed to process city {city_name}: {e}")
                            raise

                self.logger.info('Concatenating load profiles')
                df_concatenated = scenario.get_updated_load_profile()
                df_concatenated = self._sort_by_datetime(df_concatenated)
                self.logger.debug(
                    f"Final output [{scenario_name}/{projection}]: "
                    f"{df_concatenated.shape[0]} rows x {df_concatenated.shape[1]} cities, "
                    f"date range=[{df_concatenated.index[0]} .. {df_concatenated.index[-1]}]"
                )

                output_path = f"{self.output_directory}/{projection}/load_profiles_{scenario_name}.csv"
                gu.dir_exists(output_path)
                df_concatenated.to_csv(output_path)
                self.logger.info(f"Saved load profiles to: {output_path}")

                if self.aggregate_national:
                    df_national = self.get_national_load_profile(df_concatenated)
                    national_output_path = f"{self.output_directory}/{projection}/load_profiles_{scenario_name}_national.csv"
                    gu.dir_exists(national_output_path)
                    df_national.to_csv(national_output_path)
                    self.logger.info(f"Saved national load profile to: {national_output_path}")
                
            except Exception as e:
                self.logger.exception(f"Error processing scenario {scenario_name}: {e}")
                raise

    def run(self):
        self.logger.info(f"Performing analysis on projections: {self.projections}")

        for i, projection in enumerate(self.projections, start=1):
            try:
                self.logger.info(f"Projection {i}/{len(self.projections)}")
                self.get_res_lp_df_iterate_cities(projection)

            except Exception as e:
                self.logger.exception(f"Error processing projection {projection}: {e}")
                raise


