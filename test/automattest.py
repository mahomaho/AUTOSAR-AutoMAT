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
	autosar.edit().test1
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
datatype.swDataDefProps.invalidValue.select.NumericalValueSpecifications().value=2.7
#datatype.swDataDefProps.invalidValue.value.__dir__()
datatype.swDataDefProps.invalidValue.select.NumericalValueSpecifications().value.__dir__()
assert 2.7==float(datatype.swDataDefProps.invalidValue.value)
datatype.swDataDefProps.stepSize=1.1
datatype.swDataDefProps.stepSize=datatype.swDataDefProps.stepSize.__float__()+2.6
#datatype.swDataDefProps.IMPLEMENTATION_DATA_TYPE_REF.type()
datatype.swDataDefProps.implementationDataType=datatype
assert datatype.swDataDefProps.implementationDataType.ref().category.val()=='BOOLEAN'
datatype.swDataDefProps.compuMethod='/ghgf/ghfhgf/hgfhgf'
datatype.swDataDefProps.compuMethod.DEST='COMPU-METHOD'
datatype.swDataDefProps.compuMethod='/ghgf/ghfhgf/hgfhgf/hgfhgf'
datatype.annotation[0]
datatype.annotation[1]
datatype.annotation[2]
datatype.annotation[0]
# mixed string array
datatype.annotation[1].annotationText
datatype.annotation[1].annotationText.p[0].l1[0]='ggg'
datatype.annotation[1].annotationText.p[0].l1[0].l='EN'
datatype.annotation[1].annotationText.p[0].l1[1]='rrr'
datatype.annotation[1].annotationText.p[0].l1[1].l='EN'
datatype.annotation[1].annotationText.p[0].l1[2]='qqq'
datatype.annotation[1].annotationText.p[0].l1[2].l='EN'
datatype.annotation[1].annotationText.p[0].l1[1]='qwe'
datatype.annotation[1].annotationText.p[0].l1[-1]='third'
datatype.annotation[1].annotationText.p[0].l1[3].l='EN'

datatype.annotation[1].annotationText.p[0].l1[2].ie=3
datatype.annotation[1].annotationText.p[0].l1[2].ie.sub='aassdd'
datatype.save()
assert len(datatype.model().annotation)==3

assert datatype.annotation[1].annotationText.p[0].l1.__str__() == "['ggg', 'qwe', 'qqq', 'third']"
assert [e.__repr__() for e in datatype.annotation[1].annotationText.p[0].l1.model()] == ['autosar.test1.mytype.annotation[1].annotationText.p[0].l1[0]', 'autosar.test1.mytype.annotation[1].annotationText.p[0].l1[1]', 'autosar.test1.mytype.annotation[1].annotationText.p[0].l1[2]', 'autosar.test1.mytype.annotation[1].annotationText.p[0].l1[3]']

autosar.edit().test1.element.select.ApplicationSwComponentTypes()['app_comp'].internalBehavior['mybeh'].runnable['Runnable'].canEnterExclusiveArea[0]='/can/enter'
autosar.edit().test1.app_comp.mybeh.Runnable.canEnterExclusiveArea[0].DEST='EXCLUSIVE-AREA'
autosar.edit().test1.app_comp.mybeh.Runnable.runsInsideExclusiveArea[0]='/runs/inside'
autosar.edit().test1.app_comp.mybeh.Runnable.runsInsideExclusiveArea[0].DEST='EXCLUSIVE-AREA'
autosar.edit().test1.app_comp.mybeh.Runnable.runsInsideExclusiveArea[1]='/runs/inside2'
autosar.edit().test1.app_comp.mybeh.Runnable.runsInsideExclusiveArea[1].DEST='EXCLUSIVE-AREA'
autosar.edit().test1.app_comp.mybeh.exclusiveArea['exclarea']
autosar.edit().test1.app_comp.mybeh.Runnable.runsInsideExclusiveArea[2]=autosar.edit().test1.app_comp.mybeh.exclarea
autosar.edit().test1.app_comp.mybeh.Runnable.runsInsideExclusiveArea[1]=autosar.edit().test1.app_comp.mybeh.exclarea
assert not autosar.edit().test1.app_comp.mybeh.Runnable.runsInsideExclusiveArea[1].ref()==None
assert not autosar.edit().test1.app_comp.mybeh.Runnable.runsInsideExclusiveArea[2].ref()==None
autosar.edit().test1.shortName='anothername'
assert default(None).autosar.edit().anothername.app_comp.mybeh.Runnable.runsInsideExclusiveArea[1].ref()==None
assert default(None).autosar.edit().anothername.app_comp.mybeh.Runnable.runsInsideExclusiveArea[2].ref()==None
autosar.edit().anothername.app_comp.mybeh.runnable.runsInsideExclusiveArea[1]=autosar.edit().anothername.app_comp.mybeh.exclarea
assert not autosar.edit().anothername.app_comp.mybeh.runnable.runsInsideExclusiveArea[1].ref()==None
autosar.edit().anothername.shortName='test1'
assert default(None).autosar.edit().test1.app_comp.mybeh.runnable.runsInsideExclusiveArea[1].ref()==None
assert not autosar.edit().test1.app_comp.mybeh.runnable.runsInsideExclusiveArea[2].ref()==None
autosar.edit(file='test1.xml').save()
autosar.edit().test1.shortName='test2'
autosar.edit().test2.element.select.ApplicationSwComponentTypes()['app_comp'].internalBehavior['mybeh'].runnable['Runnable'].edit(file='test2.xml').category='BOOLEAN'
autosar.edit(file='test2.xml').save()
autosar.edit(file='test2.xml').test2.app_comp.mybeh.shortName
del autosar.edit(file='test2.xml').test2.app_comp.mybeh

sr=autosar.edit(file='test2.xml').arPackage['SimpleArrayTest'].element.select.ApplicationPrimitiveDataTypes()['ApplPrimType']
sr.shortNameFragment[0].fragment='asd'
sr.shortNameFragment[0].fragment='fsd'
sr.shortNameFragment[1].fragment='eff'
sr.shortNameFragment[3].fragment='ljhj'
sr2=autosar.edit(file='test2.xml').arPackage['SimpleArrayTest'].element.select.EcucModuleDefs()['kjkh']

sr2.supportedConfigVariant[0]=autosar_r4p0.SimpleTypes.ECUC_CONFIGURATION_VARIANT_ENUM__SIMPLE.VariantPostBuild
sr2.supportedConfigVariant[0]=autosar_r4p0.SimpleTypes.ECUC_CONFIGURATION_VARIANT_ENUM__SIMPLE.PreconfiguredConfiguration
sr2.supportedConfigVariant[1]=autosar_r4p0.SimpleTypes.ECUC_CONFIGURATION_VARIANT_ENUM__SIMPLE.RecommendedConfiguration
try:
	sr2.supportedConfigVariant[3]=autosar_r4p0.SimpleTypes.ECUC_CONFIGURATION_VARIANT_ENUM__SIMPLE.PreconfiguredConfiguration
	raise AssertionError('Should not be possible to create empty array properties')
except:pass
#datatype.annotation[1].annotationText.p[0].l1[2].edit(file='test2.xml')
#datatype.edit(file='test2.xml').annotation[1].annotationText.p[0].l1[2].IE[0].SUB[1].value='ppprrrr'
autosar.edit(file='test2.xml').save()
autosar.edit().save()
autosar.edit().test2.shortName='test3'
autosar.edit().save()
autosar.edit(file='test3.xml').test3.app_comp.mybeh.Runnable.save()#.runsInsideExclusiveArea[1].edit(file='test3.xml').save()
autosar.edit().save()
#autosar.test3.edit(file='merged.xml').merge()
autosar.edit(file='test4.xml').arPackage['somethingnew']
#assert not os.path.exists('test4.xml')
autosar.edit(file='test4.xml').delete()
assert not os.path.exists('test4.xml')
autosar.edit(file='test4.xml').arPackage['somethingnew'].save()
assert os.path.exists('test4.xml')
autosar.edit(file='test4.xml').somethingnew.delete()
assert os.path.exists('test4.xml')
autosar.edit(file='test4.xml').delete()
assert not os.path.exists('test4.xml')
autosar.edit(file='test_conf1.xml').arPackage['MyConf'].element.select.EcucModuleConfigurationValuess()['Com'].definition=autosar.AUTOSAR.EcucDefs.Com
Com=autosar.edit(file='test_conf1.xml').MyConf.Com
Com.__dir__()
Com.ComConfig.__dir__()
Com.ComConfig.ComIPdu['ipdu']
try:
	Com.ComConfig.ComIPduGroup['ipdu']
	raise AssertionError('Shall not be possible to create another named container with different type but same name')
except:pass
Com.ComConfig.ipdu.ComIPduHandleId=2
assert Com.ComConfig.ipdu.ComIPduHandleId.val()==2
Com.ComConfig.ipdu.shortName='ipdu1'
try:
	Com.ComConfig.ipdu1.ComIPduCallout.__dir__()
	raise AssertionError('cannot create property without value')
except:pass
Com.ComConfig.ipdu1.ComIPduCallout='xcv'
assert Com.ComConfig.ComIPdu['ipdu1'].ComIPduCallout.val()=='xcv'
Com.ComConfig.ComIPdu['ipdu1'].ComIPduCallout='asd'
Com.ComConfig.ipdu1.model().ecucAggregations().select.findfirst(lambda e:e.name()=='ComIPduDirection').values()==['RECEIVE','SEND']
Com.ComConfig.ipdu1.ComIPduDirection='RECEIVE'
Com.ComConfig.ipdu1.ComIPduDirection='SEND'
assert Com.ComConfig.ipdu1.ComIPduDirection.val()=='SEND'
Com.ComConfig.ComIPduGroup['Group1']
Com.ComConfig.ComIPduGroup['Group2']
Com.ComConfig.ComIPduGroup['Group3'].ComIPduGroupHandleId=5
Com.ComConfig.ComIPduGroup['Group4'].ComIPduGroupGroupRef
Com.ComConfig.ComIPduGroup.__repr__()
Com.ComConfig.ComIPduGroup['Group1']
Com.ComConfig.ipdu1.ComIPduGroupRef[0]=Com.ComConfig.Group2
Com.ComConfig.ipdu1.ComIPduGroupRef[1]=Com.ComConfig.Group2
Com.ComConfig.ipdu1.ComIPduGroupRef[0]=Com.ComConfig.Group1
Com.ComConfig.ipdu1.ComIPduGroupRef[-1]=Com.ComConfig.Group3
#autosar.edit(file='test_conf1.xml').arPackage['Extract'].ELEMENTS.SYSTEM_SIGNAL['MySystemSignal']
autosar.edit(file='test_conf1.xml').arPackage['Extract'].element.select.ISignals()['MyISignal']
autosar.edit(file='test_conf1.xml').arPackage['Extract'].element.select.ISignalIPdus()['MyIpdu'].iSignalToPduMapping['MyISignalMapping'].iSignal=autosar.Extract.MyISignal
Com.ComConfig.ComSignal['sig1'].ComSystemTemplateSystemSignalRef=autosar.Extract.MyIpdu.MyISignalMapping
Com.save()

autosar.MyConf.edit(file='merged.xml').save()
pass

#import readline
#from rlcompleter import Completer
#readline.parse_and_bind("tab: complete")
#readline.set_completer(Completer(locals()).complete)
#import code
#code.InteractiveConsole(locals=locals()).interact('>>>')
