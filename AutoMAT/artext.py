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
	_wordsearch=re.compile('(\s*)(\^?[a-zA-Z_]\w*(\.\^?[a-zA-Z_]\w*)*(\.\*)?|[+-]?[0-9]+(\.[0-9]+)?|\:\w+|\"\w+\"|//|/\*|[,\[\]\{\}=])')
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

def intval(key):
	try:
		return int(key,0)
	except ValueError as e:
		raise AssertionError(f'Invalid integer value {key}')

class Port():
	path=None
	ifref=None
	def __init__(self):
		self.comspecs=[]
	def interpret(self,package,keyiter,nextkey):
		if nextkey == 'server':
			self.path=package.PORTS().P_PORT_PROTOTYPE(next(keyiter))
			if next(keyiter) != 'provides':
				raise AssertionError(f'Server must provide an interface, not {nextkey}')
			self.ifref=next(keyiter)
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
					self.comspecs.append((operation,length))
					nextkey=next(keyiter)
				nextkey=next(keyiter)
		elif nextkey == 'sender':
			self.path=package.PORTS().P_PORT_PROTOTYPE(next(keyiter))
			if next(keyiter) != 'provides':
				raise AssertionError(f'Sender must provide an interface, not {nextkey}')
			self.ifref=next(keyiter)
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
						#self.comspecs.append((operation,length))
						#nextkey=next(keyiter)
					elif nextkey=='queuedComSpec':
						#todo
						pass
					else:
						raise AssertionError(f'Expected queuedComSpec or unqueuedComSpec, not {nextkey}')
				nextkey=next(keyiter)
		elif nextkey == 'receiver':
			self.path=package.PORTS().R_PORT_PROTOTYPE(next(keyiter))
			if next(keyiter) != 'requires':
				raise AssertionError(f'Receiver requires an interface, not {nextkey}')
			self.ifref=next(keyiter)
			nextkey=next(keyiter)
		elif nextkey == 'param':
			name=next(keyiter)
			nextkey=next(keyiter)
			if nextkey=='provides':
				self.path=package.PORTS().R_PORT_PROTOTYPE(name)
			elif nextkey=='requires':
				self.path=package.PORTS().R_PORT_PROTOTYPE(name)
			elif nextkey=='requiresAndProvides':
				self.path=package.PORTS().PR_PORT_PROTOTYPE(name)
			else:
				raise AssertionError(f'Parameter port requires,provides or both, an interface, not {nextkey}')
			self.ifref=next(keyiter)
			nextkey=next(keyiter)
		else:
			raise AssertionError(f'Invalid port specification {nextkey}')
		return nextkey
	def complete(self,referencebases):
		ifref=referencebases.get(self.ifref)
		if self.path._model.type() is autosar_r4p0.P_PORT_PROTOTYPE:
			self.path.PROVIDED_INTERFACE_TREF(ifref)
		else:
			self.path.REQUIRED_INTERFACE_TREF(ifref)

class Component():
	path=None
	def __init__(self):
		self.ports=ModelList()
	def interpret(self,package,keyiter):
		nextkey=next(keyiter)
		if nextkey=='service':
			self.path=package.ELEMENTS().SERVICE_SW_COMPONENT_TYPE(next(keyiter))
		elif nextkey=='sensorActuator':
			self.path=package.ELEMENTS().SENSOR_ACTUATOR_SW_COMPONENT_TYPE(next(keyiter))
		elif nextkey=='param':
			self.path=package.ELEMENTS().PARAMETER_SW_COMPONENT_TYPE(next(keyiter))
		elif nextkey=='ecuAbstraction':
			self.path=package.ELEMENTS().ECU_ABSTRACTION_SW_COMPONENT_TYPE(next(keyiter))
		elif nextkey=='application':
			self.path=package.ELEMENTS().APPLICATION_SW_COMPONENT_TYPE(next(keyiter))
		elif nextkey=='complexDeviceDriver':
			self.path=package.ELEMENTS().COMPLEX_DEVICE_DRIVER_SW_COMPONENT_TYPE(next(keyiter))
		else:
			raise AssertionError('Invalid component specification')
		nextkey=next(keyiter,None)
		if nextkey is None or nextkey != '{':
			return nextkey
		nextkey=next(keyiter)
		if nextkey == 'ports':
			nextkey=next(keyiter)
			if nextkey != '{':
				raise AssertionError('A ports list must be followed by a group ({})')
			nextkey=next(keyiter)
			while nextkey != '}':
				port=Port()
				self.ports.append(port)
				nextkey=port.interpret(self.path,keyiter,nextkey)
		nextkey=next(keyiter)
		if nextkey != '}':
			raise AssertionError('missing end for component group')
		return next(keyiter,None)
	def complete(self,referencebases):
		for port in self.ports:
			port.complete(referencebases)

class Runnable():
	name=None
	symbolname=None
	concurrent=False
	minseparation=None
	def __init__(self):
		self.withinExclareas=[]
		self.usedExclareas=[]
		self.waitpoints=[]
		self.paramaccess=[]
		self.dataSendPoint=[]
		self.dataWriteAccess=[]
		self.dataReceivePoint=[]
		self.dataReadAccess=[]
		self.modeAccessPoint=[]
		self.modeSwitchPoint=[]
		self.serverCallPoint=[]
	def interpret(self,package,keyiter):
		nextkey=next(keyiter)
		if nextkey == 'concurrent':
			self.concurrent=True
			nextkey=next(keyiter)
		self.name=shortName(nextkey)
		self.symbolname=self.name
		if next(keyiter) != '[':
			raise AssertionError(f'Invalid runnable, unexpected {nextkey}')
		self.minseparation=float(next(keyiter))
		if next(keyiter) != ']':
			raise AssertionError(f'Invalid runnable, unexpected {nextkey}')
		nextkey=next(keyiter)
		while nextkey != '{':
			if nextkey == 'in':
				while True:
					self.withinExclareas.append(shortName(next(keyiter)))
					nextkey=next(keyiter)
					if nextkey!=',':
						break
			elif nextkey == 'uses':
				while True:
					self.usedExclareas.append(shortName(next(keyiter)))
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
				self.symbolname=shortName(nextkey[1:-1])
				nextkey=next(keyiter)
			elif nextkey=='waitPoint':
				class Waitpoint():
					name=None
					timeout=None
					events=[]
				waitpoint=Waitpoint()
				self.waitpoints.append(waitpoint)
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
				self.paramaccess.append(paramaccess)
				paramaccess.name=next(keyiter)
				nextkey=next(keyiter)
				if nextkey == 'as':
					paramaccess.shortName=shortName(next(keyiter))
					nextkey=next(keyiter)
			elif nextkey=='dataSendPoint':
				self.dataSendPoint.append(ref(next(keyiter)))
				nextkey=next(keyiter)
			elif nextkey=='dataWriteAccess':
				self.dataWriteAccess.append(ref(next(keyiter)))
				nextkey=next(keyiter)
			elif nextkey=='dataReceivePoint':
				self.dataReceivePoint.append(ref(next(keyiter)))
				nextkey=next(keyiter)
			elif nextkey=='dataReadAccess':
				self.dataReadAccess.append(ref(next(keyiter)))
				nextkey=next(keyiter)
			elif nextkey=='modeAccessPoint':
				self.modeAccessPoint.append(ref(next(keyiter)))
				nextkey=next(keyiter)
			elif nextkey=='modeSwitchPoint':
				self.modeSwitchPoint.append(ref(next(keyiter)))
				nextkey=next(keyiter)
			elif nextkey=='serverCallPoint':
				self.serverCallPoint.append(ref(next(keyiter)))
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
		return next(keyiter)
		
class InternalBehavior():
	path=None
	name=None
	def __init__(self):
		self.runnables=[]
	def interpret(self,package,keyiter):
		self.name=shortName(next(keyiter))
		if next(keyiter) != 'for':
			raise AssertionError(f'Invalid behavior structure, expected for not {nextkey}')
		self.path=ref(next(keyiter))
		nextkey=next(keyiter,None)
		if nextkey is None or nextkey != '{':
			return nextkey
		nextkey=next(keyiter)
		while nextkey != '}':
			if nextkey == 'runnable':
				runnable=Runnable()
				self.runnables.append(runnable)
				nextkey=runnable.interpret(self.path, keyiter)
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
		return next(keyiter,None)

class Interface():
	path=None
	def __init__(self):
		self.refs2set=[]
	def interpret(self,package,keyiter):
		nextkey=next(keyiter)
		service=False
		if nextkey == 'clientServer':
			nextkey=next(keyiter)
			if nextkey == 'service':
				service=True
				nextkey=next(keyiter)
			self.path=package.ELEMENTS().CLIENT_SERVER_INTERFACE(shortName(nextkey))
			if next(keyiter) != '{':
				raise AssertionError('Expected start if group, {')
			nextkey=next(keyiter)
			while(nextkey != '}'):
				if nextkey=='error':
					name=shortName(next(keyiter))
					val=intval(next(keyiter))
					if val<1 or val>63:
						raise AssertionError('Invalid application error code, should be in range 1 to 63')
					self.path.POSSIBLE_ERRORS().APPLICATION_ERROR(name).ERROR_CODE(val)
					nextkey=next(keyiter)
				elif nextkey=='operation':
					name=shortName(next(keyiter))
					op=self.path.OPERATIONS().CLIENT_SERVER_OPERATION(name)
					nextkey=next(keyiter)
					if nextkey=='possibleErrors':
						while(True):
							app_err=getattr(self.path._model,shortName(next(keyiter)))
							op.POSSIBLE_ERROR_REFS().POSSIBLE_ERROR_REF(app_err)
							nextkey=next(keyiter)
							if nextkey!=',':
								break
					if nextkey=='{':
						nextkey=next(keyiter)
						while(nextkey!= '}'):
							if nextkey in ('in','out','inout'):
								dir=nextkey.upper()
							else:
								raise AssertionError('Invalid data element specification, should be one of in,out or inout')
							typename=ref(next(keyiter))
							arg=op.ARGUMENTS().ARGUMENT_DATA_PROTOTYPE(shortName(next(keyiter)))
							arg.DIRECTION(dir)
							self.refs2set.append((arg,'TYPE_TREF',typename))
							nextkey=next(keyiter)
						nextkey=next(keyiter)
				else:
					raise AssertionError(f'Unexpected {nextkey}')
		elif nextkey == 'senderReceiver':
			nextkey=next(keyiter)
			if nextkey == 'service':
				service=True
				nextkey=next(keyiter)
			self.path=package.ELEMENTS().SENDER_RECEIVER_INTERFACE(shortName(nextkey))
			if next(keyiter) != '{':
				raise AssertionError('Expected start if group, {')
			nextkey=next(keyiter)
			while(nextkey != '}'):
				if nextkey=='data':
					typename=ref(next(keyiter))
					data=self.path.DATA_ELEMENTS().VARIABLE_DATA_PROTOTYPE(shortName(next(keyiter)))
					self.refs2set.append((data,'TYPE_TREF',typename))
					nextkey=next(keyiter)
				else:
					raise AssertionError(f'Invalid specification {nextkey}')
		else:
			raise AssertionError(f'Unsupported interface type {nextkey}')
		self.path.IS_SERVICE(service)
		return next(keyiter,None)

class ArrayType():
	path=None
	element=None
	typeoftype='default'
	elementtype=None
	def __init__(self):
		self.refs2set=[]
	def _getlen(self,keyiter):
		if next(keyiter) != '[':
			raise AssertionError('Invalid array, expected [')
		arraylen=intval(next(keyiter))
		if next(keyiter) != ']':
			raise AssertionError('Invalid array, expected ]')
		return arraylen
	def _createAppl(self):
		pass
	def interpret(self,package,keyiter):
		nextkey=next(keyiter)
		if nextkey=='impl':
			self.typeoftype=nextkey
			nextkey=next(keyiter)
			self.elementtype=ref(nextkey)
			len=self._getlen(keyiter)
			name=shortName(next(keyiter))
			self.path=package.ELEMENTS().IMPLEMENTATION_DATA_TYPE(name)
			self.path.CATEGORY('ARRAY')
			self.element=self.path.SUB_ELEMENTS().IMPLEMENTATION_DATA_TYPE_ELEMENT(name)
			self.element.ARRAY_SIZE(len)
			self.element.ARRAY_SIZE_SEMANTICS('FIXED-SIZE')
		elif nextkey=='app':
			self.typeoftype=nextkey
			nextkey=next(keyiter)
			self.elementtype=ref(nextkey)
			len=self._getlen(keyiter)
			name=shortName(next(keyiter))
			self.path=package.ELEMENTS().APPLICATION_ARRAY_DATA_TYPE(name)
			self.path.CATEGORY('ARRAY')
			self.element=self.path.ELEMENT(name)
			self.element.ARRAY_SIZE_SEMANTICS('FIXED-SIZE')
			self.element.MAX_NUMBER_OF_ELEMENTS(len)
		else:
			if nextkey=='default':
				nextkey=next(keyiter)
			self.elementtype=ref(nextkey)
			len=self._getlen(keyiter)
			name=shortName(next(keyiter))
			self.path=package.ELEMENTS().APPLICATION_ARRAY_DATA_TYPE(name)
			self.path.CATEGORY('ARRAY')
			element=self.path.ELEMENT(name)
			element.ARRAY_SIZE_SEMANTICS('FIXED-SIZE')
			element.MAX_NUMBER_OF_ELEMENTS(len)

		return next(keyiter,None)

class Type():
	path=None
	base=None
	typeclass=None
	typeoftype='default'
	constraint=None
	invalidValue=None
	encoding=None
	allowNaN=False
	def interpret(self,package,keyiter,typeclass):
		if typeclass=='boolean':
			self.min=0
			self.max=1
			typeclass='int'
		elif typeclass in ('real','fixed'):
			str2val=floatval
		else:
			str2val=intval
		self.typeclass=typeclass
		nextkey=next(keyiter)
		if nextkey=='impl':
			self.typeoftype=nextkey
			nextkey=next(keyiter)
			if typeclass=='fixed':
				raise AssertionError('Only allowed to have a compu method with a physical representation on application datatypes')
		elif nextkey=='app':
			self.typeoftype=nextkey
			nextkey=next(keyiter)
		elif nextkey=='default':
			nextkey=next(keyiter)
		name=shortName(nextkey)
		nextkey=next(keyiter,None)
		compu=None
		slope=1.0
		bias=0.0
		min=None
		max=None
		while True:
			if min is None and self.constraint is None and nextkey=='min':
				min=str2val(next(keyiter))
				mintype='closed'
				nextkey=next(keyiter,None)
				if nextkey in ('open','closed'):
					mintype=nextkey
					nextkey=next(keyiter,None)
			elif max is None and self.constraint is None and nextkey=='max':
				max=str2val(next(keyiter))
				nextkey=next(keyiter,None)
				maxtype='closed'
				if nextkey in ('open','closed'):
					maxtype=nextkey
					nextkey=next(keyiter,None)
			elif nextkey=='extends':
				self.extend=ref(next(keyiter))
				nextkey=next(keyiter,None)
			elif min is None and max is None and self.constraint is None and nextkey=='constraint':
				self.constraint=ref(next(keyiter))
				nextkey=next(keyiter,None)
			elif nextkey=='invalidValue':
				self.invalidValue=str2val(next(keyiter))
				nextkey=next(keyiter,None)
			elif typeclass=='real' and nextkey=='encoding':
				self.encoding=next(keyiter)
				if self.encoding not in ('single','double'):
					raise AssertionError('Invalid encoding, should be one of single or double')
				nextkey=next(keyiter,None)
			elif typeclass=='real' and nextkey=='allowNaN':
				self.allowNaN=True
				nextkey=next(keyiter,None)
			elif typeclass=='fixed' and nextkey=='slope':
				slope=floatval(next(keyiter))
				nextkey=next(keyiter,None)
			elif typeclass=='fixed' and nextkey=='bias':
				bias=floatval(next(keyiter))
				nextkey=next(keyiter,None)
			elif typeclass=='enum' and nextkey=='{':
				nextkey=next(keyiter)
				compu=package.ELEMENTS().COMPU_METHOD('COMPU_'+name)
				compu.CATEGORY('TEXTTABLE')
				scales=compu.COMPU_INTERNAL_TO_PHYS().COMPU_SCALES()
				while True:
					scale=scales.COMPU_SCALE()
					scale.COMPU_CONST().VT(shortName(nextkey))
					if next(keyiter)!='=':
						raise AssertionError('Expected =')
					val=intval(next(keyiter))
					scale.LOWER_LIMIT(val).set_attribute('INTERVAL-TYPE','CLOSED')
					scale.UPPER_LIMIT(val).set_attribute('INTERVAL-TYPE','CLOSED')
					nextkey=next(keyiter)
					if nextkey==',':
						nextkey=next(keyiter)
						continue
					elif nextkey!='}':
						raise AssertionError('Expected }')
					break
				nextkey=next(keyiter,None)
			else:
				break
		dc=None
		if self.typeoftype=='impl':
			self.path=package.ELEMENTS().IMPLEMENTATION_DATA_TYPE(name)
			if min is not None or max is not None:
				dc=package.ELEMENTS().DATA_CONSTR('DC_'+name)
				ic=dc.DATA_CONSTR_RULES().DATA_CONSTR_RULE().INTERNAL_CONSTRS()
				if min is not None:
					ic.LOWER_LIMIT(min).set_attribute('INTERVAL-TYPE',mintype.upper())
				if max is not None:
					ic.UPPER_LIMIT(max).set_attribute('INTERVAL-TYPE',maxtype.upper())		
		else:
			self.path=package.ELEMENTS().APPLICATION_PRIMITIVE_DATA_TYPE(name)
			if min is not None or max is not None:
				dc=package.ELEMENTS().DATA_CONSTR('DC_'+name)
				pc=dc.DATA_CONSTR_RULES().DATA_CONSTR_RULE().PHYSICAL_CONSTRS()
				if min is not None:
					pc.LOWER_LIMIT(min).set_attribute('INTERVAL-TYPE',mintype)
				if max is not None:
					pc.UPPER_LIMIT(max).set_attribute('INTERVAL-TYPE',maxtype)
		if typeclass=='fixed':
			compu=package.ELEMENTS().COMPU_METHOD('COMPU_'+name)
			compu.CATEGORY('LINEAR')
			coeffs=compu.COMPU_INTERNAL_TO_PHYS().COMPU_SCALES().COMPU_SCALE().COMPU_RATIONAL_COEFFS()
			from fractions import Fraction
			f=Fraction.from_float(slope)
			num=coeffs.COMPU_NUMERATOR()
			num.V(f.denominator*bias)
			num.V(f.numerator)
			coeffs.COMPU_DENOMINATOR().V(f.denominator)
		self.path.CATEGORY('VALUE')
		self.props=self.path.SW_DATA_DEF_PROPS().SW_DATA_DEF_PROPS_VARIANTS().SW_DATA_DEF_PROPS_CONDITIONAL()
		if compu is not None:
			self.props.COMPU_METHOD_REF(compu._model)
		if dc is not None:
			self.props.DATA_CONSTR_REF(dc._model)
		return nextkey

class DataConstraint():
	def interpret(self,package,keyiter):
		dc=package.ELEMENTS().DATA_CONSTR('DC_'+shortName(next(keyiter))).DATA_CONSTR_RULES().DATA_CONSTR_RULE()
		if next(keyiter)!='{':
			raise AssertionError('Unexpected content')
		nextkey=next(keyiter)
		while True:
			if nextkey!='rule':
				raise AssertionError('Unexpected content')
			nextkey=next(keyiter)
			if nextkey=='internal':
				ic=dc.INTERNAL_CONSTRS()
				if next(keyiter)!='min':
					raise AssertionError('Unexpected content')
				ic.LOWER_LIMIT(intval(next(keyiter))).set_attribute('INTERVAL-TYPE','CLOSED')
				if next(keyiter)!='max':
					raise AssertionError('Unexpected content')
				ic.UPPER_LIMIT(intval(next(keyiter))).set_attribute('INTERVAL-TYPE','CLOSED')
			elif nextkey=='physical':
				pc=dc.PHYS_CONSTRS()
				if next(keyiter)!='min':
					raise AssertionError('Unexpected content')
				pc.LOWER_LIMIT(floatval(next(keyiter))).set_attribute('INTERVAL-TYPE','CLOSED')
				if next(keyiter)!='max':
					raise AssertionError('Unexpected content')
				pc.UPPER_LIMIT(floatval(next(keyiter))).set_attribute('INTERVAL-TYPE','CLOSED')
			else:
				raise AssertionError('Invalid constraint')
			nextkey=next(keyiter)
			if nextkey=='}':
				break
		return next(keyiter,None)
				
				

class ArPackage():
	path=None
	def __init__(self):
		self.referencebases=[]
		self.components=ModelList()
		self.types=[]
		self.intbehaviors=[]
		self.dataTypeMappingSets=[]
		self.implementations=[]
		self.interfaces=[]
		self.modeGroup=[]
	def interpret(self,package,keyiter):
			for name in next(keyiter).split('.'):
				package=package.AR_PACKAGES().AR_PACKAGE(name)
			self.path=package
			nextkey=next(keyiter,None)
			while nextkey is not None:
				if nextkey == 'import':
					self.referencebases.append(next(keyiter))
					nextkey=next(keyiter,None)
				elif nextkey == 'component':
					component=Component()
					self.components.append(component)
					nextkey=component.interpret(self.path,keyiter)
				elif nextkey == 'internalBehavior':
					intbeh=InternalBehavior()
					self.intbehaviors.append(intbeh)
					nextkey=intbeh.interpret(self.path, keyiter)
				elif nextkey == 'interface':
					interface=Interface()
					self.interfaces.append(interface)
					nextkey=interface.interpret(self.path, keyiter)
				elif nextkey == 'array':
					datatype=ArrayType()
					self.types.append(datatype)
					nextkey=datatype.interpret(self.path, keyiter)
				elif nextkey in ('int','real','boolean','fixed','enum'):
					datatype=Type()
					self.types.append(datatype)
					nextkey=datatype.interpret(self.path, keyiter,nextkey)
				#elif typeclass=='record':
				elif nextkey == 'dataConstraint':
					dataConstraint=DataConstraint()
					#self.dataConstraints.append(dataConstraint)
					nextkey=dataConstraint.interpret(self.path, keyiter)
				else:
					return nextkey
	def complete(self):
		class Bases():
			def __init__(self,bases):
				self.bases=ModelList()
				self.namedbases={}
				for base in bases:
					if base.endswith('.*'):
						try:
							b=eval('autosar.'+base[:-2])
							if b is None:
								raise AssertionError()
						except Exception as e:
							raise AssertionError(f'imported namespace {base} does not exist')
						self.bases.append(b)
					else:
						try:
							splitted=base.rsplit('.',1)
							b=eval('autosar.'+base)
						except Exception as e:
							raise AssertionError(f'imported namespace {base} does not exist')
						if splitted[1] in self.namedbases:
							raise AssertionError(f'imported namespace {base} imported twize')
						self.namedbases[splitted[1]]=b
			def get(self,relref):
				basename=relref.split('.',1)
				if basename[0] in self.namedbases:
					try:
						return eval('autosar.'+self.namedbases[basename[0]]+('.'+basename[1] if basename[1]!='' else ''))
					except Exception as e:
						raise AssertionError(f'relative path {relref} does not exist')
				else:
					res=eval('self.bases.'+relref)
					if res.isNone():
						raise AssertionError(f'relative path {relref} does not exist')
					elif len(res) > 1:
						raise AssertionError(f'multiple hits for relative path {relref}: {res.abspath()}')
					return res[0]
		bases=Bases(self.referencebases)
		for component in self.components:
			component.complete(bases)

packagelist=ModelList()
def LoadArtext(filename):
	outfilename=filename[:-4]+'arxml'
	editor=autosar.edit(file=outfilename)
	with open(filename) as file:
		keyiter=WordIterator(file)
		nextkey=next(keyiter,None)
		try:
			while nextkey is not None:
				if nextkey == 'package':
					arpackage=ArPackage()
					packagelist.append(arpackage)
					nextkey=arpackage.interpret(editor, keyiter)
				else:
					raise AssertionError(f'Invalid package content {nextkey}')
					
						
					
		except StopIteration as e:
			raise AssertionError('Invalid end of file')
		except AssertionError as e:
			raise AssertionError(f'Error: {e.args[0]} in file {filename} line {keyiter._lineidx} col {keyiter._curpos} {keyiter._buf}')
				
	print('done')
	
LoadArtext('../../Application_Code_files/SWU_EPOS_GTM/src/EPOS_swc.swcd')

try:
	for package in packagelist:
		package.complete()
except AssertionError as e:
	raise AssertionError(f'Error: {e.args[0]}')
