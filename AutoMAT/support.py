# This file is part of the AutoMAT distribution (https://github.com/mahomaho/AUTOSAR-AutoMAT).
# Copyright (c) 2021 Mattias Holmqvist.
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

import itertools as _itertools
import sys as _sys
import traceback as _traceback
from math import trunc, floor, ceil
_noobj='noobj'


class _defaultVal:
	__slots__=['_obj']
	def __init__(self,default_val):
		self._obj=default_val
	def __dir__(self):
		return self._obj.__dir__()
	def __repr__(self):
		return self._obj.__repr__()
	def __str__(self):
		return str(self._obj)
	def __getattr__(self,key):
		return self
	def __call__(self,*arg,**kwarg):
		return self
	def __getitem__(self,key):
		return self
	@property
	def __class__(self):
		return type(self._obj)
	def __lt__(self, other):
		return self._obj<other
	def __le__(self, other):
		return self._obj<=other
	def __eq__(self, other):
		return self._obj==other
	def __ne__(self, other):
		return self._obj!=other
	def __gt__(self, other):
		return self._obj>other
	def __ge__(self, other):
		return self._obj>=other

	def __hash__(self):
		return hash(self._obj)
	def __add__(self, other):
		return self._obj+other
	def __sub__(self, other):
		return self._obj-other
	def __mul__(self, other):
		return self._obj*other
	def __truediv__(self, other):
		return self._obj/other
	def __floordiv__(self, other):
		return self._obj//other
	def __mod__(self, other):
		return self._obj%other
	def __divmod__(self, other):
		return divmod(self._obj,other)
	def __pow__(self, other, *modulo):
		return pow(self._obj,float(other),*modulo)
	def __lshift__(self, other):
		return int(self._obj)<<int(other)
	def __rshift__(self, other):
		return int(self._obj)>>int(other)
	def __and__(self, other):
		return int(self._obj)&int(other)
	def __xor__(self, other):
		return int(self._obj)^int(other)
	def __or__(self, other):
		return int(self._obj)|int(other)
	def __radd__(self, other):
		return other+self._obj
	def __rsub__(self, other):
		return other-self._obj
	def __rmul__(self, other):
		return other*self._obj
	def __rtruediv__(self, other):
		return other/self._obj
	def __rfloordiv__(self, other):
		return other//self._obj
	def __rmod__(self, other):
		return other%self._obj
	def __rdivmod__(self, other):
		return divmod(other,self._obj)
	def __rpow__(self, other, *modulo):
		return pow(other,float(other),*modulo)
	def __rlshift__(self, other):
		return int(other)<<int(self._obj)
	def __rrshift__(self, other):
		return int(other)>>int(self._obj)
	def __rand__(self, other):
		return int(other)&int(self._obj)
	def __rxor__(self, other):
		return int(other)^int(self._obj)
	def __ror__(self, other):
		return int(other)|int(self._obj)
	def __neg__(self):
		return -self._obj
	def __abs__(self):
		return abs(self._obj)
	def __invert__(self):
		return 1/self._obj
	def __complex__(self):
		return complex(self._obj)
	def __bool__(self):
		return bool(self._obj)
	def __int__(self):
		return int(self._obj)
	def __float__(self):
		return float(self._obj)
	def __round__(self, *ndigits):
		return round(self._obj,*ndigits)
	def __trunc__(self):
		return trunc(self._obj)
	def __floor__(self):
		return floor(self._obj)
	def __ceil__(self):
		return ceil(self._obj)

class default(_defaultVal):
	__slots__=['__default', '_obj']
	def __init__(self,default_val,obj=_noobj):
		self.__default=default_val
		if obj is _noobj:
			# to be removed, this is here for backwards compatibility
			import inspect
			self._obj=type('',(),inspect.currentframe().f_back.f_locals)()
		else:
			self._obj=obj
	def __getattr__(self,key):
		try:
			attr=getattr(self._obj,key)
			if attr!=None:
				return default(self.__default,attr)
		except:
			pass
		return _defaultVal(self.__default)
	def __call__(self,*arg,**kwarg):
		try:
			ret=self._obj(*arg,**kwarg)
			if ret!=None:
				return default(self.__default,ret)
		except:
			pass
		return _defaultVal(self.__default)
	def __getitem__(self,key):
		try:
			item=self._obj[key]
			if item!=None:
				return default(self.__default,item)
		except:
			pass
		return _defaultVal(self.__default)

class Select:
	__slots__=['_contList']
	def __init__(self,containerlist):
		self._contList=containerlist
	def findall(self, function, *args,**kwargs):
		'''method that for every member in the list calls the function with the element as a parameter and returns a new list with all elements where the function returns true.
		It is possible to append extra arguments that will be passed to the function.'''
		ret = list(cont for cont in self._contList if function(cont,*args,**kwargs))
		if not ret:
			return CallableNone
		if callable(ret[0]):
			return CallableList(ret.__iter__)
		return ModelList(ret.__iter__)
	def foreach(self,function, *args,**kwargs):
		'''method that for every member in the list calls the function with the element as a parameter and returns a new list with elements returned from the function.
		It is possible to append extra arguments that will be passed to the function.'''
		ret=[]
		for cont in self._contList:
			res=function(cont,*args,**kwargs)
			if isinstance(res,ModelList):
				ret.extend(res)
			elif res!=None:
				ret.append(res)
		if not ret:
			return CallableNone
		if callable(ret[0]):
			return CallableList(ret.__iter__)
		return ModelList(ret.__iter__)
		#return ModelList(list(function(cont,*args,**kwargs) for cont in self._contList).__iter__)
	def findfirst(self, function,default=None, *args,**kwargs):
		'''method that loops over the list members and returns the first argument where the function returns true.
		It is possible to append extra arguments that will be passed to the function.
		If no element matches the search criteria then an exeption will be raised if no default value is added to the function. If a default value is added, then that value will be returend instead.'''
		for cont in self._contList:
			try:
				if function(cont,*args,**kwargs):
					return cont
			except:
				pass
		if default is not None:
			return default
		raise StopIteration()
	def __dir__(self):
		return list((e for e in object.__dir__(self) if e[0]!='_'))
	def sorted(self, function):
		'''Method that return a sorted version of the list. The sort function takes two list elements and returns true if first element should be sorted after second element, otherwise false'''
		s=list(self._contList)
		s.sort(key=function)
		return ModelList(s.__iter__)

class ModelList:
	"AutoMAT list. An AutoMAT list can be accesed as its members, and retult will be a list of all results or result list members if results aren't ModelNone or exception, else they will be removed."
	__slots__=['_g']
	@property
	def __doc__(self):
		return self._g.__doc__
	@property
	def select(self):
		'''Select object contains filter functitons and function that can operate on every single list member'''
		return Select(self)
	def __dir__(self):
		ret=set()
		for e in self.__iter__():
			for d in e.__dir__():
				ret.add(d)
		ret.update(('select','index'))
		return list(ret)
	def __init__(self,generator):#todo ,*args,**kwargs):
		self._g=generator
	def __hash__(self):
		vals=tuple(self.__iter__())
		if len(vals)==0:
			return hash(None)
		return hash(vals)
	def __iter__(self):
		return self._g()# todo*self._args,**self._kwargs)
	def __getitem__(self,key):
		if isinstance(key,int):
			if key < 0:
				l = list(self)
				key=len(l)+key
				if key < 0:
					return CallableNone
				return l[key]
			return next(_itertools.islice(self.__iter__(), key, None), CallableNone)
		elif isinstance(key,slice):
			def generator():
				for i in list(self)[key]:
					yield i
			return ModelList(generator)
		else:
			try:
				return next((i for i in self._g() if i.shortName.val() == key))
			except:
				raise IndexError(f'{key} is not a valid index')
	def index(self,value, *args, **kwargs):
		return next(idx for idx, val in enumerate(self.__iter__()) if val == value)
	def __len__(self):
		return sum(1 for _ in self.__iter__())
	def __contains__(self,val):
		try:
			next((e for e in self if e==val))
			return True
		except:
			return False
	def __bool__(self):
		return next(self.__iter__(),None) is not None
	def __add__(self,other):
		def generator():
			for a in self._g():
				yield a
			for a in other:
				yield a
		return ModelList(generator)
	def __getattr__(self,val):
		def generator():
			for i in self.__iter__():
				res=getattr(i,val,None)
				if res == None:
					continue
				if isinstance(res,ModelList):
					for j in res:
						if j == None:
							continue
						yield j
				else:
					yield res
		first = next(generator(), None)
		if first is None:
			return CallableNone
		if callable(first): # check if generator is empty, if so return ModelNone
			return CallableList(generator)
		return ModelList(generator)
	def __repr__(self):
		vals=list(self.__iter__())
		return repr(vals)
	def __str__(self):
		vals=list((str(i) for i in self.__iter__()))
		return str(vals)
	def __eq__(self,other):
		# Compare element-wise against any iterable. The old shortcut `hash(other)==hash(self)`
		# was wrong for hashable comparands: it gave false positives on hash collisions and
		# false negatives for the empty case (hash(()) != hash(None)), so `emptylist == ()`
		# returned False while `emptylist == []` returned True.
		try:
			otheriter=iter(other)
		except TypeError:
			return False
		for i in self.__iter__():
			try:
				j=next(otheriter)
			except StopIteration:
				return False   # other is shorter
			if i!=j:
				return False
		try:
			next(otheriter)
		except StopIteration:
			return True        # both exhausted -> equal
		return False           # other is longer
	def __ne__(self,other):
		return not self==other

class CallableList(ModelList):
	"AutoMAT list of callables, if called then returning list of call results"
	__slots__=()
	def __call__(self, *argv, **kwarg):
		ret=[]
		for i in self._g():
			result = i(*argv, **kwarg)
			if result != None:
				ret.append(result)
		if not ret:
			return CallableNone
		if callable(ret[0]):
			return CallableList(ret.__iter__)
		return ModelList(ret.__iter__)

class ModelNoneType:
	'''Automat extended none type used to indicate that an element does not exist or has no value'''
	__slots__=[]
	_hash=hash(None)
	def __dir__(self):
		return []
	def __init__(self):
		assert 'ModelNone' not in globals()
	@classmethod
	def __hash__(cls):
		return cls._hash
	@classmethod
	def __iter__(cls):
		return ().__iter__()
	def __getitem__(self,key):
		return CallableNone
	def __len__(self):
		return 0
	def __bool__(self):
		return False
	def __contains__(self,val):
		return False
	def __getattr__(self,val):
		# this function returns ModelNone since it ensures that it still is possible to fetch members from missing model items.
		return CallableNone
	def __repr__(self):
		return 'ModelNone'
	def __str__(self):
		return ''
	@classmethod
	def __eq__(cls,val):
		# ModelNone equals only None and another ModelNone. The old `hash(val)==cls._hash`
		# raised TypeError on unhashable operands (dict/list/set) -- exactly the guardless
		# `obj.missing == [...]` reads this singleton exists to make safe -- and could give
		# false positives on hash collisions.
		return val is None or isinstance(val, ModelNoneType)
	@classmethod
	def __ne__(cls,val):
		return not (val is None or isinstance(val, ModelNoneType))
	def __add__(self, val):
		if hasattr(val, '__iter__'):
			return val
		raise AssertionError('Cannot add ModelNone with object of type ' + type(val).__name__)
	def __instancecheck__(self, instance):
		# `isinstance(x, ModelNone)` -- x is treated as the value under test (not a class),
		# so answer it directly instead of issubclass(x, ...), which raised for non-class x.
		return instance is None or isinstance(instance, ModelNoneType)

#ModelNone=ModelNoneType()

def _ModelNone_init(self):
	assert 'CallableNone' not in globals(), 'ModelNone/CallableNone is a singleton'
ModelNone=CallableNone=type('ModelNoneType', (ModelNoneType,),  {'__doc__':ModelNoneType.__doc__, '__init__': _ModelNone_init, '__call__': (lambda *argv, **kwarg: CallableNone)})()
del _ModelNone_init
	
class singleiterator:
	__slots__=('_ret')
	def __iter__(self):
		return self
	def __init__(self,ret):
		self._ret=ret
	@property
	def __doc__(self):
		return self._ret.__doc__
	def __next__(self):
		if self._ret is None:
			raise StopIteration()
		ret=self._ret
		self._ret=None
		return ret

class Finding:
	"""What validate() returns for a model that does not hold: a description and the requirements it rests on.

	A validation rule returns an Error, a Warning or an Info, and nothing when it holds. The requirements are
	there for a tool to match on, to ignore a finding for instance."""
	__slots__=('descr', 'reqs')
	def __init__(self, descr, *reqs):
		self.descr = descr
		self.reqs = reqs
	def __str__(self):
		return ''.join(f'[{req}] ' for req in self.reqs) + str(self.descr)
	def __repr__(self):
		return f'{type(self).__name__}({", ".join(repr(arg) for arg in (self.descr, *self.reqs))})'

class Error(Finding):
	"A validation finding: the model is not valid."
	__slots__=()
	_severity = 3

class Warning(Finding):
	"""A validation finding: the model is usable as it is.

	The name is also a Python builtin. A module compiled with Cython that gets it only from a star import uses the
	builtin, and a rule returning that is taken to hold: such a module imports this class by name."""
	__slots__=()
	_severity = 2

class Info(Finding):
	"A validation finding that is information only."
	__slots__=()
	_severity = 1

def _worse(first, second):
	"The more severe of two validate() results, None being no finding; the first on a tie."
	if second is None or first is not None and first._severity >= second._severity:
		return first
	return second

def _finding(rule, *args):
	"""The finding of one validation rule called with args, None when it holds.

	A rule written with assert still works: the assert it fails is an Error. Any other value a rule returns is no
	finding, since rules written before findings existed may return a value of their own. Any other exception is a
	bug in the rule: it is printed with the rule's own line that raised it and is an Error naming it, so the other
	rules and every other target are still validated."""
	try:
		result = rule(*args)
	except AssertionError as e:
		return Error(str(e))
	except Exception as e:
		summary, details = _ruleFailure(rule, args, e)
		print(summary + details, file=_sys.stderr)
		return Error(summary)
	return result if isinstance(result, Finding) else None

def _ruleFailure(rule, args, e):
	"""(summary, details) of a rule that raised `e`: the rule, what it validated and the exception, then where the
	rule is defined and the rule file's own line that raised, which is the line to fix."""
	code = getattr(rule, '__code__', None)
	name = getattr(rule, '__qualname__', None) or repr(rule)
	target = repr(args[-1]) if args else ''
	summary = f'Rule {name} raised {type(e).__name__} validating {target}: {e}'
	if code is None:
		return summary, ''
	details = f'\n  rule defined at {code.co_filename}:{code.co_firstlineno}'
	own = [f for f in _traceback.extract_tb(e.__traceback__) if f.filename == code.co_filename]
	if own:
		summary += f' ({own[-1].filename}:{own[-1].lineno})'
		details += f'\n  raised at {own[-1].filename}:{own[-1].lineno}: {own[-1].line}'
	return summary, details

def _worstFinding(rules, *args):
	"""The most severe finding of the rules called with args, None when they all hold.

	Every rule runs. The rules of a target are kept in a set, so stopping at the first finding would let a Warning
	hide the Error of a rule that happened to come after it."""
	worst = None
	for rule in rules:
		worst = _worse(worst, _finding(rule, *args))
	return worst

def _definitionFinding(definition, value):
	"The finding of an ecuc definition for a value of it: the definition's own constraints first, then the rules registered for it."
	return _finding(definition._validate, value) or _worstFinding(getattr(definition, '_validationConds', None) or (), value)

class _ValidatorSet(set):
	__slots__=('_name', '_home')
	def __init__(self, function):
		self.add(function)
		# no need to call super().__init__
	def __set_name__(self, owner, name):
		self._home = owner
		self._name = name
	def __get__(self, instance, owner):
		# Walk MRO starting *after* our home class so each recursion
		# advances past it — `super(owner, ...)` would re-find self and
		# loop forever when the descriptor is inherited.
		if instance is not None:
			prev_mro = getattr(super(self._home, instance), self._name, None)
		else:
			prev_mro = getattr(super(self._home, owner),    self._name, None)
		if prev_mro:
			return self | prev_mro
		return self


def _attach_validator(owner, name, func):
	"""Attach `func` to `owner.<name>` as a _ValidatorSet. Manual
	`__set_name__` invocation is required because runtime `setattr()`
	doesn't trigger the descriptor protocol's name-binding hook."""
	vs = _ValidatorSet(func)
	vs.__set_name__(owner, name)
	setattr(owner, name, vs)


def _add_validator(owner, name, func):
	"""Add `func` to `owner.<name>`'s _ValidatorSet — extending the
	existing set if `owner.__dict__` already has one, else creating a new
	descriptor. Returns True on success; False if `owner` is an immutable
	cclass that refuses setattr (caller should retry against
	`owner.__mro__[2]`). Uses `__dict__.get` (not getattr) so ancestor
	validators stay on their own classes — MRO union happens later, on
	read, via `_ValidatorSet.__get__`."""
	existing = owner.__dict__.get(name)
	if existing is not None:
		existing.add(func)
		return True
	try:
		_attach_validator(owner, name, func)
		return True
	except TypeError:
		return False

def validator(definition):
	'''Decorator to be used to add a validation condition for a BSW configuration parameter. Write your validation condition as:
	@validator(path.to.definition)
	def validator_funct(val):
		if not validation:
			return Error('errorstring', 'requirement')

	Return a Warning or an Info instead for a finding that is not an error; a failed assert is an Error too.
	path.to.definition can be replaced with autosar class
	'''
	if isinstance(definition,type):
		def inner(func):
			if _add_validator(definition, '_validator', func):
				return func
			# Concrete cdef classes refuse setattr; walk the MRO
			# looking for the first non-cdef base (skipping the
			# XmlBase / XmlHandle bridge anchors) that accepts the
			# attribute.
			for base in definition.__mro__[1:]:
				if _add_validator(base, '_validator', func):
					return func
			return func
		return inner
	else:
		def inner(func):
			try:
				definition._validationConds.add(func)
			except:
				# `_validationConds` is declared as a public cdef slot
				# on every Ecuc definition type by the generator
				# (initial value None); writing the new set goes
				# directly to the slot — no __dict__ needed.
				definition._validationConds = {func}
			return func
		return inner

def aggregation_validator(definition):
	'''Decorator to be used to add a validation condition for a BSW configuration parameter group or Autosar aggregation.
	Write your validation condition as:

	@aggregation_validator(path.to.definition)
	def validator_funct(aggregation):
		if not validation:
			return Error('errorstring', 'requirement')
	'''
	from . import complexbase
	if not isinstance(definition,complexbase.ContainerBase):
		# Post-cclass refactor (rev 1188), `autosar_r4p0.X.binding`
		# resolves to a @property emitted on cclass X, not the bare
		# Element/Elements/DictElements descriptor. Recognise this
		# shape and attach the validator to cclass X directly (so
		# the rule is X-scoped — only fires on X instances, not on
		# sibling Identifiable subclasses). `fget.__qualname__` is
		# always 'ClassName.binding_name' for the generator's
		# @cython.final @property emit.
		if isinstance(definition,(complexbase.Element, complexbase.Elements)):
			# for base classes
			owner=definition._owner
			name = '_validator'+definition._name
		elif isinstance(definition, property):
			# for non compiled type classes
			from . import autosar_r4p0
			cls_name, bname = definition.fget.__qualname__.rsplit('.', 1)
			owner = getattr(autosar_r4p0, cls_name)
			name  = '_validator' + bname
		else:
			# for compiled type classes
			owner=definition.__objclass__
			name = '_validator'+definition.__name__
		def inner(func):
			if _add_validator(owner, name, func):
				return func
			for base in owner.__mro__[1:]:
				if _add_validator(base, name, func):
					return func
			return func
		return inner
	else:
		def inner(func):
			try:
				definition._validationCondGrouped.add(func)
			except:
				# Public cdef slot on every Ecuc definition type; see
				# `validator()` above.
				definition._validationCondGrouped = {func}
			return func
		return inner


class DefaultValueDefinition:
	"Default value"
	__slots__=('_parent', '_def')
	def __init__(self, parent, definition):
		self._parent = parent
		self._def = definition
	def val(self):
		return str(self._def)
	def ref(self):
		return self._def
	def parent(self):
		"Return parent to this container."
		return self._parent
	def __repr__(self):
		return repr(self._parent) + '.definition'


class DefaultValueType():
	"Default value"
	__slots__=('_parent', '_def')
	def __init__(self,parent,definition):
		self._parent = parent
		self._def=definition
	def val(self):
		return self._def.defaultValue.val()
	def parent(self):
		"Return parent to this container."
		return self._parent
	def module(self):
		return self._parent.module()
	@property
	def definition(self):
		return DefaultValueDefinition(self, self._def)
	def validate(self):
		"Run validation for this container: None if valid, else its most severe finding (an Error, Warning or Info)."
		if not self._def:
			return Error('Definition is missing')
		return _definitionFinding(self._def, self)
	def editor(self,*args,**kwargs):
		name=self._def.shortName.val()
		setattr(self._parent.editor(*args,**kwargs),name,self.val())
		return getattr(self._parent,name).editor(*args,**kwargs)
	def model(self):
		"Return the automat container model representing this object"
		return self
	def __repr__(self):
		return repr(self._parent)+'.'+self._def.shortName.val()
	def __str__(self):
		return str(self._parent)+'/'+self._def.shortName.val()
	@property
	def __doc__(self):
		return str(self._def.desc.l2[0].val())
