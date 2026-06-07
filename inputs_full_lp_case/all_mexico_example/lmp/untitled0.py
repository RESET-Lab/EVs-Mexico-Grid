# -*- coding: utf-8 -*-
"""
Created on Sun Dec 27 18:11:49 2020

@author: josue
"""

import os
import pandas as pd
import glob 

path = 'C:/Users/josue/Desktop/Berkeley/SWITCH_MEX/ev_load_profile_analysis3/inputs_full/all_mexico_example/lmp/extr'
os.chdir(path)

    
files = glob.glob('*.csv')
files.remove('incorrect_lmp.csv')

df =  pd.read_csv(files[0])

years = df.columns.values.tolist()
years.remove('year')

for file in files:
    df =  pd.read_csv(file)

    df.drop(0, inplace = True)
    df.drop('year', axis = 1, inplace = True)
    df.dropna(inplace = True)

    
    dict_lst = {}
    for year in years:
        dict_lst[year] = df[year]
        
    conc = pd.concat(dict_lst)
    conc.to_csv('e2/2_{}'.format(file))