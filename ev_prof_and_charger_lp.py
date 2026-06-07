"""
This function is integral to getting the EV Profiles and Charger Load Profiles
from various csv file paths. It also includes any time zone corrections that must be
applied to the charger probability density functions in order to get a working
load profile out of it. Functions include

(1) fix_pdf_time_zones: You have a city with a different time zone than the reference
        time zone (for our purposes, this reference time zone is Mexico City), and you
        need to apply corrections to ensure that they work.
(2) get_ev_prof_and_charger_lps: After you read in the dataframes, pass them into here
(3) get_ev_prof_and_charger_lps_from_csv: Take the csvs, read DataFrames from csvs,
        put into get_ev_prof_and_charger_lps
(4) get_ev_prof_and_charger_lps_into_pkl: Same as (3), but save outputs to pkl files.
"""

import pandas as pd
from classes import EV_Profile
import analysis_utils as au
import create_scenarios as cs
import growth_utils as gr
import numpy as np
import pickle
import copy
import hashlib
import logging
import os
import general_utils as gu

logger = logging.getLogger(__name__)

YEAR = "year"
REFERENCE = "UTC-6"


def fix_pdf_time_zones(chr_pdf_hr_offset_df, charger_classes, ev_city_name, reference_timezone: str = REFERENCE):
    """
    DESCRIPTION
    -----------
    In the case of our study, we noted that the while our load zones were configured to
    a common UTC time (in our case, UTC-6), the pdfs were not configured to the same standard.
    As a result, we needed to fix the charger pdfs for particular cities. This required a
    "rotation" of the pdf to the desired time zone.

    INPUTS
    ------
    chr_pdf_hr_offset_df (pd.DataFrame): has one column for city, and another column for timezone
            (which is "UTC-{number}")
    charger_classes (list of Charger_Class objects): These are the different Charger_Class objects
            we are interested in (see "classes" for more details).
    ev_city_name (string): Name of a city that we are interested in.
    reference_timezone (str): Reference timezone string, e.g. "UTC-6". Defaults to the module
            constant REFERENCE. Pass explicitly to avoid relying on module-level state.

    OUTPUTS
    -------
    charger_classes (list of Charger_Class objects): Modified version of charger_classes that
            has been deep copied and pdfs rotated.
    """
    # deep copy each charger class
    charger_classes = [copy.deepcopy(charger_class) for charger_class in charger_classes]
    # find the hour offset for the ev_city_name in question
    offset_row = chr_pdf_hr_offset_df.loc[chr_pdf_hr_offset_df["city"] == ev_city_name]
    # get rid of letters to get just the numbers, convert to numbers
    offset = int(list(offset_row["timezone"])[0][3:])
    reference = int(reference_timezone[3:])
    diff = reference - offset
    # for each charger class, rotate by that diff
    for charger_class in charger_classes:
        charger_class.charge_profile = gu.rotate(charger_class.charge_profile, diff)

    return charger_classes


# for every year from 2015 to 2030, create a new EV Profile
def get_ev_prof_and_charger_lps(
    chr_pdf_hr_offset_df, ev_projections_df, ev_habits, ev_list, charger_classes,
    reference_timezone: str = REFERENCE,
):
    """
    DESCRIPTION
    -----------
    This particular function takes information regarding the ev scenario in question (such
            as ev growth projections, ev habits, list of EV items, Charger_Class list) and constructs
            EV Profiles and Charger Load Profiles accordingly

    INPUTS
    ------
    chr_pdf_hr_offset_df (pd.Datafra,e): This dataframe represents the url of the csv of the hour offset
    by the city
    ev_projections_df (pd.DataFrame): This is a dataframe with columns by city. Each row
            (other than the header row) corresponds to the year of the EV Projection
    ev_habits (EV_Habits): This is an individual EV_Habits object that we will be using for our
            particular scenario. We only want one.
    ev_list (list of EV): This is the list of type EV object that are being sold in the region
            that you are running scenarios for .
    charger_classes (list of Charger_Class): These are the Charger Classes (types) that you will
            be focusing on in the situation you are studying

    OUTPUTS
    -------
    ev_profile_dict (dictionary): This dictionary consists of the following mapping -
            city_name -> year -> EV_Profile object
    charger_lps (dictionary): This dictionary consists of the following mapping -
            city_name -> year -> daily_profile_by_ev (dictionary)
            daily_profile_by_ev is a dictionary with two types of keys. These are -
                    charger_class => np.array (size 24, by hour, where value is the load at that time),
                    ev => individual_ev_profile_dict
    """
    # Get ev projections into a dataframe, and have index as year
    ev_projections_df = ev_projections_df.set_index(YEAR)
    years = ev_projections_df.index
    ev_profile_dict = {}
    charger_lps = {}
    # Go through each city (which are the ev projections by column)
    for ev_city_name in ev_projections_df.columns:
        charger_lps[ev_city_name] = {}
        ev_profile_dict[ev_city_name] = {}
        city_charger_classes = fix_pdf_time_zones(
            chr_pdf_hr_offset_df, charger_classes, ev_city_name, reference_timezone
        )
        for year in years:

            name = ev_city_name + " ev projections - " + str(year)
            num_evs = ev_projections_df[ev_city_name][year]
            # Dictionary of EV -> number
            old_home_chr_profile = charger_classes[0].charge_profile
            ev_profile = EV_Profile(name, year, num_evs, ev_habits, ev_list, city_charger_classes)
            home_class = ev_profile.charger_classes[0]
            ev_profile_dict[ev_city_name][year] = ev_profile
            daily_profile_by_ev = au.get_daily_profile_dict(ev_profile)
            charger_lps[ev_city_name][year] = daily_profile_by_ev
    return ev_profile_dict, charger_lps


def _interpolate_ev_projections(df: pd.DataFrame) -> pd.DataFrame:
    """Fill gaps in EV projection data using linear interpolation.

    If the projection CSV provides only sparse anchor years (e.g. 2015, 2020,
    2030, 2040), this function interpolates every integer year between them using
    growth_utils.create_granular_estimated_model.  If years are already
    consecutive, the function is a no-op and returns the original DataFrame
    unchanged.

    Parameters
    ----------
    df : pd.DataFrame
        Must contain a 'year' column plus one column per city.

    Returns
    -------
    pd.DataFrame
        Same schema as input, with all integer years filled in.
    """
    years = df["year"].values
    expected = list(range(int(years.min()), int(years.max()) + 1))
    if list(years) == expected:
        return df  # already complete — no-op

    logger.debug(
        f"EV projection has {len(years)} anchor years; interpolating to "
        f"{len(expected)} consecutive years ({expected[0]}–{expected[-1]})"
    )

    city_columns = [c for c in df.columns if c != "year"]
    result = {"year": expected}
    for city in city_columns:
        new_xs, new_ys = gr.create_granular_estimated_model(
            list(years), list(df[city].values)
        )
        result[city] = new_ys

    return pd.DataFrame(result)


def get_ev_prof_and_charger_lps_from_csv(
    ev_projections_path,
    ev_csv_path,
    chr_pdf_path,
    chr_pdf_hr_offset_path,
    chr_class_path,
    ev_habits_path,
    reference_timezone: str = REFERENCE,
):
    """
    DESCRIPTION
    -----------
    This takes in various csv paths and then gets the ev_prof_dict and charger_lps using get_ev_prof_charger_lps

    INPUTS
    ------
    ev_projections_path (string): this is the path to the EV projections for all of the years that
            you are interested in.
    ev_csv_path (string): this is the path to the ev csv, which has the following information
            in the columns: name, battery size, battery range, sales
    chr_pdf_path (string): This corresponds to the csv that contains the PDF of user behavior
            (normalized according to the hour of the day). Each column corresponds to the name of the class
            so make sure to include this attribute, or nothing will work!
    chr_pdf_hr_offset_path (string): This string represents the url of the csv of the hour offset
    by the city
    chr_class_path (string): Corresponds to the path of the csv that includes information on Charger Class
            information. The columns in this CSV are "name", "prop_charge", and "avg_kw", where "prop_charge" is
            the percentage chance that a user picks this Charger Class over another class when that person
            charges his or her vehicle.
    ev_habits_path (string): This is a path to the EV path information, which contains the columns
            corresponding to: name, avg_commute_distance, and charger_classes (names seperated by comma)

    OUTPUTS
    -------
    ev_profile_dict (dictionary): This dictionary consists of the following mapping -
            city_name -> year -> EV_Profile object
    charger_lps (dictionary): This dictionary consists of the following mapping -
            city_name -> year -> daily_profile_by_ev (dictionary)
            daily_profile_by_ev is a dictionary with two types of keys. These are -
                    charger_class => np.array (size 24, by hour, where value is the load at that time),
                    ev => individual_ev_profile_dict
    """
    ev_list = cs.create_ev_list(ev_csv_path)
    chr_pdf_hr_offset_df = pd.read_csv(chr_pdf_hr_offset_path)
    charger_classes = cs.create_charger_classes(chr_pdf_path, chr_class_path)
    ev_habits = cs.create_ev_habits(ev_habits_path, charger_classes)
    ev_projections_df = pd.read_csv(ev_projections_path)
    ev_projections_df = _interpolate_ev_projections(ev_projections_df)
    ev_profile_dict, charger_lps = get_ev_prof_and_charger_lps(
        chr_pdf_hr_offset_df, ev_projections_df, ev_habits, ev_list, charger_classes,
        reference_timezone=reference_timezone,
    )
    return ev_profile_dict, charger_lps


def _compute_inputs_hash(file_paths: list) -> str:
    """Compute a combined MD5 hash of file contents for cache validation."""
    h = hashlib.md5(usedforsecurity=False)
    for path in sorted(file_paths):
        try:
            with open(path, "rb") as f:
                h.update(f.read())
        except FileNotFoundError:
            h.update(path.encode())
    return h.hexdigest()


def get_ev_prof_and_charger_lps_into_pkl(
    ev_projections_path,
    ev_csv_path,
    chr_pdf_path,
    chr_pdf_hr_offset_path,
    chr_class_path,
    ev_habits_path,
    ev_prof_pkl_path,
    charger_lps_pkl_path,
    reference_timezone: str = REFERENCE,
):
    """
    DESCRIPTION
    -----------
    This particular function takes information regarding the ev scenario in question (such
            as ev growth projections, ev habits, list of EV items, Charger_Class list) and constructs
            EV Profiles and Charger Load Profiles accordingly. We then save these to pickle files

    INPUTS
    ------
    ev_projections_path (string): this is the path to the EV projections for all of the years that
            you are interested in.
    ev_csv_path (string): this is the path to the ev csv, which has the following information
            in the columns: name, battery size, battery range, sales
    chr_pdf_path (string): This corresponds to the csv that contains the PDF of user behavior
            (normalized according to the hour of the day). Each column corresponds to the name of the class
            so make sure to include this attribute, or nothing will work!
    chr_pdf_hr_offset_path (string): This string represents the url of the csv of the hour offset
    by the city
    chr_class_path (string): Corresponds to the path of the csv that includes information on Charger Class
            information. The columns in this CSV are "name", "prop_charge", and "avg_kw", where "prop_charge" is
            the percentage chance that a user picks this Charger Class over another class when that person
            charges his or her vehicle.
    ev_habits_path (string): This is a path to the EV path information, which contains the columns
            corresponding to: name, avg_commute_distance, and charger_classes (names seperated by comma)
    ev_prof_pkl_path (string): Absolute path of the pickle file that you will be saving your
            ev_profile_dict in
    charger_lps_pickle_path (string): Absolute path of the pickle file that you will be saving your
            charger_lps dictionary to.

    OUTPUTS
    -------
    None. Everything is saved to the pickle files specified in ev_prof_pkl_path and charger_lps_pkl_path.
    """
    input_paths = [
        ev_projections_path, ev_csv_path, chr_pdf_path,
        chr_pdf_hr_offset_path, chr_class_path, ev_habits_path,
    ]
    current_hash = _compute_inputs_hash(input_paths)
    hash_path = charger_lps_pkl_path + ".hash"

    if (os.path.exists(charger_lps_pkl_path)
            and os.path.exists(ev_prof_pkl_path)
            and os.path.exists(hash_path)):
        with open(hash_path, 'r') as f:
            stored_hash = f.read().strip()
        if stored_hash == current_hash:
            logger.debug("Cache hit: loading charger LPs from pickle")
            with open(ev_prof_pkl_path, 'rb') as f:
                ev_profile_dict = pickle.load(f)
            with open(charger_lps_pkl_path, 'rb') as f:
                charger_lps = pickle.load(f)
            return ev_profile_dict, charger_lps
        else:
            logger.warning(
                f"Cache stale (inputs changed): recomputing charger LPs. "
                f"To force a clean slate, delete: {ev_prof_pkl_path}, "
                f"{charger_lps_pkl_path}, and {hash_path}"
            )

    ev_profile_dict, charger_lps = get_ev_prof_and_charger_lps_from_csv(
        ev_projections_path,
        ev_csv_path,
        chr_pdf_path,
        chr_pdf_hr_offset_path,
        chr_class_path,
        ev_habits_path,
        reference_timezone=reference_timezone,
    )

    # Write atomically: dump to temp files then rename to avoid partial writes on crash
    ev_prof_tmp = ev_prof_pkl_path + ".tmp"
    charger_lps_tmp = charger_lps_pkl_path + ".tmp"
    hash_tmp = hash_path + ".tmp"
    try:
        with open(ev_prof_tmp, "wb") as f:
            pickle.dump(ev_profile_dict, f)
        with open(charger_lps_tmp, "wb") as f:
            pickle.dump(charger_lps, f)
        with open(hash_tmp, "w") as f:
            f.write(current_hash)
        os.replace(ev_prof_tmp, ev_prof_pkl_path)
        os.replace(charger_lps_tmp, charger_lps_pkl_path)
        os.replace(hash_tmp, hash_path)
    except Exception:
        for tmp in (ev_prof_tmp, charger_lps_tmp, hash_tmp):
            try:
                os.remove(tmp)
            except FileNotFoundError:
                pass
        raise

    return ev_profile_dict, charger_lps


if __name__ == "__main__":
    print(
        get_ev_prof_and_charger_lps_from_csv(
            "inputs/all_mexico_example/ev_projections.csv",
            "inputs/all_mexico_example/ev.csv",
            "inputs/all_mexico_example/charger_pdf.csv",
            "inputs/all_mexico_example/city_timezones.csv",
            "inputs/all_mexico_example/charger_class.csv",
            "inputs/all_mexico_example/ev_habits.csv",
        )
    )
