# This file is part of the AutoMAT distribution (https://bitbucket.com/mahomaho/AutoMAT).
# Copyright (c) 2019 Mattias Holmqvist.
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


class WordIterator():
	_buf=None
	_lineiter=None
	_lineidx=1
	_curpos=0
	_idx=0
	_wordsearch=re.compile('(\s*)(\^?[a-zA-Z_]\w*(\.\^?[a-zA-Z_]\w*)*(\.\*)?|[+-]?[0-9]+(\.[0-9]+)?|\:\w+|\"\w+\"|//|/\*|[,\[\]\{\}])')
	def __iter__(self):
		return self
	def __init__(self, obj):
		if isinstance(obj,str):
			self._lineiter=iter(obj.splitlines())
		else:
			self._lineiter=iter(obj)
		self._buf=next(self._lineiter)
	def __next__(self):
		while(True):
			m=self._wordsearch.match(self._buf, self._idx)
			if m is None:
				if not self._buf[self._idx:].isspace():
					raise AssertionError('Invalid artext format')
				self._buf=next(self._lineiter)
				self._idx=0
				self._lineidx+=1
				continue
			nextword=m.group(2)
			self._curpos=self._idx+m.group(1).__len__()
			self._idx=self._curpos+nextword.__len__()
			if nextword=='//':
				self._buf=next(self._lineiter)
				self._idx=0
				self._lineidx+=1
				continue
			elif nextword=='/*':
				while(True):
					idx=self._buf.find('*/', self._idx)
					if idx >=0:
						self._idx=idx+2
						break
					self._buf=next(self._lineiter)
					self._idx=0
					self._lineidx+=1
				continue
			return nextword
					
				
_shortName=re.compile('\^?([a-zA-Z]\w*)')
def shortName(key):
	m=_shortName.match(key)
	if not m or m.end() != len(key):
		raise AssertionError(f'Invalid shortName {key}')
	return m.group(1)

_ref=re.compile('\^?[a-zA-Z]\w*(\.\^?[a-zA-Z]\w*)*(\.\*)?')
def ref(key,depth=None):
	if depth is None:
		m=_ref.match(key)
		if not m or m.end() != len(key):
			raise AssertionError(f'Invalid reference format {key}')
		return key
	else:
		m=re.match(f'\^?[a-zA-Z]\w*(\.\^?[a-zA-Z]\w*){depth}')
		if not m or m.end() != len(key):
			raise AssertionError(f'Invalid reference format {key}')
		return key

def floatval(key):
	try:
		return float(key)
	except ValueError as e:
		raise AssertionError(f'Invalid float value {key}')
	
def LoadArtext(filename):
	outfilename=filename[:-4]+'arxml'
	editor=autosar.edit(file=outfilename)
	with open(filename) as file:
		keyiter=WordIterator(file)
		packagelist=[]
		nextkey=next(keyiter,None)
		try:
			while nextkey is not None:
				if nextkey == 'package':
					class ArPackage():
						path=None
						referencebases=[]
						components=[]
						impltypes=[]
						appltypes=[]
						intbehaviors=[]
						dataTypeMappingSets=[]
						implementations=[]
						interfaces=[]
						modeGroup=[]
					arpackage=ArPackage()
					packagelist.append(arpackage)
					nextkey=next(keyiter)
					package=editor
					for name in nextkey.split('.'):
						package=package.AR_PACKAGES().AR_PACKAGE(name)
					arpackage.path=package
					nextkey=next(keyiter,None)
				elif nextkey == 'import':
					arpackage.referencebases.append(next(keyiter))
					nextkey=next(keyiter,None)
				elif nextkey == 'component':
					class Component():
						path=None
						ports=[]
					component=Component()
					arpackage.components.append(component)
					nextkey=next(keyiter)
					if nextkey=='service':
						component.path=arpackage.path.ELEMENTS().SERVICE_SW_COMPONENT_TYPE(next(keyiter))
					elif nextkey=='sensorActuator':
						component.path=arpackage.path.ELEMENTS().SENSOR_ACTUATOR_SW_COMPONENT_TYPE(next(keyiter))
					elif nextkey=='param':
						component.path=arpackage.path.ELEMENTS().PARAMETER_SW_COMPONENT_TYPE(next(keyiter))
					elif nextkey=='ecuAbstraction':
						component.path=arpackage.path.ELEMENTS().ECU_ABSTRACTION_SW_COMPONENT_TYPE(next(keyiter))
					elif nextkey=='application':
						component.path=arpackage.path.ELEMENTS().APPLICATION_SW_COMPONENT_TYPE(next(keyiter))
					elif nextkey=='complexDeviceDriver':
						component.path=arpackage.path.ELEMENTS().COMPLEX_DEVICE_DRIVER_SW_COMPONENT_TYPE(next(keyiter))
					else:
						raise AssertionError('Invalid component specification')
					nextkey=next(keyiter,None)
					if nextkey is None or nextkey != '{':
						continue
					nextkey=next(keyiter)
					if nextkey == 'ports':
						nextkey=next(keyiter)
						if nextkey != '{':
							raise AssertionError('A ports list must be followed by a group ({})')
						nextkey=next(keyiter)
						while nextkey != '}':
							class Port():
								path=None
								ifref=None
								comspecs=[]
							port=Port()
							component.ports.append(port)
							if nextkey == 'server':
								port.path=component.path.PORTS().P_PORT_PROTOTYPE(next(keyiter))
								if next(keyiter) != 'provides':
									raise AssertionError(f'Server must provide an interface, not {nextkey}')
								port.ifref=next(keyiter)
								nextkey=next(keyiter)
								if nextkey == '{':
									nextkey=next(keyiter)
									while nextkey != '}':
										if next(keyiter)!='comSpec':
											raise AssertionError(f'Expected comSpec, not {nextkey}')
										operation=shortName(next(keyiter))
										if next(keyiter)!='queueLength':
											raise AssertionError(f'Expected queueLength, not {nextkey}')
										length=int(next(keyiter))
										port.comspecs.append((operation,length))
										nextkey=next(keyiter)
									nextkey=next(keyiter)
							elif nextkey == 'sender':
								port.path=component.path.PORTS().P_PORT_PROTOTYPE(next(keyiter))
								if next(keyiter) != 'provides':
									raise AssertionError(f'Sender must provide an interface, not {nextkey}')
								port.ifref=next(keyiter)
								nextkey=next(keyiter)
								if nextkey == '{':
									nextkey=next(keyiter)
									while nextkey != '}':
										nextkey=next(keyiter)
										if nextkey=='unqueuedComSpec':
											operation=shortName(next(keyiter))
											#if next(keyiter)!='queueLength':
											#	raise AssertionError(f'Expected queueLength, not {nextkey}')
											#length=int(next(keyiter))
											#port.comspecs.append((operation,length))
											#nextkey=next(keyiter)
										elif nextkey=='queuedComSpec':
											#todo
											pass
										else:
											raise AssertionError(f'Expected queuedComSpec or unqueuedComSpec, not {nextkey}')
									nextkey=next(keyiter)
							elif nextkey == 'receiver':
								port.path=component.path.PORTS().R_PORT_PROTOTYPE(next(keyiter))
								if next(keyiter) != 'requires':
									raise AssertionError(f'Receiver requires an interface, not {nextkey}')
								port.ifref=next(keyiter)
								nextkey=next(keyiter)
							elif nextkey == 'param':
								name=next(keyiter)
								nextkey=next(keyiter)
								if nextkey=='provides':
									port.path=component.path.PORTS().R_PORT_PROTOTYPE(name)
								elif nextkey=='requires':
									port.path=component.path.PORTS().R_PORT_PROTOTYPE(name)
								elif nextkey=='requiresAndProvides':
									port.path=component.path.PORTS().PR_PORT_PROTOTYPE(name)
								else:
									raise AssertionError(f'Parameter port requires,provides or both, an interface, not {nextkey}')
								port.ifref=next(keyiter)
								nextkey=next(keyiter)
							else:
								raise AssertionError(f'Invalid port specification {nextkey}')
						nextkey=next(keyiter)
					if nextkey != '}':
						raise AssertionError('missing end for component group')
					nextkey=next(keyiter,None)
					continue
				elif nextkey == 'internalBehavior':
					class InternalBehavior():
						path=None
						name=None
						runnables=[]
					intbeh=InternalBehavior()
					arpackage.intbehaviors.append(intbeh)
					intbeh.name=shortName(next(keyiter))
					if next(keyiter) != 'for':
						raise AssertionError(f'Invalid behavior structure, expected for not {nextkey}')
					intbeh.path=ref(next(keyiter))
					nextkey=next(keyiter,None)
					if nextkey is None or nextkey != '{':
						continue
					nextkey=next(keyiter)
					while nextkey != '}':
						if nextkey == 'runnable':
							class Runnable():
								name=None
								symbolname=None
								concurrent=False
								minseparation=None
								withinExclareas=[]
								usedExclareas=[]
								waitpoints=[]
								paramaccess=[]
								dataSendPoint=[]
								dataWriteAccess=[]
								dataReceivePoint=[]
								dataReadAccess=[]
								modeAccessPoint=[]
								modeSwitchPoint=[]
								serverCallPoint=[]
							runnable=Runnable()
							intbeh.runnables.append(runnable)
							nextkey=next(keyiter)
							if nextkey == 'concurrent':
								intbeh.concurrent=True
								nextkey=next(keyiter)
							intbeh.name=shortName(nextkey)
							intbeh.symbolname=intbeh.name
							if next(keyiter) != '[':
								raise AssertionError(f'Invalid runnable, unexpected {nextkey}')
							runnable.minseparation=float(next(keyiter))
							if next(keyiter) != ']':
								raise AssertionError(f'Invalid runnable, unexpected {nextkey}')
							nextkey=next(keyiter)
							while nextkey != '{':
								if nextkey == 'in':
									while True:
										runnable.withinExclareas.append(shortName(next(keyiter)))
										nextkey=next(keyiter)
										if nextkey!=',':
											break
								elif nextkey == 'uses':
									while True:
										runnable.usedExclareas.append(shortName(next(keyiter)))
										nextkey=next(keyiter)
										if nextkey!=',':
											break
								else:
									raise AssertionError(f'Unexpected {nextkey}')
								nextkey=next(keyiter)
							nextkey=next(keyiter)
							while nextkey != '}':
								class NamedAccess():
									name=None
									shortName=None
								if nextkey=='symbol':
									nextkey=next(keyiter)
									if nextkey[0]!='"' or nextkey[-1]!='"':
										raise AssertionError(f'expecting "[symbolname]", not {nextkey}')
									intbeh.symbolname=shortName(nextkey[1:-1])
									nextkey=next(keyiter)
								elif nextkey=='waitPoint':
									class Waitpoint():
										name=None
										timeout=None
										events=[]
									waitpoint=Waitpoint()
									runnable.waitpoints.append(waitpoint)
									waitpoint.name=shortName(next(keyiter))
									if next(keyiter) != 'timeOut':
										raise AssertionError(f'waitPoint not correct, expected timeOut, not {nextkey}')
									waitpoint.timeout=float(next(keyiter))
									if next(keyiter) != 'for':
										raise AssertionError(f'waitPoint not correct, expected for, not {nextkey}')
									while True:
										waitpoint.events.append(shortName(next(keyiter)))
										nextkey=next(keyiter)
										if nextkey!=',':
											break
								elif nextkey=='paramAccess':
									paramaccess=NamedAccess()
									runnable.paramaccess.append(paramaccess)
									paramaccess.name=next(keyiter)
									nextkey=next(keyiter)
									if nextkey == 'as':
										paramaccess.shortName=shortName(next(keyiter))
										nextkey=next(keyiter)
								elif nextkey=='dataSendPoint':
									runnable.dataSendPoint.append(ref(nextkey))
									nextkey=next(keyiter)
								elif nextkey=='dataWriteAccess':
									runnable.dataWriteAccess.append(ref(nextkey))
									nextkey=next(keyiter)
								elif nextkey=='dataReceivePoint':
									runnable.dataReceivePoint.append(ref(nextkey))
									nextkey=next(keyiter)
								elif nextkey=='dataReadAccess':
									runnable.dataReadAccess.append(ref(nextkey))
									nextkey=next(keyiter)
								elif nextkey=='modeAccessPoint':
									runnable.modeAccessPoint.append(ref(nextkey))
									nextkey=next(keyiter)
								elif nextkey=='modeSwitchPoint':
									runnable.modeSwitchPoint.append(ref(nextkey))
									nextkey=next(keyiter)
								elif nextkey=='serverCallPoint':
									runnable.serverCallPoint.append(ref(nextkey))
									nextkey=next(keyiter)
								elif nextkey=='asynchronousServerCallReturnsEvent':
									shortName(next(keyiter)) # on event
									nextkey=next(keyiter)
									if nextkey == 'as':
										nextkey=next(keyiter)
										shortName(nextkey)
										nextkey=next(keyiter)
								elif nextkey=='dataSendCompletedEvent':
									nextkey=next(keyiter)
									shortName(nextkey) # on event
									nextkey=next(keyiter)
									if nextkey == 'as':
										nextkey=next(keyiter)
										shortName(nextkey)
										nextkey=next(keyiter)
								elif nextkey=='dataWriteCompletedEvent':
									nextkey=next(keyiter)
									shortName(nextkey) # on event
									nextkey=next(keyiter)
									if nextkey == 'as':
										nextkey=next(keyiter)
										shortName(nextkey)
										nextkey=next(keyiter)
								elif nextkey=='dataReceivedEvent':
									nextkey=next(keyiter)
									ref(nextkey)
									nextkey=next(keyiter)
									if nextkey == 'as':
										nextkey=next(keyiter)
										shortName(nextkey)
										nextkey=next(keyiter)
								elif nextkey=='dataReceiveErrorEvent':
									nextkey=next(keyiter)
									ref(nextkey)
									nextkey=next(keyiter)
									if nextkey == 'as':
										nextkey=next(keyiter)
										shortName(nextkey)
										nextkey=next(keyiter)
								elif nextkey=='operationInvokedEvent':
									nextkey=next(keyiter)
									ref(nextkey)
									nextkey=next(keyiter)
									if nextkey == 'as':
										nextkey=next(keyiter)
										shortName(nextkey)
										nextkey=next(keyiter)
								elif nextkey=='modeSwitchEvent':
									nextkey=next(keyiter)
									if nextkey=='entry':
										nextkey=next(keyiter)
									elif nextkey=='exit':
										nextkey=next(keyiter)
									ref(nextkey)
									nextkey=next(keyiter)
									if nextkey == 'as':
										nextkey=next(keyiter)
										shortName(nextkey)
										nextkey=next(keyiter)
								elif nextkey=='timingEvent':
									nextkey=next(keyiter)
									floatval(nextkey)
									nextkey=next(keyiter)
									if nextkey == 'as':
										nextkey=next(keyiter)
										shortName(nextkey)
										nextkey=next(keyiter)
								else:
									raise AssertionError(f'Unexpected property {nextkey}')
							nextkey=next(keyiter)
						elif nextkey=='sharedParam':
							nextkey=next(keyiter)
							ref(nextkey)
							nextkey=next(keyiter)
							shortName(nextkey)
							nextkey=next(keyiter)
							if nextkey == 'initValue':
								nextkey=next(keyiter)
								if nextkey=='{':
									nextkey=next(keyiter)
									while nextkey!='}':
										nextkey=next(keyiter)
								else:
									pass
							nextkey=next(keyiter)
						elif nextkey=='arTypedPerInstanceMemory':
							nextkey=next(keyiter)
							ref(nextkey)
							nextkey=next(keyiter)
							shortName(nextkey)
							nextkey=next(keyiter)
							if nextkey == 'initValue':
								nextkey=next(keyiter)
								if nextkey=='{':
									nextkey=next(keyiter)
									while nextkey!='}':
										nextkey=next(keyiter)
								else:
									pass
							
						else:
							raise AssertionError(f'Unexpected property {nextkey}')
					nextkey=next(keyiter,None)
					continue
				else:
					raise AssertionError(f'Invalid package content {nextkey}')
						
					
		except StopIteration as e:
			raise AssertionError('Invalid end of file')
		except AssertionError as e:
			raise AssertionError(f'Error: {e.args[0]} in file {filename} line {keyiter._lineidx} col {keyiter._curpos} {keyiter._buf}')
				
	print('done')
	
LoadArtext('../../Application_Code_files/SWU_EPOS_GTM/src/EPOS_swc.swcd')















































#a=autosar.edit(file='apa.arxml')

#a.AR_PACKAGES.AR_PACKAGE['theShortName'].ELEMENTS.SENDER_RECEIVER_INTERFACE['ifname'].DATA_ELEMENTS.VARIABLE_DATA_PROTOTYPE['varname'].SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[1].DISPLAY_FORMAT



