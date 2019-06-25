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
from AUTOSAR import AUTOSAR_
import AutoMAT

def NoAction(m):
	pass

mode=None

class ValidationException(Exception):
	pass
def validate(a,fault):
	if not a:
		raise ValidationException(fault)

def init_modelist(modelist):
	modelist.append((r'//[^\n]*', NoAction))
	modelist.append((r'/\*.*?\*/', NoAction))

class _PackageBase():
	_prev_mode=None
	_name=None
	_names=None
	_modes=None
	def __init__(self,name):
		self._name=name
		self._names=set()
		self._modes=list()
		init_modelist(self._modes)
		global mode
		self._prev_mode=mode
		mode=self._modes
	def add_name(self,name):
		if name in self._names:
			raise ValidationException(f'Error: name {name} is not unique')
		self._names.add(name)
	def done(self):
		global mode
		mode=self._prev_mode
		
class Package(_PackageBase):
	class Behaviour(_PackageBase):
		class Runnable(_PackageBase):
			_symbol=None
			_concurrent=False
			_operationInvokedEvents=None
			_dataSendPoints=None
			_paramAccesss=None
			_timingEvents=None
			def _operationInvokedEvent(self,m):
				self._operationInvokedEvents.append((m.group(1),m.group(2),m.group(4)))
			def _dataSendPoint(self,m):
				self._dataSendPoints.append((m.group(1),m.group(2)))
			def _paramAccess(self,m):
				self._paramAccesss.append((m.group(1),m.group(2)))
			def _timingEvent(self,m):
				self._timingEvents.append((m.group(1),m.group(5)))
			def _exit(self,m):
				self.done()
			def _Symbol(self,m):
				if self._symbol is not None:
					raise ValidationException(f'Error: Symbol defined twize for runnable')
				self._symbol=m.group(1)
			def __init__(self,m):
				_PackageBase.__init__(self, m.group(2))
				self._concurrent=m.group(1).__len__() == 0
				self._operationInvokedEvents=list()
				self._dataSendPoints=list()
				self._paramAccesss=list()
				self._timingEvents=list()
				self._modes.append((r'}', self._exit))
				self._modes.append((r'symbol\s+"([a-zA-Z_][a-zA-Z0-9_]*)"', self._Symbol))
				self._modes.append((r'operationInvokedEvent\s+\^?([a-zA-Z_][a-zA-Z0-9_]*)\.\^?([a-zA-Z_][a-zA-Z0-9_]*|\*)(\s+as\s+\^?([a-zA-Z_][a-zA-Z0-9_]*))?', self._operationInvokedEvent))
				self._modes.append((r'dataSendPoint\s+\^?([a-zA-Z_][a-zA-Z0-9_]*)\.\^?([a-zA-Z_][a-zA-Z0-9_]*|\*)', self._dataSendPoint))
				self._modes.append((r'paramAccess\s+\^?([a-zA-Z_][a-zA-Z0-9_]*)(\s+as\s+\^?([a-zA-Z_][a-zA-Z0-9_]*))?', self._paramAccess))
				self._modes.append((r'timingEvent\s+(\d+(\.\d+(e-?\d+)?)?)(\s+as\s+\^?([a-zA-Z_][a-zA-Z0-9_]*))?', self._timingEvent))
		_path=None
		_runnables=None
		_sharedParams=None
		def _runnable(self,m):
			self.add_name(m.group(2))
			self._runnables.append(self.Runnable(m))
		def _sharedParam(self,m):
			self.add_name(m.group(3))
			self._sharedParams.append((m.group(1),m.group(3),m.group(5)))
				
		def _exit(self,m):
			self.done()
			#self._runnables.append(self.Runnable(m))
		def __init__(self,m):
			_PackageBase.__init__(self, m.group(2))
			self._runnables=list()
			self._sharedParams=list()
			self._type=m.group(1)
			self._modes.append((r'}', self._exit))
			self._modes.append((r'runnable\s+(concurrent\s+|)\^?([a-zA-Z_][a-zA-Z0-9_]*)\s+\[(\d+(\.\d+(e-?\d+)?)?)\]\s*{', self._runnable))
			self._modes.append((r'sharedParam\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)\s+\^?([a-zA-Z_][a-zA-Z0-9_]*)(\s+initValue\s*(true|false|-?\d+|:[a-zA-Z_][a-zA-Z0-9_]*|{.*?}))?', self._sharedParam))
	class Component(_PackageBase):
		_type=None
		_ports=None
		_within_ports=None
		def _enter_ports(self,m):
			if self._within_ports:
				print(f'Error: entering ports while ports alreay entered {linenbr} col {charnbr}: {m.string}')
			else:
				self._within_ports=True
				self._modes.pop()
				self._modes.append((r'server\s+\^?([a-zA-Z_][a-zA-Z0-9_]*)\s+provides\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)', self._server))
				self._modes.append((r'client\s+\^?([a-zA-Z_][a-zA-Z0-9_]*)\s+requires\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)', self._client))
				self._modes.append((r'serverClient\s+\^?([a-zA-Z_][a-zA-Z0-9_]*)\s+provides\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)', self._serverClient))
				self._modes.append((r'sender\s+\^?([a-zA-Z_][a-zA-Z0-9_]*)\s+provides\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)', self._sender))
				self._modes.append((r'receiver\s+\^?([a-zA-Z_][a-zA-Z0-9_]*)\s+provides\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)', self._receiver))
				self._modes.append((r'senderReceiver\s+\^?([a-zA-Z_][a-zA-Z0-9_]*)\s+provides\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)', self._senderReceiver))
		def _exit(self,m):
			if self._within_ports:
				self._within_ports=False
				self._modes.pop(6)
			else:
				self.done()
		def _server(self,m):
			self.add_name(m.group(1))
		def _client(self,m):
			self.add_name(m.group(1))
		def _serverClient(self,m):
			self.add_name(m.group(1))
		def _sender(self,m):
			self.add_name(m.group(1))
		def _receiver(self,m):
			self.add_name(m.group(1))
		def _senderReceiver(self,m):
			self.add_name(m.group(1))
		def __init__(self,m):
			_PackageBase.__init__(self, m.group(2))
			self._type=m.group(1)
			self._modes.append((r'}', self._exit))
			self._modes.append((r'ports\s*{', self._enter_ports))
	class Interface(_PackageBase):
		class Operation(_PackageBase):
			_args=None
			_errors=None
			_args=None
			def _exit(self,m):
				self.done()
			def _arg(self,m):
				self.add_name(m.group(4))
				self._args.append((m.group(1),m.group(2).split('.'),m.group(4),m.group(6)))
			def __init__(self,m):
				_PackageBase.__init__(self, m.group(1))
				if m.group(2) is not None:
					self._errors=re.split('\s*,\s*', m.group(3))
				self._modes.append((r'}', self._exit))
				self._args=list()
				self._modes.append((r'(inout|in|out)\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)\s+\^?([a-zA-Z_][a-zA-Z0-9_]*)(\s+policy\s+(useArgumentType|useArrayBaseType|useVoid))?', self._arg))
			_args=None
			_errors=None
			_args=None
			def _exit(self,m):
				self.done()
			def _arg(self,m):
				self.add_name(m.group(3))
				self._args.append(m.groups())
			def __init__(self,m):
				_PackageBase.__init__(self, m.group(1))
				if m.group(2) is not None:
					self._errors=re.split('\s*,\s*', m.group(3))
				self._modes.append((r'}', self._exit))
				self._args=list()
				self._modes.append((r'(inout|in|out)\s+\^?([a-zA-Z_][a-zA-Z0-9_]*)\s+\^?([a-zA-Z_][a-zA-Z0-9_]*)(\s+policy\s+(useArgumentType|useArrayBaseType|useVoid))?', self._arg))
		class DataElement(_PackageBase):
			_type=None
			_initValue=None
			_queued=False
			def _exit(self,m):
				self.done()
			def _arg(self,m):
				self.add_name(m.group(3))
				self._args.append(m.groups())
			def _Queued(self,m):
				self.queued=True
			def initVal(self,m):
				if self.initValue is not None:
					ValidationException('Init value already set')
				self.initValue=m.group(1)
			def __init__(self,m):
				_PackageBase.__init__(self, m.group(3))
				self._type=m.group(1)
				self._args=list()
				self._modes.append((r'queued', self._Queued))
				self._modes.append((r'initValue\s*(true|false|-?\d+|:[a-zA-Z_][a-zA-Z0-9_]*|{.*?})', self._initValue))
				self._modes.append((r'', self._exit))
		_type=None
		_service=False
		def _exit(self,m):
			self.done()
		def _error(self,m):
			self.add_name(m.group(1))
			nbr=int(m.group(2))
			if nbr < 1 or nbr > 63:
				ValidationException('Application errors are only allowed in range 1 to 63')
			self._errors.append((m.group(2),nbr))
		def _operation(self,m):
			self.add_name(m.group(1))
			self._operations.append(Package.Interface.Operation(m))
		def _dataElement(self,m):
			self.add_name(m.group(3))
			self._dataElements.append(Package.Interface.DataElement(m))
		def __init__(self,m):
			_PackageBase.__init__(self, m.group(3))
			self._type=m.group(1)
			self._service=m.group(1) is not None
			self._modes.append((r'}', self._exit))
			if self._type =='clientServer':
				self._errors=list()
				self._operations=list()
				self._modes.append((r'error\s+\^?([a-zA-Z_][a-zA-Z0-9_]*)\s+(\d+)', self._error))
				self._modes.append((r'operation\s+\^?([a-zA-Z_][a-zA-Z0-9_]*)(\s+possibleErrors\s+\^?([a-zA-Z_][a-zA-Z0-9_]*\s*(,\s*[a-zA-Z_][a-zA-Z0-9_]*\s*)*))?\s*{', self._operation))
			elif self._type == 'senderReceiver':
				self._dataElements=list()
				self._modes.append((r'data\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)\s+\^?([a-zA-Z_][a-zA-Z0-9_]*)', self._dataElement))
				
			else:
				raise ValidationException(f'no support implemented for {self._type}')
	class DataType(_PackageBase):
		_class=None
		_type=None
		_extends=None
		def _exit(self,m):
			self.done()
		def _Extends(self,m):
			self._extends=m.group(1)
		def _InvalidValue(self,m):
			self._invalidValue=m.group(1)
		def _Length(self,m):
			self.length=int(m.group(1))
		def _Constraint(self,m):
			self._constraint=m.group(1)
		def _Unit(self,m):
			self._unit=m.group(1)
		def _Encoding(self,m):
			self._encoding=m.group(1)
		def _BiasSlope(self,m):
			if m.group(1)=='bias':
				self._bias=float(m.group(2))
			else:
				self._slope=float(m.group(2))
		def _AllowNaN(self,m):
			self._allowNaN=True
		def _limit(self,m):
			if m.group(1)=='min':
				self._min=float(m.group(2))
				self.mintype=m.group(4)
			else:
				self._max=float(m.group(2))
				self.maxtype=m.group(4)
		def _EnumValue(self,m):
			if m.group(3) is not None:
				val=int(m.group(3),0)
			else:
				val=self._prevEnumVal+1
			self._enumVals.append((m.group(1),val))
			self._prevEnumVal=val
		def _LastEnumValue(self,m):
			self._EnumValue(m)
			self.done()
		def _EnumVals(self,m):
			self._modes.clear()
			init_modelist(self._modes)
			self._modes.append((r'\^?([a-zA-Z_][a-zA-Z0-9_]*)\s*(=\s*(-?(0x|0X|)\d+))?\s*,', self._EnumValue))
			self._modes.append((r'\^?([a-zA-Z_][a-zA-Z0-9_]*)\s*(=\s*(-?(0x|0X|)\d+))?\s*}', self._LastEnumValue))
			
		def __init__(self,m):
			_PackageBase.__init__(self, m.group(3))
			self._class=m.group(1)
			self._type=m.group(2)
			self._modes.append((r'extends\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)', self._Extends))
			if self._class =='record':
				raise ValidationException('Error:Not implemented type')
			elif self._class=='string':
				self._invalidValue=None
				self._modes.append((r'invalidValue\s+"(.*?)"', self._InvalidValue))
				self._length=None
				self._modes.append((r'length\s+(-?\d+)', self._Length))
				self._encoding=None
				self._modes.append((r'encoding\s+"(.*?)"', self._Encoding))
			elif self._class=='boolean':
				pass
			elif self._class=='real':
				self._min=None
				self._max=None
				self._mintype=None
				self._maxtype=None
				self._modes.append((r'(min|max)\s+(-?\d+\.\d+(e-?\d+)?|-?INF|NaN)\s+(closed|open|infinite)?', self._limit))
				self._constraint=None
				self._modes.append((r'constraint\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)', self._Constraint))
				self._allowNaN=False
				self._modes.append((r'allowNaN', self._AllowNaN))
				self._encoding=None
				self._modes.append((r'encoding\s+(single|double)', self._Encoding))
				self._unit=None
				self._modes.append((r'unit\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)', self._Unit))
				self._invalidValue=None
				self._modes.append((r'invalidValue\s+(-?\d+\.\d+(e-?\d+)?|-?INF|NaN)', self._InvalidValue))
			elif self._class=='fixed':
				self._modes.append((r'(min|max)\s+(-?\d+\.\d+(e-?\d+)?)\s+(closed|open|infinite)?', self._limit))
				self._constraint=None
				self._modes.append((r'constraint\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)', self._Constraint))
				self._bias=0.0
				self._slope=1.0
				self._modes.append((r'(bias|slope)\s+(-?\d+\.\d+(e-?\d+)?)', self._BiasSlope))
				self._unit=None
				self._modes.append((r'unit\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)', self._Unit))
				self._invalidValue=None
				self._modes.append((r'invalidValue\s+(-?\d+)', self._InvalidValue))
			elif self._class=='int':
				self._modes.append((r'(min|max)\s+(-?\d+)()\s+(closed|open|infinite)?', self._limit))
				self._constraint=None
				self._modes.append((r'constraint\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)', self._Constraint))
				self._unit=None
				self._modes.append((r'unit\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)', self._Unit))
				self._invalidValue=None
				self._modes.append((r'invalidValue\s+(-?\d+)', self._InvalidValue))
			elif self._class=='enum':
				self._modes.append((r'(min|max)\s+(-?\d+)()\s+(closed|open|infinite)?', self._limit))
				self._constraint=None
				self._modes.append((r'constraint\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)', self._Constraint))
				self._invalidValue=None
				self._modes.append((r'invalidValue\s+(-?\d+)', self._InvalidValue))
				self._enumVals=list()
				self._prevEnumVal=0
				self._modes.append((r'{', self._EnumVals))
				
			else:
				raise ValidationException(f'no support implemented for {self._type}')
			self._modes.append((r'', self._exit))
	class ArrayType(DataType):
		_class=None
		_type=None
		_elementType=None
		_size=0
		def _exit(self,m):
			self.done()
		def __init__(self,m):
			_PackageBase.__init__(self, m.group(5))
			self._class='array'
			self._type=m.group(1)
			self._elementType=m.group(2)
			self._size=int(m.group(4))
			self._modes.append((r'extends\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)', self._extends))
			self._modes.append((r'', self._exit))
	class DataConstraint(_PackageBase):
		_physical=None
		_internal=None
		def _rule(self,m):
			if m.group(1) == 'internal':
				self._internal=((m.group(3),m.group(7)))
			else:
				self._physical=((m.group(3),m.group(7)))
		def _exit(self,m):
			self.done()
		def __init__(self,m):
			_PackageBase.__init__(self, m.group(1))
			self._modes.append((r'}', self._exit))
			self._modes.append((r'rule\s+(internal|physical)\s+(min\s+(-?\d+(\.\d+(e-?\d+)?)?)\s*)?(max\s+(-?\d+(\.\d+(e-?\d+)?)?)\s*)?', self._rule))
	class DataTypeMappingSet(_PackageBase):
		_maps=None
		def _map(self,m):
			self._maps.append((m.group(1),m.group(3)))
		def _exit(self,m):
			self.done()
		def __init__(self,m):
			_PackageBase.__init__(self, m.group(1))
			self._maps=list()
			self._modes.append((r'}', self._exit))
			self._modes.append((r'map\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)', self._map))
	class Implementation(_PackageBase):
		_requiredRTEVendor=None
		_swVersion=None
		_language=None
		_codeDescriptor=None
		_vendorId=None
		_codeGenerator=None
		_compiler=None
		def _RequiredRTEVendor(self,m):
			validate(self._requiredRTEVendor is None,'Error: value already set')
			self._requiredRTEVendor=m.group(1)
		def _SwVersion(self,m):
			validate(self._swVersion is None,'Error: value already set')
			self._swVersion=m.group(1)
		def _Language(self,m):
			validate(self._language is None,'Error: value already set')
			self._language=m.group(1)
		def _CodeDescriptor(self,m):
			validate(self._codeDescriptor is None,'Error: value already set')
			self._codeDescriptor=m.group(1)
		def _VendorId(self,m):
			validate(self._vendorId is None,'Error: value already set')
			self._vendorId=m.group(1)
		def _CodeGenerator(self,m):
			validate(self._codeGenerator is None,'Error: value already set')
			self._codeGenerator=m.group(1)
		def _Compiler(self,m):
			validate(self._compiler is None,'Error: value already set')
			self._compiler=m.group(1)
		def _exit(self,m):
			self.done()
		def __init__(self,m):
			_PackageBase.__init__(self, m.group(1))
			self._maps=list()
			self._modes.append((r'}', self._exit))
			self._modes.append((r'requiredRTEVendor\s+"(.+?)"', self._RequiredRTEVendor))
			self._modes.append((r'swVersion\s+"(.+?)"', self._SwVersion))
			self._modes.append((r'language\s+(c|java|cpp)', self._Language))
			self._modes.append((r'codeDescriptor\s+"(.+?)"', self._CodeDescriptor))
			self._modes.append((r'vendorId\s+(\d+)', self._VendorId))
			self._modes.append((r'codeGenerator\s+"(.+?)"', self._CodeGenerator))
			self._modes.append((r'compiler\s+([a-zA-Z0-9_]*)', self._Compiler))
	_imports=None
	_importbases=None
	_components=None
	_behaviours=None
	_interfaces=None
	_dataTypes=None
	_dataConstraints=None
	_dataTypeMappingSets=None
	def _import(self,m):
		self._imports.append(m.group(1).split('.'))
	def _import_base(self,m):
		self._imports.append(m.group(1).split('.'))
	def _component(self,m):
		self.add_name(m.group(2))
		self._components.append(Package.Component(m))
	def _behaviour(self,m):
		self._behaviours.append(Package.Behaviour(m))
	def _interface(self,m):
		self.add_name(m.group(3))
		self.interfaces.append(Package.Interface(m))
	def _dataType(self,m):
		self.add_name(m.group(3))
		self._dataTypes.append(Package.DataType(m))
	def _arrayType(self,m):
		self.add_name(m.group(5))
		self._dataTypes.append(Package.ArrayType(m))
	def _dataConstraint(self,m):
		self.add_name(m.group(1))
		self._dataConstraints.append(Package.DataConstraint(m))
	def _dataTypeMappingSet(self,m):
		self.add_name(m.group(1))
		self._dataTypeMappingSets.append(Package.DataTypeMappingSet(m))
	def _implementation(self,m):
		self.add_name(m.group(1))
		self._implementations.append(Package.Implementation(m))
	def __init__(self,m):
		_PackageBase.__init__(self, m.group(1))
		self._imports=list()
		self._components=list()
		self._behaviours=list()
		self.interfaces=list()
		self._dataTypes=list()
		self._dataConstraints=list()
		self._dataTypeMappingSets=list()
		self._implementations=list()
		self._modes.append((r'import\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)\.\*', self._import_base))
		self._modes.append((r'import\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)', self._import))
		self._modes.append((r'component\s+(complexDeviceDriver|application|ecuAbstraction|param|sensorActuator|service)\s+\^?([a-zA-Z_][a-zA-Z0-9_]*)\s*{', self._component))
		self._modes.append((r'internalBehavior\s+(supportsMultipleInstantiation\s+)?\^?([a-zA-Z_][a-zA-Z0-9_]*)\s+for\s+\^?([a-zA-Z_][a-zA-Z0-9_]*)\s*{', self._behaviour))		
		self._modes.append((r'interface\s+(clientServer|senderReceiver|modeSwitch|param)\s+(service\s+)?\^?([a-zA-Z_][a-zA-Z0-9_]*)\s*{', self._interface))
		self._modes.append((r'(int|boolean|fixed|enum|real|string|record)\s+(app|impl)?\s*\^?([a-zA-Z_][a-zA-Z0-9_]*)', self._dataType))
		self._modes.append((r'array\s+(app|impl)?\s*\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)\[\s*(\d+)\s*\]\s+\^?([a-zA-Z_][a-zA-Z0-9_]*)', self._arrayType))
		self._modes.append((r'dataConstraint\s+\^?([a-zA-Z_][a-zA-Z0-9_]*)\s*{', self._dataConstraint))
		self._modes.append((r'dataTypeMappingSet\s+\^?([a-zA-Z_][a-zA-Z0-9_]*)\s*{', self._dataTypeMappingSet))
		self._modes.append((r'implementation\s+\^?([a-zA-Z_][a-zA-Z0-9_]*)\s+for\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)\s*{', self._implementation))
	def create1(self,asr):
		for sub in re.split(r'\.\^?',self._name):
			try:
				asr.create_AR_PACKAGES()
			finally:
				try:
					asr.AR_PACKAGES.create_AR_PACKAGE(SHORT_NAME=sub)
				finally:
					asr=getattr(asr,sub)
		#create components
		for component in self._components:
			pass

class ArtextRoot(_PackageBase):
	_packages=None
	def _Package(self,m):
		self._packages.append(Package(m))
	def __init__(self):
		_PackageBase.__init__(self, '')
		self._packages=list()
		self._modes.append((r'package\s+\^?([a-zA-Z_][a-zA-Z0-9_]*(\.[a-zA-Z_][a-zA-Z0-9_]*)*)', self._Package))
	def create1(self,asr):
		for p in self._packages:
			p.create1(asr)


def LoadArtext(filename):
	global mode
	root=ArtextRoot()
	mode=root._modes
	with open(filename) as file:
		line=file.read()
		linenbr=0
		if 1:
		#for linenbr,line in enumerate(file,1):
			#line=line.rstrip()
			charnbr=re.match(r'\s*', line,re.DOTALL|re.MULTILINE|re.ASCII).span()[1]
			while charnbr < len(line):
				try:
					start=charnbr
					for test in mode:
						m=re.match(test[0], line[charnbr:],re.DOTALL|re.MULTILINE|re.ASCII)
						if m is not None:
							test[1](m)
							charnbr+=m.span()[1]
							charnbr+=re.match(r'\s*', line[charnbr:],re.DOTALL|re.MULTILINE|re.ASCII).span()[1]
							break
					else:
						raise ValidationException('Error: Unrecongnized content')
				except ValidationException as e:
					linenbr=line[0:charnbr].count('\n')+1
					lastnl=line[:charnbr].rfind('\n')
					if lastnl > 0:
						col=charnbr-(lastnl+1)
					else:
						col=charnbr
					print(f'{e.__str__()} at line {linenbr} col {col}: "{line[charnbr:].split(chr(10))[0]}"')
					return
				except Exception as e:
					raise e
	print('done')
	
	AutoMAT._typedictionary={}
	
	base=AUTOSAR_.Factory()
	base._subs={}
	base._parent=None
	base._file=filename
	asr=AutoMAT._model(base)
	root.create1(asr)
	
LoadArtext('../Application_Code_files/SWU_EPOS_GTM/src/EPOS_swc.swcd')	