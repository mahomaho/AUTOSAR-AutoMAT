import enum
import re

class SimpleStringSelectionElement(str):
	__slots__=()
	def __new__(cls, val):
		return str.__new__(cls, val)
	def __init__(self,val):
		assert val in self._validStrings, f'"{self}" not in valid strings {self._validStrings}'

class SimpleUnlimitedStringElement(str):
	__slots__=()
	def __new__(cls, val):
		return str.__new__(cls, val)
	
class SimpleUnlimitedFloatElement(float):
	__slots__=()
	def __new__(cls, val):
		return float.__new__(cls, val)
	
class SimpleStringElement(str):
	__slots__=()
	def __new__(cls, val):
		return str.__new__(cls, val)
	def __init__(self,val):
		try:
			assert re.fullmatch(self._regex,str(val)), f'"{str(val)}" does not fulfill regular expression ("{self._regex}")'
		except:
			pass

class SimpleIntegerElement(int):
	__slots__=()
	def __new__(cls, val):
		if isinstance(val, str):
			val=int(val,0)
		return int.__new__(cls, val)
	def __init__(self,val):
		if isinstance(val, str):
			assert re.fullmatch(self._regex,val), f'"{val}" does not fulfill regular expression ("{self._regex}")'

class SimpleFloatElement(float):
	__slots__=()
	def __new__(cls, val):
		if isinstance(val, str):
			val=float(val)
		return float.__new__(cls, val)
	def __init__(self,val):
		if isinstance(val, str):
			assert re.fullmatch(self._regex,val), f'"{val}" does not fulfill regular expression ("{self._regex}")'

class SimpleBoolElement(int):
	__slots__=()
	def __new__(cls, val):
		if isinstance(val, str):
			if val in ('1','true'):
				val=1
			elif val in ('0','false'):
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

class Enum(enum.Enum):
	__slots__=()
	def __new__(cls, value, doc=None):
		self = object.__new__(cls)  # calling super().__new__(value) here would fail
		self._value_ = value
		if doc is not None:
			self.__doc__ = doc
		return self
	@classmethod
	def validvalues(cls):
		return list(cls.__members__.values())
	def __str__(self):
		return self.name
	def __repr__(self):
		return enum.Enum.__str__(self)
