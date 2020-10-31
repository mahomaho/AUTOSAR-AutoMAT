# This file is part of the AutoMAT distribution (https://bitbucket.com/mahomaho/AutoMAT).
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
import re

class SimpleStringSelectionElement(str):
	__slots__=()
	def __new__(cls, val):
		return str.__new__(cls, val)
	def __init__(self,val):
		assert val in self._validStrings, f'"{self}" not in valid strings {self._validStrings}'
	def value(self):
		return str(self)
	@classmethod
	def valuetype(cls):
		return str

class SimpleUnlimitedStringElement(str):
	__slots__=()
	def __new__(cls, val):
		return str.__new__(cls, val)
	def value(self):
		return str(self)
	@classmethod
	def valuetype(cls):
		return str
	
class SimpleUnlimitedFloatElement(float):
	__slots__=()
	def __new__(cls, val):
		return float.__new__(cls, val)
	def value(self):
		return float(self)
	@classmethod
	def valuetype(cls):
		return float
	
class SimpleStringElement(str):
	__slots__=()
	def __new__(cls, val):
		return str.__new__(cls, val)
	def __init__(self,val):
		try:
			assert re.fullmatch(self._regex,str(val)), f'"{str(val)}" does not fulfill regular expression ("{self._regex}")'
		except:
			pass
	def value(self):
		return str(self)
	@classmethod
	def valuetype(cls):
		return str

class SimpleIntegerElement(int):
	__slots__=()
	def __new__(cls, val):
		if isinstance(val, str):
			val=int(val,0)
		return int.__new__(cls, val)
	def __init__(self,val):
		if isinstance(val, str):
			assert re.fullmatch(self._regex,val), f'"{val}" does not fulfill regular expression ("{self._regex}")'
	def value(self):
		return int(self)
	@classmethod
	def valuetype(cls):
		return int

class SimpleFloatElement(float):
	__slots__=()
	def __new__(cls, val):
		if isinstance(val, str):
			val=float(val)
		return float.__new__(cls, val)
	def __init__(self,val):
		if isinstance(val, str):
			assert re.fullmatch(self._regex,val), f'"{val}" does not fulfill regular expression ("{self._regex}")'
	def value(self):
		return float(self)
	@classmethod
	def valuetype(cls):
		return float

class SimpleBoolElement(int):
	__slots__=()
	def __new__(cls, val):
		if isinstance(val, str):
			if val in ('1','true'):
				val=1
			else:
				if val not in ('0','false'):
					assert val in ('0','false'),'Invalid boolean format'
				val=0
		assert val>=0 and val<=1, 'Invalid boolean value'
		return int.__new__(cls, val)
	def __init__(self,val):
		if isinstance(val, str):
			assert re.fullmatch(self._regex,val), f'"{val}" does not fulfill regular expression ("{self._regex}")'
	def __str__(self):
		if self==0:
			return 'false'
		return 'true'
	def __repr__(self):
		if self==0:
			return 'False'
		return 'True'
	def value(self):
		return bool(self)
	@classmethod
	def valuetype(cls):
		return bool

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
		return list(cls.__members__.values())
	def __str__(self):
		return self._value_
	def __repr__(self):
		return enum.Enum.__str__(self)
	def value(self):
		return self
