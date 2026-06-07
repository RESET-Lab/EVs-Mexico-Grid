'''
This particular file allows the implementation of a number of policies
relevant to this project and the resulting publication. The policies
include: 

- efficiency_improvement
- simple_load_spread (flatten out load curve for a day)
- flexibility_with_max_charging (move load from trough to peak) USED FOR DEMAND RESPONSE

We use different policy combinations in the publication: 

- efficiency_improvement_add_additional_evs
- efficiency_improvement_demand_response
- efficiency_improvement_lmp_optimization
'''
import numpy as np 
import pandas as pd 
from general_utils import *
import ev_prof_and_charger_lp as epacl
import lmp_utils as lu
import pickle


def correct_efficiency_hours_by_tz(efficiency_hours, city_name, chr_pdf_hr_offset_path, reference_timezone: str = epacl.REFERENCE):
    '''
    DESCRIPTION
    -----------
    In the load profiles provided, the load zones are all normalized to be around some time, 
    in the case of Mexico, Mexico City time (UTC-8). The efficiency hours also need to be 
    corrected to reflect this fact. To do this, the time zones are adjusted. For example, 
    if we want to correct the TJ efficiency hours of [8, 9, 10] we need to shift this to 
    [9, 10, 11]

    INPUTS
    ------
    efficiency_hours (list of ints): These are the hours we want to apply the efficiency
        increse to
    city_name (string): The name of the city you're interested in
    chr_pdf_hr_offset_path (string): This string represents the url of the csv of the hour offset
        by the city

    OUTPUTS
    -------
    efficiency_hours (list of ints): These are the hours we want to apply the efficiency
        increse to, corrected to be adjusted to the reference time zone (i.e. what 8 pm 
        in the city you're interested would be in your reference city at that timeg)
    '''
    chr_pdf_hr_offset_df = pd.read_csv(chr_pdf_hr_offset_path)
    # find the hour offset for the ev_city_name in question
    offset_row = chr_pdf_hr_offset_df.loc[chr_pdf_hr_offset_df['city'] == city_name]
    # get rid of letters to get just the numbers, convert to numbers
    offset = int(list(offset_row['timezone'])[0][3:])
    reference = int(reference_timezone[3:])
    diff = reference - offset
    efficiency_hours = [hour + diff for hour in efficiency_hours]
    return efficiency_hours

def max_charging_balancing_window(window, dr_n_to_transfer):
    '''
    DESCRIPTION
    -----------
    This serves as a helper function to flexibility_with_max_charging (demand response). The
    thing we are doing here is we take the dr_n_to_transfer largest items, and all set it
    to the lowest of these dr_n_to_transfer items. Let us call this the plateau value.
    Then, we take the differences, and add the difference between the nth largest item
    and the plateau item to the nth smallest item.

    INPUTS
    ------
    window (list): A list corresponding to your window
    dr_n_to_transfer (int): The number of items you want to swap around for demand response

    OUTPUTS
    -------
    window (list): A list corresponding to your window, but modified as above
    '''
    enumerated_window = [item for item in enumerate(list(window))]
    sorted_window = sorted(enumerated_window, key=lambda item: item[1])
    plateau_val = sorted_window[-dr_n_to_transfer][1]
    for i in range(dr_n_to_transfer):
        low_index = sorted_window[i][0]
        high_index = sorted_window[len(window)-i-1][0]
        diff = window[high_index] - plateau_val
        window[low_index] += diff
        window[high_index] -= diff
    return window

def efficiency_improvement(load_profile_series, energy_efficiency_hours, energy_efficiency_coeff):
    '''
    DESCRIPTION
    -----------
    This function conducts a simple load spread over an individual day, which
    corresponds to the policy of just setting the entire day's load to the average
    of that particular day

    INPUTS
    ------
    lp_df (pd.DataFrame): This is a dataframe that contains columns for datetime
        and load.

    OUTPUTS
    -------
    modified_lp_series (pd.Series): This is a pd.Series with a DateTime index. The dates
        map to the load profile during the specified times. The load spread is applied to
        a single day
    '''

    modified_lp_series = load_profile_series.copy()

    modified_lp_series[pd.to_datetime(modified_lp_series.index).hour.isin(energy_efficiency_hours)] = modified_lp_series[pd.to_datetime(modified_lp_series.index).hour.isin(energy_efficiency_hours)]*energy_efficiency_coeff
    modified_lp_series.name += f"_efficiency_improvement_{energy_efficiency_coeff}"

    return modified_lp_series

def simple_load_spread(lp_df, load_col=LOAD):
    '''
    DESCRIPTION
    -----------
    This function conducts a simple load spread over an individual day, which
    corresponds to the policy of just setting the entire day's load to the average
    of that particular day

    INPUTS
    ------
    lp_df (pd.DataFrame): This is a dataframe that contains columns for datetime
        and load.

    OUTPUTS
    -------
    modified_lp_series (pd.Series): This is a pd.Series with a DateTime index. The dates
        map to the load profile during the specified times. The load spread is applied to
        a single day
    '''

    # create a column date
    lp_df['date'] = lp_df['datetime'].apply(get_date_of_dt_string)
    # group by date
    # get the average value for that day
    # rename the load column name in day_to_load_df
    day_to_load_df = lp_df.groupby(['date'], as_index=False).mean()
    day_to_load_df['day_load'] = day_to_load_df[load_col]
    day_to_load_df = day_to_load_df[['date', 'day_load']]

    # set the entire day to that value
    lp_df = lp_df.join(day_to_load_df.set_index('date'), on='date')
    lp_df[load_col] = lp_df['day_load']
    lp_df = lp_df[[DATETIME, load_col]]
    lp_series = pd.Series(list(lp_df[load_col]), lp_df[DATETIME])
    return lp_series

def flexibility_with_max_charging(load_profile_series, dr_window_size, dr_n_to_transfer):
    '''
    DESCRIPTION
    -----------
    We basically take some window of time, and some dr_n_to_transfer, and transfer the highest
    load to the lowest load. This function serves a dual purpose. It can represent demand
    response, but it can also represent battery storage taking energy when electricity is cheaper
    and using it when it is more expensive. THIS IS NOW USED FOR DEMAND RESPONSE!!!

    INPUTS
    ------
    lp_df (pd.DataFrame): This is a dataframe that contains columns for datetime
        and load.
    dr_window_size (int): Size of the window that you care about to execute max charging - typically size 24
    dr_n_to_transfer (int): number of items that you would like to transfer from peak demand to lower demand
    load_col (string): name of the load column

    OUTPUTS
    -------
    lp_series (pd.Series): This is a pd.Series with a DateTime index. The dates
        map to the load profile during the specified times. The load spreak is applied to
        a single day
    '''
    lp_size = len(load_profile_series)
    index = 0
    flexible_max_charge_list = []
    while index < lp_size:
        window = list(load_profile_series[index:index + dr_window_size])
        if len(window) == dr_window_size:

            flexible_max_charge_list += max_charging_balancing_window(window, dr_n_to_transfer)
        else:
            flexible_max_charge_list += window
        index += dr_window_size
    lp_series = pd.Series(flexible_max_charge_list, load_profile_series.index)
    return lp_series

def efficiency_improvement_add_additional_evs(stacked_lp_df, load_col=LOAD,
                                load_w_ev_col="total_load_with_evs",
                                efficiency_hours=None, efficiency=0.85):
    '''
    DESCRIPTION
    -----------
    This particular function applies efficiency improvement to the base load, then stacks the EV load
    on top of that.

    INPUTS
    ------
    stacked_lp_df (pd.Dataframe): This is a dataframe that has both base and EV loads in it.
    load_col (string): name of the column with the base load
    load_w_ev_col (string): name of the column with base load and EV load.
    efficiency_hours (list of ints): These are the hours we want to apply the efficiency
        increase to
    efficiency (float): During the hours specified in "hours", we will increase
        efficiency of value of "load" to be "efficiency*load"

    OUTPUTS
    -------
    lp_series (pd.Series): load after efficiency improvement (datetime time series)
    '''
    if efficiency_hours is None:
        efficiency_hours = [18]
    stacked_lp_df = stacked_lp_df.copy()
    stacked_lp_df["load_after_efficiency_improvement"] = list(efficiency_improvement(
                                                                    stacked_lp_df, load_col=load_col,
                                                                    efficiency_hours=efficiency_hours,
                                                                    efficiency=efficiency))
    stacked_lp_df["load_after_efficiency_improvement"] += stacked_lp_df[load_w_ev_col] - stacked_lp_df[load_col]
    lp_series = pd.Series(list(stacked_lp_df["load_after_efficiency_improvement"]), stacked_lp_df[DATETIME])
    return lp_series

def efficiency_improvement_demand_response(stacked_lp_df, pct_evs_charging,
                                load_col=LOAD,
                                load_w_ev_col="total_load_with_evs",
                                efficiency_hours=None, efficiency=0.85,
                                dr_window_size=24, dr_n_to_transfer=3):
    '''
    DESCRIPTION
    -----------
    This particular function goes throgh two possible avenues: (1) applying energy efficiency to base
    load, then demand response to base load, then stacking EVs on top, (2) applying energy efficiency to
    base load, then adding EVs, then running demand response over the entire thing.

    INPUTS
    ------
    stacked_lp_df (pd.Dataframe): This is a dataframe that has both base and EV loads in it.
    load_col (string): name of the column with the base load
    load_w_ev_col (string): name of the column with base load and EV load.
    efficiency_hours (list of ints): These are the hours we want to apply the efficiency
        increase to
    efficiency (float): During the hours specified in "hours", we will increase
        efficiency of value of "load" to be "efficiency*load"
    dr_window_size (int): Size of the window that you care about to execute max charging - typically size 24
    dr_n_to_transfer (int): number of items that you would like to transfer from peak demand to lower demand

    OUTPUTS
    -------
    lp_series_dr_on_base (pd.Series): Scenario (1) in the description
    lp_series_dr_on_total (pd.Series): Scenario (2) in the description
    '''
    if efficiency_hours is None:
        efficiency_hours = [18]
    # call efficiency_improvement_add_additional_evs
    stacked_lp_df = stacked_lp_df.copy()
    stacked_lp_df["load_after_efficiency_improvement"] = list(
            efficiency_improvement_add_additional_evs(
                                stacked_lp_df, load_col=load_col,
                                load_w_ev_col=load_w_ev_col,
                                efficiency_hours=efficiency_hours, efficiency=efficiency)
        )
    # We also want to take the efficiency improvement and just get the base load for use on the
    # demand response on just the base
    stacked_lp_df["load_after_efficiency_improvement_just_base"] = stacked_lp_df["load_after_efficiency_improvement"] - stacked_lp_df[load_w_ev_col] + stacked_lp_df[load_col]
    # call flexibility_with_max_charging
    stacked_lp_df["load_with_evs_demand_response"] = list(flexibility_with_max_charging(
                        stacked_lp_df, dr_window_size, dr_n_to_transfer,
                        load_col="load_after_efficiency_improvement"))
    # only apply demand response on base load
    stacked_lp_df["load_with_evs_demand_response_on_base"] = list(flexibility_with_max_charging(
                        stacked_lp_df, dr_window_size, dr_n_to_transfer,
                        load_col="load_after_efficiency_improvement_just_base"))
    # then add evs back on
    stacked_lp_df["load_with_evs_demand_response_on_base"] += stacked_lp_df[load_w_ev_col] - stacked_lp_df[load_col]
    # then get series
    lp_series_dr_on_base = pd.Series(list(stacked_lp_df["load_with_evs_demand_response_on_base"]),
        stacked_lp_df[DATETIME])
    lp_series_dr_on_total = pd.Series(list(stacked_lp_df["load_with_evs_demand_response"]),
        stacked_lp_df[DATETIME])

    # demand response only on ev load
    stacked_lp_df["ev_load"] =  stacked_lp_df[load_w_ev_col] - stacked_lp_df[load_col]
    stacked_lp_df["demand_response_on_ev_load"] = list(flexibility_with_max_charging(
                        stacked_lp_df, dr_window_size, dr_n_to_transfer,
                        load_col="ev_load"))
    stacked_lp_df["load_with_evs_demand_response_on_evs"] = stacked_lp_df["demand_response_on_ev_load"] + stacked_lp_df["load_after_efficiency_improvement_just_base"]
    lp_series_dr_on_evs = pd.Series(list(stacked_lp_df["load_with_evs_demand_response_on_evs"]),
        stacked_lp_df[DATETIME])

    stacked_lp_df["load_with_evs_demand_response_on_evs_lmp"] = stacked_lp_df["demand_response_on_ev_load"]*(1-pct_evs_charging) + stacked_lp_df[
        "load_after_efficiency_improvement_just_base"]
    lp_series_dr_on_evs_lmp = pd.Series(list(stacked_lp_df["load_with_evs_demand_response_on_evs_lmp"]),
                                    stacked_lp_df[DATETIME])

    return lp_series_dr_on_base, lp_series_dr_on_total, lp_series_dr_on_evs, lp_series_dr_on_evs_lmp

def efficiency_improvement_lmp_optimization(stacked_lp_df, output_dir, pct_evs_charging,
        chr_pdf_hr_offset_path,
        charger_lps, city_name, lmp_df,
        load_col=LOAD,
        load_w_ev_col="total_load_with_evs",
        efficiency_hours=None, efficiency=0.85,
        lmp_relevant_hours_dict=None,
        lmp_energy_floor=None, lmp_energy_ceiling=None, write=True,
        l2_reg_coeff=0.5):
    '''
    DESCRIPTION
    -----------
    For this particular example, we start with efficiency improvement on the base load.
    From there, LMP optimization is done on a day-to-day basis in the relevant hours for each
    charger type. The result is outputted as a series

    INPUTS
    ------
    stacked_lp_df (pd.Dataframe): This is a dataframe that has both base and EV loads in it.
    output_dir (string): This is where the LMP series will be written to
    charger_lps (dictionary): This dictionary consists of the following mapping -
        city_name -> year -> daily_profile_by_ev (dictionary)
        daily_profile_by_ev is a dictionary with two types of keys. These are -
            charger_class => np.array (size 24, by hour, where value is the load at that time),
            ev => individual_ev_profile_dict
    city_name (string): this is the name of the city that we are interested in - it allows us
        to pick what we need to pick.
    lmp_df (pd.Dataframe): This is the data frame that contains the lmp values for the city
        that we are interested in
    load_col (string): name of the column with the base load
    load_w_ev_col (string): name of the column with base load and EV load.
    efficiency_hours (list of ints): These are the hours we want to apply the efficiency
        increase to
    efficiency (float): During the hours specified in "hours", we will increase
        efficiency of value of "load" to be "efficiency*load"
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
    ev_lp_series (pd.Series): Gives the output of the load profile corrected with LMP, but just EVs
    total_lp_series (pd.Series): Base load profile (w/ efficiency) with EV load optimized by LLMP
    '''

    '''
    ev_lp_series: lp series for just evs
    total_lp series: ev lp series + base load w/ efficiency lp series
    '''
    if efficiency_hours is None:
        efficiency_hours = [18]
    if lmp_relevant_hours_dict is None:
        lmp_relevant_hours_dict = {
            "home": [0, 1, 2, 3, 4, 5, 6, 20, 21, 22, 23],
            "work": [9, 10, 11, 12, 13, 14, 15, 16, 17],
            "social": []
        }
    # call efficiency_improvement_add_additional_evs
    stacked_lp_df = stacked_lp_df.copy()
    stacked_lp_df["load_after_efficiency_improvement"] = list(
            efficiency_improvement_add_additional_evs(
                stacked_lp_df, load_col=load_col,
                load_w_ev_col=load_w_ev_col,
                efficiency_hours=efficiency_hours, efficiency=efficiency)
        )
    # create dummy df with just efficiency improvement as a column
    stacked_lp_df["base_load_after_efficiency_improvement"] = list(efficiency_improvement(
        stacked_lp_df, load_col=load_col,
        efficiency_hours=efficiency_hours,
        efficiency=efficiency))
    # lmp series function
    ev_lp, total_lp, ev_fraction_lp, total_fraction_lp = lu.optimal_energy_use_to_series(
        stacked_lp_df, output_dir, chr_pdf_hr_offset_path, pct_evs_charging,
        charger_lps, city_name, lmp_df,
        base_load_col="base_load_after_efficiency_improvement",
        lmp_relevant_hours_dict=lmp_relevant_hours_dict,
        lmp_energy_floor=lmp_energy_floor, lmp_energy_ceiling=lmp_energy_ceiling,
        write=write,
        l2_reg_coeff=l2_reg_coeff)
    ev_lp, total_lp, ev_fraction_lp, total_fraction_lp = list(ev_lp), list(total_lp), list(ev_fraction_lp), list(total_fraction_lp)
    stacked_lp_df["ev_chr_lmp"] = ev_lp
    stacked_lp_df["efficiency_improvement_with_ev_chr_lmp"] = total_lp

    stacked_lp_df["ev_chr_lmp_fraction"] = ev_fraction_lp
    stacked_lp_df["efficiency_improvement_with_ev_chr_lmp_fraction"] = total_fraction_lp
    # then get series
    ev_lp_series = pd.Series(list(stacked_lp_df["ev_chr_lmp"]),
        stacked_lp_df[DATETIME])
    total_lp_series = pd.Series(list(stacked_lp_df["efficiency_improvement_with_ev_chr_lmp"]),
        stacked_lp_df[DATETIME])

    ev_fraction_lp_series = pd.Series(list(stacked_lp_df["ev_chr_lmp_fraction"]),
        stacked_lp_df[DATETIME])
    total_fraction_lp_series = pd.Series(list(stacked_lp_df["efficiency_improvement_with_ev_chr_lmp_fraction"]),
        stacked_lp_df[DATETIME])
    return ev_lp_series, total_lp_series, ev_fraction_lp_series, total_fraction_lp_series

if __name__ == '__main__':
    dummy_loads = pd.read_csv("./outputs/city_loads/monterrey_loads.csv")
    lmp_df = pd.read_csv('./inputs/all_mexico_example/lmp/monterrey_lmp.csv')
    chr_pdf_hr_offset_path = pd.read_csv("./inputs/all_mexico_example/city_timezones.csv")
    charger_lps = pickle.load( open( "./outputs/chr_lps.pkl", "rb" ) )
    # SET UP ALL OF THE VARIABLES
    load_col = "base_load"
    load_w_ev_col="total_load_with_evs"
    efficiency_hours=[18]
    efficiency=0.85
    dr_window_size=24
    dr_n_to_transfer=3
    stacked_lp_df = dummy_loads
    output_dir = "./outputs"
    city_name = "monterrey"

    # # TEST efficiency_improvement_add_additional_evs
    # print("=== TEST EFFICIENCY IMPROVEMENT ADD ADDITIONAL EVS ===")
    # eff_imp_add_evs = efficiency_improvement_add_additional_evs(stacked_lp_df, load_col=load_col, 
    #                             load_w_ev_col=load_w_ev_col,
    #                             efficiency_hours=efficiency_hours, efficiency=efficiency)
    # print(eff_imp_add_evs)

    # # TEST efficiency_improvement_add_additional_evs
    # print("=== TEST EFFICIENCY IMPROVEMENT DEMAND RESPONSE ===")
    # eff_imp_dr = efficiency_improvement_demand_response(stacked_lp_df, load_col=load_col, 
    #     load_w_ev_col=load_w_ev_col,
    #     efficiency_hours=efficiency_hours, efficiency=efficiency, 
    #     dr_window_size=dr_window_size, dr_n_to_transfer=dr_n_to_transfer)
    # print(eff_imp_dr)

    pct_evs_charging = 1.0

    # TEST efficiency_improvement_lmp_optimization
    ev_lp_series, total_lp_series = efficiency_improvement_lmp_optimization(stacked_lp_df, output_dir,
        pct_evs_charging,
        chr_pdf_hr_offset_path,
        charger_lps, city_name, lmp_df,
        load_col=load_col,
        load_w_ev_col=load_w_ev_col,
        efficiency_hours=[18], efficiency=0.85,
        lmp_relevant_hours_dict={"home": [0, 1, 2, 3, 4, 5, 6, 20, 21, 22, 23], "work": [9, 10, 11, 12, 13, 14, 15, 16, 17], "social": []},
        lmp_energy_floor=None, lmp_energy_ceiling=None, write=True,
        l2_reg_coeff=0.5)
    print(ev_lp_series, total_lp_series)
