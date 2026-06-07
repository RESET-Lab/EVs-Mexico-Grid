'''
This function contains a bunch of all-purpose, miscellaneous functions that
are used for tasks such as:
- getting month, year, weekday, etc. out of a formatted datetime
- reading files from a sample inputs directory
- reading LMP and EV Profiles
- adding items to dictionary
'''
import timestring
import numpy as np
import pandas as pd
from os import listdir, makedirs
from os.path import isdir, isfile, join, basename, dirname, exists
import timestring
import logging

LOAD = 'load'
DATETIME = 'datetime'

LOAD_PROFILES = "load_profiles"
LOAD_PROFILE = "lp"

CHARGER_CLASSES = "charger_class"
CHARGER_PDFS = "charger_pdf"
CHARGER_PDF_OFFSET = "city_timezones"
EVS = "ev"
EV_HABITS = "ev_habits"
EV_PROJECTIONS = "ev_projections"
LMP = "lmp"

MONTHS = [
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December"
         ]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def rotate(array, rotation):
    '''
    rotation: 2
    [1, 2, 3, 4, 5]
    [4, 5, 1, 2, 3]

    rotation -2
    [3, 4, 5, 1, 2]
    '''
    array = list(array)
    array = np.array(array[-rotation:] + array[:-rotation])
    return array

def get_year(dt):
    '''
    dt is of format "2016-01-01 06:00:00"
    '''
    return timestring.Date(dt).date.year

def get_hour(dt):
    '''
    dt is of format "2016-01-01 06:00:00"
    '''
    return timestring.Date(dt).date.hour

def get_month(dt):
    '''
    dt is of format "2016-01-01 06:00:00"
    Gets the actual stringified month (i.e. "January")
    '''
    month_index = timestring.Date(dt).date.month
    return MONTHS[month_index - 1]

# get weekday function
def get_weekday(dt):
    '''
    dt is of format "2016-01-01 06:00:00"
    Gets the actual stringified month (i.e. "Monday")
    '''
    weekday_num = timestring.Date(dt).date.weekday()
    return WEEKDAYS[weekday_num]

def get_date_of_dt_string(dt_str):
    '''
    dt is of format "2016-01-01 06:00:00"
    '''
    dt_date = timestring.Date(dt_str).date
    return (dt_date.year, dt_date.month, dt_date.day)

def get_hour_of_dt_string(dt_str):
    '''
    dt is of format "2016-01-01 06:00:00"
    '''
    return timestring.Date(dt_str).date.hour

def get_load_ts_from_df(load_df):
    '''
    DESCRIPTION
    -----------
    Assuming you have a properly formatted load_df dataframe, take the dataframe
    and turn it into a pandas series

    INPUTS
    ------
    load_df (pd.DataFrame): Has columns LOAD and DATETIME

    OUTPUTS
    -------
    load_series (pd.Series): the load with the datetimes as the index
    '''
    load_series = pd.Series(load_df[LOAD].values, index=load_df[DATETIME])
    return load_series

def get_files_from_directory(directory_path, lp_cases, extension=LOAD_PROFILE + ".csv", is_lmp=False):
    # extension is set to just None if you need to get all files from that

    if is_lmp:
        full_directory_path = directory_path
        files = [join(full_directory_path, f) for f in listdir(full_directory_path) if
                 isfile(join(full_directory_path, f))]
    else:
        files = []
        for lp_case in lp_cases:
            full_directory_path = f"{directory_path}_{lp_case}"
            files.extend([join(full_directory_path, f) for f in listdir(full_directory_path) if isfile(join(full_directory_path, f))])


    if extension:
        files = [f for f in files if f.endswith(extension)]
    return files

def get_city_list(input_directory, lp_cases):
    '''
    INPUTS
    ------
    input_directory (string): This is the path of the directory that contains all of our input files.
        Inside of this directory will be another folder called LOAD_PROFILES, in which every every single
        csv file will have the path format: input_directory + INPUTS + "/" + {city}_{INPUT}.csv

    OUTPUTS
    -------
    city_to_lp_path (dictionary): This dictionary will contain the following mapping:
        city_name => city_csv_lp_filepath
        :param lp_case:
    '''
    if len(input_directory) == 0 or (len(input_directory) > 0 and input_directory[-1] != "/"):
        input_directory += "/"
    city_to_lp_path = {}
    lp_directory_path = input_directory + LOAD_PROFILES
    lp_extension = LOAD_PROFILE + ".csv"
    all_lp_csvs = get_files_from_directory(lp_directory_path, lp_cases, lp_extension)
    city_list = []
    
    for lp_csv_path in all_lp_csvs:
        # Use os.path.basename for cross-platform compatibility
        lp_csv_filename = basename(lp_csv_path)
        up_to_index = lp_csv_filename.find("_" + lp_extension)
        city = lp_csv_filename[:up_to_index]
        city_list.append(city)
    return sorted(list(set(city_list)))


def get_city_to_lp_dictionary(input_directory, lp_cases):
    '''
    INPUTS
    ------
    input_directory (string): This is the path of the directory that contains all of our input files.
        Inside of this directory will be another folder called LOAD_PROFILES, in which every every single
        csv file will have the path format: input_directory + INPUTS + "/" + {city}_{INPUT}.csv

    OUTPUTS
    -------
    city_to_lp_path (dictionary): This dictionary will contain the following mapping:
        city_name => city_csv_lp_filepath
        :param lp_case:
    '''
    if len(input_directory) == 0 or (len(input_directory) > 0 and input_directory[-1] != "/"):
        input_directory += "/"
    city_to_lp_path = {}
    lp_directory_path = input_directory + LOAD_PROFILES
    lp_extension = LOAD_PROFILE + ".csv"
    all_lp_csvs = get_files_from_directory(lp_directory_path, lp_cases, lp_extension)
    for lp_csv_path in all_lp_csvs:
        # Use os.path.basename for cross-platform compatibility
        lp_csv_filename = basename(lp_csv_path)
        up_to_index = lp_csv_filename.find("_" + lp_extension)
        city = lp_csv_filename[:up_to_index]

        if city in city_to_lp_path.keys():
            city_to_lp_path[city].append(lp_csv_path)
        else:
            city_to_lp_path[city] = []
            city_to_lp_path[city].append(lp_csv_path)
    return city_to_lp_path

def get_city_to_lmp_dictionary(input_directory, lp_cases=None):
    '''
    INPUTS
    ------
    input_directory (string): This is the path of the directory that contains all of our input files.
        Inside of this directory will be another folder called LMP, in which every every single
        csv file will have the path format: input_directory + INPUTS + "/" + {city}_{INPUT}.csv

    OUTPUTS
    -------
    city_to_lmp_path (dictionary): This dictionary will contain the following mapping:
        city_name => city_csv_lmp_filepath
        :param lp_case:
    '''
    if len(input_directory) == 0 or (len(input_directory) > 0 and input_directory[-1] != "/"):
        input_directory += "/"
    city_to_lmp_path = {}
    lmp_directory_path = input_directory + LMP
    lmp_extension = LMP + ".csv"
    all_lmp_csvs = get_files_from_directory(lmp_directory_path, lp_cases, extension=lmp_extension, is_lmp=True)
    for lmp_csv_path in all_lmp_csvs:
        # Use os.path.basename for cross-platform compatibility
        lmp_csv_filename = basename(lmp_csv_path)
        up_to_index = lmp_csv_filename.find("_" + lmp_extension)
        city = lmp_csv_filename[:up_to_index]
        city_to_lmp_path[city] = lmp_csv_path
    return city_to_lmp_path

def get_csv_paths_in_dict(input_directory, projections):
    '''
    DESCRIPTION
    -----------
    The purpose of this particular function is to abstract away access to the CSV
    filepaths. It will later be used in various functions that need to access all necessary CSVs,
    for instance functions in ev_load_profile_analysis.py.

    INPUTS
    ------
    input_directory (string): This is the path of the directory that contains all of our input files

    OUTPUTS
    -------
    csv_path_dictionary (string): This dictionary contains a mapping from the different key names
        for relevant csv attributes to the full stringified path to these files. See variable names at
        top of file for more information.
    '''
    if len(input_directory) == 0 or (len(input_directory) > 0 and input_directory[-1] != "/"):
        input_directory += "/"
    csv_path_dict = {}
    csv_path_dict[CHARGER_CLASSES] = input_directory + CHARGER_CLASSES + ".csv"
    csv_path_dict[CHARGER_PDFS] = input_directory + CHARGER_PDFS + ".csv"
    csv_path_dict[CHARGER_PDF_OFFSET] = input_directory + CHARGER_PDF_OFFSET + ".csv"
    csv_path_dict[EVS] = input_directory + EVS + ".csv"
    csv_path_dict[EV_HABITS] = input_directory + EV_HABITS + ".csv"

    ev_projection_dict = dict()
    for projection in projections:
        ev_projection_dict[projection] = input_directory + EV_PROJECTIONS + "_" + projection + ".csv"
    csv_path_dict[EV_PROJECTIONS] = ev_projection_dict

    return csv_path_dict

def add_item_to_yr_month_weekday_hr_dict(dictionary, year, month, weekday, hr, item):
    if year not in dictionary:
        dictionary[year] = {}
    if month not in dictionary[year]:
        dictionary[year][month] = {}
    if weekday not in dictionary[year][month]:
        dictionary[year][month][weekday] = np.array([0 for i in range(24)])
    if hr == None:
        dictionary[year][month][weekday] = np.array(item)
    else:
        dictionary[year][month][weekday][hr] = item

def add_item_to_yr_month_hr_dict(dictionary, year, month, hr, item):
    if year not in dictionary:
        dictionary[year] = {}
    if month not in dictionary[year]:
        dictionary[year][month] = {}
    if hr == None:
        dictionary[year][month] = np.array(item)
    else:
        dictionary[year][month][hr] = item

def dir_exists(path):

    if isdir(path) or (not isfile(path) and not '.' in basename(path.rstrip('/\\'))):
        directory = path
    else:
        directory = dirname(path)

    if directory and not exists(directory):
        makedirs(directory, exist_ok=True)
        logger = logging.getLogger(__name__)
        logger.debug(f"Created directory: {directory}")

    return path



if __name__ == '__main__':
    # get all lp files
    input_directory = 'inputs_full_lp_case/all_mexico_example'
    lp_cases = ['BAU', 'R1', 'R2']
    projection = 'inecc'

    print("===TEST FOR get_files_from_directory====")
    print(get_files_from_directory(f"{input_directory}/load_profiles", lp_cases))
    # get_csv_paths_in_dict test
    print("===TEST FOR get_csv_paths_in_dict====")
    #print(get_csv_paths_in_dict(f"./{input_directory}", projection))
    # get_csv_to_lp_directory test
    print("===TEST FOR get_csv_to_lp_directory====")
    print(get_city_to_lp_dictionary(f"./{input_directory}", lp_cases))
