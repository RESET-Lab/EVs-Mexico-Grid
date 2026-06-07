'''
These classes, as defined here, are used a lot in the various functions throughout this 
particular project. They include: 

(1) Municipality
(2) EV_Habits
(3) EV 
(4) EV_Profile 
(5) Charger_Class

All of these classes are described further in their descriptions 
'''
import numpy as np 
from abc import ABC, abstractmethod

class Municipality: 
	'''
	The Municipality class is meant to model the various attributes of EV usage 
	and energy consumption at the city level. It has information about electricity
	usage, the tarriff purchases, etc. Not too much other than ev_profiles are used
	in the current iteration of ev_load_profile_analysis. 
	'''
	def __init__(self, name, load_profile, substation_capacity, tariff_profile=None):
		self.name = name 
		self.load_profile = load_profile # This will now be a time series
		self.substation_capacity = substation_capacity
		self.ev_profiles = {} 
		self.tariff_profile = tariff_profile

	def add_ev_profile(self, ev_profile):
		year = ev_profile.year
		self.ev_profiles[year] = ev_profile 

class EV_Habits:
	'''
	This basically sets the Habits of a particular consumer (i.e. the commute distance
	and the charger classes that a consumer has access to). 
	'''
	def __init__(self, name, 
		avg_commute_distance, charger_classes):
		self.name = name
		self.avg_commute_distance = avg_commute_distance # in km
		self.charger_classes = charger_classes

class EV: 
	'''
	This is the information for a particular EV type (say the Tesla Model 3), and
	includes the info relevant to this project. 
	'''
	def __init__(self, name, battery_size, battery_range, sales):
		self.name = name
		self.battery_size = battery_size  #kw
		self.battery_range = battery_range #km
		self.sales = sales

class EV_Profile: 
	'''
	The EV Profile includes various aspects relating to EV usage. Includes information 
	such as the EV Habits, EVs available for sale (including their attributes), and the 
	Charger_Classes available to consumners. It is by year in Municipality. 
	'''
	def __init__(self, name, year, num_evs, ev_habits, ev_list, charger_classes): 
		#ev_habits is an EV_Habits object
		
		self.name = name 
		self.year = year 
		self.num_evs = num_evs
		self.ev_habits = ev_habits 
		# Dictionary of EV -> number
		self.ev_list = ev_list
		self.charger_classes = charger_classes

class Charger_Class: 
	'''
	The Charger_Class (i.e. home, work, social) has information about a particular 
	charger class, such as the prop_charge (proportion of people who use this type 
	of charger if they choose to charge their EV), charger_profile (how busy a charger
	is by the hour), and avg_kw (average energy used in a particular hour)
	'''
	def __init__(self, name, prop_charge, charge_profile, avg_kw):
		self.name = name
		# float that indicates proportion of individuals using said chargers
		self.prop_charge = prop_charge # if a person goes to a charger, what is the chance they use this one
		#size 24 array
		self.charge_profile = np.array(charge_profile)
		self.avg_kw = avg_kw

