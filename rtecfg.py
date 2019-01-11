from AutoMAT import *
import enum

try:
	# delete content from previous run
	autosar.test.delete()
except:pass
# create the root element of the config
autosar.AR_PACKAGES.create_AR_PACKAGE(SHORT_NAME='test')
autosar.test.create_ELEMENTS().create_ECUC_MODULE_CONFIGURATION_VALUES(SHORT_NAME='Rte',DEFINITION_REF=autosar.ArcCore.EcucDefs.Generic.Rte)
rte = autosar.test.Rte.conf()
rte.__dir__()

# set arccore admin data
autosar.test.Rte.create_ADMIN_DATA().create_SDGS().create_SDG().create_SD('GENERATE_A2L',GID='_ExtensionKey')
autosar.test.Rte.ADMIN_DATA.SDGS.SDG[0].create_SD('java.lang.String', GID='_Type')
autosar.test.Rte.ADMIN_DATA.SDGS.SDG[0].create_SD('0', GID='_Value')
autosar.test.Rte.ADMIN_DATA.SDGS.create_SDG().create_SD('OPTIMIZE_CALL_CLEAR_EVENT',GID='_ExtensionKey')
autosar.test.Rte.ADMIN_DATA.SDGS.SDG[1].create_SD('java.lang.String',GID='_Type')
autosar.test.Rte.ADMIN_DATA.SDGS.SDG[1].create_SD('1',GID='_Value')
autosar.test.Rte.ADMIN_DATA.SDGS.create_SDG().create_SD('OPTIMIZE_EXCLUSIVE_AREAS',GID='_ExtensionKey')
autosar.test.Rte.ADMIN_DATA.SDGS.SDG[2].create_SD('java.lang.String',GID='_Type')
autosar.test.Rte.ADMIN_DATA.SDGS.SDG[2].create_SD('1',GID='_Value')
autosar.test.Rte.ADMIN_DATA.SDGS.create_SDG().create_SD('OPTIMIZE_CALPRMS',GID='_ExtensionKey')
autosar.test.Rte.ADMIN_DATA.SDGS.SDG[3].create_SD('java.lang.String',GID='_Type')
autosar.test.Rte.ADMIN_DATA.SDGS.SDG[3].create_SD('1',GID='_Value')
autosar.test.Rte.ADMIN_DATA.SDGS.create_SDG().create_SD('AVOID_EXCLUSIVE_AREAS',GID='_ExtensionKey')
autosar.test.Rte.ADMIN_DATA.SDGS.SDG[4].create_SD('java.lang.String',GID='_Type')
autosar.test.Rte.ADMIN_DATA.SDGS.SDG[4].create_SD('1',GID='_Value')
autosar.test.Rte.ADMIN_DATA.SDGS.create_SDG().create_SD('OPTIMIZE_SENDER_RECEIVER',GID='_ExtensionKey')
autosar.test.Rte.ADMIN_DATA.SDGS.SDG[5].create_SD('java.lang.String',GID='_Type')
autosar.test.Rte.ADMIN_DATA.SDGS.SDG[5].create_SD('1',GID='_Value')
autosar.test.Rte.ADMIN_DATA.SDGS.create_SDG().create_SD('GENERATE_AND_VALIDATE',GID='_ExtensionKey')
autosar.test.Rte.ADMIN_DATA.SDGS.SDG[6].create_SD('java.lang.String',GID='_Type')
autosar.test.Rte.ADMIN_DATA.SDGS.SDG[6].create_SD('TRUE',GID='_Value')

# some more module parameters
autosar.test.Rte.create_IMPLEMENTATION_CONFIG_VARIANT('VARIANT-PRE-COMPILE')
autosar.test.Rte.create_MODULE_DESCRIPTION_REF('/ArcCore/EcucDefs/Generic/Implementations/Rte')

rte.create_RteBswGeneral().create_RteSchMVersionInfoApi(0)
rte.RteBswGeneral.create_RteUseComShadowSignalApi(False)

rte.create_RteGeneration().create_RteCalibrationSupport('NONE')
rte.RteGeneration.create_RteCodeVendorId(0)
rte.RteGeneration.create_RteDevErrorDetect(False)
rte.RteGeneration.create_RteDevErrorDetectUninit(False)
rte.RteGeneration.create_RteGenerationMode('VENDOR_MODE')
rte.RteGeneration.create_RteIocInteractionReturnValue('RTE_IOC')
rte.RteGeneration.create_RteMeasurementSupport(False)
rte.RteGeneration.create_RteOptimizationMode('RUNTIME')
rte.RteGeneration.create_RteValueRangeCheckEnabled(False)
rte.RteGeneration.create_RteVfbTraceEnabled(False)

rte.create_RteInitializationBehavior().create_RteInitializationStrategy('RTE_INITIALIZATION_STRATEGY_NONE')
rte.RteInitializationBehaviors[0].create_RteSectionInitializationPolicy('')

rte.create_RteOsInteraction()

#rte.create_RtePostBuildVariantConfiguration().create_RtePostBuildUsedPredefinedVariant('/a')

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
		rteSwComInstance = rte.create_RteSwComponentInstance(SHORT_NAME=swc[0].lower())
		rteSwComInstance.create_RteSoftwareComponentInstanceRef('/BSW_pkg/RootComposition/'+instance)
		inst=autosar.getRef('/BSW_pkg/RootComposition/'+instance)
		intbehavior = inst.TYPE_TREF.dest().INTERNAL_BEHAVIORS.SWC_INTERNAL_BEHAVIOR[0]
		if len(intbehavior.EVENTS.TIMING_EVENT) == 0:
			print('info: SWC '+swc[0] + ' has no timing events')
		for event in intbehavior.EVENTS.TIMING_EVENT + intbehavior.EVENTS.SWC_MODE_SWITCH_EVENT:
			runnable = event.START_ON_EVENT_REF.dest()
			if runnable.name() not in scheduling:
				print('error: missing scheduling info for ' + runnable.name() + ' in ' +  swc[0])
				err = True
				continue
			mapping=rteSwComInstance.create_RteEventToTaskMapping(SHORT_NAME='Event_' + runnable.name().replace('Runnable_', '', 1))
			mapping.create_RteImmediateRestart(False)
			mapping.create_RtePositionInTask(scheduling[runnable.name()][2])
			mapping.create_RteEventRef(event)
			mapping.create_RteMappedToTaskRef('/BSW_pkg/Os/' + scheduling[runnable.name()][0],DEST="ECUC-CONTAINER-VALUE")
			mapping.create_RteUsedOsEventRef('/BSW_pkg/Os/' + scheduling[runnable.name()][1],DEST="ECUC-CONTAINER-VALUE")
		for exclusiveArea in intbehavior.EXCLUSIVE_AREAS.EXCLUSIVE_AREA:
			exclImpl=rteSwComInstance.create_RteExclusiveAreaImplementation(SHORT_NAME=exclusiveArea.name())
			exclImpl.create_RteExclusiveAreaImplMechanism('ALL_INTERRUPT_BLOCKING')
			exclImpl.create_RteExclusiveAreaRef(exclusiveArea)
print('save to file')

autosar.test.save('test.xml')

print('done')