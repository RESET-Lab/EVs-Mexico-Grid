'''
The create_scenarios file is used by various other functions in order to initialize 
the scenarios that they are interested in for a particular run in a city or cities. 
The information provided by this function are all read from csvs that are provided by 
path (typically from the "inputs" folder). Functions include: 

(1) create_ev_list: generates a list of EV objects available on the market at a given time
(2) create_charger_classes: Generates charger_class objects from a csv
(3) create_ev_habits: generates EV_Habits from csv
'''
import logging
import analysis_utils as au
import pandas as pd
from classes import *

logger = logging.getLogger(__name__)

SALES = "sales"
NAME = "name"
BATTERY_SIZE = "battery_size"
BATTERY_RANGE = "battery_range"
PROP_CHARGE = "prop_charge"
AVG_KW = "avg_kw"
AVG_COMMUTE_DISTANCE = "avg_commute_distance"

def create_ev_list(ev_csv_path):
	'''
	DESCRIPTION
	-----------
	In this, we create a list of representative vehicles in the modern market, which 
	we will use to model EV growth in the future. The return item is a list of items of 
	the class type "EV"

	INPUTS
	------
	ev_csv_path (string): this is the path to the ev csv, which has the following information 
		in the columns: name, battery size, battery range, sales

	OUTPUTS
	-------
	ev_list (list of EV): this is the list of representative EV objects that you will use in 
		your later models
	'''
	ev_df = pd.read_csv(ev_csv_path)
	names = ev_df[NAME]
	battery_sizes = ev_df[BATTERY_SIZE]
	battery_ranges = ev_df[BATTERY_RANGE]
	sales = ev_df[SALES]
	n = len(names)

	ev_list = []
	for i in range(n): 
	    name = names[i] 
	    battery_size = battery_sizes[i]
	    battery_range = battery_ranges[i]
	    sale = sales[i] 
	    ev = EV(name, battery_size, battery_range, sale)
	    ev_list.append(ev)
	return ev_list

def create_charger_classes(chr_pdf_path, chr_class_path):
	'''
	DESCRIPTION
	-----------
	The idea here is that we create Charger Classes, which has information on different 
	charger categories (for example, Fast Chargers) and their various information (see the
	class itself for details)

	INPUTS
	------
	chr_pdf_path (string): This corresponds to the csv that contains the PDF of user behavior
		(normalized according to the hour of the day). Each column corresponds to the name of the class
		so make sure to include this attribute, or nothing will work!
	chr_class_path (string): Corresponds to the path of the csv that includes information on Charger Class
		information. The columns in this CSV are "name", "prop_charge", and "avg_kw", where "prop_charge" is 
		the percentage chance that a user picks this Charger Class over another class when that person 
		charges his or her vehicle. 

	OUTPUTS
	-------
	charger_classes (list of Charger_Class objects): This is the resulting list of Charger_Class
		objects that correspond to the scenario that you are exploring. 
	'''
	chr_pdf_df = pd.read_csv(chr_pdf_path)
	chr_class_df = pd.read_csv(chr_class_path)

	name_list = chr_class_df[NAME]
	prop_charge_list = chr_class_df[PROP_CHARGE]
	avg_kw_list = chr_class_df[AVG_KW]
	charger_classes = [] 

	n = len(name_list)
	for i in range(n): 
	    name = name_list[i] 
	    prop_charge = prop_charge_list[i] 
	    avg_kw = avg_kw_list[i] 
	    charger_profile = list(chr_pdf_df[name])
	    charger = Charger_Class(name, prop_charge, charger_profile, avg_kw)
	    charger_classes.append(charger)
	return charger_classes

def create_ev_habits(ev_habits_path, charger_classes):
	'''
	DESCRIPTION
	-----------
	This particular function creates EV Habit objects that can be used in scenario modeling for
	EV Growth Impact Assessment.

	The pipeline uses a single representative commute profile per run. The CSV may contain
	multiple rows (habit profiles), but only the first row is used. Multi-profile support
	was prototyped but not used in the published paper (Maldonado et al. 2024) — all
	paper scenarios use one national average commute profile derived from the CDMX
	origin-destination survey (INEGI 2017).

	INPUTS
	------
	ev_habits_path (string): This is a path to the EV path information, which contains the columns
		corresponding to: name, avg_commute_distance, and charger_classes (names seperated by comma)
	charger_classes (list of Charger_Class objects): This is a list of Charger_Class objects that were
		generated in the "create_charger_classes" function

	OUTPUTS
	-------
	ev_habits (EV_Habits): This is an EV_Habits instance. See the "classes" file for more details.
	'''
	ev_habits_df = pd.read_csv(ev_habits_path)

	if len(ev_habits_df) > 1:
		logger.warning(
			f"ev_habits CSV has {len(ev_habits_df)} rows — only row 0 is used. "
			f"Multi-profile support was prototyped but not used in the published paper. "
			f"Ignored profiles: {list(ev_habits_df[NAME][1:])}"
		)

	ev_habit_name_list = ev_habits_df[NAME]
	avg_commute_distance_list = ev_habits_df[AVG_COMMUTE_DISTANCE]

	ev_habit_name = ev_habit_name_list[0]
	avg_commute_distance = avg_commute_distance_list[0]
	ev_habits = EV_Habits(ev_habit_name, avg_commute_distance, charger_classes)
	return ev_habits

if __name__ == '__main__':
	# Test Create_EVs List
	print("===CREATE_EV_LIST TEST===")
	ev_list = create_ev_list('inputs/all_mexico_example/ev.csv')
	print(ev_list)
	# Test Create charger_classes
	print("===CREATE_CHARGER_CLASSES===")
	charger_classes = create_charger_classes('inputs/all_mexico_example/charger_pdf.csv', 'inputs/all_mexico_example/charger_class.csv')
	print(charger_classes)
	# Test Create EV Habits using charger_classes
	print("===CREATE EV HABITS OBJECT TEST====")
	ev_habits = create_ev_habits('inputs/all_mexico_example/ev_habits.csv', charger_classes)
	print(ev_habits)