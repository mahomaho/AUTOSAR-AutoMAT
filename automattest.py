
import re
from AutoMAT import *
import itertools
import os

try:
	autosar.test1
except AttributeError as e:
	pass
else:
	print('Error 1:should lead to error')
try:
	autosar.edit().test1()
except AttributeError as e:
	pass
else:
	print('Error 2:should lead to error')
	
autosar.edit(file='test1.xml').AR_PACKAGES().AR_PACKAGE['test1']

autosar.test1
autosar.edit().__dir__()
autosar.edit().test1()

datatype=autosar.edit().test1().ELEMENTS().IMPLEMENTATION_DATA_TYPE['mytype']

#set simple string
datatype.CATEGORY='VALUE'
datatype.SW_DATA_DEF_PROPS().SW_DATA_DEF_PROPS_VARIANTS().SW_DATA_DEF_PROPS_CONDITIONAL[0].ADDITIONAL_NATIVE_TYPE_QUALIFIER()
datatype.SW_DATA_DEF_PROPS().SW_DATA_DEF_PROPS_VARIANTS().SW_DATA_DEF_PROPS_CONDITIONAL[0].DISPLAY_FORMAT='%12.0f'
datatype.ANNOTATIONS().ANNOTATION[0]
datatype.ANNOTATIONS().ANNOTATION[1]
datatype.ANNOTATIONS().ANNOTATION[2]
datatype.ANNOTATIONS().ANNOTATION[1]
# mixed string array
datatype.ANNOTATIONS().ANNOTATION[1].ANNOTATION_TEXT().P[0].L_1[0]='ggg'
datatype.ANNOTATIONS().ANNOTATION[1].ANNOTATION_TEXT().P[0].L_1[1]
datatype.ANNOTATIONS().ANNOTATION[1].ANNOTATION_TEXT().P[0].L_1[2]
datatype.ANNOTATIONS().ANNOTATION[1].ANNOTATION_TEXT().P[0].L_1[1]='qwe'

datatype.ANNOTATIONS().ANNOTATION[1].ANNOTATION_TEXT().P[0].L_1[2].IE[0].SUB[0]='aassdd'
datatype.ANNOTATIONS().ANNOTATION[1].ANNOTATION_TEXT().P[0].L_1[2].IE[0].SUB[1]='ppppppp'
autosar.edit(file='test1.xml').save()
pass
