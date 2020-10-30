# This file is part of the AutoMAT distribution (https://bitbucket.com/mahomaho/AutoMAT).
# Copyright (c) 2020 Mattias Holmqvist.
# 
# AutoMAT is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
# 
# AutoMAT is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
# 
# You should have received a copy of the GNU General Public License
# along with AutoMAT.  If not, see <https://www.gnu.org/licenses/>.

import re
from AutoMAT import *
import itertools
import os

try:
	autosar.test1
except AttributeError as e:
	pass
else:
	raise AssertionError('Error 1:should lead to error')
try:
	autosar.edit().test1()
except AttributeError as e:
	pass
else:
	raise AssertionError('Error 2:should lead to error')

autosar.__dir__()
autosar.edit(file='test1.xml').delete()
autosar.edit(file='test2.xml').delete()
autosar.edit(file='test3.xml').delete()
autosar.edit(file='test_conf1.xml').delete()
autosar.edit(file='test1.xml').arPackage['test1']
autosar.__dir__()
autosar.test1
autosar.edit().__dir__()
autosar.edit().test1

datatype=autosar.edit().test1.element.select.ImplementationDataTypes()['mytype']

#set simple string
datatype.category='VALUE'
datatype.category='BOOLEAN'
datatype.swDataDefProps.additionalNativeTypeQualifier
datatype.swDataDefProps.displayFormat='%12.0f'
datatype.swDataDefProps.invalidValue.select.NumericalValueSpecifications().value=3.6
datatype.swDataDefProps.invalidValue.__dir__()
datatype.swDataDefProps.invalidValue.value=2.7
#datatype.swDataDefProps.invalidValue.select.NumericalValueSpecifications().value=2.7
datatype.swDataDefProps.invalidValue.value.__dir__()
#datatype.swDataDefProps.invalidValue.select.NumericalValueSpecifications().value.__dir__()
assert 2.7==datatype.swDataDefProps.invalidValue.value.value()
datatype.swDataDefProps.stepSize=1.1
datatype.save()
datatype.swDataDefProps.stepSize=datatype.swDataDefProps.stepSize.value()+2.6
#datatype.swDataDefProps.IMPLEMENTATION_DATA_TYPE_REF.type()
datatype.swDataDefProps.implementationDataType=datatype
assert datatype.swDataDefProps.implementationDataType.ref.category.value()=='BOOLEAN'
datatype.swDataDefProps.COMPU_METHOD_REF.value='/ghgf/ghfhgf/hgfhgf'
datatype.swDataDefProps.COMPU_METHOD_REF.DEST='COMPU-METHOD'
datatype.swDataDefProps.COMPU_METHOD_REF.value='/ghgf/ghfhgf/hgfhgf/hgfhgf'
datatype.ANNOTATIONS.ANNOTATION[0].type()
datatype.ANNOTATIONS.ANNOTATION[1].type()
datatype.ANNOTATIONS.ANNOTATION[2]
datatype.ANNOTATIONS.ANNOTATION[0].type()
# mixed string array
datatype.ANNOTATIONS.ANNOTATION[1].ANNOTATION_TEXT.P[0].L_1[0].value='ggg'
datatype.ANNOTATIONS.ANNOTATION[1].ANNOTATION_TEXT.P[0].L_1[0].L='EN'
datatype.ANNOTATIONS.ANNOTATION[1].ANNOTATION_TEXT.P[0].L_1[1].value='rrr'
datatype.ANNOTATIONS.ANNOTATION[1].ANNOTATION_TEXT.P[0].L_1[1].L='EN'
datatype.ANNOTATIONS.ANNOTATION[1].ANNOTATION_TEXT.P[0].L_1[2].value='qqq'
datatype.ANNOTATIONS.ANNOTATION[1].ANNOTATION_TEXT.P[0].L_1[2].L='EN'
datatype.ANNOTATIONS.ANNOTATION[1].ANNOTATION_TEXT.P[0].L_1[1].value='qwe'
datatype.ANNOTATIONS.ANNOTATION[1].ANNOTATION_TEXT.P[0].L_1[-1].value='third'
datatype.ANNOTATIONS.ANNOTATION[1].ANNOTATION_TEXT.P[0].L_1[3].L='EN'

datatype.ANNOTATIONS.ANNOTATION[1].ANNOTATION_TEXT.P[0].L_1[2].IE[0].SUB[0].value='aassdd'
datatype.ANNOTATIONS.ANNOTATION[1].ANNOTATION_TEXT.P[0].L_1[2].IE[0].SUB[1].value='ppppppp'
datatype.ANNOTATIONS.ANNOTATION[1].ANNOTATION_TEXT.P[0].L_1[2].IE[0].SUB[1].value='ppprrrr'
assert len(ModelList((datatype.model(),)).ANNOTATIONS.ANNOTATION)==2
assert len(ModelList((datatype,)).ANNOTATIONS.ANNOTATION)==2

assert datatype.ANNOTATIONS.ANNOTATION[1].ANNOTATION_TEXT.P[0].L_1.value == ['ggg','qwe','qqq','third']
assert datatype.ANNOTATIONS.ANNOTATION[1].ANNOTATION_TEXT.P[0].L_1.abspath() == ['/test1/mytype/ANNOTATIONS/ANNOTATION[1]/ANNOTATION_TEXT/P[0]/L_1[0]', '/test1/mytype/ANNOTATIONS/ANNOTATION[1]/ANNOTATION_TEXT/P[0]/L_1[1]', '/test1/mytype/ANNOTATIONS/ANNOTATION[1]/ANNOTATION_TEXT/P[0]/L_1[2]', '/test1/mytype/ANNOTATIONS/ANNOTATION[1]/ANNOTATION_TEXT/P[0]/L_1[3]']

autosar.edit().test1.ELEMENTS.APPLICATION_SW_COMPONENT_TYPE['app_comp'].INTERNAL_BEHAVIORS.SWC_INTERNAL_BEHAVIOR['mybeh'].RUNNABLES.RUNNABLE_ENTITY['runnable'].CAN_ENTER_EXCLUSIVE_AREA_REFS.CAN_ENTER_EXCLUSIVE_AREA_REF[0].value='/can/enter'
autosar.edit().test1.app_comp.mybeh.runnable.CAN_ENTER_EXCLUSIVE_AREA_REFS.CAN_ENTER_EXCLUSIVE_AREA_REF[0].DEST='EXCLUSIVE-AREA'
autosar.edit().test1.app_comp.mybeh.runnable.RUNS_INSIDE_EXCLUSIVE_AREA_REFS.RUNS_INSIDE_EXCLUSIVE_AREA_REF[0].value='/runs/inside'
autosar.edit().test1.app_comp.mybeh.runnable.RUNS_INSIDE_EXCLUSIVE_AREA_REFS.RUNS_INSIDE_EXCLUSIVE_AREA_REF[0].DEST='EXCLUSIVE-AREA'
autosar.edit().test1.app_comp.mybeh.runnable.RUNS_INSIDE_EXCLUSIVE_AREA_REFS.RUNS_INSIDE_EXCLUSIVE_AREA_REF[1].value='/runs/inside2'
autosar.edit().test1.app_comp.mybeh.runnable.RUNS_INSIDE_EXCLUSIVE_AREA_REFS.RUNS_INSIDE_EXCLUSIVE_AREA_REF[1].DEST='EXCLUSIVE-AREA'
autosar.edit().test1.app_comp.mybeh.EXCLUSIVE_AREAS.EXCLUSIVE_AREA['exclarea']
autosar.edit().test1.app_comp.mybeh.runnable.RUNS_INSIDE_EXCLUSIVE_AREA_REFS.RUNS_INSIDE_EXCLUSIVE_AREA_REF[2].dest=autosar.edit().test1.app_comp.mybeh.exclarea
autosar.edit().test1.app_comp.mybeh.runnable.RUNS_INSIDE_EXCLUSIVE_AREA_REFS.RUNS_INSIDE_EXCLUSIVE_AREA_REF[1].dest=autosar.edit().test1.app_comp.mybeh.exclarea
assert not autosar.edit().test1.app_comp.mybeh.runnable.RUNS_INSIDE_EXCLUSIVE_AREA_REFS.RUNS_INSIDE_EXCLUSIVE_AREA_REF[1].dest.isNone()
assert not autosar.edit().test1.app_comp.mybeh.runnable.RUNS_INSIDE_EXCLUSIVE_AREA_REFS.RUNS_INSIDE_EXCLUSIVE_AREA_REF[2].dest.isNone()
autosar.edit().test1.SHORT_NAME.value='anothername'
assert autosar.edit().anothername.app_comp.mybeh.runnable.RUNS_INSIDE_EXCLUSIVE_AREA_REFS.RUNS_INSIDE_EXCLUSIVE_AREA_REF[1].dest.isNone()
assert autosar.edit().anothername.app_comp.mybeh.runnable.RUNS_INSIDE_EXCLUSIVE_AREA_REFS.RUNS_INSIDE_EXCLUSIVE_AREA_REF[2].dest.isNone()
autosar.edit().anothername.app_comp.mybeh.runnable.RUNS_INSIDE_EXCLUSIVE_AREA_REFS.RUNS_INSIDE_EXCLUSIVE_AREA_REF[1].dest=autosar.edit().anothername.app_comp.mybeh.exclarea
assert not autosar.edit().anothername.app_comp.mybeh.runnable.RUNS_INSIDE_EXCLUSIVE_AREA_REFS.RUNS_INSIDE_EXCLUSIVE_AREA_REF[1].dest.isNone()
autosar.edit().anothername.SHORT_NAME.value='test1'
assert autosar.edit().test1.app_comp.mybeh.runnable.RUNS_INSIDE_EXCLUSIVE_AREA_REFS.RUNS_INSIDE_EXCLUSIVE_AREA_REF[1].dest.isNone()
assert not autosar.edit().test1.app_comp.mybeh.runnable.RUNS_INSIDE_EXCLUSIVE_AREA_REFS.RUNS_INSIDE_EXCLUSIVE_AREA_REF[2].dest.isNone()
autosar.edit(file='test1.xml').save()
autosar.edit().test1.SHORT_NAME.value='test2'
autosar.edit().test2.ELEMENTS.APPLICATION_SW_COMPONENT_TYPE['app_comp'].INTERNAL_BEHAVIORS.SWC_INTERNAL_BEHAVIOR['mybeh'].RUNNABLES.RUNNABLE_ENTITY['runnable'].edit(file='test2.xml').CATEGORY.value='bla'
autosar.edit(file='test2.xml').save()
autosar.edit(file='test2.xml').test2.app_comp.mybeh.SHORT_NAME.__dir__()
del autosar.edit(file='test2.xml').test2.app_comp.mybeh
datatype.ANNOTATIONS.ANNOTATION[1].ANNOTATION_TEXT.P[0].L_1[2].edit(file='test2.xml')
datatype.edit(file='test2.xml').ANNOTATIONS.ANNOTATION[1].ANNOTATION_TEXT.P[0].L_1[2].IE[0].SUB[1].value='ppprrrr'
autosar.edit(file='test2.xml').save()
autosar.edit().save()
autosar.edit().test2.SHORT_NAME.value='test3'
autosar.edit().save()
autosar.edit(file='test3.xml').test3.app_comp.mybeh.runnable.RUNS_INSIDE_EXCLUSIVE_AREA_REFS.RUNS_INSIDE_EXCLUSIVE_AREA_REF[1].dest.edit(file='test3.xml').save()
autosar.edit().save()
autosar.test3.edit(file='merged.xml').merge()
autosar.edit(file='test4.xml').AR_PACKAGES.AR_PACKAGE['somethingnew']
assert not os.path.exists('test4.xml')
autosar.edit(file='test4.xml').delete()
assert not os.path.exists('test4.xml')
autosar.edit(file='test4.xml').AR_PACKAGES.AR_PACKAGE['somethingnew'].save()
assert os.path.exists('test4.xml')
autosar.edit(file='test4.xml').somethingnew.delete()
assert os.path.exists('test4.xml')
autosar.edit(file='test4.xml').delete()
assert not os.path.exists('test4.xml')
autosar.edit(file='test_conf1.xml').AR_PACKAGES.AR_PACKAGE['MyConf'].ELEMENTS.ECUC_MODULE_CONFIGURATION_VALUES['Com'].DEFINITION_REF.dest=autosar.AUTOSAR.EcucDefs.Com
Com=autosar.edit(file='test_conf1.xml').MyConf.Com.conf().edit(file='test_conf1.xml')
Com.__dir__()
Com.ComConfig.__dir__()
Com.ComConfig.ComIPdu['ipdu']
try:
	Com.ComConfig.ComIPduGroup['ipdu']
	raise AssertionError('Shall not be possible to create another named container with different type but same name')
except:pass
Com.ComConfig.ipdu.ComIPduHandleId.value=2
Com.ComConfig.ipdu.rename('ipdu1')
Com.ComConfig.ipdu1.ComIPduCallout.__dir__()
Com.ComConfig.ComIPdu['ipdu1'].ComIPduCallout.value='asd'
assert Com.ComConfig.ipdu1.ComIPduDirection.values()==['RECEIVE','SEND']
Com.ComConfig.ipdu1.ComIPduDirection.value='RECEIVE'
Com.ComConfig.ipdu1.ComIPduDirection.value='SEND'
assert Com.ComConfig.ipdu1.ComIPduDirection.value=='SEND'
Com.ComConfig.ComIPduGroup['Group1'].ComIPduGroupHandleId.value
Com.ComConfig.ComIPduGroup['Group2']
Com.ComConfig.ComIPduGroup['Group3'].ComIPduGroupHandleId.value=5
Com.ComConfig.ComIPduGroup['Group4'].ComIPduGroupGroupRef[0].dest
Com.config().conf().ComConfig.ComIPduGroup.__repr__()
Com.config().conf().ComConfig.ComIPduGroup['Group1']
Com.ComConfig.ipdu1.ComIPduGroupRef[0].dest=Com.ComConfig.Group2
Com.ComConfig.ipdu1.ComIPduGroupRef[1].dest=Com.ComConfig.Group2
Com.ComConfig.ipdu1.ComIPduGroupRef[0].dest=Com.ComConfig.Group1
Com.ComConfig.ipdu1.ComIPduGroupRef[-1].dest=Com.ComConfig.Group3
#autosar.edit(file='test_conf1.xml').AR_PACKAGES.AR_PACKAGE['Extract'].ELEMENTS.SYSTEM_SIGNAL['MySystemSignal']
autosar.edit(file='test_conf1.xml').AR_PACKAGES.AR_PACKAGE['Extract'].ELEMENTS.I_SIGNAL['MyISignal']
autosar.edit(file='test_conf1.xml').AR_PACKAGES.AR_PACKAGE['Extract'].ELEMENTS.I_SIGNAL_I_PDU['MyIpdu'].I_SIGNAL_TO_PDU_MAPPINGS.I_SIGNAL_TO_I_PDU_MAPPING['MyISignalMapping'].I_SIGNAL_REF.dest=autosar.Extract.MyISignal
Com.ComConfig.ComSignal['sig1'].ComSystemTemplateSystemSignalRef.dest=autosar.Extract.MyIpdu.MyISignalMapping
Com.save()

autosar.MyConf.edit(file='merged.xml').merge().save()
pass

#import readline
#from rlcompleter import Completer
#readline.parse_and_bind("tab: complete")
#readline.set_completer(Completer(locals()).complete)
#import code
#code.InteractiveConsole(locals=locals()).interact('>>>')
