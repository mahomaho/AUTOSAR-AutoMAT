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

from .support import *
import lxml.etree as ET
from collections import defaultdict
from functools import reduce

AR_NS='{http://autosar.org/schema/r4.0}'
AR={None : AR_NS}
def no_ns(tag):
	return tag.replace(AR_NS,'')

class ContainerBase(object):
	__slots__=()
	def __iter__(self):
		return singleiterator(self)
	def __len__(self):
		return 1
	def __bool__(self):
		return True
	def edit(self,file=None,undo=None):
		#todo: get fileInfo
		from . import edit
		if file is not None:
			from .. import LoadFile
			file=LoadFile(file)
		return edit.Editor(self,file,undo)
	def path(self):
		names=[]
		cont=self
		from ..autosar_r4p0 import Group
		while cont._parent is not None:
			if isinstance(cont,Group.Identifiable):
				names.append(cont._xml[0].find('{http://autosar.org/schema/r4.0}SHORT-NAME').text)
			else:
				child=cont._parent.__dict__[cont._binding._childname]
				if child is cont:
					names.append(cont._binding._name)
				else:
					names.append(cont._binding._name+'['+str(child.index(cont))+']')
			cont=cont._parent
		names.append('autosar')
		return '.'.join(reversed(names))
	def parent(self):
		return self._parent
	def file(self):
		def generator():
			for xml in self._xml:
				try:
					yield xml.base
				except:
					print(f'aaaaaaa {self.path()}, {self._xml}')
		return ModelList(generator)

class SimpleTypeBase(ContainerBase):
	__slots__=('_xml','_parent','_binding')
	_instances=[]
	def __init__(self):
		self._xml=()
	def _setup(self):
		self._instances.append(self)
	def _unsetup(self):
		self._instances.remove(self)
	def __lt__(self, other):
		return self._value()<other
	def __le__(self, other):
		return self._value()<=other
	def __eq__(self, other):
		return self._value()==other
	def __ne__(self, other):
		return self._value()!=other
	def __gt__(self, other):
		return self._value()>other
	def __ge__(self, other):
		return self._value()>=other
	def _setxml(self,xml,binding,parent=None):
		self._parent=parent
		self._simpleType(xml.text)
		self._xml=(xml,)
		self._binding=binding
		if parent is not None:
			parent._children.append(self)
	def _appendxml(self,other):
		if self._xml[0].text!=other._xml[0].text:
			print(f'Error: Merging simple content at {self.path()} where value differs {self._xml[0].text}:{self._xml[0].base} != {other._xml[0].text}:{other._xml[0].base}')
		if self._xml[0].attrib!=other._xml[0].attrib:
			print(f'Error: Merging simple content at {self.path()} where value differs {self._xml[0].attrib}:{self._xml[0].base} != {other._xml[0].attrib}:{other._xml[0].base}')
		self._xml=(*self._xml,other._xml[0])
	def _merge(self,other,splitkey=None):
		if self._xml[0].text!=other._xml[0].text:
			print(f'Error: Merging simple content at {self.path()} where value differs {self._xml[0].text}:{self._xml[0].base} != {other._xml[0].text}:{other._xml[0].base}')
		if self._xml[0].attrib!=other._xml[0].attrib:
			print(f'Error: Merging simple content at {self.path()} where value differs {self._xml[0].attrib}:{self._xml[0].base} != {other._xml[0].attrib}:{other._xml[0].base}')
		self._xml=(*self._xml,other._xml[0])
	@property
	def __class__(cls):
		return cls._simpleType
	def _value(self):
		return self._simpleType(self._xml[0].text)
	def __str__(self):
		return str(self._value())
	def __repr__(self):
		return type(self).__name__+': '+repr(self._value())
	def __hash__(self):
		return hash(self._value())
	def replace(self,*arg):
		return str(self).replace(*arg)
	def __getitem__(self,key):
		return self._value()[key]
	def __len__(self):
		return len(self._value())
	def __getattr__(self,name):
		return getattr(self._value(),name)

class ModelReference(SimpleTypeBase):
	__slots__=()
	"""This primitive denotes a name based reference. For detailed syntax see the xsd.pattern.

* first slash (relative or absolute reference) [optional]
* Identifier  [required]
* a sequence of slashes and Identifiers [optional]

This primitive is used by the meta-model tools to create the references."""
#	def __init__(self,val):
#		pass
	from ..autosar_r4p0 import SimpleTypes
	_simpleType=SimpleTypes.REF__SIMPLE
	def _setup(self):
		self._instances.append(self)
		self._dests[self.DEST]._references[self._value()].append(self)
	def _unsetup(self):
		self._instances.remove(self)
		self._dests[self.DEST]._references[self._value()].remove(self)	
	@property
	def __class__(self):
		return ModelReference
	def __hash__(self):
		return hash(repr(self))
	#@property
	#def DEST(self):
	#	dest=self._xml.attrib['DEST']
	#	return self._dests[dest]
	@property
	def Ref(self):
		from .. import autosar
		return reduce(getattr,self._value()[8:].split('.'),autosar)
	def _value(self):
		"get absolute path to reference if possible, else throw exeption"
		cont=self._xml[0].text
		if cont[0]!='/':
			return cont.rsplit('.',1)[-1]
		return 'autosar'+cont.replace('/','.')
	def __eq__(self,other):
		if isinstance(other,ModelReference):
			return repr(other)==repr(self)
	def __ne__(self,other):
		return not self.__eq__(other)
	def __str__(self):
		try:
			return str(self._value())
		except:
			return self._xml[0].text
	def __repr__(self):
		return type(self).__name__+': '+self.__str__()+' ['+self._dests[self.DEST].__name__+']'

class SimpleEnumTypeBase(SimpleTypeBase):
	__slots__=()
	def __hash__(self):
		return hash(self._value())

class SimpleNumericalTypeBase(SimpleTypeBase):
	__slots__=()
	def __hash__(self):
		return hash(self._value())
	def __add__(self, other):
		return self._value()+other
	def __sub__(self, other):
		return self._value()-other
	def __mul__(self, other):
		return self._value()*other
	def __truediv__(self, other):
		return self._value()/other
	def __floordiv__(self, other):
		return self._value()//other
	def __mod__(self, other):
		return self._value()%other
	def __divmod__(self, other):
		return divmod(self._value(),other)
	def __pow__(self, other, *modulo):
		return pow(self._value(),float(other),*modulo)
	def __lshift__(self, other):
		return int(self._value())<<int(other)
	def __rshift__(self, other):
		return int(self._value())>>int(other)
	def __and__(self, other):
		return int(self._value())&int(other)
	def __xor__(self, other):
		return int(self._value())^int(other)
	def __or__(self, other):
		return int(self._value())|int(other)
	def __radd__(self, other):
		return other+self._value()
	def __rsub__(self, other):
		return other-self._value()
	def __rmul__(self, other):
		return other*self._value()
	def __rtruediv__(self, other):
		return other/self._value()
	def __rfloordiv__(self, other):
		return other//self._value()
	def __rmod__(self, other):
		return other%self._value()
	def __rdivmod__(self, other):
		return divmod(other,self._value())
	def __rpow__(self, other, *modulo):
		return pow(other,float(other),*modulo)
	def __rlshift__(self, other):
		return int(other)<<int(self._value())
	def __rrshift__(self, other):
		return int(other)>>int(self._value())
	def __rand__(self, other):
		return int(other)&int(self._value())
	def __rxor__(self, other):
		return int(other)^int(self._value())
	def __ror__(self, other):
		return int(other)|int(self._value())
	def __neg__(self):
		return -self._value()
	def __abs__(self):
		return abs(self._value())
	def __invert__(self):
		return 1/self._value()
	def __complex__(self):
		return complex(self._value())
	def __int__(self):
		return int(self._value())
	def __float__(self):
		return float(self._value())
	def __round__(self, *ndigits):
		return round(self._value(),*ndigits)
	def __trunc__(self):
		return trunc(self._value())
	def __floor__(self):
		return floor(self._value())
	def __ceil__(self):
		return ceil(self._value())

class ComplexTypeBase(ContainerBase):
	_xml=()
	_binding=None
	_parent=None
	def __init__(self):
		self._children=[]
	def children(self):
		def generator():
			for c in self._children:
				yield c
		return ModelList(generator)
	def _setup(self):
		self._instances.append(self)
		for element in self._xmlchildren.values():
			me=self
			while not isinstance(me,element._parenttype):
				me=me._parent
			element._setup(me)
	def _unsetup(self):
		self._instances.remove(self)
		for element in self._xmlchildren.values():
			me=self
			while not isinstance(me,element._parenttype):
				me=me._parent
			element._unsetup(me)	
	def _setxml(self,xml,binding,parent=None):
		self._xml=(xml,)
		self._binding=binding
		self._parent=parent
		for child in xml.iterchildren('{*}*'):
			tag=child.tag.replace('{http://autosar.org/schema/r4.0}','')
			if tag in self._xmlchildren:
				element=self._xmlchildren[tag]
				me=self
				while not isinstance(me,element._parenttype):
					me=me._parent
				element._setxml(me,child)
		if parent:
			# replace with special solution for root element
			parent._children.append(self)
	def _appendxml(self,other):
		self._xml=(*self._xml,other._xml[0])
		for element in self._xmlchildren.values():
			me=self
			that=other
			while not isinstance(me,element._parenttype):
				me=me._parent
				that=that._parent
			element._appendxml(me,that)
	def _merge(self,other,splitkey=None):
		if splitkey is not None:
			splitelements= tuple(key.split('.')[0] for key in splitkey)
		else:
			splitelements=()
		self._xml=(*self._xml,other._xml[0])
		for element in self._xmlchildren.values():
			me=self
			that=other
			while not isinstance(me,element._parenttype):
				me=me._parent
				that=that._parent
			if element._name in splitelements:
				element._appendxml(me,that)
			else:
				element._merge(me,that)
	def _matchkey(self,*key):
		try:
			splitkeys=iter(self._binding._splitkey)
			for keyval in key:
				splitkey=next(splitkeys)
				ref=self
				for cont in splitkey.split('.'):
					ref=getattr(ref,cont)
				if ref!=keyval:
					return False
			return True
		except StopIteration as e:
			raise AssertionError('Trying to index array with more arguments than splitkeys available')
		
	def __dir__(self):
		ret=[]
		for d in object.__dir__(self):
			if d[0]!='_':
				a=getattr(self,d)
				if a:
					ret.append(d)
		return ret
	def __repr__(self):
		return type(self).__name__+':'+str(self.path())

def _init():
	from ..autosar_r4p0 import Group
	def __dir__shortName(self):
		ret=[o for o in object.__dir__(self) if o[0]!='_' and getattr(self,o)!=ModelNone]
		ret.extend(str(c.shortName) for c in self._children if isinstance(c,Group.Referrable))
		return ret
	def __getattr__shortName(self,name):
		ret=next((child for child in self._children if isinstance(child,Group.Referrable) and child.shortName==name),None)
		if ret is None:
			raise AttributeError(f'No subcontainer named {name}' in {self.path()})
		return ret
	Group.Referrable.__dir__=__dir__shortName
	Group.Referrable.__getattr__=__getattr__shortName
	Group.AUTOSAR.__dir__=__dir__shortName
	Group.AUTOSAR.__getattr__=__getattr__shortName
	def references(self):
		def generator():
			path=self.path()
			for base in type(self).__mro__[1:-4]: # ignore self class, and obj and complexbase, groupbase and containerbase
				if hasattr(base,'_references'):
					for ref in base._references.get(path,()):
						yield ref
		return ModelList(generator)
	Group.Referrable.references=references
	class InstanceRef:
		def __get__(self,instance,owner):
			return print('todo')
	Group.AtpInstanceRef.InstanceRef=InstanceRef()
	
class Element(object):
	_numInstancesMax=1
	__slots__=('_parenttype','_name','_simple','_numInstancesMin','_splitable','_splitkey','_xmlname','_desttype','_childname','__doc__')
	def _setup(self,parent):
		child=parent.__dict__[self._childname]
		if child!=ModelNone:
			child._setup()
	def _unsetup(self,parent):
		child=parent.__dict__[self._childname]
		if child!=ModelNone:
			child._unsetup()
	def __init__(self,parenttype,name,simple,numInstancesMin,splitable,splitkey,xmlname,desttype,childname,doc):
		self._parenttype=parenttype
		self._name=name
		self._simple=simple
		self._numInstancesMin=numInstancesMin
		self._splitable     =splitable     
		self._splitkey       =splitkey
		self._xmlname        =xmlname
		self._desttype       =desttype
		self._childname=childname
		self.__doc__=doc
	def _setxml(self,instance,xml):
		childobj=self._desttype()
		try:
			instance.__dict__[self._childname]=childobj # must be set to be able to get path
			childobj._setxml(xml,self,instance)
		except:
			instance.__dict__[self._childname]=ModelNone
			print(f'Invalid content at {instance.path()}.{self._name}, object will be ignored')
	def _appendxml(self,to,other):
		otherval=other.__dict__[self._childname]
		if otherval==ModelNone:
			return
		otherval._parent=to
		toval=to.__dict__[self._childname]
		if toval==ModelNone:
			to.__dict__[self._childname]=otherval
			to._children.append(otherval)
			otherval._setup()
			return
		toval._appendxml(otherval)
	def _merge(self,to,other):
		otherval=other.__dict__[self._childname]
		if otherval==ModelNone:
			return
		otherval._parent=to
		toval=to.__dict__[self._childname]
		if toval==ModelNone:
			to.__dict__[self._childname]=otherval
			to._children.append(otherval)
			otherval._setup()
			return
		if not self._splitable:
			print(f'Error: Trying to merge unmergeable content at {toval.path()} from files {[otherval._xml[0].base,*(xml.base for xml in toval._xml)]}')
			return
		toval._merge(otherval)
	def __get__(self, instance, owner):
		if instance is None:
			return self
		return instance.__dict__[self._childname]
	def __set__(self,instance,value):
		raise AttributeError() # to make it a data descriptor

class Elements(object):
	__slots__=('_parenttype','_name','_simple','_numInstancesMin','_splitable','_splitkey','_numInstancesMax','_xmlname','_desttype','_childname','__doc__')
	def __init__(self,parenttype,name,simple,numInstancesMin,splitable,splitkey,numInstancesMax,xmlname,childtypes,childname,doc):
		self._parenttype=parenttype
		self._name=name
		self._simple=simple
		self._numInstancesMin=numInstancesMin
		self._splitable=splitable     
		self._splitkey=splitkey
		self._numInstancesMax=numInstancesMax
		self._xmlname=xmlname
		self._desttype=childtypes
		self._childname=childname
		self.__doc__=doc
	def _setup(self,parent):
		children=parent.__dict__[self._childname]
		for child in children:
			child._setup()
	def _unsetup(self,parent):
		children=parent.__dict__[self._childname]
		for child in children:
			child._unsetup()
	def __get__(self, instance, owner):
		if instance is None:
			return self
		def generator():
			for i in instance.__dict__[self._childname]:
				yield i
		generator.__doc__=self.__doc__
		ret=ModelList(generator)
		ret._instance=instance
		ret._element=self
		return ret
	def __set__(self,instance,value):
		raise AttributeError() # to make it a data descriptor
	def _appendxml(self,to,other):
		otherval=other.__dict__[self._childname]
		if len(otherval)==0:
			return
		for val in otherval:
			val._parent=to
		toval=to.__dict__[self._childname]
		if len(toval)==0:
			to.__dict__[self._childname]=otherval
			to._children.extend(otherval)
			for v in otherval:
				v._setup()
			return
		assert 0,f'Trying to merge unmergeable content'
	def _merge(self,to,other):
		otherval=other.__dict__[self._childname]
		if len(otherval)==0:
			return
		for val in otherval:
			val._parent=to
		toval=to.__dict__[self._childname]
		if len(toval)==0:
			to.__dict__[self._childname]=otherval
			to._children.extend(otherval)
			for v in otherval:
				v._setup()
			return
		if not self._splitable:
			print(f'Error: Trying to merge unmergeable content arrays at {to.path}.{self._name}, content from {otherval[0]._xml[0].base} will be ignored')
			return
		merge={}
		tolist=defaultdict(list)
		def generator(val,splitkey):
			yield type(val)
			for key in splitkey:
				ret=val
				for spl in key.split('.'):
					ret=getattr(ret,spl,ModelNone)
				yield ret
		for t in toval:
			key=tuple(generator(t,self._splitkey))
			#assert key not in merge, f'Mergeble content within file without unique split key'
			merge[key]=t
		#otherkeys=set()
		for o in otherval:
			key=tuple(generator(o,self._splitkey))
			#assert key not in otherkeys,f'Mergeable content within file without unique split key'
			#otherkeys.add(key)
			if key in merge:
				merge[key]._merge(o,self._splitkey)
			else:
				to._children.append(o)
				o._setup()
				merge[key]=o
		children=list(merge.values())
		assert len(children) <= self._numInstancesMax, f'To many child instances ({len(children)} > {self._numInstancesMax}) of {self._name} in {to.path()} after merge'
		to.__dict__[self._childname]=children
	def _setxml(self,instance,xml):
		if isinstance(self._desttype,dict):
			children=instance.__dict__[self._childname]
			for child in xml.iterchildren('{*}*'):
				tag=no_ns(child.tag)
				if tag in self._desttype:
					assert len(children) < self._numInstancesMax, f'To many child instances in {no_ns(xml.tag)}, file {child.base}, line {child.sourceline}'
					childtype=self._desttype[tag]
					childobj=childtype()
					try:
						children.append(childobj) # must be set to be able to get path
						childobj._setxml(child,self,instance)
					except:
						children.pop()
						print(f'Invalid content at {instance.path()}, object will be ignored')
		else:
			children=instance.__dict__[self._childname]
			assert len(children) < self._numInstancesMax, f'To many child instances in {no_ns(xml.tag)}, file {child.base}, line {child.sourceline}'
			childobj=self._desttype()
			try:
				children.append(childobj) # must be set to be able to get path
				childobj._setxml(xml,self,instance)
			except:
				children.pop()
				print(f'Invalid content at {instance.path()}, object will be ignored')			

class Attribute:
	def __init__(self,simpletype,xmlname,required,doc):
		self._simpletype=simpletype
		self._xmlname   =xmlname
		self._required  =required
		self.__doc__=doc
	def __get__(self, instance, owner):
		if instance is None:
			return self
		xml=instance._xml[0]
		if self._xmlname in xml.attrib:
			return self._simpletype(xml.attrib[self._xmlname])
		return ModelNone
	def __set__(self,instance,value):
		raise AttributeError() # to make it a data descriptor
