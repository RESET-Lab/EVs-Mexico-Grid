'''
lmp_utils.py is a file that aims to optimize different load profiles based on the prices
at particular hours. Every function in general aims to run optimal_energy_use_to_series

(1) get_representative_lmp_by_weekday_month: maps (year, month, weekday) -> lmp_value
(2) optimal_energy_balancing_window: has optimization of load profile based on lmp
(3) calculate_optimal_energy_use_from_lmp_by_chr_type: apply (2) for everything
(4) create_combined_profile_from_energy_use_dict: add result of (3) to overall profile
(5) get_energy_from_dt: read lmp from the dictionary from (1)
(6) calculate_optimal_energy_use_from_lmp: get dictionary for each category
(7) get_lmp_from_dt: get energy from lmp_dict
(8) lmp_series: get the lmp series (just the lmp values, not the load zone)
(9) optimal_energy_use_to_series: get lmp adjusted load profile with just EVs and overall. 
'''

import general_utils as gu
import pandas as pd
import numpy as np
import cvxpy as cp  
import pickle
import os


def get_representative_lmp_by_weekday_month(lmp_df, start_yr=2015, end_yr=2040):
    '''
    DESCRIPTION
    -----------
    So we want to get the lmp by date from 
    our csv file. From there, we group by month. 
    For each month, we group by hour. Then, we 
    create a representative dictionary 

    INPUTS
    ------
    lmp_df (pd.DataFrame): This is a dataframe 
        that has columns ["year", "month", "hour", "lmp"]. 
    start_yr (int): start year of projection
    end_yr (int): end year of the projection

    OUTPUTS
    -------
    lmp_dict (dictionary): {year: {month: {hour: lmp}}}
        year YYYY, month int, hour int, lmp float

    '''
    # load in only lmp into new column using apply
    lmp_df = lmp_df.copy()
    lmp_dict_T = lmp_df.T.to_dict()
    final_lmp_dict = {}
    for index in sorted(list(lmp_dict_T.keys())): 
        index_df = lmp_dict_T[index]
        year = int(index_df['year'])
        month = int(index_df['month'])
        hour = int(index_df['hour'])
        lmp = index_df['lmp']
        gu.add_item_to_yr_month_hr_dict(final_lmp_dict, year, month, hour, lmp)
    return final_lmp_dict

def optimal_energy_balancing_window(yr_month_weekday_hr, energy_window, lmp_dict,
            # lmp_relevant_hours=[0, 1, 2, 3, 4, 5, 6, 20, 21, 22, 23],
            lmp_relevant_hours=[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23],
            lmp_energy_floor=None, lmp_energy_ceiling = None, l2_reg_coeff=0.5):
    '''
    DESCRIPTION
    -----------
    We take a particular window, optimize for the hours in question with the following: 
    minimize (window_energy_use)^T.window_lmp_cost
    s.t. 1^T.(window_energy_use) == 1^T.(old_window_energy_use)
         0 <= window_energy_use[i] <= max(old_window_energy_use)

    INPUTS
    ------
    yr_month_weekday_hr (list): a list of tuples that include the year, month, weekday, and hr. 
        As an example - [("January", "Monday", 2), ...]
    energy_window (list): list of energy consumption, where each index corresponds to the datetime
        described in month_weekday_hr. 
    lmp_dict (dict): dictionary format outputted by get_representative_lmp_by_weekday_month
        {year (int): {month (int): {hour (int): lmp (float)}}}
    lmp_relevant_hours (list): list of hours that are included on our calculations
    lmp_energy_floor (float): This is the min energy that we are interested in for our calculations. 
        If it is inputted as None, then we simply take the minimum value for the energy in the 
        "hours" array.
    lmp_energy_ceiling (float): This is the max energy that we are interested in for our calculations. 
        If it is inputted as None, then we simply take the maximum value for the energy in the 
        "hours" array.
    l2_reg_coeff (float): regularization coefficient that scales the square of the L2 Norm 

    OUTPUTS
    -------
    optimized_energy_window (list): contains the optimized energy consumption for the energy_window
        in question. 
    '''
    #print(lmp_relevant_hours)
    if len(lmp_relevant_hours) == 0: 
        return energy_window
    years, months, weekdays, hours = zip(*yr_month_weekday_hr)
    if isinstance(months[0], str): 
        months = [gu.MONTHS.index(month) + 1 for month in months]
    relevant_energy_vals_indices = [hours.index(hr) for hr in lmp_relevant_hours]
    relevant_energy_vals = np.array([energy_window[index] for index in relevant_energy_vals_indices])
    relevant_lmp_values = np.array([lmp_dict[years[index]][months[index]][hours[index]] for index in relevant_energy_vals_indices])
    
    if lmp_energy_floor is None:
        lmp_energy_floor = min(relevant_energy_vals)
    if lmp_energy_ceiling is None:
        lmp_energy_ceiling = max(relevant_energy_vals)
    total_energy = np.sum(relevant_energy_vals)

    n = len(relevant_energy_vals)
    e = cp.Variable(n)

    objective = cp.Minimize(cp.sum(cp.multiply(relevant_lmp_values, e)) + l2_reg_coeff*cp.norm(e, 2))
    constraints = [e >= lmp_energy_floor, e <= lmp_energy_ceiling, cp.sum(e) == total_energy]
    prob = cp.Problem(objective, constraints)
    prob.solve()
    relevant_optimal_energy_window = e.value

    optimized_energy_window = list(energy_window)
    for i in range(len(relevant_energy_vals_indices)):
        index = relevant_energy_vals_indices[i] 
        optimized_energy_window[index] = relevant_optimal_energy_window[i]
    return optimized_energy_window


def calculate_optimal_energy_use_from_lmp_by_chr_type(charger_lps, charger_type, pct_evs_charging, city_name, lmp_dict,
            # lmp_relevant_hours=[0, 1, 2, 3, 4, 5, 6, 20, 21, 22, 23],
            lmp_relevant_hours=[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23],
            lmp_energy_floor = None, lmp_energy_ceiling = None, l2_reg_coeff=0.5):
    '''4
    DESCRIPTION
    -----------
    The goal of this is to create a new function that gets the optimal energy sage in the case that, say, a smart
    charger wants to save money with LMP in mind.

    INPUTS
    ------
    charger_lps (dictionary): This dictionary consists of the following mapping -
        city_name -> year -> daily_profile_by_ev (dictionary)
        daily_profile_by_ev is a dictionary with two types of keys. These are -
            charger_class => np.array (size 24, by hour, where value is the load at that time),
            ev => individual_ev_profile_dict
    charger_type (string): type of charger (probably 'home', 'work', 'social')
    city_name (string): name of city you're interested in a load profile for
    lmp_dict (dictionary): {year: {month: {hour: lmp}}}
    lmp_relevant_hours (list): list of hours that are included on our calculations
    lmp_energy_floor (float): This is the min energy that we are interested in for our calculations.
        If it is inputted as None, then we simply take the minimum value for the energy in the
        "hours" array.
    lmp_energy_ceiling (float): This is the max energy that we are interested in for our calculations.
        If it is inputted as None, then we simply take the maximum value for the energy in the
        "hours" array.
    l2_reg_coeff (float): regularization coefficient that scales the square of the L2 Norm

    OUTPUTS
    -------
    optimal_energy_use_dict (dictionary): {year (int): {month (str): {weekday (str): optimized energy window}}}
    '''
    # create empty optimal_energy_use_dict
    optimal_energy_use_dict = {}
    optimal_energy_use_dict_fraction = {}

    # Loop through year, month, weekday, hour
    city_charger_lps = charger_lps[city_name]
    years = list(sorted(set(lmp_dict.keys()).intersection(set(city_charger_lps.keys()))))
    for year in years:
        # select proper lp from charger type
        cur_charger_lp = city_charger_lps[year][charger_type]
        months = [gu.MONTHS[month_int - 1] for month_int in list(sorted(lmp_dict[year].keys()))]
        for month in months:
            for weekday in gu.WEEKDAYS:
                years = [year for i in range(24)]
                months = [month for i in range(24)]
                weekdays = [weekday for i in range(24)]
                hours = [i for i in range(24)]
                # Get an array of zipped value of above, size 24
                yr_month_weekday_hr = zip(years, months, weekdays, hours)
                yr_month_weekday_hr_f = zip(years, months, weekdays, hours)
                # Get energy usage for that
                energy_window = pct_evs_charging*cur_charger_lp
                # Run function to get new optimal energy window
                optimal_energy_window = optimal_energy_balancing_window(yr_month_weekday_hr, energy_window, lmp_dict,
                                                lmp_relevant_hours=lmp_relevant_hours,
                                                lmp_energy_floor=lmp_energy_floor, lmp_energy_ceiling=lmp_energy_ceiling,
                                                l2_reg_coeff=l2_reg_coeff)
                # Add to dictionary by year, month, weekday
                gu.add_item_to_yr_month_weekday_hr_dict(dictionary=optimal_energy_use_dict,
                        year=year, month=month, weekday=weekday, hr=None, item=optimal_energy_window)

    return optimal_energy_use_dict

def create_combined_profile_from_energy_use_dict(energy_use_dict):
    '''
    DESCRIPTION
    -----------
    We want to take an energy_use_dict that may have a number of
    different charger types and combine the dictionaries to create a
    single one that covers EV energy use in general.

    INPUTS
    ------
    energy_use_dict (dictionary): {charger_type: {year: {month:
        {weekday: optimized energy window}}}}
    '''
    all_energy_use_dict = {}
    holder_charger_type = list(energy_use_dict.keys())[0]
    for year in energy_use_dict[holder_charger_type]:
        for month in energy_use_dict[holder_charger_type][year]:
            for weekday in energy_use_dict[holder_charger_type][year][month]:
                empty_arr = np.array([0. for i in range(24)])
                gu.add_item_to_yr_month_weekday_hr_dict(dictionary=all_energy_use_dict,
                        year=year, month=month, weekday=weekday, hr=None, item=empty_arr)
                for charger_type in energy_use_dict:
                    all_energy_use_dict[year][month][weekday] += np.array(energy_use_dict[charger_type][year][month][weekday])/1000.
    return all_energy_use_dict

def get_energy_from_dt(dt, energy_use_dict):
    '''
    DESCRIPTION
    -----------
    We need to get the energy for a particular datetime from our
    energy_use_dict to map onto a column. This is mostly a helper
    function to be used as a lambda function.

    INPUTS
    ------
    dt (string): stringified datetime ("2010-02-05 10:11:12")
    energy_use_dict (dictionary): {year: {month: {weekday: optimized energy window}}}

    OUTPUTS
    -------
    energy (float): value for energy consumption during that time
    '''
    # get year
    year = gu.get_date_of_dt_string(dt)[0]
    # get month
    month = gu.get_month(dt)
    # get day of week
    weekday = gu.get_weekday(dt)
    # get hour
    hour = gu.get_hour(dt)
    # get energy
    energy = energy_use_dict[year][month][weekday][hour]
    return energy

def calculate_optimal_energy_use_from_lmp(output_dir, charger_lps, pct_evs_charging, city_name, lmp_dict,
                                            lmp_relevant_hours_dict=None,
                                            start_yr=2015, end_yr=2040,
                                            lmp_energy_floor=None, lmp_energy_ceiling=None, write=True,
                                            l2_reg_coeff=0.5):
    '''
    DESCRIPTION
    -----------
    This gets us the optimal energy use dictionary for each charger type,
    and writes it if we need to.

    INPUTS
    ------
    output_dir (string): file path to our output
    charger_lps (dictionary): This dictionary consists of the following mapping -
        city_name -> year -> daily_profile_by_ev (dictionary)
        daily_profile_by_ev is a dictionary with two types of keys. These are -
            charger_class => np.array (size 24, by hour, where value is the load at that time),
            ev => individual_ev_profile_dict
    charger_type (string): type of charger (probably 'home', 'work', 'social')
    city_name (string): name of city you're interested in a load profile for
    lmp_dict (dictionary): {year (int): {month (int): {hour (int): lmp (float)}}}
    lmp_relevant_hours_dict (list): list of hours that are included on our calculations
    lmp_energy_floor (float): This is the min energy that we are interested in for our calculations.
        If it is inputted as None, then we simply take the minimum value for the energy in the
        "hours" array.
    lmp_energy_ceiling (float): This is the max energy that we are interested in for our calculations.
        If it is inputted as None, then we simply take the maximum value for the energy in the
        "hours" array.
    l2_reg_coeff (float): regularization coefficient that scales the square of the L2 Norm

    OUTPUTS
    -------
    lmp_energy_use_dict: (dictionary): {charger_type: {year: {month: {weekday: optimized energy window}}}}
    '''
    if lmp_relevant_hours_dict is None:
        lmp_relevant_hours_dict = {
            "home": [0, 1, 2, 3, 4, 5, 6, 20, 21, 22, 23],
            "work": [11, 12, 13, 14, 15],
            "social": []
        }
    lmp_energy_use_dict = {}
    for charger_type in lmp_relevant_hours_dict:
        lmp_relevant_hours = lmp_relevant_hours_dict[charger_type]
        lmp_energy_use_dict[charger_type] = calculate_optimal_energy_use_from_lmp_by_chr_type(charger_lps,
            charger_type, pct_evs_charging, city_name, lmp_dict, lmp_relevant_hours=lmp_relevant_hours,
            lmp_energy_floor=lmp_energy_floor, lmp_energy_ceiling=lmp_energy_ceiling,
            l2_reg_coeff=l2_reg_coeff)
    if write:
        lmp_use_output_path = os.path.join(output_dir, f"lmp_energy_use_by_type_{city_name}.pk")
        with open(lmp_use_output_path, "wb") as f:
            pickle.dump(lmp_energy_use_dict, f)

    return lmp_energy_use_dict

def get_lmp_from_dt(dt, lmp_dict):
    '''
    DESCRIPTION
    -----------
    We have a datetime dt of the format 2016-01-01 00:00:00 and we
    want to get information out of it. So, let's do it! We want the lmp
    values from the dictionary fed to it.

    INPUTS
    ------
    dt (string): of form "2016-01-01 00:00:00"
    lmp_dict (dictionary): year (int) -> month (int) -> hour (int) -> lmp value (float)

    OUTPUTS
    -------
    lmp_value (float): lmp for the dt group that we are interested in.
    '''
    year = gu.get_year(dt)
    month = gu.get_month(dt)
    hour = gu.get_hour(dt)
    month_index = gu.MONTHS.index(month) + 1
    lmp_value = lmp_dict[year][month_index][hour]
    return lmp_value


def lmp_series(load_profile_series, lmp_df):
    '''
    DESCRIPTION
    -----------
    Gets us an lmp dictionary that can be tapped into, then loop through
    the datetimes in lp_df. After that, create a series with all of the lmp
    prices to be passed for policy use.

    INPUTS
    ------
    lp_df (pd.DataFrame): This is a dataframe that contains columns for datetime
        and load.
    lmp_dict (dictionary): {year (int): {month (int): {hour (int): lmp (float)}}}

    OUTPUTS
    -------
    lp_series (pd.Series): This is a pd.Series with a DateTime index. Corresponds to
        LMP prices.
    '''
    date_series = pd.Series(load_profile_series.sort_index().index)
    lmp_df = lmp_df.copy()
    # create a dictionary: year -> month -> day -> lmp_price
    start_yr = gu.get_year(list(date_series))
    end_yr = gu.get_year(list(date_series))
    lmp_dict = get_representative_lmp_by_weekday_month(lmp_df, start_yr=start_yr, end_yr=end_yr)
    # create some lambda function that extracts (year, month, hour) from datetime

    lp_series = pd.Series(list(date_series.apply(lambda dt: get_lmp_from_dt(dt, lmp_dict))), date_series)
    return lp_series

def optimal_energy_use_to_series(load_profile_series, pct_evs_charging,
                                            charger_lps, city_name,
                                            lmp_energy_floor=None, lmp_energy_ceiling=None, write=True,
                                            l2_reg_coeff=0.5,
                                            output_dir=None, lmp_dir=None,
                                            lmp_relevant_hours_dict=None):
    '''
    DESCRIPTION
    -----------
    This particular function takes the different dictionaries that we're interested in
    and converts them into time series.

    INPUTS
    ------
    lp_df (pd.DataFrame): This is a dataframe that contains columns for datetime
        and load.
    output_dir (string): file path to our output
    charger_lps (dictionary): This dictionary consists of the following mapping -
        city_name -> year -> daily_profile_by_ev (dictionary)
        daily_profile_by_ev is a dictionary with two types of keys. These are -
            charger_class => np.array (size 24, by hour, where value is the load at that time),
            ev => individual_ev_profile_dict
    chr_pdf_hr_offset_path (string): This string represents the url of the csv of the hour offset
        by the city
    charger_type (string): type of charger (probably 'home', 'work', 'social')
    base_load_col (string): DataFrame column associate with the base load
    lmp_dict (dictionary): {year (int): {month (int): {hour (int): lmp (float)}}}
    lmp_relevant_hours_dict (dictionary): chr_type => list of hours that are included on our calculations
    lmp_energy_floor (float): This is the min energy that we are interested in for our calculations.
        If it is inputted as None, then we simply take the minimum value for the energy in the
        "hours" array.
    lmp_energy_ceiling (float): This is the max energy that we are interested in for our calculations.
        If it is inputted as None, then we simply take the maximum value for the energy in the
        "hours" array.
    l2_reg_coeff (float): regularization coefficient that scales the square of the L2 Norm

    OUTPUTS
    -------
    ev_lp_series (pd.Series): This is a pd.Series with a DateTime index. Corresponds to energy for just the EVs.
    total_lp_series (pd.Series): This is a pd.Series with a DateTime index. Corresponds to energy for EVs + Base Load
    '''

    if output_dir is None:
        output_dir = "./outputs"
    if lmp_dir is None:
        lmp_dir = "./inputs_full_lp_case/all_mexico_example/lmp"
    if lmp_relevant_hours_dict is None:
        lmp_relevant_hours_dict = {
            "home": [0, 1, 2, 3, 4, 5, 6, 20, 21, 22, 23],
            "work": [11, 12, 13, 14, 15],
            "social": []
        }

    date_series = pd.Series(load_profile_series.index)

    start_yr = gu.get_year(min(list(date_series)))
    end_yr = gu.get_year(max(list(date_series)))

    lmp_df = pd.read_csv(os.path.join(lmp_dir, f'{city_name}_lmp.csv'))

    lmp_dict = get_representative_lmp_by_weekday_month(lmp_df, start_yr=start_yr, end_yr=end_yr)

    lmp_energy_use_dict = calculate_optimal_energy_use_from_lmp(output_dir, charger_lps, pct_evs_charging, city_name, lmp_dict,
                                            lmp_relevant_hours_dict=lmp_relevant_hours_dict,
                                            start_yr=start_yr, end_yr=end_yr, lmp_energy_floor=lmp_energy_floor,
                                            lmp_energy_ceiling=lmp_energy_ceiling, write=write,
                                            l2_reg_coeff=l2_reg_coeff)
    # create an "all" option
    all_energy_use_dict = create_combined_profile_from_energy_use_dict(lmp_energy_use_dict)
    # create new column through "apply"

    lp_series = pd.Series(list(date_series.apply(lambda dt: get_energy_from_dt(dt, all_energy_use_dict))), date_series)

    return lp_series

if __name__ == '__main__':
    lmp_df = pd.read_csv("./inputs_full_lp_case/all_mexico_example/lmp/guadalajara_lmp.csv")

    # === TEST get_representative_lmp_by_weekday_month ===
    lmp_dict = get_representative_lmp_by_weekday_month(lmp_df)

    # === CREATE COMMON PARAMS FOR ALL TESTS ====
    years = [2024 for i in range(24)]
    months = ["May" for i in range(24)]
    weekdays = ["Monday" for i in range(24)]
    hours = [i for i in range(24)]
    yr_month_weekday_hr = zip(years, months, weekdays, hours)

    lmp_relevant_hours=[i for i in range(24)]
    lmp_energy_floor=None
    lmp_energy_ceiling = None
    pct_evs_charging = 0.8
    l2_reg_coeff=0.0
    city_name="guadalajara"
    charger_type="home"

    with open('./outputs/chr_lps.pkl', 'rb') as f:
        charger_lps = pickle.load(f)

    output_dir = "./outputs"
    lp_df = pd.read_csv("./inputs_full/all_mexico_example/load_profiles/guadalajara_lp.csv")

    # # === TEST OPTIMAL ENERGY BALANCING WINDOW ===
    # print("=== OPTIMAL ENERGY BALANCING WINDOW TEST ===")
    # energy_window = [i + 1 for i in range(24)]
    # optimal_energy_window = optimal_energy_balancing_window(yr_month_weekday_hr,
    #         energy_window, lmp_dict,
    #         lmp_relevant_hours=lmp_relevant_hours,
    #         lmp_energy_floor=lmp_energy_floor, lmp_energy_ceiling=lmp_energy_ceiling,
    #         l2_reg_coeff=l2_reg_coeff)
    # print optimal_energy_window

    # # === CREATE OPT ENERGY USE BY CHR TYPE TEST ===
    # print("=== OPT ENERGY USE BY CHR TYPE TEST ===")
    # opt_energy_use_by_chr_type = calculate_optimal_energy_use_from_lmp_by_chr_type(
    #     charger_lps, charger_type, city_name, lmp_dict,
    #     lmp_relevant_hours=lmp_relevant_hours,
    #     lmp_energy_floor=lmp_energy_floor, lmp_energy_ceiling=lmp_energy_ceiling, l2_reg_coeff=l2_reg_coeff)
    # print(opt_energy_use_by_chr_type)

    # === CREATE CALC OPTIMAL ENERGY USE FROM LMP TEST ===
    print("=== OPT ENERGY USE FROM LMP TEST ===")
    energy_use_through_lmp_dict = calculate_optimal_energy_use_from_lmp(
        output_dir, charger_lps, pct_evs_charging, city_name, lmp_dict,
        lmp_relevant_hours_dict={"home": [0, 1, 2, 3, 4, 5, 6, 20, 21, 22, 23], "work": [11, 12, 13, 14, 15], "social": []},
        start_yr=2015, end_yr=2040,
        lmp_energy_floor=10, lmp_energy_ceiling=None, write=True,
        l2_reg_coeff=0.1)
    print(energy_use_through_lmp_dict)

    # # === CREATE COMBINED PROFILE FROM ENERGY USE DICT TEST
    # print("=== CREATE COMBINED PROF FROM ENERGY USE DICT TEST ===")
    # combined_prof_from_energy_use_dict = create_combined_profile_from_energy_use_dict(
    #     energy_use_through_lmp_dict)
    # print(combined_prof_from_energy_use_dict)

    # # === OPTIMAL ENERGY USE TO SERIES TEST ===
    # print("=== OPTIMAL ENERGY USE TO SERIES TEST ===")
    # optimal_energy_use_series = optimal_energy_use_to_series(
    #     lp_df, output_dir, charger_lps, city_name, lmp_df,
    #     lmp_relevant_hours_dict=LMP_RELEVANT_HOURS_DICT,
    #     lmp_energy_floor=None, lmp_energy_ceiling=None, write=True,
    #     l2_reg_coeff=l2_reg_coeff)
    # print(optimal_energy_use_series)

   # === TEST LMP SERIES ===
    #print("=== TEST LMP SERIES ===")
    #print(lmp_series(lp_df, lmp_df))
