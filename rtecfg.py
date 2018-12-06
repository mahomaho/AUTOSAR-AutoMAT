from AutoMAT import *
import enum

#autosar.COTM_pkg.pyxb().SHORT_NAME._setValue('asd')
try:
	autosar.test.edit().remove()
except:pass
autosar.edit().AR_PACKAGES.AR_PACKAGE.SHORT_NAME.set('test')
autosar.test.edit().ELEMENTS.ECUC_MODULE_CONFIGURATION_VALUES.SHORT_NAME.set('Rte')
autosar.test.Rte.edit().DEFINITION_REF.__dir__()

rte = autosar.BSW_pkg.Rte.conf()

rte.RteSwComponentInstances[0].RteEventToTaskMappings.RteEventRef[0]
rte.__dir__()
rte.RteInitializationBehaviors[0].RteInitializationStrategy.__dir__();

rte.RteSwComponentInstances[0].RteEventToTaskMappings[0].RtePositionInTask.value()

autosar.ACBD_pkg.edit().AR_PACKAGES.AR_PACKAGE.ELEMENTS.APPLICATION_ARRAY_DATA_TYPE.SHORT_NAME.set('apa')
autosar.ACBD_pkg.AR_PACKAGE.apa.__dir__()
autosar.ACBD_pkg.ACBD_dt.Boolean.pyxb().CATEGORY='apa'

autosar.ACBD_pkg.edit().AR_PACKAGES.AR_PACKAGE.AR_PACKAGES.AR_PACKAGE.ELEMENTS.ACL_PERMISSION.factory()
#rte.edit().RteGeneration.RteCalibrationSupport.__dir__()
#rte.RteGeneration.RteCalibrationSupport.__dir__()

class CWriter():
	_indent = None
	def __init__(self, filename):
		self._indent=''
		print 'opened file ' + filename + '.h for write'
	
	def __lshift__(self, val):
		print self._indent + val
		return self
	
	def inc(self):
		self._indent+='    '
	
	def dec(self):
		self.indent=self.indent[:-4]

class EventType(enum.Enum): 
    TIMING_EVENT = 0
    SWC_MODE_SWITCH_EVENT = 1
    OPERATION_INVOKED_EVENT = 2
    
from collections import defaultdict
    
class Event():
	type = None
	
	task = None
	alarm = None
	osevent = None
	
	runnable = None
	concurrent = None
	index = None
	minSepTime = None
	
	servercalls = None
	modeswitches = None
	sendports = None
	receiveports = None
	def sameevent(self,other):
		return (self.type		== other.type and
				self.task		== other.task and
				self.alarm		== other.alarm and
				self.osevent	== other.osevent and
				self.minSepTime	== other.minSepTime)
	def __init__(self):
		self.servercalls = []
		self.modeswitches = []
		self.sendports = []
		self.receiveports = []

class CSV():
	pims = None
	irvs = None
	events = None
	def __init__(self):
		self.pims = []
		self.irvs = []
		self.events = []

csvdict = defaultdict(CSV)

class DataType():
	name = None
	type = None
	


class TimingEvent(Event):
	type = EventType.TIMING_EVENT
	period = None
	activationoffset = None
	
class ModeSwitchEvent(Event):
	type = EventType.SWC_MODE_SWITCH_EVENT
	modeProvidePort = None
	onEntry = False

class OperationInvokedEvent(Event):
	type = EventType.OPERATION_INVOKED_EVENT
	callport = None

class ModeSwitchPoint():
	port = None
	
	
eventlist = []
eventcauselist = []

rootcomposition = rte.RteSwComponentInstances[0].RteSoftwareComponentInstanceRef.dest().parent().parent()

print rte.RteSwComponentInstances.RteSoftwareComponentInstanceRef.dest().TYPE_TREF.dest().SHORT_NAME.value()
#for swc in rte.RteSwComponentTypes.RteImplementationRef.dest().BEHAVIOR_REF.dest().parent().parent()
for swc in rte.RteSwComponentInstances.RteSoftwareComponentInstanceRef.dest().TYPE_TREF.dest():
	print 'SWC: '+ swc.SHORT_NAME.value()
	
for inst in rte.RteSwComponentInstances:
	csv = inst.RteSoftwareComponentInstanceRef.dest().SHORT_NAME.value()
	w = CWriter(csv)
	for mapping in inst.RteEventToTaskMappings:
		event = mapping.RteEventRef.dest()
		evt = None
		if event.pyxb()._ExpandedName.localName() == 'TIMING-EVENT':
			evt = TimingEvent()
			#evt.type = EventType.TIMING_EVENT
			#evt.event = event				evt.period = event.PERIOD.value().default(0)
			evt.activationoffset = mapping.RteActivationOffset.value().default(0)
			w << 'Timing event ' + event.SHORT_NAME.value() + ' executes runnable ' + event.START_ON_EVENT_REF.dest().SHORT_NAME.value()
		elif event.pyxb()._ExpandedName.localName() == 'SWC-MODE-SWITCH-EVENT':
			evt = ModeSwitchEvent()
			#evt.type = EventType.SWC_MODE_SWITCH_EVENT
			#evt.event = event
			w << 'Mode switch event ' + event.SHORT_NAME.value() + ' executes runnable ' + event.START_ON_EVENT_REF.dest().SHORT_NAME.value()
		elif event.pyxb()._ExpandedName.localName() == 'OPERATION-INVOKED-EVENT':
			evt = OperationInvokedEvent()
			#evt.type = EventType.OPERATION_INVOKED_EVENT
			#evt.event = op.OPERATION_IREF.TARGET_REQUIRED_OPERATION_REF.dest
			w << 'OperationInvokedEvent ' + event.SHORT_NAME.value() + ' executes runnable ' + event.START_ON_EVENT_REF.dest().SHORT_NAME.value()
		else:
			continue
		evt.runnable = event.START_ON_EVENT_REF.dest()
		evt.task = mapping.RteMappedToTaskRef.dest().default(None)
		evt.alarm = mapping.RteUsedOsAlarmRef.dest().default(None)
		evt.osevent = mapping.RteUsedOsEventRef.dest().default(None)
		evt.index = mapping.RtePositionInTask.value().default(0)
		evt.minSepTime = event.START_ON_EVENT_REF.dest().MINIMUM_START_INTERVAL.value().default(0)
		csvdict[csv].events.append(evt)
		eventlist.append(evt)
		# list all called events
		#evt.runnable.
		for callpoint in evt.runnable.SERVER_CALL_POINTS.SYNCHRONOUS_SERVER_CALL_POINTs:
			w << 'callpoint: ' + callpoint.OPERATION_IREF.CONTEXT_R_PORT_REF.value()
			w << 'operation: ' + callpoint.OPERATION_IREF.TARGET_REQUIRED_OPERATION_REF.value()
			callpoint.OPERATION_IREF.TARGET_REQUIRED_OPERATION_REF
			refs = callpoint.OPERATION_IREF.CONTEXT_R_PORT_REF.dest().references().parent().select(lambda self:inst.RteSoftwareComponentInstanceRef.dest() == self.CONTEXT_COMPONENT_REF.dest())
			w << str(refs.parent().PROVIDER_IREF.TARGET_P_PORT_REF.dest().SHORT_NAME.value())

		for modeswitchpoint in evt.runnable.MODE_SWITCH_POINTS.MODE_SWITCH_POINTs:
			#w << 'callpoint: ' + modeswitchpoint.OPERATION_IREF.CONTEXT_R_PORT_REF.value()
			#w << 'operation: ' + modeswitchpoint.OPERATION_IREF.TARGET_REQUIRED_OPERATION_REF.value()
			w << 'swc mode switch port name ' + modeswitchpoint.MODE_GROUP_IREF.CONTEXT_P_PORT_REF.dest().SHORT_NAME.value()
			pp=modeswitchpoint.MODE_GROUP_IREF.CONTEXT_P_PORT_REF.dest()
			pp.references()
			refs = modeswitchpoint.MODE_GROUP_IREF.CONTEXT_P_PORT_REF.dest().references().parent().select(lambda self:inst.RteSoftwareComponentInstanceRef.dest() == self.CONTEXT_COMPONENT_REF.dest())
			w << str(refs.parent().REQUESTER_IREF.TARGET_R_PORT_REF.dest().SHORT_NAME.value())
			if len(refs.parent().REQUESTER_IREF.TARGET_R_PORT_REF.dest()) > 0:
				print 'aaaa'

eventtypelist = []
eventlist.sort(key=lambda csv:csv.index)
while len(eventlist) > 0:
	sublist = [x for x in eventlist if eventlist[0].sameevent(x)]
	eventlist = [x for x in eventlist if x not in sublist]
	eventtypelist.append(sublist)

with open('Rte.c','w') as to:
	to.write('/* this is the rte scheduling file */')
	for evtype in eventtypelist:
		if evtype[0].task != None:
			to.write(evtype[0].task.SHORT_NAME.value())
	print 'aa'
#for behavior in rte.RteSwComponentInstances.RteSoftwareComponentInstanceRef.dest().TYPE_TREF.dest().INTERNAL_BEHAVIORS.SWC_INTERNAL_BEHAVIORs:
#	w = CWriter(behavior.parent().parent().SHORT_NAME.value())
#	for event in behavior.EVENTS.TIMING_EVENTs:
#		evt = TimingEvent()
#		#evt.type = EventType.TIMING_EVENT
#		evt.runnable = event.START_ON_EVENT_REF.dest()
#		#evt.event = event
#		evt.period = event.PERIOD.value()
#		eventlist.append(evt)
#
#		w << 'Timing event ' + event.SHORT_NAME.value() + ' executes runnable ' + event.START_ON_EVENT_REF.dest().SHORT_NAME.value()
#	for event in behavior.EVENTS.SWC_MODE_SWITCH_EVENTs:
#		evt = ModeSwitchEvent()
#		#evt.type = EventType.SWC_MODE_SWITCH_EVENT
#		evt.runnable = event.START_ON_EVENT_REF.dest()
#		#evt.event = event
#		eventlist.append(evt)
#		
#		w << 'Mode switch event ' + event.SHORT_NAME.value() + ' executes runnable ' + event.START_ON_EVENT_REF.dest().SHORT_NAME.value()
#		
#	for event in behavior.EVENTS.OPERATION_INVOKED_EVENTs:
#		evt = OperationInvokedEvent()
#		#evt.type = EventType.OPERATION_INVOKED_EVENT
#		#evt.event = op.OPERATION_IREF.TARGET_REQUIRED_OPERATION_REF.dest
#		evt.runnable = event.START_ON_EVENT_REF.dest()
#		eventlist.append(evt)
#		
#		w << 'OperationInvokedEvent ' + event.SHORT_NAME.value() + ' executes runnable ' + event.START_ON_EVENT_REF.dest().SHORT_NAME.value()
	

print 'done'