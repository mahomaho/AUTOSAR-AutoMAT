# This file is part of the AutoMAT distribution (https://github.com/mahomaho/AUTOSAR-AutoMAT).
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

import enum
import math
import re

class SimpleArrayElement(tuple):
	_multidim = True
	_text = True
	def __new__(cls, val = ()):
		if isinstance(val,str):
			val = eval(val)
		dims = []
		datatype = []
		v = cls._vals(val, dims, datatype)
		if not datatype:
			ret = tuple.__new__(cls)
			ret._dims = tuple()
			ret._datatype = None
		else:
			ret = tuple.__new__(cls, v)
			ret._dims = tuple(dims)
			ret._datatype = datatype[0]
		return ret
	@classmethod
	def _vals(cls, val, dims, datatype):
		subdims = []
		if isinstance(val, (int, float, str)):
			if isinstance(val, int):
				if datatype:
					if not datatype[0] in (int, float):
						raise ValueError('Mixed datatypes not accepted')
				else:
					datatype.append(int)
			elif isinstance(val, float):
				if datatype:
					if datatype[0] is int:
						datatype[0] = float
					elif not datatype[0] is float:
						raise ValueError('Mixed datatypes not accepted')
				else:
					datatype.append(float)
			elif isinstance(val, str):
				if not cls._text:
					raise ValueError('text content not allowed')
				if datatype:
					if not datatype[0] is  str:
						raise ValueError('Mixed datatypes not accepted')
				else:
					datatype.append(str)
			v = val
		else:
			try:
				v = tuple(cls._vals(element, subdims, datatype) for element in val)
			except TypeError as e:
				raise ValueError(f'Value cannot be converted: {e}')
			subdims.append(len(v))
		if dims:
			if not cls._multidim:
				raise ValueError('Multidim not allowed')
			if subdims != dims:
				raise ValueError('Dimensions not consistent')
		else:
			dims.extend(subdims)
		return v

class SimpleStringSelectionElement(str):
	__slots__=()
	def __new__(cls, val):
		return str.__new__(cls, val)
	def __init__(self,val):
		assert val in self._validStrings, f'"{val}" is not valid value for property of type {type(self).__name__}, does not fulfill regular expression ("{self._regex}")'
	@classmethod
	def valuetype(cls):
		return str
	@classmethod
	def values(cls):
		return cls._validStrings
	@classmethod
	def _validate(cls,val):
		assert val in cls._validStrings

class SimpleUnlimitedStringElement(str):
	__slots__=()
	def __new__(cls, val):
		assert isinstance(val,str)
		return str.__new__(cls, val)
	@classmethod
	def valuetype(cls):
		return str
	@classmethod
	def _validate(cls,val):
		assert isinstance(val,str)
	
class SimpleUnlimitedFloatElement(float):
	__slots__=()
	def __new__(cls, val):
		return float.__new__(cls, val)
	@classmethod
	def valuetype(cls):
		return float
	@classmethod
	def _validate(cls,val):
		float(val)
	def __repr__(self):
		if math.isnan(self):
			return 'NaN'
		return float.__repr__(self).upper()
	
class _CompiledRegex:
	"""Lazy-compiling regex descriptor. On first access, compiles _regex and replaces itself."""
	__slots__=()
	def __get__(self, obj, objtype):
		if objtype is None:
			objtype = type(obj)
		compiled = re.compile(objtype._regex)
		objtype._compiledRegex = compiled
		return compiled

class SimpleStringElement(str):
	__slots__=()
	_compiledRegex = _CompiledRegex()
	def __new__(cls, val):
		assert isinstance(val,str)
		return str.__new__(cls, val)
	def __init__(self,val):
		assert self._compiledRegex.fullmatch(val), f'"{val}" is not valid value for property of type {type(self).__name__}, does not fulfill regular expression ("{self._regex}")'
	@classmethod
	def valuetype(cls):
		return str
	@classmethod
	def _validate(cls,val):
		assert cls._compiledRegex.fullmatch(val)

class SimpleIntegerElement(int):
	__slots__=()
	_compiledRegex = _CompiledRegex()
	# Numeric value range. The XSD carries no min/max facets -- the only
	# machine-readable statement is the type documentation's "The value is
	# between X and Y", which the generator emits as _min/_max per type
	# (e.g. PositiveInteger: 0 / 0xFFFFFFFF). None = unbounded.
	_min = None
	_max = None
	def __new__(cls, val):
		if isinstance(val, str):
			# int(val,0) rejects the leading-zero octal form the AUTOSAR regex admits
			# (0[0-7]+, e.g. "017"); parse those explicitly as base 8.
			val = int(val, 8) if re.fullmatch(r'[+-]?0[0-7]+', val) else int(val, 0)
		return int.__new__(cls, val)
	def __init__(self,val):
		if isinstance(val, str):
			assert self._compiledRegex.fullmatch(val), f'"{val}" is not valid value for property of type {type(self).__name__}, does not fulfill regular expression ("{self._regex}")'
		else:
			# Non-string input never passes the string gate: validate the
			# canonical decimal form against the same regex -- the pattern is
			# how these types are specified (e.g. PositiveInteger and
			# PositiveUnlimitedInteger admit no sign). Every AUTOSAR integer
			# pattern admits plain decimal, so no valid value is rejected.
			assert self._compiledRegex.fullmatch(str(int(self))), f'"{val}" is not valid value for property of type {type(self).__name__}, does not fulfill regular expression ("{self._regex}")'
		# The regex cannot express an upper bound; where the schema documents
		# one ("The value is between X and Y") it is emitted as _min/_max and
		# the VALUE is checked -- e.g. PositiveInteger caps at 0xFFFFFFFF
		# while PositiveUnlimitedInteger stays unbounded.
		if self._min is not None:
			assert self >= self._min, f'"{val}" is not valid value for property of type {type(self).__name__}, below the minimum {self._min}'
		if self._max is not None:
			assert self <= self._max, f'"{val}" is not valid value for property of type {type(self).__name__}, above the maximum {self._max}'
	@classmethod
	def valuetype(cls):
		return int
	@classmethod
	def _validate(cls,val):
		int(val, 8) if re.fullmatch(r'[+-]?0[0-7]+', val) else int(val, 0)

class SimpleFloatElement(float):
	__slots__=()
	_compiledRegex = _CompiledRegex()
	def __new__(cls, val):
		if isinstance(val, str):
			val=float(val)
		return float.__new__(cls, val)
	def __init__(self,val):
		if isinstance(val, str):
			assert self._compiledRegex.fullmatch(val), f'"{val}" is not valid value for property of type {type(self).__name__}, does not fulfill regular expression ("{self._regex}")'
	def __repr__(self):
		if math.isnan(self):
			return 'NaN'
		return float.__repr__(self).upper()
	@classmethod
	def valuetype(cls):
		return float
	@classmethod
	def _validate(cls,val):
		float(val)

class SimpleNumericalElement(float):
	__slots__=('_valtype',)
	_compiledRegex = _CompiledRegex()
	def __repr__(self):
		if self._valtype is float:
			if math.isnan(self):
				return 'NaN'
			return float.__repr__(self).upper()
		return int(self).__repr__()
	@property
	def __class__(self):
		if self._valtype is int:
			return SimpleIntegerElement
		return SimpleFloatElement
	def __new__(cls, val):
		if isinstance(val, str):
			assert cls._compiledRegex.fullmatch(val), f'"{val}" is not valid value for property of type {cls.__name__}, does not fulfill regular expression ("{cls._regex}")'
			_u = val.upper()
			if _u == 'INF':
				val = math.inf
			elif _u == '-INF':
				val = -math.inf
			elif _u == 'NAN':
				val = math.nan
			elif re.fullmatch(r'[+-]?0[0-7]+', val):
				val = int(val, 8)   # AUTOSAR octal literal (regex group 0[0-7]+); eval() can't parse it
			else:
				val=eval(val,{'true':True,'TRUE':True,'false':False,'FALSE':False},{})
		if isinstance(val,int):
			valtype=int
		elif isinstance(val,float):
			valtype=float
		else:
			raise ValueError('Not a valid numerical value')
		self=float.__new__(cls,val)
		self._valtype=valtype
		return self
	def valuetype(self):
		return self._valtype
	@classmethod
	def _validate(cls,val):
		assert cls._compiledRegex.fullmatch(val)
	

class SimpleBoolElement(int):
	__slots__=()
	_compiledRegex = _CompiledRegex()
	def __new__(cls, val):
		if isinstance(val, str):
			val=val.lower()
			if val in ('1','true'):
				val=1
			else:
				val=0
		else:
			assert val>=0 and val<=1, 'Invalid boolean value'
		return int.__new__(cls, val)
	def __init__(self,val):
		if isinstance(val, str):
			val=val.lower()
			assert self._compiledRegex.fullmatch(val), f'"{val}" is not valid value for property of type {type(self).__name__}, does not fulfill regular expression ("{self._regex}")'
	def __str__(self):
		if self==0:
			return 'false'
		return 'true'
	def __repr__(self):
		if self==0:
			return 'False'
		return 'True'
	@classmethod
	def values(cls):
		return (True,False)
	@classmethod
	def valuetype(cls):
		return bool
	@classmethod
	def _validate(cls,val):
		# Accept exactly what the regex (0|1|true|false) and __new__/__init__ accept,
		# case-insensitively -- the old tuple rejected the legal 0/1 forms, so a bool
		# leaf of 0 or 1 was wrongly deleted on load.
		assert val.lower() in ('0', '1', 'true', 'false')

class Enum(enum.Enum):
	__slots__=()
	def __new__(cls, value, doc=None):
		self = object.__new__(cls)  # calling super().__new__(value) here would fail
		self._value_ = value
		if doc is not None:
			self.__doc__ = doc
		return self
	@classmethod
	def valuetype(cls):
		return cls
	@classmethod
	def values(cls):
		return list(cls.__members__.keys())
	@classmethod
	def _missing_(cls, value):
		return cls.__members__[value]
	def __str__(self):
		return self.name
	def __repr__(self):
		return enum.Enum.__str__(self)
	@classmethod
	def _validate(cls,val):
		assert val in cls._value2member_map_
