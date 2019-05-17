from AutoMAT import *
from enum import Enum
from collections import defaultdict, OrderedDict
import csv
import sys,os
sys.path.append(os.path.abspath('.'))
import helpers.rtehelper
from importlib import reload
reload(helpers.rtehelper)
from helpers.rtehelper import *

# and finally get the conf
EcucValueCollection = autosar.BSW_pkg.AQ_E41
extract = EcucValueCollection.ECU_EXTRACT_REF.dest()
rte = EcucValueCollection.ECUC_VALUES.ECUC_MODULE_CONFIGURATION_VALUES_REF_CONDITIONAL.ECUC_MODULE_CONFIGURATION_VALUES_REF.dest().next(lambda self:self.name()=='Rte').conf()
rootcomposition = extract.ROOT_SOFTWARE_COMPOSITIONS.ROOT_SW_COMPOSITION_PROTOTYPE[0]


class CWriter():
	_indent = None
	_filename = None
	_content=None
	def __init__(self, filename):
		self._indent=''
		self._filename = filename
		self._content=''
		print('opened file ' + filename + ' for write')
	
	def __lshift__(self, val):
		print(self._indent + val)
		self._content+=self._indent + val+'\n'
		return self
	
	def inc(self):
		self._indent+='    '
	
	def dec(self):
		self.indent=self.indent[:-4]
	
	def close(self):
		with open('Rte/'+self._filename,'w') as f:
			f.write(self._content)
		print(f'file {self._filename} closed')

# get all types
# get all tasks
# get all calibrations
# get all globals
# per swc instance:
# get client calls
# get send receive
# get events

class _Rte_type_h():
	_handledtypes = None
	_rte_types_includes = None
	_typedefs = None
	_pimtypes = None
	def __init__(self):
		self._handledtypes = set()
		self._rte_types_includes = {}
		self._typedefs = OrderedDict()
		self._pimtypes = ''
	
		impltypes = {}
		for impltype in typedictionary['IMPLEMENTATION-DATA-TYPE']:
			impltypes[impltype.name()] = impltype
		
		for name,impltype in impltypes.items():
			try:
				deps = []
				props = impltype.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0]
				if not impltype.TYPE_EMITTER.value().isNone() and impltype.TYPE_EMITTER.value() != 'RTE':
					self._rte_types_includes[impltype.TYPE_EMITTER.value()] = f'#include "{impltype.TYPE_EMITTER.value()}"'
					self._handledtypes.add(name)
					continue
				elif impltype.CATEGORY.value() == 'VALUE':
					if not props.BASE_TYPE_REF.dest().NATIVE_DECLARATION.value().isNone():
						res = f'typedef {props.BASE_TYPE_REF.dest().NATIVE_DECLARATION.value()} {name};'
					else:
						#type should be emitted in this case
						self._handledtypes.add(name)
						continue
				elif impltype.CATEGORY.value() == 'TYPE_REFERENCE':
					# redefinition type
					typename = props.IMPLEMENTATION_DATA_TYPE_REF.dest().name()
					res = f'typedef {typename} {name};'
					deps.append(typename)
				elif impltype.CATEGORY.value() == 'ARRAY':
					impltypeelem = impltype.SUB_ELEMENTS.IMPLEMENTATION_DATA_TYPE_ELEMENT[-1]
					props = impltypeelem.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0]
					if impltypeelem.CATEGORY.value() == 'VALUE':
						typename = props.BASE_TYPE_REF.dest().NATIVE_DECLARATION.value()
					elif impltypeelem.CATEGORY.value() == 'TYPE_REFERENCE':
						typename = props.IMPLEMENTATION_DATA_TYPE_REF.dest().name()
						deps.append(typename)
					else:
						raise 'not supported'
					res = f'''typedef {typename} {name}'''
					for dim in impltype.SUB_ELEMENTS.IMPLEMENTATION_DATA_TYPE_ELEMENT:
						res += f'[{dim.ARRAY_SIZE.value()}]'
					res += ';'
				else:
					raise 'not supported'
				#print(res)
			except:
				print(f'Failed to include implementationtype {name}')
				continue
			self._typedefs[name] = (res,deps)

	def AddPimType(self, pimtype):
		self._pimtypes += pimtype + '\n'
		
	def Write_Rte_type(self):
		c = CWriter('Rte_type.h')
		c << '''#ifndef RTE_TYPE_H
#define RTE_TYPE_H

#include "Rte.h"'''
		for h in self._rte_types_includes:
			c << '#include "'+h+'"'
		c << ''
		numfailed=0
		while len(self._typedefs) > 0:
			try:
				name,(val,deps) = self._typedefs.popitem(last=False)
				for dep in deps:
					if dep.isNone():
						print(f'error: implementation dependency for {name} missing')
					elif dep not in self._handledtypes:
						numfailed+=1
						self._typedefs[name] = (val,deps)
						raise Exception('wait with type until deps generated')
				c << val
				self._handledtypes.add(name)
				numfailed=0
			except Exception as ignore:
				# this is expected, generate the type when all deps are generated
				if numfailed>=len(self._typedefs):
					#cannot generate the last types
					print('circular dependencies makes it impossible to generate all types')
					break
		c << self._pimtypes
		c << '''
#endif // RTE_TYPE_H
'''
		c.close()

Rte_type_h = _Rte_type_h()

class Rte_CSV_h():
	class Instance():
		class DataElement():
			_dataelementref=None
			_type=None
			_compu=None
			#_initval=None
			_rxcomspec=None
			_txcomspec=None
			_runnables=None
			_storeLocal=None
			_buf_name=None
			def __init__(self, dataelement,port,behavior,instance):
				self._dataelementref=[]
				self._type=TYPE(dataelement.TYPE_TREF.dest(),behavior)
				self._runnables=defaultdict(list)
				self._storeLocal=False
				self._buf_name=f'Rte_{instance.name()}_{port.name()}_{dataelement.name()}'
				if port.type_name() == 'R-PORT-PROTOTYPE':
					if not port.REQUIRED_COM_SPECS.isNone():
						self._rxcomspec=dataelement.references().enclosing_container().next(lambda self:self.enclosing_container() == port.REQUIRED_COM_SPECS)
				else:
					if not port.PROVIDED_COM_SPECS.isNone():
						self._txcomspec=dataelement.references().enclosing_container().next(lambda self:self.enclosing_container() == port.PROVIDED_COM_SPECS)
		class CSOperation():
			_dataelementref=None
			_operation=None
			_port=None
			_runnables=None
			_assync=False
			def __init__(self,operation,port):
				self._dataelementref=[]
				self._operation=operation
				self._port=port
				self._runnables=[]
		class Mode():
			_dataelementref=None
			_modeGroup=None
			_port=None
			_runnables=None
			def __init__(self,modeGroup,port):
				self._dataelementref=[]
				self._modeGroup=modeGroup
				self._port=port
				self._runnables=defaultdict(ModelList)
			
		class Runnable():
			_runnable=None
			_taskMappings=None
			def __init__(self,runnable,mappings):
				self._runnable=runnable
				self._taskMappings=mappings
			
		_behavior=None
		_rxdataelements=None
		_txdataelements=None
		_clients=None
		_servers=None
		_runnables=None
		def _set_dataref(self,dataref,dataelements,runnable,accesstype,beh,instace):
			id=(dataref.PORT_PROTOTYPE_REF.dest(),dataref.TARGET_DATA_PROTOTYPE_REF.dest())
			dataelement = dataelements.setdefault(id,self.DataElement(dataref.TARGET_DATA_PROTOTYPE_REF.dest(),dataref.PORT_PROTOTYPE_REF.dest(),beh,instace))
			dataelement._runnables[accesstype].append(runnable)
		def _set_operationref(self,operationref,operations,runnable,accesstype):
			id=(operationref.CONTEXT_R_PORT_REF.dest(),operationref.TARGET_REQUIRED_OPERATION_REF.dest())
			operation = operations.setdefault(id,self.CSOperation(operationref.TARGET_REQUIRED_OPERATION_REF.dest(),operationref.CONTEXT_R_PORT_REF.dest()))
			operation._runnables.append(runnable)
			operation._assync = accesstype == 'ASYNCHRONOUS_SERVER_CALL_POINT'
			
		def __init__(self,instace,beh):
			rteSwComponentInstace=rte.RteSwComponentInstances.next(lambda self:self.RteSoftwareComponentInstanceRef.dest()==instace)
			self._behavior=beh
			runnables=beh.RUNNABLES.RUNNABLE_ENTITY#.select(lambda self:beh.EVENTS in self.references().parent().enclosing_container())
			self._runnables={}
			self._rxdataelements={}
			self._txdataelements={}
			self._clients={}
			self._servers={}
			self._modes={}
			self._rxmodes={}
			for runnable in runnables:
				events=runnable.references().parent().select(lambda self:self.enclosing_container() == beh.EVENTS)
				mappings=rteSwComponentInstace.RteEventToTaskMappings.select(lambda self:self.RteEventRef.dest() in events)
				runnableObj=self._runnables.setdefault(runnable,self.Runnable(runnable,mappings))
				for dataref in runnable.DATA_RECEIVE_POINT_BY_VALUES.VARIABLE_ACCESS.ACCESSED_VARIABLE.AUTOSAR_VARIABLE_IREF:
					self._set_dataref(dataref,self._rxdataelements,runnableObj,'DATA_RECEIVE_POINT_BY_VALUES',beh,instace)
				for dataref in runnable.DATA_RECEIVE_POINT_BY_ARGUMENTS.VARIABLE_ACCESS.ACCESSED_VARIABLE.AUTOSAR_VARIABLE_IREF:
					self._set_dataref(dataref,self._rxdataelements,runnableObj,'DATA_RECEIVE_POINT_BY_ARGUMENTS',beh,instace)
				for dataref in runnable.DATA_READ_ACCESSS.VARIABLE_ACCESS.ACCESSED_VARIABLE.AUTOSAR_VARIABLE_IREF:
					self._set_dataref(dataref,self._rxdataelements,runnableObj,'DATA_READ_ACCESSS',beh,instace)
				for dataref in runnable.DATA_SEND_POINTS.VARIABLE_ACCESS.ACCESSED_VARIABLE.AUTOSAR_VARIABLE_IREF:
					self._set_dataref(dataref,self._txdataelements,runnableObj,'DATA_SEND_POINTS',beh,instace)
				for dataref in runnable.DATA_WRITE_ACCESSS.VARIABLE_ACCESS.ACCESSED_VARIABLE.AUTOSAR_VARIABLE_IREF:
					self._set_dataref(dataref,self._txdataelements,runnableObj,'DATA_WRITE_ACCESSS',beh,instace)
				for operationref in runnable.SERVER_CALL_POINTS.SYNCHRONOUS_SERVER_CALL_POINT.OPERATION_IREF:
					self._set_operationref(operationref,self._clients,runnableObj,'SYNCHRONOUS_SERVER_CALL_POINT')
				for operationref in runnable.SERVER_CALL_POINTS.ASYNCHRONOUS_SERVER_CALL_POINT.OPERATION_IREF:
					self._set_operationref(operationref,self._clients,runnableObj,'ASYNCHRONOUS_SERVER_CALL_POINT')
				for operationref in beh.EVENTS.OPERATION_INVOKED_EVENT.OPERATION_IREF.select(lambda self:self.parent().START_ON_EVENT_REF.dest() == runnable):
					id=(operationref.CONTEXT_P_PORT_REF.dest(),operationref.TARGET_PROVIDED_OPERATION_REF.dest())
					server = self._servers.setdefault(id,self.CSOperation(operationref.TARGET_PROVIDED_OPERATION_REF.dest(),operationref.CONTEXT_P_PORT_REF.dest()))
					#event=operationref.parent()
					server._runnables.append(runnableObj)
				for moderef in beh.EVENTS.SWC_MODE_SWITCH_EVENT.MODE_IREFS.MODE_IREF.select(lambda self:self.parent().START_ON_EVENT_REF.dest() == runnable):
					id=(moderef.CONTEXT_PORT_REF.dest(),moderef.CONTEXT_MODE_DECLARATION_GROUP_PROTOTYPE_REF.dest())
					mode = self._rxmodes.setdefault(id,self.Mode(moderef.CONTEXT_MODE_DECLARATION_GROUP_PROTOTYPE_REF.dest(),moderef.CONTEXT_PORT_REF.dest()))
					#event=moderef.parent()
					mode._runnables[(moderef.parent().ACTIVATION.value(),moderef.TARGET_MODE_DECLARATION_REF.dest())].append(runnableObj)
				for modegroupref in runnable.MODE_SWITCH_POINTS.MODE_SWITCH_POINT.MODE_GROUP_IREF:
					id=(modegroupref.CONTEXT_P_PORT_REF.dest(),modegroupref.TARGET_MODE_GROUP_REF.dest())
					mode = self._modes.setdefault(id,self.Mode(modegroupref.TARGET_MODE_GROUP_REF.dest(),modegroupref.CONTEXT_P_PORT_REF.dest()))
					mode._runnables['MODE_SWITCH_POINT'].append(runnableObj)
				for modegroupref in runnable.MODE_ACCESS_POINTS.MODE_ACCESS_POINT.MODE_GROUP_IREF.R_MODE_GROUP_IN_ATOMIC_SWC_INSTANCE_REF:
					id=(modegroupref.CONTEXT_R_PORT_REF.dest(),modegroupref.TARGET_MODE_GROUP_REF.dest())
					mode = self._rxmodes.setdefault(id,self.Mode(modegroupref.TARGET_MODE_GROUP_REF.dest(),modegroupref.CONTEXT_R_PORT_REF.dest()))
					mode._runnables['MODE_ACCESS_POINT'].append(runnableObj)
				for modegroupref in runnable.MODE_ACCESS_POINTS.MODE_ACCESS_POINT.MODE_GROUP_IREF.P_MODE_GROUP_IN_ATOMIC_SWC_INSTANCE_REF:
					id=(modegroupref.CONTEXT_P_PORT_REF.dest(),modegroupref.TARGET_MODE_GROUP_REF.dest())
					mode = self._modes.setdefault(id,self.Mode(modegroupref.TARGET_MODE_GROUP_REF.dest(),modegroupref.CONTEXT_P_PORT_REF.dest()))
					mode._runnables['MODE_ACCESS_POINT'].append(runnableObj)
				
	_csv = None
	_instances=None
	_internal_behavior=None
	def __init__(self, csv):
		self._csv = csv
		self._instances={}
	def add(self,instance, behavior):
		instanceObj = self._instances[instance]=self.Instance(instance,behavior)
		self._internal_behavior=behavior
	def Write_Rte_SWC_type_h(self):
		c = CWriter(f'Rte_{self._csv.name()}_type.h')
		c << f'''#ifndef RTE_{self._csv.name().upper()}_type_H
#define RTE_{self._csv.name().upper()}_H

#include "Rte_Type.h"

'''
		refs=ReferencedObjects(self._internal_behavior)
		scales={}
		for scale in (refs['APPLICATION-PRIMITIVE-DATA-TYPE'] + refs['IMPLEMENTATION-DATA-TYPE']).SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL.COMPU_METHOD_REF.dest().select(lambda e:e.CATEGORY.value() == 'TEXTTABLE').COMPU_INTERNAL_TO_PHYS.COMPU_SCALES.COMPU_SCALE:
			if not scale.SYMBOL.isNone():
				name = scale.SYMBOL.value()
			elif not scale.COMPU_CONST.VT.isNone():
				name = scale.COMPU_CONST.VT.value()
			elif not scale.SHORT_LABEL.isNone():
				name = scale.SHORT_LABEL.value()
			else:
				continue
			if scale.LOWER_LIMIT.value() != scale.UPPER_LIMIT.value():
				continue
			scales[name] = scale.LOWER_LIMIT.value()
		for name, val in scales.items():
			c << f'#ifndef {name}'
			c << f'#define {name} {val}\n#endif // {name}'
		c << f'''
#endif // RTE_{self._csv.name().upper()}_type_H
'''
		c.close()
		
	def Write_Rte_SWC_h(self):
		c = CWriter(f'Rte_{self._csv.name()}.h')
		c << f'''#ifndef RTE_{self._csv.name().upper()}_H
#define RTE_{self._csv.name().upper()}_H

#ifdef RTE_APPLICATION_HEADER_FILE
#error Multiple application header files included.
#endif // RTE_APPLICATION_HEADER_FILE
#define RTE_APPLICATION_HEADER_FILE

#ifdef __cplusplus
extern "C" {{
#endif

#include "Rte_{self._csv.name()}_type.h"'''
		used_runnables = self._internal_behavior.RUNNABLES.RUNNABLE_ENTITY
		res = ''
		for i,runnable in enumerate(used_runnables.name()):
			if i == 0:
				res = f'#if  !defined(RTE_RUNNABLEAPI_{runnable})'
			else:
				res += f' && !defined(RTE_RUNNABLEAPI_{runnable})'
			if i == len(used_runnables)-1:
				res += '''
	#define RTE_RUNNABLEAPI
#else
	#undef RTE_APPLICATION_HEADER_FILE
#endif
'''
		c << res
		
		#application data types
		c << '// define all used application data types'
		for map in self._internal_behavior.DATA_TYPE_MAPPING_REFS.DATA_TYPE_MAPPING_REF.dest().DATA_TYPE_MAPS.DATA_TYPE_MAP:
			if map.APPLICATION_DATA_TYPE_REF.dest_name() != map.IMPLEMENTATION_DATA_TYPE_REF.dest_name():
				c << f'#define {map.APPLICATION_DATA_TYPE_REF.dest_name()} {map.IMPLEMENTATION_DATA_TYPE_REF.dest_name()}'

		c << '// Define all initial values'
		for port in self._csv.PORTS.P_PORT_PROTOTYPE:
			for initval in port.PROVIDED_COM_SPECS.NONQUEUED_SENDER_COM_SPEC.select(lambda self:self.DATA_ELEMENT_REF.dest().TYPE_TREF.dest().CATEGORY.value() == 'VALUE').INIT_VALUE:
				c << f'#define Rte_InitValue_{port.name()}_{initval.enclosing_container().DATA_ELEMENT_REF.dest().name()} {initval.CONSTANT_REFERENCE.CONSTANT_REF.dest().VALUE_SPEC.NUMERICAL_VALUE_SPECIFICATION.VALUE.value()}' #<suffix>
		for port in self._csv.PORTS.R_PORT_PROTOTYPE:
			for initval in port.REQUIRED_COM_SPECS.NONQUEUED_RECEIVER_COM_SPEC.select(lambda self:self.DATA_ELEMENT_REF.dest().TYPE_TREF.dest().CATEGORY.value() == 'VALUE').INIT_VALUE:
				c << f'#define Rte_InitValue_{port.name()}_{initval.enclosing_container().DATA_ELEMENT_REF.dest().name()} {initval.CONSTANT_REFERENCE.CONSTANT_REF.dest().VALUE_SPEC.NUMERICAL_VALUE_SPECIFICATION.VALUE.value()}' #<suffix>
		
		c << '// Define all PIM types'
		pimtypes = {}
		for pim in self._csv.INTERNAL_BEHAVIORS.SWC_INTERNAL_BEHAVIOR.PER_INSTANCE_MEMORYS.PER_INSTANCE_MEMORY:
			pimtypes[pim.TYPE.value()] = pim.TYPE_DEFINITION.value()
		for type,typedefinition in pimtypes.items():
			c << f'typedef Rte_PimType_{self._csv.name()}_{type} {type}'
			Rte_type_h.AddPimType(f'typedef {typedefinition} Rte_PimType_{self._csv.name()}_{type};')
		
		# read and write functions
		if self._internal_behavior.SUPPORTS_MULTIPLE_INSTANTIATION.value().toBool().default(0):
			runnables=set()
			for instance in self._instances.values():
				runnables.union(set(instance._runnables))
			for runnalbe in runnables:
				pass
		else:
			instanceobj,instance=self._instances.items().__iter__().__next__()
			
			for id, dataelement in instance._rxdataelements.items():
				runnables = ModelList(dataelement._runnables['DATA_RECEIVE_POINT_BY_VALUES'])._runnable
				if len(runnables) > 0:
					dataelement=instance._rxdataelements[id]
					res = RunnableApiOpen(runnables)
					res+=f'''static inline {dataelement._type.name()} Rte_DRead_{id[0].name()}_{id[1].name()}(void) {{
	extern {dataelement._type.name()} Rte_CDATA_{id[0].name()}_{id[1].name()};
	return Rte_CDATA_{id[0].name()}_{id[1].name()};
}}
'''
					res+=RunnableApiClose()
					c << res

			for id, dataelement in instance._rxdataelements.items():
				runnables = ModelList(dataelement._runnables['DATA_RECEIVE_POINT_BY_ARGUMENTS'])._runnable
				if len(runnables) > 0:
					res = RunnableApiOpen(runnables)
					res+=f'static inline Std_ReturnType Rte_Read_{id[0].name()}_{id[1].name()}({dataelement._type.name()} {"" if dataelement._type.isArray() else "*"}data) {{\n'
					if dataelement._dataelementref.__len__() == 0:
						#unconnected
						if dataelement._type.isArray():
							res+=f'\tmemcpy(data, ({dataelement._type.name()})Rte_InitValue_{id[0].name()}_{id[1].name()}, sizeof({dataelement._type.name()}));\n'
						else:
							res+=f'\t*data = ({dataelement._type.name()})Rte_InitValue_{id[0].name()}_{id[1].name()};\n'
						res+='\treturn RTE_E_UNCONNECTED;\n}\n'
					else:
						if dataelement._storeLocal:
							res+=f'\textern {dataelement._type.name()} {dataelement._buf_name};\n'
							if dataelement._type.isArray():
								res+=f'\tmemcpy(data, {dataelement._buf_name}, sizeof({dataelement._buf_name}));\n'
							else:
								res+=f'\t*data = {dataelement._buf_name};\n'
						else:
							res+=f'\textern {dataelement._dataelementref[0]._type.name()} {dataelement._dataelementref[0]._buf_name};\n'
							if dataelement._type.isArray():
								res+=f'\tmemcpy(data, {dataelement._dataelementref[0]._buf_name}, sizeof({dataelement._dataelementref[0]._buf_name}));\n'
							else:
								res+=f'\t*data = {dataelement._type.Scale(dataelement._dataelementref[0]._type,dataelement._dataelementref[0]._buf_name)};\n'
						res+='\treturn Rte_E_OK;\n}\n'
					res+=RunnableApiClose()
					c << res
				
			for id, dataelement in instance._txdataelements.items():
				runnables = ModelList(dataelement._runnables['DATA_SEND_POINTS'])._runnable
				if len(runnables) > 0:
					res = RunnableApiOpen(runnables)
					res+=f'static inline Std_ReturnType Rte_Write_{id[0].name()}_{id[1].name()}({dataelement._type.name()} {"*" if dataelement._type.isRecord() else ""}data) {{\n'
					if dataelement._storeLocal:
						res+=f'\textern {dataelement._type.name()} {dataelement._buf_name};\n'
						if dataelement._type.isArray():
							res+=f'\tmemcpy({dataelement._buf_name}, data, sizeof({dataelement._buf_name}));\n'
						else:
							res+=f'\t{dataelement._buf_name} = data;\n'
					for rxdataelement in ModelList(dataelement._dataelementref).select(lambda self: self._storeLocal):
						res+=f'\textern {rxdataelement._type.name()} {rxdataelement._buf_name};\n'
						if dataelement._type.isArray():
							res+=f'\tmemcpy({rxdataelement._buf_name}, data, sizeof({rxdataelement._buf_name}));\n'
						else:
							res+=f'\t{rxdataelement._buf_name} = {rxdataelement._type.Scale(dataelement._type, "data")};\n'
					res+='\treturn Rte_E_OK;\n}\n'
					res+=RunnableApiClose()
					c << res
			for id,operation in instance._clients.items():
				res = RunnableApiOpen(ModelList(operation._runnables)._runnable)
				arglist=[]
				for arg in id[1].ARGUMENTS.ARGUMENT_DATA_PROTOTYPE:
					argtype=TYPE(arg.TYPE_TREF.dest())
					arglist.append(f'\n\t/* {arg.DIRECTION.value()} */ {argtype.name()} ' +
						('*' if not arg.DIRECTION.isIN() and not argtype.isArray() or arg.DIRECTION.isIN() and argtype.isRecord() else '') +
						arg.name())
				args=','.join(arglist)
				res += f'static inline Std_ReturnType Rte_Call_{id[0].name()}_{id[1].name()}({args})'
				if len(operation._dataelementref) == 0:
					res += '{\n\treturn RTE_E_UNCONNECTED;\n}\n'
				elif operation._dataelementref[0]._runnables[0]._taskMappings.__len__() > 0:
					fname=f'Rte_Call_{self._csv.name()}_{id[0].name()}_{id[1].name()}'
					res += f'''{{
	extern Std_ReturnType {fname}({args});
	return {fname}({', '.join(id[1].ARGUMENTS.ARGUMENT_DATA_PROTOTYPE.name())});
}}
'''
				else:
					op=operation._dataelementref[0]
					intbeh=op._runnables[0]._runnable.parent()
					opname=op._runnables[0]._runnable.SYMBOL.value()
					portApiOption=intbeh.PORT_API_OPTIONS.PORT_API_OPTION.select(lambda self:self.PORT_REF.dest() == operation._dataelementref[0]._port)
					arglist=[]
					for i,arg in enumerate(portApiOption.PORT_ARG_VALUES.PORT_DEFINED_ARGUMENT_VALUE):
						arglist.append(f'\n\t\t/* IN */ {TYPE(arg.VALUE_TYPE_TREF.dest(),intbeh).impl_name()} arg_{i}')
					for arg in op._operation.ARGUMENTS.ARGUMENT_DATA_PROTOTYPE:
						argtype=TYPE(arg.TYPE_TREF.dest(),intbeh)
						arglist.append(f'\n\t\t/* {arg.DIRECTION.value()} */ {argtype.impl_name()} ' +
							('*' if not arg.DIRECTION.isIN() and not argtype.isArray() or arg.DIRECTION.isIN() and argtype.isRecord() else '') +
							arg.name())
					args=','.join(arglist)
					voidtype=op._operation.POSSIBLE_ERROR_REFS.POSSIBLE_ERROR_REF.isNone()
					res += f'''{{
	extern {"void" if voidtype else "Std_ReturnType"} {opname}({args});
	{'return ' if not voidtype else ''}{opname}({', '.join(portApiOption.PORT_ARG_VALUES.PORT_DEFINED_ARGUMENT_VALUE.VALUE.NUMERICAL_VALUE_SPECIFICATION.VALUE.value() + id[1].ARGUMENTS.ARGUMENT_DATA_PROTOTYPE.name())});
'''
					res+='\treturn RTE_E_OK;\n}\n' if voidtype else '}\n'
					res+=RunnableApiClose()
					c << res
			
			for id,mode in instance._modes.items():
				res = RunnableApiOpen(mode._runnables['MODE_SWITCH_POINT']._runnable)
				modeType=TYPE(mode._modeGroup.TYPE_TREF.dest(),instance._behavior)
				name=f'{id[0].name()}_{id[1].name()}'
				res += f'''static inline Std_ReturnType Rte_Switch_{name}({modeType.impl_name()} mode){{}}
	extern Std_ReturnType Rte_Switch_{self._csv.name()}_{name}({modeType.impl_name()} mode);
	return Rte_Switch_{self._csv.name()}_{name}(mode);
}}
'''
				res+=RunnableApiClose()
				c << res
				
		# per runnable med event: gen
		
		#cleanup in the end
		for runnable in used_runnables.name():
			c << f'''#ifdef RTE_RUNNABLEAPI_{runnable}
	#undef RTE_RUNNABLEAPI_{runnable}
#endif'''
		c << '''#ifdef RTE_RUNNABLEAPI
	#undef RTE_RUNNABLEAPI
#endif
#ifdef __cplusplus
} // extern "C"
#endif
'''
		c.close()

csvs = {}
# add all instances
for instmap in extract.MAPPINGS.SYSTEM_MAPPING.SW_IMPL_MAPPINGS.SWC_TO_IMPL_MAPPING:
	behavior = instmap.COMPONENT_IMPLEMENTATION_REF.dest().BEHAVIOR_REF.dest()
	for inst in instmap.COMPONENT_IREFS.COMPONENT_IREF.select(lambda self:self.CONTEXT_COMPOSITION_REF.dest() == rootcomposition).TARGET_COMPONENT_REF.dest():
		if behavior.parent() not in csvs:
			csvs[behavior.parent()] = Rte_CSV_h(behavior.parent())
		csvs[behavior.parent()].add(inst,behavior)

# map the ports
for conn in rootcomposition.SOFTWARE_COMPOSITION_TREF.dest().CONNECTORS.ASSEMBLY_SW_CONNECTOR:
	provider_port=conn.PROVIDER_IREF.TARGET_P_PORT_REF.dest()
	requester_port=conn.REQUESTER_IREF.TARGET_R_PORT_REF.dest()
	provider_instance=conn.PROVIDER_IREF.CONTEXT_COMPONENT_REF.dest()
	provider_csv=csvs[provider_instance.TYPE_TREF.dest()]
	provider_inst_obj=provider_csv._instances[provider_instance]
	requester_instance=conn.REQUESTER_IREF.CONTEXT_COMPONENT_REF.dest()
	requester_csv=csvs[requester_instance.TYPE_TREF.dest()]
	requester_inst_obj=requester_csv._instances[requester_instance]
	if provider_port.PROVIDED_INTERFACE_TREF.dest().type_name() == 'SENDER-RECEIVER-INTERFACE':
		for dataelement in provider_port.PROVIDED_INTERFACE_TREF.dest().DATA_ELEMENTS.VARIABLE_DATA_PROTOTYPE:
			if (provider_port,dataelement) in provider_inst_obj._txdataelements:
				# search for requester port
				requester_dataelement=None
				if dataelement in conn.MAPPING_REF.dest().DATA_MAPPINGS.DATA_PROTOTYPE_MAPPING.FIRST_DATA_PROTOTYPE_REF.dest():
					requester_dataelement=conn.MAPPING_REF.dest().DATA_MAPPINGS.DATA_PROTOTYPE_MAPPING.next(lambda self:self.FIRST_DATA_PROTOTYPE_REF.dest()==dataelement).SECOND_DATA_PROTOTYPE_REF.dest()
				elif dataelement in conn.MAPPING_REF.dest().DATA_MAPPINGS.DATA_PROTOTYPE_MAPPING.SECOND_DATA_PROTOTYPE_REF.dest():
					requester_dataelement=conn.MAPPING_REF.dest().DATA_MAPPINGS.DATA_PROTOTYPE_MAPPING.next(lambda self:self.SECOND_DATA_PROTOTYPE_REF.dest()==dataelement).FIRST_DATA_PROTOTYPE_REF.dest()
				else:
					for (rport,relement) in requester_inst_obj._rxdataelements.keys():
						if rport == requester_port and relement.name() == dataelement.name():
							requester_dataelement=relement
							break
				if requester_dataelement is not None and (requester_port,requester_dataelement) in requester_inst_obj._rxdataelements:
					rxdataelem=requester_inst_obj._rxdataelements[(requester_port,requester_dataelement)]
					txdataelem=provider_inst_obj._txdataelements[(provider_port,dataelement)]
					rxdataelem._dataelementref.append(txdataelem)
					txdataelem._dataelementref.append(rxdataelem)
	elif provider_port.PROVIDED_INTERFACE_TREF.dest().type_name() == 'CLIENT-SERVER-INTERFACE':
		for operation in provider_port.PROVIDED_INTERFACE_TREF.dest().OPERATIONS.CLIENT_SERVER_OPERATION:
			if (provider_port,operation) in provider_inst_obj._servers:
				# search for requester port
				client_op=None
				if operation in conn.MAPPING_REF.dest().OPERATION_MAPPINGS.CLIENT_SERVER_OPERATION_MAPPING.FIRST_OPERATION_REF.dest():
					client_op=conn.MAPPING_REF.dest().OPERATION_MAPPINGS.CLIENT_SERVER_OPERATION_MAPPING.next(lambda self:self.FIRST_OPERATION_REF.dest()==operation).SECOND_OPERATION_REF.dest()
				elif operation in conn.MAPPING_REF.dest().OPERATION_MAPPINGS.CLIENT_SERVER_OPERATION_MAPPING.SECOND_OPERATION_REF.dest():
					client_op=conn.MAPPING_REF.dest().OPERATION_MAPPINGS.CLIENT_SERVER_OPERATION_MAPPING.next(lambda self:self.SECOND_OPERATION_REF.dest()==operation).FIRST_OPERATION_REF.dest()
				else:
					for (rport,rop) in requester_inst_obj._clients.keys():
						if rport == requester_port and rop.name() == operation.name():
							client_op=rop
							break
				if client_op is not None and (requester_port,client_op) in requester_inst_obj._clients:
					rxdataelem=requester_inst_obj._clients[(requester_port,client_op)]
					txdataelem=provider_inst_obj._servers[(provider_port,operation)]
					rxdataelem._dataelementref.append(txdataelem)
					txdataelem._dataelementref.append(rxdataelem)
	elif provider_port.PROVIDED_INTERFACE_TREF.dest().type_name() == 'MODE-SWITCH-INTERFACE':
		#for operation in provider_port.PROVIDED_INTERFACE_TREF.dest().OPERATIONS.CLIENT_SERVER_OPERATION:
		modegroup=provider_port.PROVIDED_INTERFACE_TREF.dest().MODE_GROUP
		if not modegroup.isNone():
			if (provider_port,modegroup) in provider_inst_obj._modes:
				# search for requester port
				modeclient=None
				#if modegroup in conn.MAPPING_REF.dest().OPERATION_MAPPINGS.CLIENT_SERVER_OPERATION_MAPPING.FIRST_OPERATION_REF.dest():
				#	modeclient=conn.MAPPING_REF.dest().OPERATION_MAPPINGS.CLIENT_SERVER_OPERATION_MAPPING.next(lambda self:self.FIRST_OPERATION_REF.dest()==modegroup).SECOND_OPERATION_REF.dest()
				#elif modegroup in conn.MAPPING_REF.dest().OPERATION_MAPPINGS.CLIENT_SERVER_OPERATION_MAPPING.SECOND_OPERATION_REF.dest():
				#	modeclient=conn.MAPPING_REF.dest().OPERATION_MAPPINGS.CLIENT_SERVER_OPERATION_MAPPING.next(lambda self:self.SECOND_OPERATION_REF.dest()==modegroup).FIRST_OPERATION_REF.dest()
				#else:
				for (rport,rop) in requester_inst_obj._rxmodes.keys():
					if rport == requester_port and rop.name() == modegroup.name():
						modeclient=rop
						break
				if modeclient is not None and (requester_port,modeclient) in requester_inst_obj._rxmodes:
					rxdataelem=requester_inst_obj._rxmodes[(requester_port,modeclient)]
					txdataelem=provider_inst_obj._modes[(provider_port,modegroup)]
					rxdataelem._dataelementref.append(txdataelem)
					txdataelem._dataelementref.append(rxdataelem)
		#provider_port.PROVIDED_INTERFACE_TREF.

srbuffers=""
# identify sender receiver storage location
for csv in csvs.values():
	for instanceobj,instance in csv._instances.items():
		for txdataelem in instance._txdataelements.values():
			txstorage=False
			if txdataelem._dataelementref.__len__() > 0:
				for rxdataelem in txdataelem._dataelementref:
					if rxdataelem._dataelementref.__len__() > 1:
						if rxdataelem._storeLocal == False:
							srbuffers+=f'{rxdataelem._type.impl_name()} {rxdataelem._buf_name};\n'
						rxdataelem._storeLocal=True
					else:
						txstorage=True
			else:
				txstorage=True
			txdataelem._storeLocal=txstorage
			if txdataelem._storeLocal == True:
				srbuffers+=f'{txdataelem._type.impl_name()} {txdataelem._buf_name};\n'

print(srbuffers)

list(csvs.values())[0].Write_Rte_SWC_h()
Rte_type_h.Write_Rte_type()

for csv in csvs.values():
	csv.Write_Rte_SWC_h()
	#csv.Write_Rte_SWC_type_h()

adsadd.err()
		

class EventType(Enum): 
    TIMING_EVENT = 0
    SWC_MODE_SWITCH_EVENT = 1
    OPERATION_INVOKED_EVENT = 2
    
datatypes = {}

class CSV():
	enumvals = None
	initvals = None
	errorvals = None
	pims = None
	irvs = None
	events = None
	def __init__(self):
		self.enumvals = {}
		self.initvals = {}
		self.errorvals = {}
		self.pims = []
		self.irvs = []
		self.events = []

csvdict = defaultdict(CSV)

class DataType():
	name = None
	type = None
	

class Event():
	def __eq__(self,other):
		return self.__dict__ == other.__dict__ and self.type == other.type
	def __hash__(self):
		return self.__dict__.values().__hash__() ^ self.type.value


class TimingEvent(Event):
	type = EventType.TIMING_EVENT
	period = None
	activationoffset = None
	
class ModeSwitchEvent(Event):
	type = EventType.SWC_MODE_SWITCH_EVENT
	modeProvidePort = None
	ACTIVATION = None

class OperationInvokedEvent(Event):
	type = EventType.OPERATION_INVOKED_EVENT
	callport = None

class ModeSwitchPoint():
	port = None
	
	
eventlist = []
eventcauselist = []
tasklist = defaultdict(lambda: defaultdict(list))	

print(rte.RteSwComponentInstances.RteSoftwareComponentInstanceRef.dest().TYPE_TREF.dest().name())
#for swc in rte.RteSwComponentTypes.RteImplementationRef.dest().BEHAVIOR_REF.dest().parent().parent()
for swc in rte.RteSwComponentInstances.RteSoftwareComponentInstanceRef.dest().TYPE_TREF.dest():
	print('SWC: '+ swc.name())
	
for inst in rte.RteSwComponentInstances:
	csv = inst.RteSoftwareComponentInstanceRef.dest().name()
	w = CWriter(csv)
	for mapping in inst.RteEventToTaskMappings:
		event = mapping.RteEventRef.dest()
		evt = None
		if event.type_name() == 'TIMING-EVENT':
			evt = TimingEvent()
			#evt.type = EventType.TIMING_EVENT
			#evt.event = event
			evt.period = event.PERIOD.value().default(0)
			evt.activationoffset = mapping.RteActivationOffset.value().default(0)
			w << 'Timing event ' + event.name() + ' executes runnable ' + event.START_ON_EVENT_REF.dest().name()
			tasklist[mapping.RteMappedToTaskRef.dest()][evt].append((mapping.RtePositionInTask.value().default(0),event))
		elif event.type_name() == 'SWC-MODE-SWITCH-EVENT':
			evt = ModeSwitchEvent()
			#evt.type = EventType.SWC_MODE_SWITCH_EVENT
			#evt.event = event
			evt.ACTIVATION = event.ACTIVATION.value().default('ON-ENTRY')
			evt.minSepTime = event.START_ON_EVENT_REF.dest().MINIMUM_START_INTERVAL.value().default(0)
			w << 'Mode switch event ' + event.name() + ' executes runnable ' + event.START_ON_EVENT_REF.dest().name()
			for r_port in event.MODE_IREFS.MODE_IREF.CONTEXT_PORT_REF.dest():
				pp=modeswitchpoint.MODE_GROUP_IREF.CONTEXT_P_PORT_REF.dest()
				pp.references()
				refs = modeswitchpoint.MODE_GROUP_IREF.CONTEXT_P_PORT_REF.dest().references().parent().select(lambda self:inst.RteSoftwareComponentInstanceRef.dest() == self.PROVIDER_IREF.CONTEXT_COMPONENT_REF.dest())
		elif event.type_name() == 'OPERATION-INVOKED-EVENT':
			evt = OperationInvokedEvent()
			#evt.type = EventType.OPERATION_INVOKED_EVENT
			#evt.event = op.OPERATION_IREF.TARGET_REQUIRED_OPERATION_REF.dest
			evt.minSepTime = event.START_ON_EVENT_REF.dest().MINIMUM_START_INTERVAL.value().default(0)
			w << 'OperationInvokedEvent ' + event.name() + ' executes runnable ' + event.START_ON_EVENT_REF.dest().name()
		else:
			continue
		#evt.runnable = event.START_ON_EVENT_REF.dest()
		#evt.task = mapping.RteMappedToTaskRef.dest().default(None)
		#evt.alarm = mapping.RteUsedOsAlarmRef.dest().default(None)
		#evt.osevent = mapping.RteUsedOsEventRef.dest().default(None)
		#evt.index = mapping.RtePositionInTask.value().default(0)
		#evt.minSepTime = event.START_ON_EVENT_REF.dest().MINIMUM_START_INTERVAL.value().default(0)
		csvdict[csv].events.append(evt)
		eventlist.append(evt)
		runnable = event.START_ON_EVENT_REF.dest()
		# list all called events
		#evt.runnable.
		for callpoint in runnable.SERVER_CALL_POINTS.SYNCHRONOUS_SERVER_CALL_POINT:
			w << 'callpoint: ' + callpoint.OPERATION_IREF.CONTEXT_R_PORT_REF.value()
			w << 'operation: ' + callpoint.OPERATION_IREF.TARGET_REQUIRED_OPERATION_REF.value()
			callpoint.OPERATION_IREF.TARGET_REQUIRED_OPERATION_REF
			refs = callpoint.OPERATION_IREF.CONTEXT_R_PORT_REF.dest().references().parent().select(lambda self:inst.RteSoftwareComponentInstanceRef.dest() == self.PROVIDER_IREF.CONTEXT_COMPONENT_REF.dest())
			w << str(refs.parent().PROVIDER_IREF.TARGET_P_PORT_REF.dest().name())

		for modeswitchpoint in runnable.MODE_SWITCH_POINTS.MODE_SWITCH_POINT:
			#w << 'callpoint: ' + modeswitchpoint.OPERATION_IREF.CONTEXT_R_PORT_REF.value()
			#w << 'operation: ' + modeswitchpoint.OPERATION_IREF.TARGET_REQUIRED_OPERATION_REF.value()
			w << 'swc mode switch port name ' + modeswitchpoint.MODE_GROUP_IREF.CONTEXT_P_PORT_REF.dest().name()
			pp=modeswitchpoint.MODE_GROUP_IREF.CONTEXT_P_PORT_REF.dest()
			pp.references()
			refs = modeswitchpoint.MODE_GROUP_IREF.CONTEXT_P_PORT_REF.dest().references().parent().select(lambda self:inst.RteSoftwareComponentInstanceRef.dest() == self.PROVIDER_IREF.CONTEXT_COMPONENT_REF.dest())
			w << str(refs.parent().REQUESTER_IREF.TARGET_R_PORT_REF.dest().name())
			if len(refs.parent().REQUESTER_IREF.TARGET_R_PORT_REF.dest()) > 0:
				print('aaaa')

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
			to.write(evtype[0].task.name())
	print('aa')
#for behavior in rte.RteSwComponentInstances.RteSoftwareComponentInstanceRef.dest().TYPE_TREF.dest().INTERNAL_BEHAVIORS.SWC_INTERNAL_BEHAVIORs:
#	w = CWriter(behavior.parent().parent().name())
#	for event in behavior.EVENTS.TIMING_EVENTs:
#		evt = TimingEvent()
#		#evt.type = EventType.TIMING_EVENT
#		evt.runnable = event.START_ON_EVENT_REF.dest()
#		#evt.event = event
#		evt.period = event.PERIOD.value()
#		eventlist.append(evt)
#
#		w << 'Timing event ' + event.name() + ' executes runnable ' + event.START_ON_EVENT_REF.dest().name()
#	for event in behavior.EVENTS.SWC_MODE_SWITCH_EVENTs:
#		evt = ModeSwitchEvent()
#		#evt.type = EventType.SWC_MODE_SWITCH_EVENT
#		evt.runnable = event.START_ON_EVENT_REF.dest()
#		#evt.event = event
#		eventlist.append(evt)
#		
#		w << 'Mode switch event ' + event.name() + ' executes runnable ' + event.START_ON_EVENT_REF.dest().name()
#		
#	for event in behavior.EVENTS.OPERATION_INVOKED_EVENTs:
#		evt = OperationInvokedEvent()
#		#evt.type = EventType.OPERATION_INVOKED_EVENT
#		#evt.event = op.OPERATION_IREF.TARGET_REQUIRED_OPERATION_REF.dest
#		evt.runnable = event.START_ON_EVENT_REF.dest()
#		eventlist.append(evt)
#		
#		w << 'OperationInvokedEvent ' + event.name() + ' executes runnable ' + event.START_ON_EVENT_REF.dest().name()

#ifdef RTE_APPLICATION_HEADER_FILE
 #error Multiple application header files included.
 #endif /* RTE_APPLICATION_HEADER_FILE */
 #define RTE_APPLICATION_HEADER_FILE

#ifdef __cplusplus
# extern "C" {
 #endif /* __cplusplus */
 #ifdef __cplusplus
# } /* extern "C" */
 #endif /* __cplusplus */

print('done')