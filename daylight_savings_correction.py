import pandas as pd 
from pytz import timezone
import timestring

def is_daylight_savings(city_name, chr_pdf_hr_offset_path):
	# read csv from path 
	chr_pdf_hr_offset_df = pd.read_csv(chr_pdf_hr_offset_path)
	# get the chr_pdf_offset_pdf from the path  
	offset_row = chr_pdf_hr_offset_df.loc[chr_pdf_hr_offset_df['city'] == city_name]
	tz_val = list(offset_row['timezone'])[0]
	ds_val = list(offset_row['daylight_savings'])[0]
	# if ds_val is empty or tz_val != ds_val
	if pd.isnull(ds_val) or tz_val == ds_val: 
		return False
	else: 
		return True

def get_timezone_pairs_dict(tz="America/Mexico_City"): 
	'''
	Should get a mapping from year -> dates where daylight savings is valid
	'''
	tz = timezone(tz)
	transition_times = tz._utc_transition_times
	timezone_pairs_dict = {} 
	for datetime in transition_times: 
		year = datetime.year 
		if year not in timezone_pairs_dict:
			timezone_pairs_dict[year] = []
		timezone_pairs_dict[year].append(datetime)
	return timezone_pairs_dict

def adjust_series_for_daylight_savings(lp_series, city_name, chr_pdf_hr_offset_path, 
										tz="America/Mexico_City"):
	'''
	DESCRIPTION
	-----------
	Example use case: Say you're in Cancun. You've adjusted your time to be in UTC-8 
	but you have not yet taken into consideration daylight savings for, say, the EV 
	profile. Call this function to take care of that. 
	'''
	# get the dates from the lp_series
	# get the values from the lp_series
	if is_daylight_savings(city_name, chr_pdf_hr_offset_path): 
		# get the start date of daylight savings for a year
		# get the end date of daylight savings for a year
		timezone_pairs_dict = get_timezone_pairs_dict(tz=tz)
		# datetimes will be strings of form "2016-01-01 00:00:00"
		datetimes = list(lp_series.index)
		values = list(lp_series)
		n = len(values)
		for i in range(n): 
			datetime = timestring.Date(datetimes[i]).date
			yr = datetime.year
			daylight_savings_start, daylight_savings_end = timezone_pairs_dict[yr]
			# check if we're in daylight savings time 
			if datetime >= daylight_savings_start and datetime < daylight_savings_end: 
				if i > 0: 
					values[i] = values[i - 1]
		lp_series = pd.Series(values, datetimes)
	return lp_series

if __name__ == '__main__':
	# TEST #
	# === is_daylight_savings test ===
	print("=== TEST IS_DAYLIGHT_SAVINGS ===")
	chr_pdf_hr_offset_path = "./inputs/all_mexico_example/city_timezones.csv"
	print(is_daylight_savings("cancun", chr_pdf_hr_offset_path) == False, "Should be True")
	print(is_daylight_savings("mexicali", chr_pdf_hr_offset_path) == True,  "Should be True")
	print(is_daylight_savings("veracruz", chr_pdf_hr_offset_path) == True,  "Should be True")
	# === test get_timezone_pairs_dict() ===
	print("=== TEST GET_TIMEZONE_PAIRS_DICT() ===")
	print(get_timezone_pairs_dict())