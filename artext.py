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
from AutoMAT import _vprint as vprint
import itertools
import os
import argparse
import sys


class WordIterator():
	class RefSaver():
		def __init__(self,keyiter):
			self.name=ref(next(keyiter))
			self.file=keyiter.file
			self.line=keyiter._lineidx
			self.curpos=keyiter._curpos
		def get_ref(self,bases):
			try:
				return bases.get(self.name)
			except Exception as e:
				fileline=''
				with open(self.file) as f:
					fileline=f.readlines()[self.line-1]
				raise AssertionError(f'Error: {e.__str__()}.\nFile {self.file} line {self.line} col {self.curpos}::{fileline}')
		def set_ref(self,ref2set,bases):
			ref=self.get_ref(bases)
			try:
				ref2set.dest=ref
			except Exception as e:
				fileline=''
				with open(self.file) as f:
					fileline=f.readlines()[self.line-1]
				raise AssertionError(f'Error: {e.__str__()}.\nFile {self.file} line {self.line} col {self.curpos}::{fileline}')
	_buf=None
	_lineiter=None
	_lineidx=1
	_curpos=0
	_idx=0
	_wordsearch=re.compile('(\s*)(\^?[a-zA-Z_]\w*(\.\^?[a-zA-Z_]\w*)*(\.\*)?|[+-]?0[xX][\da-fA-F]+|[+-]?\d+(\.\d+)?([eE][+-]?\d+)?|\:\w+|\".+\"|//|/\*|[,\[\]\{\}=])')
	def __iter__(self):
		return self
	def __init__(self, obj):
		if obj is None:
			return
		if isinstance(obj,str):
			self._lineiter=iter(obj.splitlines())
		else:
			self._lineiter=iter(obj.readlines())
		self._buf=next(self._lineiter)
	def split(self):
		import itertools
		ret=WordIterator(None)
		self._lineiter,ret._lineiter=itertools.tee(self._lineiter,2)
		ret._buf=self._buf
		ret._lineidx=self._lineidx
		ret._curpos=self._curpos
		ret._idx=self._idx
		ret.file=self.file
		return ret
	def current_ref(self):
		self._idx=self._curpos
		return self.RefSaver(self)
	def next_ref(self):
		return self.RefSaver(self)
	def __next__(self):
		while(True):
			m=self._wordsearch.match(self._buf, self._idx)
			if m is None:
				if not self._buf[self._idx:].isspace():
					if self._buf[self._idx:]=='':
						raise StopIteration()
					else:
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

class RefsToSet():
	def __init__(self):
		self._refs=[]
	def append(self,prop2set,keyiter):
		name=ref(next(keyiter))
		file=keyiter.file
		line=keyiter._lineidx
		curpos=keyiter._curpos
		self._refs.append([prop2set,file,line,curpos,name])
		return name
	def replace_last_prop2set(self,val):
		self._refs[-1][0]=val
	def prefix_last_dest_name(self,prefix):
		self._refs[-1][4]=prefix+self._refs[-1][4]
	def finish(self,bases):
		for prop2set,file,line,curpos,name in self._refs:
			try:
				prop2set.dest=bases.get(name)
			except AssertionError as e:
				with open(file) as f:
					args=list(e.args)
					args[0]=f'Error: {e.args[0]}\n\tFailed to set {prop2set.abspath()} to relative ref {name} in file {file} line {line} col {curpos}::{f.readlines()[line-1]}'
					e.args=tuple(args)
					raise
		
class Bases():
	def __init__(self,bases):
		self.bases=ModelList((autosar,))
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
				t=self.namedbases[basename[0]]
				ref='t'+(('.'+basename[1]) if len(basename)>1 else '')
				return eval(ref)
			except Exception as e:
				raise AssertionError(f'relative path {relref} does not exist')
		else:
			res=eval('self.bases.'+relref)
			if res.isNone():
				raise AssertionError(f'relative path {relref} does not exist')
			elif len(res) > 1:
				#raise AssertionError(f'multiple hits for relative path {relref}: {res.abspath()}')
				print(f'Warning: multiple hits for relative path {relref}: {res.abspath()}, using {res[0].abspath()}')
			return res[0]
				
_shortName=re.compile('\^?([a-zA-Z]\w*)')
def shortName(key):
	m=_shortName.match(key)
	if not m or m.end() != len(key):
		raise AssertionError(f'Invalid shortName {key}')
	return m.group(1)

def ASSERT_EQ(tested,expected):
	if tested!=expected:
		raise AssertionError(f'Unexpected content, expected {expected} but received {tested}.')

def ASSERT_IN(tested,expected):
	if tested not in expected:
		raise AssertionError(f'Unexpected content, expected one of {expected} but received {tested}.')

_ref=re.compile('\^?[a-zA-Z]\w*(\.\^?[a-zA-Z]\w*)*(\.\*)?')
def ref(key,depth=None):
	if depth is None:
		m=_ref.match(key)
		if not m or m.end() != len(key):
			raise AssertionError(f'Invalid reference format {key}')
	else:
		m=re.match(f'\^?[a-zA-Z]\w*(\.\^?[a-zA-Z]\w*){depth}')
		if not m or m.end() != len(key):
			raise AssertionError(f'Invalid reference format {key}')
	return key.replace('^','')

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
	def __init__(self):
		self.comspecs={}
	def interpret(self,package,component,keyiter,nextkey):
		self.type=nextkey
		if nextkey == 'server':
			self.path=component.PORTS.P_PORT_PROTOTYPE[next(keyiter)]
			if next(keyiter) != 'provides':
				raise AssertionError(f'Server must provide an interface, not {nextkey}')
			package.refs2set_1.append(self.path.PROVIDED_INTERFACE_TREF,keyiter)
			nextkey=next(keyiter)
			if nextkey == '{':
				nextkey=next(keyiter)
				while nextkey != '}':
					if nextkey!='comSpec':
						raise AssertionError(f'Expected comSpec, not {nextkey}')
					operation=shortName(next(keyiter))
					nextkey=next(keyiter)
					comspecInBraces=False
					if nextkey=='{':
						comspecInBraces=True;
						nextkey=next(keyiter)
					if nextkey!='queueLength':
						raise AssertionError(f'Expected queueLength, not {nextkey}')
					length=int(next(keyiter),0)
					self.comspecs[operation]=length
					nextkey=next(keyiter)
					if comspecInBraces:
						if nextkey!='}':
							raise AssertionError(f'Expected enclosing brace not {nextkey}')
						nextkey=next(keyiter)
				nextkey=next(keyiter)
		elif nextkey == 'client':
			self.path=component.PORTS.R_PORT_PROTOTYPE[next(keyiter)]
			if next(keyiter) != 'requires':
				raise AssertionError(f'Receiver requires an interface, not {nextkey}')
			package.refs2set_1.append(self.path.REQUIRED_INTERFACE_TREF,keyiter)
			nextkey=next(keyiter)
		elif nextkey == 'sender':
			self.path=component.PORTS.P_PORT_PROTOTYPE[next(keyiter)]
			if next(keyiter) != 'provides':
				raise AssertionError(f'Sender must provide an interface, not {nextkey}')
			package.refs2set_1.append(self.path.PROVIDED_INTERFACE_TREF,keyiter)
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
						#self.comspecs[operation]=length
						#nextkey=next(keyiter)
					elif nextkey=='queuedComSpec':
						#todo
						pass
					else:
						raise AssertionError(f'Expected queuedComSpec or unqueuedComSpec, not {nextkey}')
				nextkey=next(keyiter)
		elif nextkey == 'receiver':
			self.path=component.PORTS.R_PORT_PROTOTYPE[next(keyiter)]
			if next(keyiter) != 'requires':
				raise AssertionError(f'Receiver requires an interface, not {nextkey}')
			package.refs2set_1.append(self.path.REQUIRED_INTERFACE_TREF,keyiter)
			nextkey=next(keyiter)
		elif nextkey == 'param':
			name=next(keyiter)
			nextkey=next(keyiter)
			if nextkey=='provides':
				self.path=component.PORTS.R_PORT_PROTOTYPE[name]
				package.refs2set_1.append(self.path.PROVIDED_INTERFACE_TREF,keyiter)
			elif nextkey=='requires':
				self.path=component.PORTS.R_PORT_PROTOTYPE[name]
				package.refs2set_1.append(self.path.REQUIRED_INTERFACE_TREF,keyiter)
			elif nextkey=='requiresAndProvides':
				self.path=component.PORTS.PR_PORT_PROTOTYPE[name]
				package.refs2set_1.append(self.path.PROVIDED_REQUIRED_INTERFACE_TREF,keyiter)
			else:
				raise AssertionError(f'Parameter port requires,provides or both, an interface, not {nextkey}')
			nextkey=next(keyiter)
		else:
			raise AssertionError(f'Invalid port specification {nextkey}')
		return nextkey
	def complete(self,bases):
		if self.type=='server':
			intf=self.path.PROVIDED_INTERFACE_TREF.dest
			for operation in intf.OPERATIONS.CLIENT_SERVER_OPERATION:
				# add a default comspec with length 1 if noone else provided
				if operation.name() not in self.comspecs:
					self.comspecs[operation.name()]=1
			for operation,length in self.comspecs.items():
				if not hasattr(intf,operation):
					raise AssertionError(f'operation {operation} specified for comspec not available in {intf.abspath()}')
				if length>0:
					spec=self.path.PROVIDED_COM_SPECS.SERVER_COM_SPEC[-1]
					spec.QUEUE_LENGTH.value=length
					spec.OPERATION_REF.dest=getattr(intf,operation)
			
class Component():
	path=None
	def __init__(self):
		self.ports=ModelList()
	def interpret(self,package,keyiter):
		nextkey=next(keyiter)
		if nextkey=='service':
			self.path=package.path.ELEMENTS.SERVICE_SW_COMPONENT_TYPE[next(keyiter)]
		elif nextkey=='sensorActuator':
			self.path=package.path.ELEMENTS.SENSOR_ACTUATOR_SW_COMPONENT_TYPE[next(keyiter)]
		elif nextkey=='param':
			self.path=package.path.ELEMENTS.PARAMETER_SW_COMPONENT_TYPE[next(keyiter)]
		elif nextkey=='ecuAbstraction':
			self.path=package.path.ELEMENTS.ECU_ABSTRACTION_SW_COMPONENT_TYPE[next(keyiter)]
		elif nextkey=='application':
			self.path=package.path.ELEMENTS.APPLICATION_SW_COMPONENT_TYPE[next(keyiter)]
		elif nextkey=='complexDeviceDriver':
			self.path=package.path.ELEMENTS.COMPLEX_DEVICE_DRIVER_SW_COMPONENT_TYPE[next(keyiter)]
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
				nextkey=port.interpret(package,self.path,keyiter,nextkey)
			nextkey=next(keyiter)
		if nextkey != '}':
			raise AssertionError('missing end for component group')
		return next(keyiter,None)
	def complete(self,bases):
		for port in self.ports:
			port.complete(bases)

class Runnable():
	path=None
	def __init__(self):
		self.waitpoints=[]
	def interpret(self,intbeh,keyiter,package):
		swc=intbeh._model.parent()
		nextkey=next(keyiter)
		concurrent=False
		if nextkey == 'concurrent':
			concurrent=True
			nextkey=next(keyiter)
		name=shortName(nextkey)
		self.path=intbeh.RUNNABLES.RUNNABLE_ENTITY[name]
		self.path.CAN_BE_INVOKED_CONCURRENTLY.value=concurrent
		self.path.SYMBOL.value=name
		if next(keyiter) != '[':
			raise AssertionError(f'Invalid runnable, unexpected {nextkey}')
		self.path.MINIMUM_START_INTERVAL.value=floatval(next(keyiter))
		if next(keyiter) != ']':
			raise AssertionError(f'Invalid runnable, unexpected {nextkey}')
		nextkey=next(keyiter)
		while nextkey != '{':
			if nextkey == 'in':
				while True:
					package.refs2set.append(self.path.RUNS_INSIDE_EXCLUSIVE_AREA_REFS,keyiter)
					nextkey=next(keyiter)
					if nextkey!=',':
						break
			elif nextkey == 'uses':
				while True:
					package.refs2set.append(self.path.CAN_ENTER_EXCLUSIVE_AREA_REFS,keyiter)
					nextkey=next(keyiter)
					if nextkey!=',':
						break
			else:
				raise AssertionError(f'Unexpected {nextkey}')
			nextkey=next(keyiter)
		nextkey=next(keyiter)
		while nextkey != '}':
			def SetAccess(self,keyiter,accesstype,interfaceref):
				access=ref(next(keyiter))
				nextkey=next(keyiter)
				if access.endswith('.*'):
					port=getattr(swc,access[:-2])
					dataelements=getattr(port,interfaceref).dest.DATA_ELEMENTS
					if dataelements.isNone():
						raise AssertionError(f'interface for port {access[:-2]} not in SWC')
					for pref in dataelements.VARIABLE_DATA_PROTOTYPE:
						iref=getattr(self.path,accesstype).VARIABLE_ACCESS[access[:-2]+'_'+pref.name()].ACCESSED_VARIABLE.AUTOSAR_VARIABLE_IREF
						iref.PORT_PROTOTYPE_REF.dest=port
						iref.TARGET_DATA_PROTOTYPE_REF.dest=pref
				else:
					access=access.split('.',1)
					port=getattr(swc,access[0])
					pref=getattr(getattr(port,interfaceref).dest,access[1])
					if nextkey=='as':
						name=shortName(next(keyiter))
						nextkey=next(keyiter)
					else:
						name=access[0]+'_'+access[1]
					iref=getattr(self.path,accesstype).VARIABLE_ACCESS[name].ACCESSED_VARIABLE.AUTOSAR_VARIABLE_IREF
					iref.PORT_PROTOTYPE_REF.dest=port
					iref.TARGET_DATA_PROTOTYPE_REF.dest=pref
				return nextkey
			class NamedAccess():
				name=None
				shortName=None
			if nextkey=='symbol':
				nextkey=next(keyiter)
				if nextkey[0]!='"' or nextkey[-1]!='"':
					raise AssertionError(f'expecting "[symbolname]", not {nextkey}')
				self.path.SYMBOL.value=shortName(nextkey[1:-1])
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
				# set param later on
				name=package.refs2set.append(None,keyiter)
				nextkey=next(keyiter)
				if nextkey == 'as':
					name=shortName(next(keyiter))
					nextkey=next(keyiter)
				access=self.path.PARAMETER_ACCESSS.PARAMETER_ACCESS[name].ACCESSED_PARAMETER #.LOCAL_PARAMETER_REF(intbeh._model.abspath()+'/'+param,DEST='PARAMETER-DATA-PROTOTYPE')
				package.refs2set.replace_last_prop2set(access.LOCAL_PARAMETER_REF)
				package.refs2set.prefix_last_dest_name(intbeh._model.abspath()[1:].replace('/','.')+'.')
			elif nextkey=='dataSendPoint':
				nextkey=SetAccess(self,keyiter,'DATA_SEND_POINTS','PROVIDED_INTERFACE_TREF')
			elif nextkey=='dataWriteAccess':
				nextkey=SetAccess(self,keyiter,'DATA_WRITE_ACCESSS','PROVIDED_INTERFACE_TREF')
			elif nextkey=='dataReceivePoint':
				nextkey=SetAccess(self,keyiter,'DATA_RECEIVE_POINT_BY_ARGUMENTS','REQUIRED_INTERFACE_TREF')
			elif nextkey=='dataReadAccess':
				nextkey=SetAccess(self,keyiter,'DATA_READ_ACCESSS','REQUIRED_INTERFACE_TREF')
			elif nextkey=='modeAccessPoint':
				access=ref(next(keyiter))
				nextkey=next(keyiter)
				if access.endswith('.*'):
					port=getattr(swc,access[:-2])
					pref=getattr(port,'REQUIRED_INTERFACE_TREF').dest.MODE_GROUP
					if pref.isNone():
						raise AssertionError(f'interface for port {access[:-2]} not in SWC')
					name=access[:-2]+'_'+pref.name()
					accesspt=getattr(self.path,'MODE_ACCESS_POINTS').MODE_ACCESS_POINT[-1]
					accesspt.IDENT.SHORT_NAME.value=name
					iref=accesspt.MODE_GROUP_IREF
					iref.R_MODE_GROUP_IN_ATOMIC_SWC_INSTANCE_REF.CONTEXT_R_PORT_REF.dest=port
					iref.R_MODE_GROUP_IN_ATOMIC_SWC_INSTANCE_REF.TARGET_MODE_GROUP_REF.dest=pref
				else:
					access=access.split('.',1)
					port=getattr(swc,access[0])
					pref=getattr(getattr(port,'REQUIRED_INTERFACE_TREF').dest,access[1])
					if nextkey=='as':
						name=shortName(next(keyiter))
						nextkey=next(keyiter)
					else:
						name=access[0]+'_'+access[1]
					accesspt=getattr(self.path,'MODE_ACCESS_POINTS').MODE_ACCESS_POINT[-1]
					accesspt.IDENT.SHORT_NAME.value=name
					iref=accesspt.MODE_GROUP_IREF
					iref.R_MODE_GROUP_IN_ATOMIC_SWC_INSTANCE_REF.CONTEXT_R_PORT_REF.dest=port
					iref.R_MODE_GROUP_IN_ATOMIC_SWC_INSTANCE_REF.TARGET_MODE_GROUP_REF.dest=pref
			elif nextkey=='modeSwitchPoint':
				access=ref(next(keyiter))
				nextkey=next(keyiter)
				if access.endswith('.*'):
					port=getattr(swc,access[:-2])
					pref=getattr(port,'PROVIDED_INTERFACE_TREF').dest.MODE_GROUP
					if pref.isNone():
						raise AssertionError(f'interface for port {access[:-2]} not in SWC')
					name=access[:-2]+'_'+pref.name()
					accesspt=getattr(self.path,'MODE_SWITCH_POINTS').MODE_SWITCH_POINT[name]
					iref=accesspt.MODE_GROUP_IREF
					iref.R_MODE_GROUP_IN_ATOMIC_SWC_INSTANCE_REF.CONTEXT_R_PORT_REF.dest=port
					iref.R_MODE_GROUP_IN_ATOMIC_SWC_INSTANCE_REF.TARGET_MODE_GROUP_REF.dest=pref
				else:
					access=access.split('.',1)
					port=getattr(swc,access[0])
					pref=getattr(getattr(port,'PROVIDED_INTERFACE_TREF').dest,access[1])
					if nextkey=='as':
						name=shortName(next(keyiter))
						nextkey=next(keyiter)
					else:
						name=access[0]+'_'+access[1]
					accesspt=getattr(self.path,'MODE_SWITCH_POINTS').MODE_SWITCH_POINT[name]
					iref=accesspt.MODE_GROUP_IREF
					iref.CONTEXT_P_PORT_REF.dest=port
					iref.TARGET_MODE_GROUP_REF.dest=pref
			elif nextkey=='serverCallPoint':
				nextkey=next(keyiter)
				if nextkey=='asynchronous':
					accesstype='ASYNCHRONOUS_SERVER_CALL_POINT'
					nextkey=next(keyiter)
				else:
					if nextkey=='synchronous':
						nextkey=next(keyiter)
					accesstype='SYNCHRONOUS_SERVER_CALL_POINT'
				access=ref(nextkey)
				nextkey=next(keyiter)
				if access.endswith('.*'):
					port=getattr(swc,access[:-2])
					operations=port.REQUIRED_INTERFACE_TREF.dest.OPERATIONS
					if operations.isNone():
						raise AssertionError(f'interface for port {access[:-2]} not in SWC')
					for opref in operations.CLIENT_SERVER_OPERATION:
						acc=getattr(self.path.SERVER_CALL_POINTS,accesstype)[access[:-2]+'_'+opref.name()].OPERATION_IREF
						acc.CONTEXT_R_PORT_REF.dest=port
						acc.TARGET_REQUIRED_OPERATION_REF.dest=opref
				else:
					access=access.split('.',1)
					port=getattr(swc,access[0])
					opref=getattr(port.REQUIRED_INTERFACE_TREF.dest,access[1])
					if nextkey=='as':
						name=shortName(next(keyiter))
						nextkey=next(keyiter)
					else:
						name=access[0]+'_'+access[1]
					acc=getattr(self.path.SERVER_CALL_POINTS,accesstype)[name].OPERATION_IREF
					acc.CONTEXT_R_PORT_REF.dest=port
					acc.TARGET_REQUIRED_OPERATION_REF.dest=opref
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
				op=ref(next(keyiter)).split('.',1)
				port=getattr(swc,op[0])
				opref=getattr(port.PROVIDED_INTERFACE_TREF.dest,op[1])
				nextkey=next(keyiter)
				if nextkey == 'as':
					name=shortName(next(keyiter))
					nextkey=next(keyiter)
				else:
					name='Ev_'+op[0]+'_'+op[1]
				ev=intbeh.EVENTS.OPERATION_INVOKED_EVENT[name]
				iref=ev.OPERATION_IREF
				iref.CONTEXT_P_PORT_REF.dest=port
				iref.TARGET_PROVIDED_OPERATION_REF.dest=opref
				ev.START_ON_EVENT_REF.dest=self.path._model
			elif nextkey=='modeSwitchEvent':
				nextkey=next(keyiter)
				if nextkey=='entry':
					nextkey=next(keyiter)
					activation='ON-ENTRY'
				elif nextkey=='exit':
					nextkey=next(keyiter)
					activation='ON-EXIT'
				else:
					activation='ON-ACCESS'					
				mode=ref(nextkey).split('.',2)
				port=getattr(swc,mode[0])
				nextkey=next(keyiter)
				if nextkey == 'as':
					name=shortName(next(keyiter))
					nextkey=next(keyiter)
				else:
					name='Ev_'+mode[0]+'_'+mode[1]+'_'+mode[2]
				ev=intbeh.EVENTS.SWC_MODE_SWITCH_EVENT[name]
				ev.ACTIVATION.value=activation
				iref=ev.MODE_IREFS.MODE_IREF[-1]
				iref.CONTEXT_PORT_REF.dest=port
				modedeclgroup=getattr(port.REQUIRED_INTERFACE_TREF.dest,mode[1])
				iref.CONTEXT_MODE_DECLARATION_GROUP_PROTOTYPE_REF.dest=modedeclgroup
				iref.TARGET_MODE_DECLARATION_REF.dest=getattr(modedeclgroup.TYPE_TREF.dest,mode[2])
				ev.START_ON_EVENT_REF.dest=self.path._model
			elif nextkey=='timingEvent':
				period=floatval(next(keyiter))
				nextkey=next(keyiter)
				if nextkey == 'as':
					name=shortName(next(keyiter))
					nextkey=next(keyiter)
				else:
					name='Event_'+self.path._model.name()
				ev=intbeh.EVENTS.TIMING_EVENT[name]
				ev.PERIOD.value=period
				ev.START_ON_EVENT_REF.dest=self.path._model
			elif nextkey=='backgroundEvent':
				nextkey=next(keyiter)
				if nextkey == 'as':
					name=shortName(next(keyiter))
					nextkey=next(keyiter)
				else:
					name='Event_'+self.path._model.name()
				ev=intbeh.EVENTS.BACKGROUND_EVENT[name]
				ev.START_ON_EVENT_REF.dest=self.path._model
			elif nextkey=='initEvent':
				nextkey=next(keyiter)
				if nextkey == 'as':
					name=shortName(next(keyiter))
					nextkey=next(keyiter)
				else:
					name='Event_'+self.path._model.name()
				ev=intbeh.EVENTS.INIT_EVENT[name]
				ev.START_ON_EVENT_REF.dest=self.path._model
			else:
				raise AssertionError(f'Unexpected property {nextkey}')
		return next(keyiter)
		
class Value():
	_values=[]
	def __init__(self,keyiter,path,type_):
		self._values.append(self)
		self._path=path
		self._type=type_
		self._keyiter=keyiter.split()
		nextkey=next(keyiter)
		if nextkey=='{':
			cnt=1
			nextkey=next(keyiter)
			while cnt>1 or nextkey!='}':
				if nextkey=='}':
					cnt-=1
				elif nextkey=='{':
					cnt+=1
				nextkey=next(keyiter)
	def _interpret(self,path,_type,nextkey,idx=None):
		#compu=_type.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].COMPU_METHOD_REF.dest
		if _type.type() in (autosar_r4p0.IMPLEMENTATION_DATA_TYPE,autosar_r4p0.IMPLEMENTATION_DATA_TYPE_ELEMENT):
			while _type.CATEGORY.value=='TYPE_REFERENCE':
				_type=_type.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].IMPLEMENTATION_DATA_TYPE_REF.dest
			if _type.CATEGORY.value in ('VALUE','BOOLEAN'):
				if nextkey[0]==':':
					nextkey=nextkey[1:]
					val=path.TEXT_VALUE_SPECIFICATION
				else:
					val=path.NUMERICAL_VALUE_SPECIFICATION
				if idx is not None:
					val=val[idx]
				val.VALUE.value=nextkey
			elif _type.CATEGORY.value=='ARRAY':
				ASSERT_EQ(nextkey, '{')
				if idx is None:
					array=path.ARRAY_VALUE_SPECIFICATION.ELEMENTS
				else:
					array=path.ARRAY_VALUE_SPECIFICATION[idx].ELEMENTS
				nextkey=next(self._keyiter)
				idx=0
				while True:
					self._interpret(array,_type.SUB_ELEMENTS.IMPLEMENTATION_DATA_TYPE_ELEMENT[0],nextkey,idx)
					idx+=1
					nextkey=next(self._keyiter)
					if nextkey==',':
						nextkey=next(self._keyiter)
						continue
					ASSERT_EQ(nextkey,'}')
					break
						
			elif _type.CATEGORY.value=='RECORD':
				raise AssertionError('Not implemented yet')
			else:
				raise AssertionError(f'type category {_type.CATEGORY.value} not supported')
		elif _type.type() is autosar_r4p0.APPLICATION_PRIMITIVE_DATA_TYPE:
			if _type.CATEGORY.value in ('VALUE','BOOLEAN'):
				val=path.APPLICATION_VALUE_SPECIFICATION
				if idx is not None:
					val=val[idx]
				swDataDefProps=_type.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0]
				if not swDataDefProps.COMPU_METHOD_REF.dest.UNIT_REF.dest.isNone():
					val.SW_VALUE_CONT.UNIT_REF.dest=swDataDefProps.COMPU_METHOD_REF.dest.UNIT_REF.dest
				elif not swDataDefProps.UNIT_REF.dest.isNone():
					val.SW_VALUE_CONT.UNIT_REF.dest=swDataDefProps.UNIT_REF.dest
				if nextkey[0]==':':
					val.SW_VALUE_CONT.SW_VALUES_PHYS.VT[0].value=nextkey[1:]
				else:
					val.SW_VALUE_CONT.SW_VALUES_PHYS.V[0].value=nextkey
				val.CATEGORY.value=_type.CATEGORY.value
			else:
				ASSERT_EQ(nextkey, '{')
				nextkey=next(self._keyiter)
				val=path.APPLICATION_VALUE_SPECIFICATION
				if _type.CATEGORY.value=='COM_AXIS':
					swDataDefProps=_type.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL.SW_CALPRM_AXIS_SET.SW_CALPRM_AXIS.SW_AXIS_INDIVIDUAL
				else:
					swDataDefProps=_type.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0]
				if not swDataDefProps.COMPU_METHOD_REF.dest.UNIT_REF.dest.isNone():
					val.SW_VALUE_CONT.UNIT_REF.dest=swDataDefProps.COMPU_METHOD_REF.dest.UNIT_REF.dest
				elif not swDataDefProps.UNIT_REF.dest.isNone():
					val.SW_VALUE_CONT.UNIT_REF.dest=swDataDefProps.UNIT_REF.dest
				if idx is not None:
					val=val[idx]
				val.CATEGORY.value=_type.CATEGORY.value
				val=val.SW_VALUE_CONT.SW_VALUES_PHYS
				idx=0
				numEnumVals=0
				numIntVals=0
				while True:
					if nextkey[0]==':':
						val.VT[-1].value=nextkey[1:]
						numEnumVals+=1
					else:
						val.V[-1].value=nextkey
						numIntVals+=1
					idx+=1
					nextkey=next(self._keyiter)
					if nextkey==',':
						nextkey=next(self._keyiter)
						continue
					ASSERT_EQ(nextkey,'}')
					break
					if numIntVals!=0 and numEnumVals!=0:
						raise AssertionError('Cannot mix initialization with enum vals and value vals')
				path.APPLICATION_VALUE_SPECIFICATION.SW_VALUE_CONT.SW_ARRAYSIZE.V[0].value=str(idx)
		elif _type.type() is autosar_r4p0.APPLICATION_ARRAY_DATA_TYPE:
			ASSERT_EQ(nextkey, '{')
			nextkey=next(self._keyiter)
			val=path.ARRAY_VALUE_SPECIFICATION
			if idx is not None:
				val=val[idx]
			val=val.ELEMENTS
			idx=0
			while True:
				self._interpret(val,_type.ELEMENT.TYPE_TREF.dest,nextkey,idx)
				
				idx+=1
				nextkey=next(self._keyiter)
				if nextkey==',':
					nextkey=next(self._keyiter)
					continue
				ASSERT_EQ(nextkey,'}')
				break
		elif _type.type() is autosar_r4p0.APPLICATION_RECORD_DATA_TYPE:
			raise AssertionError('Not implemented yet')
		else:
			raise AssertionError(f'type category {_type.CATEGORY.value} not supported')
	def complete(self):
		self._interpret(self._path,self._type.dest,next(self._keyiter))
		
class InternalBehavior():
	path=None
	name=None
	def __init__(self):
		self.runnables=[]
	def skip(self,keyiter):
		shortName(next(keyiter))
		if next(keyiter) != 'for':
			raise AssertionError(f'Invalid behavior structure, expected for not {nextkey}')
		ref(next(keyiter))
		nextkey=next(keyiter,None)
		if nextkey is None or nextkey != '{':
			return nextkey
		count=1
		while count>0:
			nextkey=next(keyiter)
			if nextkey == '}':
				count-=1
			elif nextkey=='{':
				count+=1
		return next(keyiter,None)
	def interpret(self,package,keyiter):
		name=shortName(next(keyiter))
		if next(keyiter) != 'for':
			raise AssertionError(f'Invalid behavior structure, expected for not {nextkey}')
		self.path=modeleditor(getattr(package.path._model,shortName(next(keyiter))),file=package.path._fileInfo,undo=package.path._undo).INTERNAL_BEHAVIORS.SWC_INTERNAL_BEHAVIOR[name] # fix this when new api is there
		nextkey=next(keyiter,None)
		if nextkey is None or nextkey != '{':
			return nextkey
		nextkey=next(keyiter)
		while nextkey != '}':
			if nextkey == 'runnable':
				runnable=Runnable()
				self.runnables.append(runnable)
				nextkey=runnable.interpret(self.path, keyiter,package)
			elif nextkey=='sharedParam':
				package.refs2set.append(None,keyiter)
				param=self.path.SHARED_PARAMETERS.PARAMETER_DATA_PROTOTYPE[shortName(next(keyiter))]
				package.refs2set.replace_last_prop2set(param.TYPE_TREF)
				nextkey=next(keyiter)
				if nextkey == 'initValue':
					Value(keyiter,param.INIT_VALUE,param.TYPE_TREF)
					nextkey=next(keyiter)
			elif nextkey=='arTypedPerInstanceMemory':
				nextkey=next(keyiter)
				ref(nextkey)
				nextkey=next(keyiter)
				shortName(nextkey)
				nextkey=next(keyiter)
				if nextkey == 'initValue':
					Value(keyiter,param.INIT_VALUE,param.TYPE_TREF)
					nextkey=next(keyiter)
			elif nextkey=='portAPIOption':
				portAPIOption=self.path.PORT_API_OPTIONS.PORT_API_OPTION[-1]
				nextkey=next(keyiter)
				if nextkey=='enableTakeAddress':
					portAPIOption.ENABLE_TAKE_ADDRESS.value=True
					nextkey=next(keyiter)
				portAPIOption.PORT_REF.dest=getattr(self.path._model.parent(),shortName(nextkey))
				nextkey=next(keyiter)
				if nextkey=='{':
					while True:
						val=portAPIOption.PORT_ARG_VALUES.PORT_DEFINED_ARGUMENT_VALUE[-1]
						val.VALUE_TYPE_TREF.dest=package.bases.get(next(keyiter))
						Value(keyiter,val.VALUE,val.VALUE_TYPE_TREF) #val.VALUE.NUMERICAL_VALUE_SPECIFICATION.VALUE.value=intval(next(keyiter))
						nextkey=next(keyiter)
						if nextkey == ',':
							continue
						break
					ASSERT_EQ(nextkey,'}')
					nextkey=next(keyiter)
			elif nextkey=='dataTypeMappings':
				ASSERT_EQ(next(keyiter),'{')
				nextkey=next(keyiter)
				while nextkey!='}':
					self.path.DATA_TYPE_MAPPING_REFS.DATA_TYPE_MAPPING_REF[-1].dest=package.bases.get(ref(nextkey))
					nextkey=next(keyiter)
				nextkey=next(keyiter)
			else:
				raise AssertionError(f'Unexpected property {nextkey}')
		return next(keyiter,None)

class Interface():
	path=None
	def interpret(self,package,keyiter):
		nextkey=next(keyiter)
		service=False
		if nextkey == 'clientServer':
			nextkey=next(keyiter)
			if nextkey == 'service':
				service=True
				nextkey=next(keyiter)
			self.path=package.path.ELEMENTS.CLIENT_SERVER_INTERFACE[shortName(nextkey)]
			if next(keyiter) != '{':
				raise AssertionError('Expected start if group, {')
			nextkey=next(keyiter)
			while(nextkey != '}'):
				if nextkey=='error':
					name=shortName(next(keyiter))
					val=intval(next(keyiter))
					if val<1 or val>63:
						if val==0 and name=='E_OK':
							print(f'Warning: Invalid application error code E_OK 0, should be in range 1 to 63. {self.path.abspath()}:E_OK shouldn\'t be listed here')
						else:
							raise AssertionError(f'Invalid application error code, should be in range 1 to 63. {self.path.abspath()}:{name}')
					self.path.POSSIBLE_ERRORS.APPLICATION_ERROR[name].ERROR_CODE.value=val
					nextkey=next(keyiter)
				elif nextkey=='operation':
					name=shortName(next(keyiter))
					op=self.path.OPERATIONS.CLIENT_SERVER_OPERATION[name]
					nextkey=next(keyiter)
					if nextkey=='possibleErrors':
						while(True):
							app_err=getattr(self.path._model,shortName(next(keyiter)))
							op.POSSIBLE_ERROR_REFS.POSSIBLE_ERROR_REF[-1].dest=app_err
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
							package.refs2set_1.append(None,keyiter)
							arg=op.ARGUMENTS.ARGUMENT_DATA_PROTOTYPE[shortName(next(keyiter))]
							package.refs2set_1.replace_last_prop2set(arg.TYPE_TREF)
							arg.DIRECTION.value=dir
							nextkey=next(keyiter)
						nextkey=next(keyiter)
				else:
					raise AssertionError(f'Unexpected {nextkey}')
		elif nextkey == 'senderReceiver':
			nextkey=next(keyiter)
			if nextkey == 'service':
				service=True
				nextkey=next(keyiter)
			self.path=package.path.ELEMENTS.SENDER_RECEIVER_INTERFACE[shortName(nextkey)]
			if next(keyiter) != '{':
				raise AssertionError('Expected start if group, {')
			nextkey=next(keyiter)
			while(nextkey != '}'):
				if nextkey=='data':
					package.refs2set_1.append(None,keyiter)
					data=self.path.DATA_ELEMENTS.VARIABLE_DATA_PROTOTYPE[shortName(next(keyiter))]
					package.refs2set_1.replace_last_prop2set(data.TYPE_TREF)
					nextkey=next(keyiter)
				else:
					raise AssertionError(f'Invalid specification {nextkey}')
		elif nextkey=='modeSwitch':
			nextkey=next(keyiter)
			if nextkey == 'service':
				service=True
				nextkey=next(keyiter)
			self.path=package.path.ELEMENTS.MODE_SWITCH_INTERFACE[shortName(nextkey)]
			ASSERT_EQ(next(keyiter),'{')
			ASSERT_EQ(next(keyiter),'mode')
			package.refs2set_1.append(self.path.MODE_GROUP.TYPE_TREF,keyiter)
			self.path.MODE_GROUP.SHORT_NAME.value=shortName(next(keyiter))
			ASSERT_EQ(next(keyiter),'}')
		else:
			raise AssertionError(f'Unsupported interface type {nextkey}')
		self.path.IS_SERVICE.value=service
		return next(keyiter,None)

class Unit():
	path=None
	element=None
	typeoftype='default'
	elementtype=None
	def _getlen(self,keyiter):
		if next(keyiter) != '[':
			raise AssertionError('Invalid array, expected [')
		arraylen=intval(next(keyiter))
		if next(keyiter) != ']':
			raise AssertionError('Invalid array, expected ]')
		return arraylen
	def interpret(self,package,keyiter):
		name=shortName(next(keyiter))
		self.path=package.ELEMENTS.UNIT[name]
		nextkey=next(keyiter,None)
		factorSiToUnit=1.0
		offsetSiToUnit=0.0
		while True:
			if nextkey=='factorSiToUnit':
				factorSiToUnit=floatval(next(keyiter))
				nextkey=next(keyiter,None)
			elif nextkey=='offsetSiToUnit':
				offsetSiToUnit=floatval(next(keyiter))
				nextkey=next(keyiter,None)
			else:
				break
		self.path.FACTOR_SI_TO_UNIT.value=factorSiToUnit
		self.path.OFFSET_SI_TO_UNIT.value=offsetSiToUnit
		return nextkey

class ArrayType():
	path=None
	element=None
	typeoftype='default'
	elementtype=None
	def _getlen(self,keyiter):
		if next(keyiter) != '[':
			raise AssertionError('Invalid array, expected [')
		arraylen=intval(next(keyiter))
		if next(keyiter) != ']':
			raise AssertionError('Invalid array, expected ]')
		return arraylen
	def interpret(self,package,keyiter):
		# always create a datatype mappingset when types in package
		package.ELEMENTS.DATA_TYPE_MAPPING_SET['dataTypeMappingSet']
		nextkey=next(keyiter)
		if nextkey=='impl':
			self.typeoftype=nextkey
			self.elementtype=keyiter.next_ref()
			len=self._getlen(keyiter)
			name=shortName(next(keyiter))
			self.path=package.ELEMENTS.IMPLEMENTATION_DATA_TYPE[name]
			self.implpath = self.path
			self.element=self.path.SUB_ELEMENTS.IMPLEMENTATION_DATA_TYPE_ELEMENT[name]
			self.path.CATEGORY.value='ARRAY'
			self.element.ARRAY_SIZE.value=len
			self.element.ARRAY_SIZE_SEMANTICS.value='FIXED-SIZE'
		elif nextkey=='app':
			self.typeoftype=nextkey
			self.elementtype=keyiter.next_ref()
			len=self._getlen(keyiter)
			name=shortName(next(keyiter))
			self.path=package.ELEMENTS.APPLICATION_ARRAY_DATA_TYPE[name]
			self.path.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].SW_CALIBRATION_ACCESS.value='READ-ONLY'
			self.element=self.path.ELEMENT
			self.element.SHORT_NAME.value=name
			self.path.CATEGORY.value='ARRAY'
			self.element.ARRAY_SIZE_SEMANTICS.value='FIXED-SIZE'
			self.element.MAX_NUMBER_OF_ELEMENTS.value=len
		else:
			if nextkey=='default':
				nextkey=next(keyiter)
			self.elementtype=keyiter.current_ref()
			len=self._getlen(keyiter)
			name=shortName(next(keyiter))
			self.path=package.ELEMENTS.APPLICATION_ARRAY_DATA_TYPE[name]
			self.path.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].SW_CALIBRATION_ACCESS.value='READ-ONLY'
			self.element=self.path.ELEMENT
			self.element.SHORT_NAME.value=name
			self.path.CATEGORY.value='ARRAY'
			self.element.ARRAY_SIZE_SEMANTICS.value='FIXED-SIZE'
			self.element.MAX_NUMBER_OF_ELEMENTS.value=len
			self.implpath=package.AR_PACKAGES.AR_PACKAGE['ImplementationDataTypes'].ELEMENTS.IMPLEMENTATION_DATA_TYPE[name]
			self.implelement=self.implpath.SUB_ELEMENTS.IMPLEMENTATION_DATA_TYPE_ELEMENT[name]
			self.implpath.CATEGORY.value='ARRAY'
			self.implelement.ARRAY_SIZE.value=len
			self.implelement.ARRAY_SIZE_SEMANTICS.value='FIXED-SIZE'
			map=package.ELEMENTS.DATA_TYPE_MAPPING_SET['dataTypeMappingSet'].DATA_TYPE_MAPS.DATA_TYPE_MAP[-1]
			map.APPLICATION_DATA_TYPE_REF.dest=self.path
			map.IMPLEMENTATION_DATA_TYPE_REF.dest=self.implpath
		nextkey=next(keyiter,None)
		typeEmitter=None
		if self.typeoftype!='app' and nextkey=='typeEmitter' and typeEmitter is None:
			nextkey=next(keyiter,None)
			ASSERT_EQ(nextkey[0],'"')
			ASSERT_EQ(nextkey[-1],'"')
			typeEmitter=nextkey[1:-1]
			self.implpath.TYPE_EMITTER.value=typeEmitter
			nextkey=next(keyiter,None)
		return nextkey
	def complete(self,referencebases):
		reftype=self.elementtype.get_ref(referencebases)
		if self.typeoftype == 'impl':
			if reftype.type_name()=='IMPLEMENTATION_DATA_TYPE':
				self.element.CATEGORY.value='TYPE_REFERENCE'
				self.elementtype.set_ref(self.element.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].IMPLEMENTATION_DATA_TYPE_REF,referencebases)
			elif reftype.type_name()=='SW_BASE_TYPE':
				self.element.CATEGORY.value='VALUE'
				self.elementtype.set_ref(self.element.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].BASE_TYPE_REF,referencebases)
			else:
				raise AssertionError(f'Error: Implementation datatype array {self.path.name()} must have elements of BaseType or Implementationtype, not {reftype.type_name()}')
		elif self.typeoftype == 'app':
			self.element.CATEGORY.value='VALUE'
			self.elementtype.set_ref(self.element.TYPE_TREF,referencebases)
		else:
			self.element.CATEGORY.value='VALUE'
			self.elementtype.set_ref(self.element.TYPE_TREF,referencebases)
			reftype=referencebases.get('ImplementationDataTypes.'+self.elementtype.name)
			self.implelement.CATEGORY.value='TYPE_REFERENCE'
			self.implelement.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].IMPLEMENTATION_DATA_TYPE_REF.dest=reftype
		
		
class Type():
	package=None
	path=None
	implpath=None
	extend=None
	base=None
	typeclass=None
	typeoftype='default'
	constraint=None
	invalidValue=None
	encoding=None
	allowNaN=False
	unit=None
	def interpret(self,package,keyiter,typeclass):
		# always create a datatype mappingset when types in package
		package.ELEMENTS.DATA_TYPE_MAPPING_SET['dataTypeMappingSet']
		self.package=package
		category='VALUE'
		if typeclass=='boolean':
			self.min=0
			self.max=1
			typeclass='int'
			category='BOOLEAN'
		elif typeclass in ('real','fixed'):
			str2val=floatval
		else:
			str2val=intval
		self.typeclass=typeclass
		nextkey=next(keyiter)
		if nextkey=='impl':
			self.typeoftype=nextkey
			nextkey=next(keyiter)
			name=shortName(nextkey)
			if typeclass=='fixed':
#				raise AssertionError('Only allowed to have a compu method with a physical representation on application datatypes')
				print(f'Warning:Only allowed to have a compu method with a physical representation on application datatypes {package.abspath()}:{name}')
			self.path=package.ELEMENTS.IMPLEMENTATION_DATA_TYPE[name]
			self.implpath=self.path			
		elif nextkey=='app':
			self.typeoftype=nextkey
			nextkey=next(keyiter)
			name=shortName(nextkey)
			self.path=package.ELEMENTS.APPLICATION_PRIMITIVE_DATA_TYPE[name]
			self.path.CATEGORY.value=category
			self.path.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].SW_CALIBRATION_ACCESS.value='READ-ONLY'
			self.implpath=None
		else:
			if nextkey=='default':
				nextkey=next(keyiter)
			name=shortName(nextkey)
			self.path=package.ELEMENTS.APPLICATION_PRIMITIVE_DATA_TYPE[name]
			self.path.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].SW_CALIBRATION_ACCESS.value='READ-ONLY'
			self.path.CATEGORY.value='VALUE'
			self.implpath=package.AR_PACKAGES.AR_PACKAGE['ImplementationDataTypes'].ELEMENTS.IMPLEMENTATION_DATA_TYPE[name]
			self.implpath.CATEGORY.value='VALUE'
			map=package.ELEMENTS.DATA_TYPE_MAPPING_SET['dataTypeMappingSet'].DATA_TYPE_MAPS.DATA_TYPE_MAP[-1]
			map.APPLICATION_DATA_TYPE_REF.dest=self.path
			map.IMPLEMENTATION_DATA_TYPE_REF.dest=self.implpath
		
		nextkey=next(keyiter,None)
		compu=None
		slope=1.0
		bias=0.0
		min=None
		max=None
		typeEmitter=None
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
				self.extend=keyiter.next_ref()
				nextkey=next(keyiter,None)
			elif nextkey=='unit':
				self.unit=keyiter.next_ref()
				nextkey=next(keyiter,None)
			elif min is None and max is None and self.constraint is None and nextkey=='constraint':
				self.constraint=keyiter.next_ref()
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
			elif self.typeoftype!='app' and nextkey=='typeEmitter' and typeEmitter is None:
				nextkey=next(keyiter,None)
				ASSERT_EQ(nextkey[0],'"')
				ASSERT_EQ(nextkey[-1],'"')
				typeEmitter=nextkey[1:-1]
				self.implpath.TYPE_EMITTER.value=typeEmitter
				nextkey=next(keyiter,None)
			elif typeclass=='fixed' and nextkey=='slope':
				slope=floatval(next(keyiter))
				nextkey=next(keyiter,None)
			elif typeclass=='fixed' and nextkey=='bias':
				bias=floatval(next(keyiter))
				nextkey=next(keyiter,None)
			elif typeclass=='enum' and nextkey=='{':
				nextkey=next(keyiter)
				compu=package.ELEMENTS.COMPU_METHOD['COMPU_'+name]
				compu.CATEGORY.value='TEXTTABLE'
				scales=compu.COMPU_INTERNAL_TO_PHYS.COMPU_SCALES
				while True:
					scale=scales.COMPU_SCALE[-1]
					scale.COMPU_CONST.VT.value=shortName(nextkey)
					if next(keyiter)!='=':
						raise AssertionError('Expected =')
					val=intval(next(keyiter))
					scale.LOWER_LIMIT.value=val
					scale.LOWER_LIMIT.INTERVAL_TYPE='CLOSED'
					scale.UPPER_LIMIT.value=val
					scale.UPPER_LIMIT.INTERVAL_TYPE='CLOSED'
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
			if min is not None or max is not None:
				dc=package.ELEMENTS.DATA_CONSTR['DC_'+name]
				ic=dc.DATA_CONSTR_RULES.DATA_CONSTR_RULE[0].INTERNAL_CONSTRS
				if min is not None:
					ic.LOWER_LIMIT.value=min
					ic.LOWER_LIMIT.INTERVAL_TYPE=mintype.upper()
				if max is not None:
					ic.UPPER_LIMIT.value=max
					ic.UPPER_LIMIT.INTERVAL_TYPE=maxtype.upper()
		else:
			if min is not None or max is not None:
				dc=package.ELEMENTS.DATA_CONSTR['DC_'+name]
				pc=dc.DATA_CONSTR_RULES.DATA_CONSTR_RULE[0].PHYS_CONSTRS
				if min is not None:
					pc.LOWER_LIMIT.value=min
					pc.LOWER_LIMIT.INTERVAL_TYPE=mintype.upper()
				if max is not None:
					pc.UPPER_LIMIT.value=max
					pc.UPPER_LIMIT.INTERVAL_TYPE=maxtype.upper()
		if typeclass=='fixed':
			compu=package.ELEMENTS.COMPU_METHOD['COMPU_'+name]
			compu.CATEGORY.value='LINEAR'
			coeffs=compu.COMPU_INTERNAL_TO_PHYS.COMPU_SCALES.COMPU_SCALE[-1].COMPU_RATIONAL_COEFFS
			from fractions import Fraction
			f=Fraction.from_float(slope)
			num=coeffs.COMPU_NUMERATOR
			num.V[0].value=bias
			num.V[1].value=slope
			coeffs.COMPU_DENOMINATOR.V[0].value=1
		if compu is not None:
			self.path.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].COMPU_METHOD_REF.dest=compu
		if dc is not None:
			self.path.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].DATA_CONSTR_REF.dest=dc
		return nextkey
	def complete(self,referencebases):
		if self.extend is not None:
			if self.implpath is None:
				#typeref must be an impl type
				map=self.package.ELEMENTS.DATA_TYPE_MAPPING_SET['dataTypeMappingSet'].DATA_TYPE_MAPS.DATA_TYPE_MAP[-1]
				map.APPLICATION_DATA_TYPE_REF.dest=self.path
				self.extend.set_ref(map.IMPLEMENTATION_DATA_TYPE_REF,referencebases)
			elif type(self.extend.get_ref(referencebases))==autosar_r4p0.IMPLEMENTATION_DATA_TYPE:
				self.implpath.CATEGORY.value='TYPE_REFERENCE'
				self.extend.set_ref(self.implpath.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].IMPLEMENTATION_DATA_TYPE_REF,referencebases)
			else:
				self.implpath.CATEGORY.value='VALUE'
				self.extend.set_ref(self.implpath.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].BASE_TYPE_REF,referencebases)
		if self.constraint is not None:
			self.constraint.set_ref(self.path.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].DATA_CONSTR_REF,referencebases)
		compu=self.path.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].COMPU_METHOD_REF.dest
		if self.unit is not None:
			if not compu.isNone() and compu.UNIT_REF.isNone():
				self.unit.set_ref(compu.edit().UNIT_REF,referencebases)
			self.unit.set_ref(self.path.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].UNIT_REF,referencebases)
			constr=self.path.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].DATA_CONSTR_REF.dest
			if self.constraint is None and not constr.isNone():
				# autogenerated contraints, set unit
				for phys_constr in constr.DATA_CONSTR_RULES.DATA_CONSTR_RULE.PHYS_CONSTRS:
					self.unit.set_ref(phys_constr.edit().UNIT_REF,referencebases)

class DataConstraint():	
	def interpret(self,package,keyiter):
		dc=package.ELEMENTS.DATA_CONSTR[shortName(next(keyiter))].DATA_CONSTR_RULES.DATA_CONSTR_RULE[-1]
		ASSERT_EQ(next(keyiter),'{')
		nextkey=next(keyiter)
		while True:
			if nextkey!='rule':
				raise AssertionError('Unexpected content')
			nextkey=next(keyiter)
			if nextkey=='internal':
				ic=dc.INTERNAL_CONSTRS
				if next(keyiter)!='min':
					raise AssertionError('Unexpected content')
				ic.LOWER_LIMIT.value=intval(next(keyiter))
				ic.LOWER_LIMIT.INTERVAL_TYPE='CLOSED'
				if next(keyiter)!='max':
					raise AssertionError('Unexpected content')
				ic.UPPER_LIMIT.value=intval(next(keyiter))
				ic.UPPER_LIMIT.INTERVAL_TYPE='CLOSED'
			elif nextkey=='physical':
				pc=dc.PHYS_CONSTRS
				if next(keyiter)!='min':
					raise AssertionError('Unexpected content')
				pc.LOWER_LIMIT.value=floatval(next(keyiter))
				pc.LOWER_LIMIT.INTERVAL_TYPE='CLOSED'
				if next(keyiter)!='max':
					raise AssertionError('Unexpected content')
				pc.UPPER_LIMIT.value=floatval(next(keyiter))
				pc.UPPER_LIMIT.INTERVAL_TYPE='CLOSED'
			else:
				raise AssertionError('Invalid constraint')
			nextkey=next(keyiter)
			if nextkey=='}':
				break
		return next(keyiter,None)

class DataTypeMappingSet():
	def interpret(self,package,keyiter):
		self.path=package.ELEMENTS.DATA_TYPE_MAPPING_SET[shortName(next(keyiter))]
		self.mappings=[]
		ASSERT_EQ(next(keyiter),'{')
		nextkey=next(keyiter)
		while nextkey!='}':
			ASSERT_EQ(nextkey,'map')
			impltype=ref(next(keyiter))
			applormode=ref(next(keyiter))
			self.mappings.append((impltype,applormode))
			nextkey=next(keyiter)
		return next(keyiter,None)
	def complete(self,referencebases):
		for impltype,applormode in self.mappings:
			impl=referencebases.get(impltype)
			if impl.type_name()!='IMPLEMENTATION_DATA_TYPE':
				raise AssertionError(f'Trying to create datatypemappingset {self.path.parent().name()} and map from {impltype} which is a {impl.type_name()} not an IMPLEMENTATION_DATA_TYPE')
			datatype=referencebases.get(applormode)
			if datatype.type_name() in self.path.type().DATA_TYPE_MAPS.DATA_TYPE_MAP.APPLICATION_DATA_TYPE_REF.dest_types():
				mapping=self.path.DATA_TYPE_MAPS.DATA_TYPE_MAP[-1]
				mapping.IMPLEMENTATION_DATA_TYPE_REF.dest=impl
				mapping.APPLICATION_DATA_TYPE_REF.dest=datatype
			elif datatype.type_name() in self.path.type().MODE_REQUEST_TYPE_MAPS.MODE_REQUEST_TYPE_MAP.MODE_GROUP_REF.dest_types():
				mapping=self.path.MODE_REQUEST_TYPE_MAPS.MODE_REQUEST_TYPE_MAP[-1]
				mapping.IMPLEMENTATION_DATA_TYPE_REF.dest=impl
				mapping.MODE_GROUP_REF.dest=datatype
			else:
				raise AssertionError(f'Trying to create datatypemappingset {self.path.parent().name()} and map to {applormode} which is a {datatype.type_name()} not one of {self.path.type().DATA_TYPE_MAPS.DATA_TYPE_MAP.APPLICATION_DATA_TYPE_REF.dest_types()+self.path.type().MODE_REQUEST_TYPE_MAPS.MODE_REQUEST_TYPE_MAP.MODE_GROUP_REF.dest_types()}')
				
class Implementation():
	def interpret(self,package,keyiter):
		implementation=package.path.ELEMENTS.SWC_IMPLEMENTATION[shortName(next(keyiter))]
		ASSERT_EQ(next(keyiter),'for')
		package.refs2set.append(implementation.BEHAVIOR_REF,keyiter)
		nextkey=next(keyiter)
		if nextkey=='compiler':
			compiler=implementation.COMPILERS.COMPILER[shortName(next(keyiter))]
			ASSERT_EQ(next(keyiter),'vendor')
			nextkey=next(keyiter)
			ASSERT_EQ(nextkey[0],'"')
			ASSERT_EQ(nextkey[-1],'"')
			compiler.VENDOR.value=nextkey[1:-1]
			ASSERT_EQ(next(keyiter),'version')
			nextkey=next(keyiter)
			ASSERT_EQ(nextkey[0],'"')
			ASSERT_EQ(nextkey[-1],'"')
			compiler.VERSION.value=nextkey[1:-1]
			nextkey=next(keyiter)
		ASSERT_EQ(nextkey,'{')
		nextkey=next(keyiter)
		while nextkey != '}':
			if nextkey=='language':
				nextkey=next(keyiter)
				ASSERT_IN(nextkey,('c','cpp','java'))
				implementation.PROGRAMMING_LANGUAGE.value=nextkey.upper()
			elif nextkey=='codeDescriptor':
				nextkey=next(keyiter)
				ASSERT_EQ(nextkey[0],'"')
				ASSERT_EQ(nextkey[-1],'"')
				implementation.CODE_DESCRIPTORS.CODE[nextkey[1:-1]]
			elif nextkey=='requiredRTEVendor':
				nextkey=next(keyiter)
				ASSERT_EQ(nextkey[0],'"')
				ASSERT_EQ(nextkey[-1],'"')
				implementation.REQUIRED_RTE_VENDOR.value=nextkey[1:-1]
			elif nextkey=='codeGenerator':
				nextkey=next(keyiter)
				ASSERT_EQ(nextkey[0],'"')
				ASSERT_EQ(nextkey[-1],'"')
				implementation.USED_CODE_GENERATOR.value=nextkey[1:-1]
			elif nextkey=='swVersion':
				nextkey=next(keyiter)
				ASSERT_EQ(nextkey[0],'"')
				ASSERT_EQ(nextkey[-1],'"')
				implementation.SW_VERSION.value=nextkey[1:-1]
			elif nextkey=='vendorId':
				implementation.VENDOR_ID.value=intval(next(keyiter))
			else:
				ASSERT_EQ(0,1)
			nextkey=next(keyiter)
		return 	next(keyiter,None)


class ArPackage():
	path=None
	def __init__(self):
		self.refs2set=RefsToSet()
		self.refs2set_1=RefsToSet()
		self.referencebases=[]
		self.units=[]
		self.types=[]
		self.intbehaviors=[]
		self.dataTypeMappingSets=[]
		self.implementations=[]
		self.components=[]
	def interpret(self,package,keyiter):
		nextkey=ref(next(keyiter))
		self.referencebases.append(nextkey+'.*')
		for name in nextkey.split('.'):
			package=package.AR_PACKAGES.AR_PACKAGE[name]
		self.path=package
		nextkey=next(keyiter,None)
		while nextkey is not None:
			if nextkey == 'import':
				self.referencebases.append(ref(next(keyiter)))
				nextkey=next(keyiter,None)
			elif nextkey == 'component':
				component=Component()
				nextkey=component.interpret(self,keyiter)
				self.components.append(component)
			elif nextkey == 'internalBehavior':
				intbeh=InternalBehavior()
				self.intbehaviors.append(intbeh)
				intbeh.keyiter=keyiter.split()
				intbeh.keyiter.file=keyiter.file
				nextkey=intbeh.skip(keyiter)
			elif nextkey == 'interface':
				interface=Interface()
				nextkey=interface.interpret(self, keyiter)
			elif nextkey == 'unitDeclaration':
				unit=Unit()
				self.units.append(unit)
				nextkey=unit.interpret(self.path, keyiter)
			elif nextkey == 'array':
				datatype=ArrayType()
				self.types.append(datatype)
				nextkey=datatype.interpret(self.path, keyiter)
			elif nextkey in ('int','real','boolean','fixed','enum'):
				datatype=Type()
				self.types.append(datatype)
				nextkey=datatype.interpret(self.path, keyiter,nextkey)
			#elif typeclass=='record':
			elif nextkey=='modeGroup':
				modeGroup=self.path.ELEMENTS.MODE_DECLARATION_GROUP[shortName(next(keyiter))]
				nextkey=next(keyiter)
				initial=None
				if nextkey=='initial':
					initial=shortName(next(keyiter))
					nextkey=next(keyiter)
				modeGroup.CATEGORY.value='ALPHABETIC_ORDER'
				ASSERT_EQ(nextkey,'{')
				nextkey=next(keyiter)
				while True:
					mode=modeGroup.MODE_DECLARATIONS.MODE_DECLARATION[shortName(nextkey)]
					nextkey=next(keyiter)
					if nextkey=='=':
						mode.VALUE.value=intval(next(keyiter))
						nextkey=next(keyiter)
					if nextkey!=',':
						break
					nextkey=next(keyiter)
				ASSERT_EQ(nextkey,'}')
				if initial is not None:
					modeGroup.INITIAL_MODE_REF.dest=getattr(modeGroup._model,initial)
				nextkey=next(keyiter)
			elif nextkey == 'dataConstraint':
				dataConstraint=DataConstraint()
				nextkey=dataConstraint.interpret(self.path, keyiter)
			elif nextkey=='implementation':
				implementation=Implementation()
				nextkey=implementation.interpret(self, keyiter)
			elif nextkey=='dataTypeMappingSet':
				dataTypeMappingSet=DataTypeMappingSet()
				nextkey=dataTypeMappingSet.interpret(self.path, keyiter)
				self.dataTypeMappingSets.append(dataTypeMappingSet)
			else:
				return nextkey
	def create_bases(self):
		self.bases=Bases(self.referencebases)		
	def complete(self):
		self.refs2set.finish(self.bases)
		for dataTypeMappingSet in self.dataTypeMappingSets:
			dataTypeMappingSet.complete(self.bases)
		for component in self.components:
			component.complete(self.bases)

def LoadArtext(packagelist,filename,outfile):
	editor=autosar.edit(file=outfile)
	with open(filename) as file:
		keyiter=WordIterator(file)
		keyiter.file=filename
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
			raise AssertionError(f'Invalid end of file {filename}')
		except AssertionError as e:
			args=list(e.args)
			args[0]=f'Error: {e.args[0]} in file {filename} line {keyiter._lineidx} col {keyiter._curpos} {keyiter._buf}'
			e.args=tuple(args)
			raise
	
def FinishArtext(packagelist):
	for package in packagelist:
		package.create_bases()
		for typeref in package.types:
			typeref.complete(package.bases)
		package.types=None
		package.refs2set_1.finish(package.bases)
		package.refs2set_1=None
		for intbeh in package.intbehaviors:
			try:
				intbeh.interpret(package,intbeh.keyiter)
			except StopIteration as e:
				raise AssertionError(f'Error: Invalid end of file {intbeh.keyiter.file}')
			except Exception as e:
				args=list(e.args)
				args[0]=f'Error: {e.args[0]} in file {intbeh.keyiter.file} line {intbeh.keyiter._lineidx} col {intbeh.keyiter._curpos} {intbeh.keyiter._buf}'
				e.args=tuple(args)
				raise
				#raise AssertionError(f'Error: {e.args[0]} in file {intbeh.keyiter.file} line {intbeh.keyiter._lineidx} col {intbeh.keyiter._curpos} {intbeh.keyiter._buf}')
		package.intbehaviors=None

	for package in packagelist:
		package.complete()
	package=None
	try:
		for value in Value._values:
			value.complete()
	except StopIteration as e:
		raise AssertionError('Error: Invalid end of file')
	except AssertionError as e:
		args=list(e.args)
		args[0]=f'Error: {e.args[0]} in file {value._keyiter.file} line {value._keyiter._lineidx} col {value._keyiter._curpos} {value._keyiter._buf}'
		e.args=tuple(args)
		raise


def main(argv):
	_parser = argparse.ArgumentParser(description='ARTEXT compiler from AutoMAT')
	_parser.add_argument('-o', '--outputFile', nargs='?', help='file to save merged model to, default files with extension replaced to arxml are created', default=None)
	_parser.add_argument('-d', '--outputDir', nargs='?', help='directory for saved files. Ignored if ouputFile set', default=None)
	_parser.add_argument('files', nargs=argparse.REMAINDER, help='artext files to load', default=[]) # , type=argparse.FileType('r')
	_args = _parser.parse_args(argv)

	packagelist=ModelList()
	try:
		for file in _args.files:
			if _args.outputFile is None:
				if _args.outputDir is not None:
					outfile=_args.outputDir+'/'+os.path.basename(file).rsplit('.',1)[0]+'.arxml'
				else:
					outfile=file.rsplit('.',1)[0]+'.arxml'
			else:
				outfile=_args.outputFile
			LoadArtext(packagelist,file,outfile)
		FinishArtext(packagelist)
	except AssertionError as e:
		import traceback
		vprint(traceback.format_exc())
		sys.stderr.write('\n'+e.args[0]+'\n')
		return 1

	autosar.edit().save()
	vprint('done')
