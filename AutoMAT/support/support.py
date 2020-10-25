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

class default:
	__exception=False
	__stat=None
	def __init__(self,default,env=None,*,stat=None):
		self.__default=default
		if stat is not None:
			if stat:
				self.__stat=stat
			else:
				self.__stat=default
				self.__exception=True
			return
		elif env is None:
			import inspect
			frame = inspect.currentframe()
			env=frame.f_back.f_locals
		self.__stat=type('',(),env)()
	def __dir__(self):
		return self.__stat.__dir__()
	def __repr__(self):
		return self.__stat.__repr__()
	def __str__(self):
		return str(self.__stat)
	def __getattr__(self,key):
		if self.__exception:
			return self
		try:
			return default(self.__default,stat=getattr(self.__stat,key))
		except Exception as e:
			self.__exception=True
			self.__stat=self.__default
			return self
	def __call__(self,*arg,**kwarg):
		if self.__exception:
			return self
		try:
			return default(self.__default,stat=self.__stat.__call__(*arg,**kwarg))
		except:
			self.__exception=True
			self.__stat=self.__default
		return self
	def __getitem__(self,key):
		if self.__exception:
			return self
		try:
			return default(self.__default,stat=self.__stat[key])
		except:
			self.__exception=True
			self.__stat=self.__default
		return self
	
	@property
	def __class__(self):
		return type(self.__stat)
	def __lt__(self, other):
		return self.__stat<other
	def __le__(self, other):
		return self.__stat<=other
	def __eq__(self, other):
		return self.__stat==other
	def __ne__(self, other):
		return self.__stat!=other
	def __gt__(self, other):
		return self.__stat>other
	def __ge__(self, other):
		return self.__stat>=other

	def __hash__(self):
		return hash(self.__stat)
	def __add__(self, other):
		return self.__stat+other
	def __sub__(self, other):
		return self.__stat-other
	def __mul__(self, other):
		return self.__stat*other
	def __truediv__(self, other):
		return self.__stat/other
	def __floordiv__(self, other):
		return self.__stat//other
	def __mod__(self, other):
		return self.__stat%other
	def __divmod__(self, other):
		return divmod(self.__stat,other)
	def __pow__(self, other, *modulo):
		return pow(self.__stat,float(other),*modulo)
	def __lshift__(self, other):
		return int(self.__stat)<<int(other)
	def __rshift__(self, other):
		return int(self.__stat)>>int(other)
	def __and__(self, other):
		return int(self.__stat)&int(other)
	def __xor__(self, other):
		return int(self.__stat)^int(other)
	def __or__(self, other):
		return int(self.__stat)|int(other)
	def __radd__(self, other):
		return other+self.__stat
	def __rsub__(self, other):
		return other-self.__stat
	def __rmul__(self, other):
		return other*self.__stat
	def __rtruediv__(self, other):
		return other/self.__stat
	def __rfloordiv__(self, other):
		return other//self.__stat
	def __rmod__(self, other):
		return other%self.__stat
	def __rdivmod__(self, other):
		return divmod(other,self.__stat)
	def __rpow__(self, other, *modulo):
		return pow(other,float(other),*modulo)
	def __rlshift__(self, other):
		return int(other)<<int(self.__stat)
	def __rrshift__(self, other):
		return int(other)>>int(self.__stat)
	def __rand__(self, other):
		return int(other)&int(self.__stat)
	def __rxor__(self, other):
		return int(other)^int(self.__stat)
	def __ror__(self, other):
		return int(other)|int(self.__stat)
	def __neg__(self):
		return -self.__stat
	def __abs__(self):
		return abs(self.__stat)
	def __invert__(self):
		return 1/self.__stat
	def __complex__(self):
		return complex(self.__stat)
	def __int__(self):
		return int(self.__stat)
	def __float__(self):
		return float(self.__stat)
	def __round__(self, *ndigits):
		return round(self.__stat,*ndigits)
	def __trunc__(self):
		return trunc(self.__stat)
	def __floor__(self):
		return floor(self.__stat)
	def __ceil__(self):
		return ceil(self.__stat)

class Select:
	def __init__(self,containerlist):
		self._contList=containerlist
	def findall(self, function, *args,default=None,**kwargs):
		def generator():
			for cont in self._contList:
				if function(cont,*args,**kwargs):
					yield cont
		return ModelList(generator)
	def findfirst(self, function, *args,default=None,**kwargs):
		for cont in self._contList:
			if function(cont,*args,**kwargs):
				return cont
		if default is not None:
			return default
		raise StopIteration()
	def __dir__(self):
		ret=list((e for e in object.__dir__(self) if e[0]!='_'))
		# check if elementlist
		if hasattr(self._contList,'_element') and isinstance(self._contList._element._desttype,dict):
			ret.extend((t.__name__+'s' for t in self._contList._element._desttype.values()))
			#for cont in self._contList:
			#	if isinstance(cont._binding._desttype,dict):
			#		ret.update((dtype.__name__+'s' for dtype in cont._binding._desttype.values()))
			#	else:
			#		ret.add('select'+cont._binding._desttype.__name__)
		return list(ret)
	def __getattr__(self,name):
		if not hasattr(self._contList,'_element') or name[:-1] not in (t.__name__ for t in self._contList._element._desttype.values()):
			raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{name}'")
		#if name not in self.__dir__():
		#	raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{name}'")
		def op():
			def generator():
				for cont in self._contList:
					if type(cont).__name__==name[:-1]:
						yield cont
			ret=ModelList(generator)
			ret._selected=name[0:-1]
			ret._element=self._contList._element
			ret._instance=self._contList._instance
			return ret
		return op

class ModelList:
	@property
	def __doc__(self):
		return self._g.__doc__
	@property
	def select(self):
		return Select(self)
	def __dir__(self):
		ret=set(('select',))
		for i in self.__iter__():
			ret.update(dir(i))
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
		if isinstance(key,int) or isinstance(key,slice):
			vals=tuple(self.__iter__())
			return vals[key]
		else:
			def generator():
				called=False
				for i in self.__iter__():
					called=True
					if i._matchkey(key):
						yield i
				assert called, 'Cannot get item from empty list'
			return ModelList(generator)
	def __len__(self):
		return sum(1 for _ in self.__iter__())
	def __contains__(self,val):
		vals=tuple(self.__iter__())
		return val in vals
	def __bool__(self):
		try:
			next(self.__iter__())
			return True
		except:
			return False		
	def __getattr__(self,val):
		first=next(self.__iter__(),None)
		assert first is not None, 'Cannot get attribute from empty list'
		try:
			if callable(getattr(type(first),val)):
				def call(*args,**kwargs):
					def generator():
						for i in self.__iter__():
							res=getattr(i,val)(*args,**kwargs)
							if isinstance(res,ModelList):
								for r in res:
									yield r
							else:
								yield res
					return ModelList(generator)
				return call
		except:pass
		def generator():
			for i in self.__iter__():
				res=getattr(i,val)
				if isinstance(res,ModelList):
					for j in res:
						yield j
				else:
					yield res
		return ModelList(generator)
	def __repr__(self):
		vals=list(self.__iter__())
		if len(vals)==1:
			return repr(vals[0])
		return repr(vals)
	def __str__(self):
		vals=list(self.__iter__())
		if len(vals)==1:
			return str(vals[0])
		return str(vals)

class ModelNoneType(ModelList):
	def __init__(self):
		assert 'ModelNone' not in globals()
	def __hash__(self):
		return hash(None)
	def __iter__(self):
		return ().__iter__()
	def __getitem__(self,key):
		raise KeyError('Cannot get item from ModelNone')
	def __len__(self):
		return 0
	def __bool__(self):
		return False
	def __contains__(self,val):
		return False
	def __getattr__(self,val):
		raise AttributeError(f'Cannot get attribute {val} from ModelNone')
	def __repr__(self):
		return 'ModelNone'
	def __eq__(self,val):
		return hash(val)==hash(None)
	def __ne__(self,val):
		return hash(val)!=hash(None)
	def __instancecheck__(self,cls):
		return cls is ModelNoneType or cls is type(None)

ModelNone=ModelNoneType()	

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
