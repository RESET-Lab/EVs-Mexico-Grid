'''
The growth_utils python file contains various functions that allow various interpolation
methods to occur, which is useful for stuff such as projecting EV growth. Not used by
any other functions, but was used to get EV Growth set up.
'''
import logging
import numpy as np

logger = logging.getLogger(__name__)

def get_linear_model(x1, x2, y1, y2):
	m = float(y2 - y1)/float(x2 - x1)
	equation = lambda x: m*(x - x1) + y1
	return equation 

def exponential_growth_model(x_init=2015, y_init=787*2, x_final=2030, y_final=(112*10**6)*(0.275*1.019**15)/3):
	'''
	DESCRIPTION
	-----------
	This function gets your an exponential growth model that is defined by: 
	f(year) = x_init*((y_final/y_init)**(1./float(y_final/y_init))**(year - x_init)
	
	INPUTS
	------
	x_init (float): initial x value 
	y_init (float): initial y value at x_init 
	x_final (float): second x value you are using for exponential growth interpolation
	y_final (float): second y value corresponding to your x_final 

	OUTPUTS
	-------
	exp_growth (lambda -> year): lambda function that takes in a single parameter of year. 
	'''
	r = (float(y_final)/float(y_init))**(1./(float(x_final - x_init)))
	exp_growth = lambda x: y_init*(r**(x - x_init))
	return exp_growth

def create_granular_estimated_model(xs, ys, granularity=1):
	n = len(xs)
	new_xs = [] 
	new_ys = [] 

	for i in range(1, len(xs)):
		start = xs[i - 1]
		end = xs[i]
		linear_model = get_linear_model(start, end, ys[i - 1], ys[i])

		counter = start
		while counter < end:
			new_xs.append(counter)
			new_ys.append(int(linear_model(counter)))
			counter += 1

	new_xs.append(counter)
	new_ys.append(int(ys[-1]))

	return new_xs, new_ys

def exponential_growth_domain_range(x_init=2015, y_init=787*2, x_final=2030, y_final=(112*10**6)*(0.275*1.019**15)/3):
	'''
	DESCRIPTION
	-----------
	This function gets your an exponential growth model that is defined by: 
	f(year) = x_init*((y_final/y_init)**(1./float(y_final/y_init))**(year - x_init)
	We then create the domain and range for that function
	
	INPUTS
	------
	x_init (float): initial x value 
	y_init (float): initial y value at x_init 
	x_final (float): second x value you are using for exponential growth interpolation
	y_final (float): second y value corresponding to your x_final 

	OUTPUTS
	-------
	x_vals (np.array): This will be every single year you're interested in 
	y_vals (np.array): The values for exponential growth corresponding to each of these years
	'''
	exp_growth = exponential_growth_model(x_init=x_init, y_init=y_init, x_final=x_final, y_final=y_final)
	x_vals = np.array(range(x_init, x_final + 1))
	y_vals = np.array([int(exp_growth(year)) for year in x_vals])
	return x_vals, y_vals 

if __name__ == '__main__':
	logging.basicConfig(level=logging.DEBUG)
	xs = np.array([2015, 2020, 2022, 2025, 2030])
	ys = np.array([1574., 0.75*15000., 0.75*22000., 0.75*115000., 0.75*229000.])
	logger.debug(create_granular_estimated_model(xs, ys, granularity=1))
