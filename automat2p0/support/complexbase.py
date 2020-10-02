from automat2p0 import Group
import automat2p0
import lxml.etree as ET
from collections import defaultdict
from operator import __getitem__

class default:
	__exception=False
	__stat=None
	def __init__(self,default,env=None):
		if env is None:
			import inspect
			frame = inspect.currentframe()
			self.__stat=type('',(),frame.f_back.f_locals)()
		else:
			self.__stat=env
		self.__default=default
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
			self.__stat=getattr(self.__stat,key)
		except Exception as e:
			self.__exception=True
			self.__stat=self.__default
		return self
	def __call__(self,*arg,**kwarg):
		if self.__excetion:
			return self
		try:
			self.__stat=self.__stat.__call__(*arg,**kwarg)
		except:
			self.__exception=True
			self.__stat=self.__default
		return self
	def __getitem__(self,key):
		if self.__excetion:
			return self
		try:
			self.__stat=self.__stat[key]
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

def no_ns(tag):
	return tag.replace('{http://autosar.org/schema/r4.0}','')

class SimpleTypeBase(object):
	__slots__=('_xml','_parent')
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
	def _setxml(self,xml,parent=None):
		self._xml=xml
	def _merge(self,other,splitkey=None):
		if isinstance(self._xml,list):
			self._xml.append(other)
		else:
			self._xml=[self._xml,other]
	@property
	def __class__(cls):
		return cls._simpleType
	def _value(self):
		if isinstance(self._xml,list):
			return self._simpleType(self._xml[0].text)
		else:
			return self._simpleType(self._xml.text)
	def __str__(self):
		if isinstance(self._xml,list):
			return self._xml[0].text
		else:
			return self._xml.text
	def __repr__(self):
		return type(self).__name__+': '+self.__str__()
	def __hash__(self):
		return hash(ET.tostring(self._xml))
	def replace(self,*arg):
		return str(self).replace(*arg)
	def __getitem__(self,key):
		return self._value()[key]
	def __len__(self):
		return len(self._value())

class ReferenceBase(SimpleTypeBase):
	__slots__=()
	"""This primitive denotes a name based reference. For detailed syntax see the xsd.pattern.

* first slash (relative or absolute reference) [optional]
* Identifier  [required]
* a sequence of slashes and Identifiers [optional]

This primitive is used by the meta-model tools to create the references."""
#	def __init__(self,val):
#		pass
	@property
	def __class__(cls):
		return cls
	def _setxml(self,xml,parent=None):
		self._xml=xml
	def _merge(self,other,splitkey=None):
		if isinstance(self._xml,list):
			self._xml.append(other)
		else:
			self._xml=[self._xml,other]
	def __hash__(self):
		return hash(repr(self))
	@property
	def DEST(self):
		dest=self._xml.attrib['DEST']
		return self._dests[dest]
	@property
	def Ref(self):
		autosar=self._parent
		while autosar._parent!=None:
			autosar=autosar._parent
		return eval(self._value(),{'autosar':autosar})
	def _value(self):
		"get absolute path to reference if possible, else throw exeption"
		if isinstance(self._xml,list):
			cont=self._xml[0].text
		else:
			cont=self._xml.text
		if cont[0]!='/':
			#todo
			raise AssertionError()
		return 'autosar'+cont.replace('/','.')
	def __eq__(self,other):
		if isinstance(other,ReferenceBase):
			return repr(other)==repr(self)
	def __neq__(self,other):
		return not self.__eq__(other)
	def __str__(self):
		try:
			return self._value()
		except:
			return self._xml.text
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

class Path:
	def __init__(self,cont):
		self._cont=cont
	def __repr__(self):
		names=[]
		cont=self._cont
		while cont._parent is not None:
			if isinstance(cont,Group.Identifiable):
				names.append(str(cont.shortName))
			cont=cont._parent
		names.append('autosar')
		names.reverse()
		return '.'.join(names)
	def model(self):
		return self._cont
				

class ComplexTypeBase:
	_xml=None
	def _setxml(self,xml,parent=None):
		self._xml=xml
		for child in xml.iterchildren():
			tag=child.tag.replace('{http://autosar.org/schema/r4.0}','')
			if tag in self._children:
				self._children[tag]._setxml(self,child)
	def _merge(self,other,splitkey=None):
		if splitkey is not None:
			splitelements= tuple(key.split('.')[0] for key in splitkey)
		else:
			splitelements=()
		if isinstance(self._xml,list):
			self._xml.append(other)
		else:
			self._xml=[self._xml,other]
		for element in self._children.values():
			if element._name in splitelements:
				#todo: validate equal, set xml tag
				#assert self==other,f'Splitkey container not equal'
				pass
			else:
				element._merge(self,other)
	def path(self):
		return Path(self)
	def __dir__(self):
		ret=[]
		for d in object.__dir__(self):
			if d[0]!='_':
				a=getattr(self,d)
				if a is not None:
					ret.append(d)
		return ret
	def __repr__(self):
		return type(self).__name__+':'+str(self.path())

def __dir__shortName(self):
	ret=[o for o in object.__dir__(self) if o[0]!='_' and getattr(self,o) is not None]
	for child in self._children.values():
		e=getattr(self,child._name)
		if isinstance(e,Group.Referrable):
			ret.append(str(e.shortName))
		elif isinstance(e,ElementArray):
			names=(str(i.shortName) for i in e if isinstance(i,Group.Referrable))
			ret.extend(names)
	return ret
def __getattr__shortName(self,name):
	for child in self._children.values():
		e=getattr(self,child._name)
		if isinstance(e,Group.Referrable):
			if e.shortName==name:
				return e
		elif isinstance(e,ElementArray):
			for i in e:
				if isinstance(i,Group.Referrable) and i.shortName==name:
					return i
	raise KeyError(name)

def _init():
	Group.Referrable.__dir__=__dir__shortName
	Group.Referrable.__getattr__=__getattr__shortName
	Group.AUTOSAR.__dir__=__dir__shortName
	Group.AUTOSAR.__getattr__=__getattr__shortName
	
class SimpleElement(object):
	_splitable=True
	__slots__=('_name','_numInstancesMin','_xmlname','_desttype','_childname','__doc__')
	def __init__(self,name,numInstancesMin,xmlname,desttype,childname,doc):
		self._name=name
		self._numInstancesMin=numInstancesMin
		self._xmlname        =xmlname
		self._desttype       =desttype
		self._childname=childname
		self.__doc__=doc
	def _setxml(self,instance,xml):
		childobj=self._desttype(instance)
		setattr(instance,self._childname,childobj)
		childobj._setxml(xml,self)
	def _merge(self,to,other):
		otherval=other.__dict__[self._childname]
		if otherval is None:
			return
		otherval._parent=to
		toval=to.__dict__[self._childname]
		if toval is None:
			to.__dict__[self._childname]=otherval
			return
		if not self._splitable:
			assert issubclass(self._desttype,SimpleTypeBase), f'Trying to merge unmergeable content {self._xmlname} in class {to.__class__.__name__}'
			# todo implement binary compare
		toval._merge(otherval)
	def __get__(self, instance, owner):
		if instance is None:
			return self._desttype
		ret=instance.__dict__[self._childname]
		return ret
class SimpleElements(object):
	__slots__=('_name','_numInstancesMin','_numInstancesMax','_xmlname','_childtypes','_childname','__doc__')
	_splitable=False
	def __init__(self,name,numInstancesMin,numInstancesMax,xmlname,desttype,childname,doc):
		self._name=name
		self._numInstancesMin=numInstancesMin
		self._numInstancesMax=numInstancesMax
		self._xmlname        =xmlname
		self._childtypes       =desttype
		self._childname=childname
		self.__doc__=doc
	def _setxml(self,instance,xml):
		if isinstance(self._childtypes,dict):
			children=[]
			for child in xml.iterchildren():
				tag=no_ns(child.tag)
				if tag in self._childtypes:
					assert len(children) < self._numInstancesMax, f'To many child instances in {no_ns(xml.tag)}, file {child.base}, line {child.sourceline}'
					childtype=self._childtypes[tag]
					childobj=childtype(instance)
					children.append(childobj)
					childobj._setxml(child,self)
			instance.__dict__[self._childname]=children
		else:
			assert len(instance.__dict__[self._childname]) < self._numInstancesMax, f'To many child instances in {no_ns(xml.tag)}, file {child.base}, line {child.sourceline}'
			childobj=self._childtypes(instance)
			instance.__dict__[self._childname].append(childobj)
			childobj._setxml(xml,self)
	def _merge(self,to,other):
		otherval=other.__dict__[self._childname]
		if len(otherval)==0:
			return
		for val in otherval:
			val._parent=to
		toval=to.__dict__[self._childname]
		if len(toval)==0:
			to.__dict__[self._childname]=otherval
			return
		assert self._splitable,f'Trying to merge unmergeable content'
	def __get__(self, instance, owner):
		return ElementArray(instance,self)
class Element(object):
	__slots__=('_name','_numInstancesMin','_splitable','_splitkey','_xmlname','_desttype','_childname','__doc__')
	def __init__(self,name,numInstancesMin,splitable,splitkey,xmlname,desttype,childname,doc):
		self._name=name
		self._numInstancesMin=numInstancesMin
		self._splitable     =splitable     
		self._splitkey       =splitkey
		self._xmlname        =xmlname
		self._desttype       =desttype
		self._childname=childname
		self.__doc__=doc
	def _setxml(self,instance,xml):
		#self._xml=(xml,)
		childobj=self._desttype(instance)
		instance.__dict__[self._childname]=childobj
		childobj._setxml(xml,self)
	def _merge(self,to,other):
		otherval=other.__dict__[self._childname]
		if otherval is None:
			return
		otherval._parent=to
		toval=to.__dict__[self._childname]
		if toval is None:
			to.__dict__[self._childname]=otherval
			return
		if not self._splitable:
			assert issubclass(self._desttype,SimpleTypeBase), f'Trying to merge unmergeable content {self._xmlname} in class {to.__class__.__name__}'
			# todo implement binary compare
		toval._merge(otherval)
		
	def __get__(self, instance, owner):
		if instance is None:
			return self._desttype
		ret=instance.__dict__[self._childname]
		return ret

class _ElementsBase(object):
	__slots__=('_name','_numInstancesMin','_splitable','_splitkey','_numInstancesMax','_childtypes','_childname','__doc__')
	def __init__(self,name,numInstancesMin,splitable,splitkey,numInstancesMax,childtypes,childname,doc):
		self._name=name
		self._numInstancesMin=numInstancesMin
		self._splitable     =splitable     
		self._splitkey       =splitkey
		self._numInstancesMax=numInstancesMax
		self._childtypes     =childtypes
		self._childname=childname
		self.__doc__=doc
	def _merge(self,to,other):
		otherval=other.__dict__[self._childname]
		if len(otherval)==0:
			return
		for val in otherval:
			val._parent=to
		toval=to.__dict__[self._childname]
		if len(toval)==0:
			to.__dict__[self._childname]=otherval
			return
		assert self._splitable,f'Trying to merge unmergeable content'
		merge={}
		tolist=defaultdict(list)
		for t in toval:
			key=(type(t),tuple(eval('default(None).t.'+key,{'default':default,'t':t}) for key in self._splitkey))
			#todo
			#if key in tomerge:
			#	if isinstance(tomerge[key],list):
			#		tomerge[key].append(t)
			if isinstance(t,Group.Referrable):
				merge[key]=t
			else:
				tolist[key].append(t)
		otherlist=defaultdict(list)
		for o in otherval:
			key=(type(o),tuple(eval('default(None).o.'+key,{'default':default,'o':o}) for key in self._splitkey))
			if isinstance(o,Group.Referrable):
				if key in merge:
					merge[key]._merge(o,self._splitkey)
				else:
					merge[key]=o
			else:
				assert key not in tolist,f'Trying to merge unsplittable list'
				otherlist[key].append(o)
		tolist.update(otherlist)
		merge=list(merge.values())
		merge.extend((item for sublist in tolist.values() for item in sublist))
		to.__dict__[self._childname]=merge

	def _setxml(self,instance,xml):
		#self._xml=(xml,)
		#self._parent=parent
		if isinstance(self._childtypes,dict):
			children=[]
			for child in xml.iterchildren():
				tag=no_ns(child.tag)
				if tag in self._childtypes:
					assert len(children) < self._numInstancesMax, f'To many child instances in {no_ns(xml.tag)}, file {child.base}, line {child.sourceline}'
					childtype=self._childtypes[tag]
					childobj=childtype(instance)
					children.append(childobj)
					childobj._setxml(child,self)
			instance.__dict__[self._childname]=children
		else:
			childtype=self._childtypes
			childobj=childtype(instance)
			if not isinstance(instance.__dict__[self._childname],list):
				instance.__dict__[self._childname]=[]
			instance.__dict__[self._childname].append(childobj)
			childobj._setxml(xml,self)
			assert len(instance.__dict__[self._childname]) < self._numInstancesMax, f'To many child instances in {no_ns(xml.tag)}, file {child.base}, line {child.sourceline}'
			

class Elements(_ElementsBase):
	def __get__(self, instance, owner):
		return ElementArray(instance,self)

class ElementArray:
	def __init__(self,instance,element):
		self._instance=instance
		self._element=element
	def __getitem__ (self,key):
		children=self._instance.__dict__[self._element._childname]
		if isinstance(key,int):
			return children[key]
		elif isinstance(self._element._childtypes,dict) and isinstance(key, type):
			assert key in self._element._childtypes.values(),f'the key type {str(key)} is not a valid type under this element'
			return list(x for x in children if isinstance(x, key))
		else:
			if isinstance(key,str):
				key=(key,)
			argiter=iter(key)
			if isinstance(key[0],type):
				children=self.__getitem__(next(argiter))
			splitkeys=iter(self._element._splitkey)
			for arg in argiter:
				splitkey=next(splitkeys)
				children=(child for child in children if eval("child."+splitkey)==arg)
			children=list(children)
			assert len(children)>0,f'No child matches the key {key}' 
			assert len(children)==1,f'More than one ({len(children)}) matches the key {key}'
			return children[0]
	def __len__(self):
		return len(list(self._instance.__dict__[self._element._childname]))
	def __repr__(self):
		return repr(list(self._instance.__dict__[self._element._childname]))
		

class ElementSelector(_ElementsBase):
	def __get__(self, instance, owner):
		array=instance.__dict__[self._childname]
		if len(array)==0:
			return None
		return array[0]

class Attribute:
	def __init__(self,simpletype,xmlname,required,doc):
		self._simpletype=simpletype
		self._xmlname   =xmlname
		self._required  =required
		self.__doc__=doc
	def __get__(self, instance, owner):
		try:
			if self._xmlname in instance._xml.attrib:
				return self._simpletype(instance._xml.attrib[self._xmlname])
			return None
		except:
			#todo
			return None
