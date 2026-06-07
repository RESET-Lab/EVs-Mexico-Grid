"""
This particular python file analysis_utils.py contains a number of functions
that are useful to the analysis of our load profile. Most functions act as helper
functions to get_daily_profile_dict, which will get your mappings from different charger
classes to their daily load profiles, and similarly, the mapping from individual EV types
to their daily profiles. Some of the functions include:

(1) get_midnight_start_charger_profile_arr: Gives an array that corresponds to the
        load profile of a single car charging at some charger type that will be convolved
        to get a comprehensive profile of an individual car.
(2) shift_array_right: Allows for an array to be rotated for a circular convolution
(3) circular_convolution_ev_ch_prof
(4) get_daily_individual_ev_profile_by_charger_class
(5) get_daily_individual_ev_profile, which maps an EV to the load profile by charger class
        and overall.
(6) get_total_evs: helps to get total EVs, added up by type of vehicle
(7) initialize_daily_profile_by_ev_dict: Doesn't do much other than
(8) add_daily_individual_ev_profile_to_dict
(9) get_daily_profile_dict: Comprehensive function that gets load based on ChargerType, and also
        based on a mapping of EV to ChargerType
...

"""

import numpy as np
from classes import *

OVERALL = "overall_ev"


def get_midnight_start_charger_profile_arr(num_hrs_charging, avg_charger_kw):
    """
    DESCRIPTION
    -----------
    The idea is to create an array (dirac deltas of the height of charging size)
    that corresponds to the charger usage if it were started at midnight.

    INPUTS
    ------
    num_hrs_charging (float): number of hours that we spend charging
    avg_charger_kw (float): the average power outputted by a particular charger class

    OUTPUTS
    -------
    charger_profile_arr (float): a size 24 array of the power usage
    """
    floor_num_hrs_charging = int(num_hrs_charging)
    charger_profile_arr = np.array([0.0 for i in range(24)])
    for i in range(floor_num_hrs_charging):
        charger_profile_arr[i] = float(avg_charger_kw)
    charger_profile_arr[floor_num_hrs_charging] = (
        float(num_hrs_charging - floor_num_hrs_charging) * avg_charger_kw
    )
    return charger_profile_arr


def shift_array_right(array):
    """
    DESCRIPTION
    -----------
    This particular function takes an array, and moves every index right by 1. As an example, if we have array:
    [0, 1, 1, 1, 0, 0, ..0, 1]
    This will turn into:
    [1, 0, 1, 1, 1, 0, 0, ...., 0]

    INPUTS
    ------
    array (np.float array): Just an array of your kw charger production, size 24

    OUTPUTS
    -------
    array (np.float array): same as above, but with every item shifted
    """
    prev = array[-1]
    n = len(array)
    for i in range(n):
        cur = array[i]
        array[i] = prev
        prev = cur
    return array


def circular_convolution_ev_ch_prof(charger_pdf, num_hrs_charging, avg_charger_kw):
    """
    DESCRIPTION
    -----------
    This item takes a pdf and generates a charger consumption array. We do elementwise multiplication, shift
    the charger consumption array, and repeatedly sum and multiply. Basically just a circular convolution

    INPUTS
    ------
    charger_pdf (np.float array): size 24 probability density function of when a user uses a charger
    num_hrs_charging (float): number of hours that we spend charging
    avg_charger_kw (float): the average power outputted by a particular charger class

    OUTPUTS
    -------
    overall_charger_profile (np.float array): Gives the resulting charger profile for an individual EV type
            and an individual charger type
    """
    overall_charger_profile = np.array([0.0 for i in range(24)])
    charger_hr_profile_arr = get_midnight_start_charger_profile_arr(
        num_hrs_charging, avg_charger_kw
    )
    # print(f'charger profile array: \n {charger_hr_profile_arr}')
    for i in range(24):
        current_hr_ev_ch_prof = charger_hr_profile_arr * charger_pdf[i]
        overall_charger_profile += current_hr_ev_ch_prof
        charger_hr_profile_arr = shift_array_right(charger_hr_profile_arr)
    # print(f'OVERALL profile array: \n {overall_charger_profile}')

    return overall_charger_profile


def get_daily_individual_ev_profile_by_charger_class(ev, ev_habits, charger_class):
    """
    DESCRIPTION
    -----------
    For an individual EV and Charger Type, we want to get the charging profile.
    The outputted array values reflect an average day, in kW

    INPUTS
    ------
    ev (EV): Item of type EV that you want to find out about
    ev_habits (EV_Habits): an EV Habits instance corresponding to your desired output
    charger_class (Charger_Type): an instance of Charger_Type for this purpose

    OUTPUTS
    -------
    individual_ev_prof_chr_type (np.float): size 24 numpy array that corresponds to kW output
            for a particular ev and charger_class
    """
    percentage_daily_drain = float(ev_habits.avg_commute_distance) / float(ev.battery_range)
    kwh_drain = percentage_daily_drain * ev.battery_size
    num_hrs_charging = float(kwh_drain) / float(charger_class.avg_kw)
    # print(num_hrs_charging)

    pdf = charger_class.prop_charge * charger_class.charge_profile
    # print(f'PDF: \n {pdf}')

    individual_ev_prof_chr_type = circular_convolution_ev_ch_prof(
        pdf, num_hrs_charging, charger_class.avg_kw
    )
    return individual_ev_prof_chr_type


def get_daily_individual_ev_profile(ev, ev_habits, charger_classes):
    """
    DESCRIPTION
    -----------
    For an individual EV and all Charger Types, we want to get a dictionary. The key
    of each is a charger type, while the value is the np.array corresponding to the
    charging profile of that type for the EV you're looking at

    INPUTS
    ------
    ev (EV): Item of type EV that you want to find out about
    ev_habits (EV_Habits): an EV Habits instance corresponding to your desired output
    charger_classes (Charger_Types): an array of Charger_Type for this purpose

    OUTPUTS
    -------
    individual_ev_prof_dict (dictionary): charger_class => array of charger usage
    """
    individual_ev_prof_dict = {}
    individual_ev_prof_dict[OVERALL] = np.array([0.0 for i in range(24)])
    for charger_class in charger_classes:
        # 	print(charger_class.name)
        individual_ev_prof_dict[charger_class.name] = (
            get_daily_individual_ev_profile_by_charger_class(ev, ev_habits, charger_class)
        )
        charger_class_ev_prof = individual_ev_prof_dict[charger_class.name]
        individual_ev_prof_dict[OVERALL] += charger_class_ev_prof
    # print(f'Individual EV Profile Dictionary: \n {individual_ev_prof_dict}')
    return individual_ev_prof_dict


def get_total_evs(ev_list):
    """
    Takes in a list of EV objects, gets adds up
    the sales of the EVs
    """
    total_evs = 0
    for ev in ev_list:
        ev_list_num = ev.sales
        total_evs += ev_list_num
    return total_evs


def initialize_daily_profile_by_ev_dict(daily_profile_by_ev, charger_classes):
    """
    This particular function takes in a daily_profile_by_ev dictionary that has
    none of its EV charging profiles initialized. It initializes
    these charging profiles for both the overall profile and all ChargerClass
    objects in charger_classes (in our case, home, work, and social).
    """
    daily_profile_by_ev[OVERALL] = np.array([0.0 for i in range(24)])
    n = len(charger_classes)
    for i in range(n):
        charger_class = charger_classes[i]
        daily_profile_by_ev[charger_class.name] = np.array([0.0 for h in range(24)])
    return daily_profile_by_ev


def add_daily_individual_ev_profile_to_dict(
    ev_name, daily_profile_by_ev, individual_ev_daily_profile, cars_this_type
):
    daily_profile_by_ev["ev_profiles"][ev_name] = {}
    for charger_class_name in individual_ev_daily_profile:
        daily_profile_by_ev["ev_profiles"][ev_name][charger_class_name] = (
            cars_this_type * individual_ev_daily_profile[charger_class_name]
        )
        # if charger_class_name == 'home':
        # 	print("---------------------")
        # 	print(ev_name)
        # 	print(cars_this_type*individual_ev_daily_profile[charger_class_name])
        # 	print(daily_profile_by_ev[charger_class_name])
        # 	print("---------------------")
        daily_profile_by_ev[charger_class_name] += daily_profile_by_ev["ev_profiles"][ev_name][
            charger_class_name
        ]


def get_daily_profile_dict(ev_profile):
    """
    DESCRIPTION
    -----------
    Get a number of various EV dictionaries

    INPUTS
    ------
    ev_profile (EV_Profile): see the class

    OUTPUTS
    -------
    daily_profile_by_ev (dictionary): two types of keys. dict => charger_class => np.array,
            dict => 'ev_profiles' => ev.name => individual_ev_profile_dict (modified by population of car)
    """
    daily_profile_by_ev = {}
    daily_profile_by_ev["ev_profiles"] = {}
    ev_list = ev_profile.ev_list
    ev_habits = ev_profile.ev_habits
    charger_classes = ev_profile.charger_classes

    initialize_daily_profile_by_ev_dict(daily_profile_by_ev, charger_classes)

    total_evs = get_total_evs(ev_list)
    for ev in ev_list:
        # add individual car profile to dictionary
        individual_ev_profile = get_daily_individual_ev_profile(ev, ev_habits, charger_classes)
        ev_sales_num = ev.sales
        prop_cars_this_type = float(ev_sales_num) / float(total_evs)
        cars_this_type = ev_profile.num_evs * prop_cars_this_type
        add_daily_individual_ev_profile_to_dict(
            ev.name, daily_profile_by_ev, individual_ev_profile, cars_this_type
        )
        # print("EV SALES NUM for %s: %f, prop of cars this type: %f")

    return daily_profile_by_ev


if __name__ == "__main__":
    ch_type_pdf = np.array([1.0 / 24.0 for i in range(24)])
    ch_home = [
        0,
        0,
        0,
        0,
        0,
        0,
        0.000567967,
        0.003092263,
        0.013757415,
        0.035529471,
        0.017796289,
        0.021140982,
        0.033573141,
        0.087340654,
        0.115865203,
        0.113656443,
        0.075350246,
        0.069355042,
        0.076675502,
        0.141045059,
        0.082355168,
        0.070049224,
        0.042849931,
        0,
    ]

    ch_work = [
        0,
        0,
        0,
        0,
        0,
        0,
        0.074632077,
        0.218397025,
        0.296346083,
        0.13765472,
        0.066514202,
        0.037796128,
        0.020163754,
        0.028630785,
        0.057872593,
        0.021036644,
        0.012482324,
        0.009776366,
        0.005848362,
        0.004800894,
        0.003316981,
        0.002705958,
        0.002025104,
        0,
    ]

    ch_s = [
        0.01209,
        0,
        0,
        0,
        0,
        0.010363,
        0.025907,
        0.029361,
        0.046632,
        0.056995,
        0.088083,
        0.070812,
        0.074266,
        0.084629,
        0.058722,
        0.058722,
        0.081174,
        0.072539,
        0.060449,
        0.056995,
        0.039724,
        0.039724,
        0.027634,
        0.005181,
    ]
    num_hrs_charging = 6.2
    avg_charger_kw = 4
    # overall_day_cp = circular_convolution_ev_ch_prof(ch_home, num_hrs_charging, avg_charger_kw)

    tesla_model_3 = EV("tesla model 3", 75, 352, 12000)
    chevy_bolt = EV("chevy bolt", 60, 380.8, 8000)

    home = Charger_Class("home", 0.85, ch_home, 1.4)
    work = Charger_Class("work", 0.075, ch_work, 7)
    social = Charger_Class("social", 0.075, ch_s, 20)
    charger_classes = [home, work, social]

    example_ev_list = [tesla_model_3, chevy_bolt]
    example_ev_habits = EV_Habits("example ev habits", 45, charger_classes)
    example_ev_profile = EV_Profile(
        "2016 basic mxc profile", 2016, 20000, example_ev_habits, example_ev_list, charger_classes
    )

    model_3_chr_profile = get_daily_individual_ev_profile(
        tesla_model_3, example_ev_habits, charger_classes
    )
# 	print(get_daily_profile_dict(example_ev_profile))
