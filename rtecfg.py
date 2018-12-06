from AutoMAT import *
import enum
autosar.AR_PACKAGEs.__dir__()
#autosar.COTM_pkg.pyxb().SHORT_NAME._setValue('asd')
try:
	# remove content from previous run
	autosar.test.edit().remove()
except:pass
# create the root element of the config
autosar.edit().AR_PACKAGES.AR_PACKAGE.SHORT_NAME.set('test')
autosar.test.edit().ELEMENTS.ECUC_MODULE_CONFIGURATION_VALUES.SHORT_NAME.set('Rte')
autosar.test.Rte.edit().DEFINITION_REF.set(autosar.ArcCore.EcucDefs.Generic.Rte)
rte = autosar.test.Rte.conf()

# set arccore admin data
autosar.test.Rte.edit().ADMIN_DATA.SDGS.SDG.SD.set('GENERATE_A2L').set_attribute('GID','_ExtensionKey')
autosar.test.Rte.ADMIN_DATA.SDGs[0].edit().SD.set('java.lang.String').set_attribute('GID','_Type')
autosar.test.Rte.ADMIN_DATA.SDGs[0].edit().SD.set('0').set_attribute('GID','_Value')
autosar.test.Rte.ADMIN_DATA.edit().SDGS.SDG.SD.set('OPTIMIZE_CALL_CLEAR_EVENT').set_attribute('GID','_ExtensionKey')
autosar.test.Rte.ADMIN_DATA.SDGs[1].edit().SD.set('java.lang.String').set_attribute('GID','_Type')
autosar.test.Rte.ADMIN_DATA.SDGs[1].edit().SD.set('1').set_attribute('GID','_Value')
autosar.test.Rte.ADMIN_DATA.edit().SDGS.SDG.SD.set('OPTIMIZE_EXCLUSIVE_AREAS').set_attribute('GID','_ExtensionKey')
autosar.test.Rte.ADMIN_DATA.SDGs[2].edit().SD.set('java.lang.String').set_attribute('GID','_Type')
autosar.test.Rte.ADMIN_DATA.SDGs[2].edit().SD.set('1').set_attribute('GID','_Value')
autosar.test.Rte.ADMIN_DATA.edit().SDGS.SDG.SD.set('OPTIMIZE_CALPRMS').set_attribute('GID','_ExtensionKey')
autosar.test.Rte.ADMIN_DATA.SDGs[3].edit().SD.set('java.lang.String').set_attribute('GID','_Type')
autosar.test.Rte.ADMIN_DATA.SDGs[3].edit().SD.set('1').set_attribute('GID','_Value')
autosar.test.Rte.ADMIN_DATA.edit().SDGS.SDG.SD.set('AVOID_EXCLUSIVE_AREAS').set_attribute('GID','_ExtensionKey')
autosar.test.Rte.ADMIN_DATA.SDGs[4].edit().SD.set('java.lang.String').set_attribute('GID','_Type')
autosar.test.Rte.ADMIN_DATA.SDGs[4].edit().SD.set('1').set_attribute('GID','_Value')
autosar.test.Rte.ADMIN_DATA.edit().SDGS.SDG.SD.set('OPTIMIZE_SENDER_RECEIVER').set_attribute('GID','_ExtensionKey')
autosar.test.Rte.ADMIN_DATA.SDGs[5].edit().SD.set('java.lang.String').set_attribute('GID','_Type')
autosar.test.Rte.ADMIN_DATA.SDGs[5].edit().SD.set('1').set_attribute('GID','_Value')
autosar.test.Rte.ADMIN_DATA.edit().SDGS.SDG.SD.set('GENERATE_AND_VALIDATE').set_attribute('GID','_ExtensionKey')
autosar.test.Rte.ADMIN_DATA.SDGs[6].edit().SD.set('java.lang.String').set_attribute('GID','_Type')
autosar.test.Rte.ADMIN_DATA.SDGs[6].edit().SD.set('TRUE').set_attribute('GID','_Value')

# some more module parameters
autosar.test.Rte.edit().IMPLEMENTATION_CONFIG_VARIANT.set('VARIANT-PRE-COMPILE')
rte.config().edit().MODULE_DESCRIPTION_REF.set('/ArcCore/EcucDefs/Generic/Implementations/Rte')

rte.edit().RteBswGeneral.set().RteSchMVersionInfoApi.set(0)
rte.edit().RteBswGeneral.RteUseComShadowSignalApi.set(False)

rte.edit().RteGeneration.set().RteCalibrationSupport.set('NONE')
rte.RteGeneration.edit().RteCodeVendorId.set(0)
rte.RteGeneration.edit().RteDevErrorDetect.set(False)
rte.RteGeneration.edit().RteDevErrorDetectUninit.set(False)
rte.RteGeneration.edit().RteGenerationMode.set('VENDOR_MODE')
rte.RteGeneration.edit().RteIocInteractionReturnValue.set('RTE_IOC')
rte.RteGeneration.edit().RteMeasurementSupport.set(False)
rte.RteGeneration.edit().RteOptimizationMode.set('RUNTIME')
rte.RteGeneration.edit().RteValueRangeCheckEnabled.set(False)
rte.RteGeneration.edit().RteVfbTraceEnabled.set(False)

rte.edit().RteInitializationBehaviors.set().RteInitializationStrategy.set('RTE_INITIALIZATION_STRATEGY_NONE')
rte.RteInitializationBehaviors[0].edit().RteSectionInitializationPolicys.set('')

rte.edit().RteOsInteractions.set()

#rte.edit().RtePostBuildVariantConfiguration.set().RtePostBuildUsedPredefinedVariants.set('/a')

import csv
scheduling={}
with open('../../Specifications/Scheduling.csv') as SchedulingFile:
	Scheduling = csv.reader(SchedulingFile, delimiter=';')
	for i,s in enumerate(Scheduling, start=1):
		#runnalbe as key, task and event as array values
		scheduling[s[0]] = [s[1],s[2],i]

with open('../../Specifications/CodedItems_List.csv') as codedItemsFile:
	codedItems = csv.reader(codedItemsFile, delimiter=';')
	for swc in codedItems:
		instance = swc[0].lower()
		rteSwComInstance = rte.edit().RteSwComponentInstances.set(shortName=swc[0].lower())
		rteSwComInstance.RteSoftwareComponentInstanceRef.set('/BSW_pkg/RootComposition/'+instance)
		inst=autosar.getRef('/BSW_pkg/RootComposition/'+instance)
		intbehavior = inst.TYPE_TREF.dest().SWC_INTERNAL_BEHAVIORs[0]
		if not hasattr(intbehavior, 'TIMING_EVENTs'):
			print 'info: SWC '+swc[0] + ' has no timing events'
		for event in intbehavior.TIMING_EVENTs + intbehavior.SWC_MODE_SWITCH_EVENTs:
			runnable = event.START_ON_EVENT_REF.dest()
			if runnable.name() not in scheduling:
				print 'error: missing scheduling info for ' + runnable.name() + ' in ' +  swc[0]
				err = True
				continue
			mapping=rteSwComInstance.RteEventToTaskMappings.set(shortName='Event_' + runnable.name().replace('Runnable_', '', 1))
			mapping.RteImmediateRestart.set(False)
			mapping.RtePositionInTask.set(scheduling[runnable.name()][2])
			mapping.RteEventRef.set(event)
			mapping.RteMappedToTaskRef.set('/BSW_pkg/Os/' + scheduling[runnable.name()][0],DEST="ECUC-CONTAINER-VALUE")
			mapping.RteUsedOsEventRef.set('/BSW_pkg/Os/' + scheduling[runnable.name()][1],DEST="ECUC-CONTAINER-VALUE")
		for exclusiveArea in intbehavior.EXCLUSIVE_AREAs:
			exclImpl=rteSwComInstance.RteExclusiveAreaImplementations.set(shortName=exclusiveArea.name())
			exclImpl.RteExclusiveAreaImplMechanism.set('ALL_INTERRUPT_BLOCKING')
			exclImpl.RteExclusiveAreaRef.set(exclusiveArea)
			
print 'save to file'

autosar.test.edit().save('test.xml')

print 'done'