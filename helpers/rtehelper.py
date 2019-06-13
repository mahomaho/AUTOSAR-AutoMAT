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

from AutoMAT import *

def RunnableApiOpen(runnables):
	res = '#if defined(RTE_RUNNABLEAPI)'
	for runnable in runnables:
		res += f' || \\\n\tdefined(RTE_RUNNABLEAPI_{runnable.name()})'
	return res+'\n'
def RunnableApiClose():
	return '#endif // RTE_RUNNABLEAPI\n'

class TYPE():
	_impl_type=None
	_type=None
	_type_root=None
	_type_base=None
	_compu=ModelList()
	#_int_beh=None
	def __init__(self,type_ref, internalBehavior=None,compu=None):
		self._type=type_ref
		# internalBehaviour only needed for application data types
		if type_ref.type_name() == 'SW-BASE-TYPE':
			self._type_root=type_ref
			self._type_base=type_ref
			self._impl_type=type_ref
			self._compu=compu
			return
		if type_ref.type_name() == 'APPLICATION-PRIMITIVE-DATA-TYPE':
			self._compu=type_ref.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].COMPU_METHOD_REF.dest()
			if internalBehavior is not None:
				type_ref=internalBehavior.DATA_TYPE_MAPPING_REFS.DATA_TYPE_MAPPING_REF.dest().DATA_TYPE_MAPS.DATA_TYPE_MAP.next(lambda self: self.APPLICATION_DATA_TYPE_REF.dest() == type_ref).IMPLEMENTATION_DATA_TYPE_REF.dest()
		#if type_ref.CATEGORY.value() == 'ARRAY' and 
		elif type_ref.type_name() == 'APPLICATION-ARRAY-DATA-TYPE':
			self._compu=type_ref.ELEMENT.TYPE_TREF.dest().SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].COMPU_METHOD_REF.dest()
			if internalBehavior is not None:
				type_ref=internalBehavior.DATA_TYPE_MAPPING_REFS.DATA_TYPE_MAPPING_REF.dest().DATA_TYPE_MAPS.DATA_TYPE_MAP.next(lambda self: self.APPLICATION_DATA_TYPE_REF.dest() == type_ref).IMPLEMENTATION_DATA_TYPE_REF.dest()
		elif type_ref.type_name() == 'MODE-DECLARATION-GROUP':
			if internalBehavior is not None:
				type_ref=internalBehavior.DATA_TYPE_MAPPING_REFS.DATA_TYPE_MAPPING_REF.dest().MODE_REQUEST_TYPE_MAPS.MODE_REQUEST_TYPE_MAP.next(lambda self: self.MODE_GROUP_REF.dest() == type_ref).IMPLEMENTATION_DATA_TYPE_REF.dest()
		self._impl_type = type_ref
		while type_ref.CATEGORY.value() == 'TYPE_REFERENCE':
			type_ref = type_ref.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].IMPLEMENTATION_DATA_TYPE_REF.dest()
		self._type_root = type_ref
		self._type_base=type_ref.SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].BASE_TYPE_REF.dest()
		#self._int_beh=internalBehavior
	def isArray(self):
		return self._type_root.CATEGORY.value() == 'ARRAY'
	def isRecord(self):
		return self._type_root.CATEGORY.value() == 'RECORD'
	def isPrimitive(self):
		return self._type_root.CATEGORY.value() == 'VALUE'
	def isAtomic(self):
		return self._type_root.CATEGORY.value() == 'VALUE' and int(self._type_base.BASE_TYPE_SIZE.value()) <= 64
	def isAppl(self):
		return self._type.type_name() is not 'IMPLEMENTATION-DATA-TYPE'
	def name(self):
		return self._type.name()
	def impl_name(self):
		return self._impl_type.name()
	def base_isSigned(self):
		return self._type_base.BASE_TYPE_ENCODING.value() in ('2C','IEEE754')
	def base_isFloat(self):
		return self._type_base.BASE_TYPE_ENCODING.value() == 'IEEE754'
	def base_isBoolean(self):
		return self._type_base.BASE_TYPE_ENCODING.value() == 'BOOLEAN'
	def base_size(self):
		return int(self._type_base.BASE_TYPE_SIZE.value())
	def element_type(self):
		elementtype=TYPE(self._type_root.SUB_ELEMENTS.IMPLEMENTATION_DATA_TYPE_ELEMENT[0].SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].IMPLEMENTATION_DATA_TYPE_REF.dest())
		elementtype._compu=self._compu
		return elementtype
	def scale_val(self,val):
		if self._compu.CATEGORY.value() == 'LINEAR':
			toF = float(self._compu.COMPU_INTERNAL_TO_PHYS.COMPU_SCALES.COMPU_SCALE.COMPU_RATIONAL_COEFFS[0].COMPU_NUMERATOR.V[1].value().default('1')) / float(self._compu.COMPU_INTERNAL_TO_PHYS.COMPU_SCALES.COMPU_SCALE.COMPU_RATIONAL_COEFFS[0].COMPU_DENOMINATOR.V[0].value().default('1'))
			toO=float(self._compu.COMPU_INTERNAL_TO_PHYS.COMPU_SCALES.COMPU_SCALE.COMPU_RATIONAL_COEFFS[0].COMPU_NUMERATOR.V[0].value().default('0')) / float(self._compu.COMPU_INTERNAL_TO_PHYS.COMPU_SCALES.COMPU_SCALE.COMPU_RATIONAL_COEFFS[0].COMPU_DENOMINATOR.V[0].value().default('1'))
			val=(val+toO)/toF
		return val
	def str2val(self,valuestring):
		if self.base_isFloat():
			return float(valuestring.default('0'))
		elif self.base_isBoolean():
			val = valuestring.default('False').lower()
			if val in ('true','false'):
				return val=='true'
			else:
				return int(val,0)
		else:
			return int(valuestring.default('0'),0)
		
		
	def print_val(self,val):
		if self.base_isFloat():
			return str(val)
		elif self.base_isSigned():
			return str(val.__round__())
		elif self.base_isBoolean():
			return 'TRUE' if val else 'FALSE'
		else:
			return str(val.__round__())+'U'
		
	def VALUE2str(self,VALUE_SPEC):
		while not VALUE_SPEC.CONSTANT_REFERENCE.isNone():
			VALUE_SPEC=VALUE_SPEC.CONSTANT_REFERENCE.CONSTANT_REF.dest().VALUE_SPEC
		if self.isArray():
			elementtype=self.element_type()
			vals=[]
			for val in VALUE_SPEC.ARRAY_VALUE_SPECIFICATION.ELEMENTS.NUMERICAL_VALUE_SPECIFICATION:
				val=elementtype.str2val(val.VALUE.value())
				val=elementtype.scale_val(val)
				vals.append(elementtype.print_val(val))
			return f'{{{", ".join(vals)}}}'
		else:
			if not VALUE_SPEC.APPLICATION_VALUE_SPECIFICATION.isNone():
				val=self.str2val(VALUE_SPEC.APPLICATION_VALUE_SPECIFICATION.VALUE.value())
				val=self.scale_val(val)
			elif not VALUE_SPEC.NUMERICAL_VALUE_SPECIFICATION.isNone():
				val=self.str2val(VALUE_SPEC.NUMERICAL_VALUE_SPECIFICATION.VALUE.value())
				val=self.scale_val(val)
			else:
				val=0.0
			return self.print_val(val)
	def isLinear(self):
		if self._compu.isNone():
			return True
		if self._compu.CATEGORY.value() == 'LINEAR':
			return True
		if self._compu.CATEGORY.value() == 'RATIONAL':
			if(self._compu.COMPU_INTERNAL_TO_PHYS.COMPU_SCALES.COMPU_SCALE.COMPU_RATIONAL_COEFFS[0].COMPU_NUMERATOR.V.__len__() <= 2 and
			   self._compu.COMPU_INTERNAL_TO_PHYS.COMPU_SCALES.COMPU_SCALE.COMPU_RATIONAL_COEFFS[0].COMPU_DENOMINATOR.V.__len__() <= 1):
				return True
		return False
			
	def ScalingNeeded(self,fromT):
		if fromT.isLinear() and self.isLinear():
			fromCoffs=fromT._compu.COMPU_INTERNAL_TO_PHYS.COMPU_SCALES.COMPU_SCALE.COMPU_RATIONAL_COEFFS[0]
			toCoffs=self._compu.COMPU_INTERNAL_TO_PHYS.COMPU_SCALES.COMPU_SCALE.COMPU_RATIONAL_COEFFS[0]
			if(fromCoffs.COMPU_NUMERATOR.V[0].value().default('0') != toCoffs.COMPU_NUMERATOR.V[0].value().default('0') or
			   fromCoffs.COMPU_NUMERATOR.V[1].value().default('1') != toCoffs.COMPU_NUMERATOR.V[1].value().default('1') or
			   fromCoffs.COMPU_DENOMINATOR.V[0].value().default('1') != toCoffs.COMPU_DENOMINATOR.V[0].value().default('1')):
				return True
			else:
				return False
		else:
			#todo
			return False
	#def _arrayElement(self):
	#	assert(self.isArray())
	#	toelementtype=TYPE(self._type_root.SUB_ELEMENTS.IMPLEMENTATION_DATA_TYPE_ELEMENT[0].SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].IMPLEMENTATION_DATA_TYPE_REF.dest())
	#	toelementtype._compu=self._compu
	#	return toelementtype
		
	def copy(self, tovar, fromT, var):
		if self.isArray():
			res=f'for(int Rte_i = 0; Rte_i < {self._type_root.SUB_ELEMENTS.IMPLEMENTATION_DATA_TYPE_ELEMENT[0].ARRAY_SIZE.value()}; Rte_i++) {{\n'
			#toelementtype=TYPE(self._type_root.SUB_ELEMENTS.IMPLEMENTATION_DATA_TYPE_ELEMENT[0].SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].IMPLEMENTATION_DATA_TYPE_REF.dest())
			#toelementtype._compu=self._compu
			#fromelementtype=TYPE(fromT._type_root.SUB_ELEMENTS.IMPLEMENTATION_DATA_TYPE_ELEMENT[0].SW_DATA_DEF_PROPS.SW_DATA_DEF_PROPS_VARIANTS.SW_DATA_DEF_PROPS_CONDITIONAL[0].IMPLEMENTATION_DATA_TYPE_REF.dest())
			#fromelementtype._compu=fromT._compu
			res+=f'{tovar}[Rte_i] = {self.element_type().Scale(fromT.element_type(),var+"[Rte_i]")};\n'
			res+='}\n'
			return res
		else:
			return f'{tovar} = {self.Scale(fromT,var)};\n'
	def Scale(self,fromT, var):
		toT = self
		fromC=fromT._compu
		toC=toT._compu
		res=f'({toT.impl_name()})('
		if fromT.isLinear() and toT.isLinear():
			fromF = float(fromC.COMPU_INTERNAL_TO_PHYS.COMPU_SCALES.COMPU_SCALE.COMPU_RATIONAL_COEFFS[0].COMPU_NUMERATOR.V[1].value().default('1')) / float(fromC.COMPU_INTERNAL_TO_PHYS.COMPU_SCALES.COMPU_SCALE.COMPU_RATIONAL_COEFFS[0].COMPU_DENOMINATOR.V[0].value().default('1'))
			toF = float(toC.COMPU_INTERNAL_TO_PHYS.COMPU_SCALES.COMPU_SCALE.COMPU_RATIONAL_COEFFS[0].COMPU_NUMERATOR.V[1].value().default('1')) / float(toC.COMPU_INTERNAL_TO_PHYS.COMPU_SCALES.COMPU_SCALE.COMPU_RATIONAL_COEFFS[0].COMPU_DENOMINATOR.V[0].value().default('1'))
			fromO=float(fromC.COMPU_INTERNAL_TO_PHYS.COMPU_SCALES.COMPU_SCALE.COMPU_RATIONAL_COEFFS[0].COMPU_NUMERATOR.V[0].value().default('0')) / float(fromC.COMPU_INTERNAL_TO_PHYS.COMPU_SCALES.COMPU_SCALE.COMPU_RATIONAL_COEFFS[0].COMPU_DENOMINATOR.V[0].value().default('1'))
			toO=float(toC.COMPU_INTERNAL_TO_PHYS.COMPU_SCALES.COMPU_SCALE.COMPU_RATIONAL_COEFFS[0].COMPU_NUMERATOR.V[0].value().default('0')) / float(toC.COMPU_INTERNAL_TO_PHYS.COMPU_SCALES.COMPU_SCALE.COMPU_RATIONAL_COEFFS[0].COMPU_DENOMINATOR.V[0].value().default('1'))
			offset = (fromO-toO)/toF
			if fromT.base_isFloat() or toT.base_isFloat():
				if fromF != toF:
					res+=f'{fromF/toF} * (float){var}'
				else:
					res+=f'(float){var}'
				if offset < 0:
					res+=f' - {-offset}'
				elif offset > 0:
					res+=f' + {offset}'
			else:
				from fractions import Fraction
				maxsize = max(fromT.base_size(),toT.base_size())
				fr = Fraction.from_float(toF/fromF).limit_denominator(2**maxsize)
				offset = float(offset*fr.numerator).__round__()
				if offset != 0 and fr.numerator != 1:
					res += '('
				if fr.denominator == 1:
					res+=f'{var}'
				else:
					import math
					numsize=math.ceil(math.log2(fr.denominator))
					temptype = 'sint' if toT.base_isSigned() else 'uint'
					temptype+=f'{2 ** math.ceil(math.log2(fromT.base_size()+numsize))}'
					res+=f'({temptype}){var} * {fr.denominator}'
				if offset < 0:
					res += f' - {-offset}'
				elif offset > 0:
					res += f' + {offset}'
				if fr.numerator != 1:
					if offset != 0:
						res+=')'
					res += f' / {fr.numerator}'
		else:
			res+=var
		res+=')'
		return res

def ReferencedObjects(obj):
	import AutoMAT
	def CreateRefs(obj, reflist):
		reflist[obj.type_name()].append(obj)
		if type(obj) is AutoMAT._model_ref:
			CreateRefs(obj.dest(), reflist)
		else:
			for sibling in obj.siblings():
				CreateRefs(sibling,reflist)
	reflist = defaultdict(ModelList)
	CreateRefs(obj,reflist)
	return reflist

class OsTask():
	prio=0
	_task=None
	_tasks={}
	def __init__(self, task):
		self._task=task
		self.prio=task.OsTaskPriority.value()
	@staticmethod
	def get(task):
		if task in OsTask._tasks:
			return OsTask._tasks[task]
		else:
			t=OsTask(task)
			OsTask._tasks[task]=t
			return t
			
		
		