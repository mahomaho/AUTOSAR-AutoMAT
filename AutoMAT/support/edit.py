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

from lxml import etree as ET
from .complexbase import *
from .support import *
from copy import deepcopy
from ..autosar_r4p0 import Group

def _dirmembers(cont):
	ret=set()
	for c in cont.__iter__():
		ret.update((d for d in object.__dir__(c) if d[0]!='_'))
	return ret

def _getparent(cont,element):
	parentlist=((type(cont),[]),)
	while True:
		nextlist=[]
		for parent,path in parentlist:
			for xmlname,e in parent._xmlchildren.items():
				if e is element:
					return path,xmlname
				elif type(e._desttype) is dict:
					if len(e._desttype)==1:
						desttype=e._desttype.values().__iter__().__next__()
						nextlist.append((desttype,(*path,(e._name,desttype))))
				elif issubclass(e._desttype,ComplexTypeBase):
					nextlist.append((e._desttype,(*path,(e._name,e._desttype))))
		assert len(nextlist) > 0, 'bug in automat'
		parentlist=nextlist
				
# 				xmlname=next((xmlname for xmlname,e in parent._xmlchildren.items() if e is element),None)
# 				if xmlname is not None:
# 					break
# 				nextlist.extend(parent._children)
# 		if xmlname is not None:
# 			break
# 		assert len(nextlist)>0,'Parent does not exist, create it first'
# 		parentlist=nextlist
		#todo: ensure file in parent
	return parent,xmlname

def _complement(cont,file):
	if file in (xml.base for xml in cont._xml):
		return
	assert cont._parent is not None,'automat error'
	assert cont._binding._splitable, 'current action will result in creation of a container split for a non splitable container'

	assert len(cont._xml) > 0, 'automat error'
	val=cont._xml[0]
	newcont=_create(cont._parent,cont._binding,file,val,type(cont))
	cont._appendxml(newcont)
	
def _create(parent,element,file,val=None,newtype=None):
	# find xml parent
	path,xmlname=_getparent(parent,element)
	xmlparent=parent
	_complement(xmlparent,file)
	for p,desttype in path:
		ret=getattr(xmlparent,p)
		if ret==ModelNone:
			xmlparent=_create(xmlparent,getattr(type(xmlparent),p),file,newtype=desttype)
		else:
			if isinstance(ret,ModelList):
				xmlparent=ret[0]
			else:
				xmlparent=ret				
			_complement(xmlparent,file)
	#_complement(xmlparent,file)
	parentxml=next((xml for xml in xmlparent._xml if xml.base==file))
	if isinstance(element,Elements):
		# add eventual group
		if isinstance(element._desttype,dict):
			assert newtype is not None,'Cannot create child to node where multiple types are supported without type specified'
			if parentxml.find(AR_NS+xmlname) is None:
				parentxml=ET.SubElement(parentxml,AR_NS+xmlname)
			newxml=ET.SubElement(parentxml,AR_NS+next((xname for xname,atype in element._desttype.items() if atype is newtype)))
		else:
			newtype=element._desttype
			newxml=ET.SubElement(parentxml,AR_NS+xmlname)
	else:
		newtype=element._desttype
		newxml=ET.SubElement(parentxml,AR_NS+xmlname)
	if val is not None:
		if type(val) is ET._Element:
			newxml.text=val.text
			newxml.attrib.update(val.attrib)
			for key in element._splitkey:
				keyroot=key.split('.')[0]
				elem=getattr(newtype,keyroot)
				subelement=val.find(AR_NS+elem._xmlname)
				if subelement is not None:
					newxml.append(deepcopy(subelement))
		elif issubclass(newtype,Group.Referrable):
			binding=getattr(newtype,'shortName')
			val=binding._desttype._valueType(val)
			shortName=ET.SubElement(newxml,AR_NS+'SHORT-NAME')
			shortName.text=str(val)
		else:
			val=newtype._valueType(val)
			newxml.text=str(val)
	e=newtype()
	childref=parent.__dict__[element._childname]
	if type(childref) is list:
		childref.append(e)
	else:
		parent.__dict__[element._childname]=e
	e._setxml(newxml,element,parent)
	return e
		

class Editor(object):
	__slots__=('_instance','_file','_undo')
	def _createchild(self,binding,val=None,newtype=None):
		if isinstance(self._instance,ElementList):
			parent=self._instance._instance
		else:
			parent=self._instance
		if isinstance(binding._desttype,dict):
			if newtype==None:
				assert len(binding._desttype)==1, 'Cannot create arraymember when multiple member types supported and no type selected'
				newtype=next(binding._desttype.values().__iter__())
			else:
				newtype=next(t for t in binding._desttype.values() if t.__name__==newtype)
		else:
			newtype=binding._desttype
		files=iter((xml.base for xml in parent._xml) if self._file is None else (self._file,))
		newcont=_create(parent,binding,next(files),val,newtype)
		for file in files:
			_complement(newcont,file)
		newcont._setup()
		return newcont
	@property
	def __class__(self):
		return type(self._instance)
	@property
	def __dict__(self):
		return self._instance.__dict__
	def __repr__(self):
		return self._instance.__repr__()
	def __init__(self, instance,file=None,undo=None):
		object.__setattr__(self,'_instance',instance)
		object.__setattr__(self,'_file',file)
		object.__setattr__(self,'_undo',undo)
	def __dir__(self):
		ret=list((d for d in object.__dir__(self) if d[0]!='_'))
		ret+=self._instance.__dir__()
		return ret
	def set(self,value):
		vals=tuple(self._instance)
		assert len(vals)==1,'Cannot set value to non existing element or array of elements'
		val=vals[0]
		assert val._binding._property,'Cannot set value to non property elements'
		toval=val._valueType(value)
		if self._file is not None:
			assert len(val._xml)==1 and self._file==val._xml[0].base,'Cannot set splitted property when not all variants are updated'
		if toval==val.value():
			return
		if val._binding._name=='shortName':
			val._parent._unsetup()
		for xml in val._xml:
			xml.text=str(toval)
		if val._binding._name=='shortName':
			val._parent._setup()
	def __getattr__(self,name):
		ret=getattr(self._instance,name)
		if callable(ret):
			def op(*args,**kwargs):
				res=ret(*args,**kwargs)
				if isinstance(res,ModelList) or isinstance(res,ContainerBase):
					return Editor(res,self._file,self._undo)
				return res
			return op
		elif isinstance(ret,ElementList) or isinstance(ret,ElementSelect):
			return Editor(ret,self._file,self._undo)
		elif type(ret) is ModelList:
			if self._file is not None:
				for i in ret:
					if isinstance(i,ContainerBase):	
						_complement(i,self._file)
			return Editor(ret,self._file,self._undo)
		elif isinstance(ret,ContainerBase):	
			if self._file is not None:
				_complement(ret,self._file)
			return Editor(ret,self._file,self._undo)
		elif ret==ModelNone:
			assert isinstance(self._instance,ContainerBase),'Automat error'
			binding=getattr(type(self._instance),name)
			if type(binding) is Attribute:
				return ModelNone
			if binding._property:
				return ModelNone
			ret=self._createchild(binding)
			return Editor(ret,self._file,self._undo)
		else:
			return ret
	def __setattr__(self, name, value):
		if not isinstance(self._instance,ContainerBase):
			assert self._instance._element._numInstancesMax==1,'Cannot set parameters on arrays'
			assert len(self._instance)==0,'AutoMAT bug'
			setattr(self[0],name,value)
			return
		binding=getattr(type(self._instance),name)
		if type(binding) is Attribute:
			assert self._file is None or len(self._instance._xml)==1 and self._file==self._instance._xml[0].base,'File selection makes it impossible to update attribute'
			val=binding._valueType(value)
			for xml in self._instance._xml:
				xml.attrib[binding._xmlname]=str(val)
			return
		assert binding._property,'Currently only support for setting values to properties'
		assert binding._numInstancesMax==1,'Currently only support for setting values to properties, no array updates'
		res=getattr(self._instance,name)
		if res==ModelNone:
			self._createchild(binding, value)
		else:
			Editor(res,self._file,self._undo).set(value)
	def __getitem__(self,key):
		if not isinstance(self._instance,ModelList):
			raise AttributeError('Object is not a list')
		if isinstance(key,int):
			length=len(self._instance)
			if key >=0 and key < length:
				ret=self._instance[key]
				if self._file:
					for r in ret:
						_complement(r,self._file)
				return Editor(ret,self._file,self._undo)
			assert key==-1 or key==length,'Index out of range, use -1 or arraylength to create new instance'
			key=None
		elif isinstance(key,str):
			try:
				ret=self._instance[key]
				if ret!=ModelNone:
					if self._file:
						for r in ret:
							_complement(r,self._file)
					return Editor(ret,self._file,self._undo)				
			except:
				ret=ModelNone
			assert isinstance(self._instance,ElementList),'Cannot create named container on this list.'
			assert issubclass(self._instance._element._desttype.values().__iter__().__next__(),Group.Referrable), 'This element does not contain named containers'
		else:
			raise AssertionError('Index key type not supported')
		if '_selected' in self._instance.__dict__:
			selected=self._instance._selected
		else:
			assert len(self._instance._element._desttype)==1,'Cannot create child without knowing type. Call select.[typename]s() to select type and then index the array'
			selected=None
		res=self._createchild(self._instance._element, key, newtype=selected)
		return Editor(res,self._file,self._undo)
	def __setitem__(self,key,value):
		if not isinstance(self._instance,ModelList):
			raise AttributeError('Object is not a list')
		if isinstance(key,int):
			length=len(self._instance)
			if key >=0 and key < length:
				res=self._instance[key]
				Editor(res,self._file,self._undo).set(value)
			else:
				assert key==-1 or key==length,'Index out of range, use -1 or arraylength to create new instance'
				assert isinstance(self._instance,ElementList),'index out of range for general list, can only create container on element lists'
				binding=self._instance._element
				assert binding._property,'Currently no support for setting containers, only properties'
				val=binding._valueType(value)
				self._createchild(binding, val)
		else:
			raise AttributeError('Cannot index arrays with names when setting properties')
	def delete(self):
		parent=self._instance._parent
		self._delete(self._instance)
		if parent is None:
			if self._file:
				self._file.delete()
		else:
			from files import deleteallfiles
			deleteallfiles()
	def _delete(self,cont):
		if self._file:
			remaining=tuple((x for x in cont._xml if x.base!=self._file))
			if len(cont._xml)==len(remaining):
				return
		else:
			remaining=()
		if isinstance(cont,ComplexTypeBase):
			for element in cont._xmlchildren.values():
				parent=cont
				while not isinstance(parent,element._parenttype):
					parent=parent._parent
				children=element.__get__(parent,type(parent))
				for child in children:
					self._delete(child)
		cont._xml=remaining
		if len(remaining)==0 and cont._parent is not None:
			cont._unsetup()
			cont._parent._children.remove(cont)
			c=cont._parent.__dict__[cont._binding._childname]
			if isinstance(c,list):
				c.remove(cont)
			else:
				cont._parent.__dict__[cont._binding._childname]=ModelNone
			cont._parent=None
			cont._binding=None
	def __delattr__(self, name):
		for child in getattr(self._instance,name):
			Editor(self._instance,self._file,self._undo).delete()
	def save(self):
		# ensure that all content written
		for cont in self._instance:
			pass
		if self._file:
			with open(str(self._file),'wb') as file:
				file.write(ET.tostring(self._file._root,pretty_print=True, xml_declaration=True, encoding='utf-8'))
		else:
			from .. import files
			filenames=set((xml.base for cont in self._instance for xml in cont._xml))
			for filename in filenames:
				fileH=files.get(filename)
				with open(str(fileH),'wb') as file:
					file.write(ET.tostring(fileH._root,pretty_print=True, xml_declaration=True, encoding='utf-8'))
		

# class Select:
# 	def __init__(self,containerlist,file,undo):
# 		self._contList=containerlist
# 		self._file=file
# 		self._undo=undo
# 	def findall(self, function, *args,default=None,**kwargs):
# 		def generator():
# 			for cont in self._contList:
# 				if function(cont,*args,**kwargs):
# 					if self._file is not None:
# 						_complement(cont,self._file)
# 					yield cont
# 		return Editor(ModelList(generator),self._file,self._undo)
# 	def findfirst(self, function, *args,default=None,**kwargs):
# 		for cont in self._contList:
# 			if function(cont,*args,**kwargs):
# 				if self._file is not None:
# 					_complement(cont,self._file)
# 				return Editor(cont,self._file,self._undo)
# 		if default is not None:
# 			return default
# 		raise StopIteration()
# 	def __dir__(self):
# 		ret=list((e for e in object.__dir__(self) if e[0]!='_'))
# 		# check if elementlist
# 		if hasattr(self._contList,'_element') and isinstance(self._contList._element._desttype,dict):
# 			ret.extend((t.__name__+'s' for t in self._contList._element._desttype.values()))
# 		return list(ret)
# 	def __getattr__(self,name):			
# 		def op():
# 			vals=tuple(getattr(self._contList.select,name)())
# 			if hasattr(self._contList,'_element') and self._contList._element._numInstancesMax==1:
# 				if len(vals)==0:
# 					files=iter((xml.base for xml in self._contList._instance._xml) if self._file is None else (self._file,))
# 					newtype=next((t for t in self._contList._element._desttype.values() if t.__name__==name[:-1]),None)
# 					assert newtype is not None, f'The selected type {name[:-1]} is not a valid type under {vals[0].path()}'
# 					newcont=_create(self._contList._instance,self._contList._element,next(files),newtype=newtype)
# 					for file in files:
# 						_complement(newcont,file)
# 					newcont._setup()
# 					return Editor(newcont,self._file,self._undo)
# 				else:
# 					return Editor(vals[0],self._file,self._undo)
# 			else:
# 				def generator():
# 					for cont in vals:
# 						yield cont
# 				ret=ModelList(generator)
# 				ret._selected=name[0:-1]
# 				ret._element=self._contList._element
# 				ret._instance=self._contList._instance
# 				return Editor(ret,self._file,self._undo)
# 		return op
# 
# 
# class Editor_(object):
# 	def _content(self):
# 		if isinstance(self._cont,ModelList):
# 			if '_scalar' in self._cont.__dict__ or '_element' in self._cont.__dict__ and self._cont._element._numInstancesMax==1 and len(self._cont)==1:
# 				self.__dict__['_cont']=next(self._cont.__iter__())
# 		return self._cont		
# 	def __lt__(self, other):
# 		return self._content()<other
# 	def __le__(self, other):
# 		return self._content()<=other
# 	def __eq__(self, other):
# 		return self._content()==other
# 	def __ne__(self, other):
# 		return self._content()!=other
# 	def __gt__(self, other):
# 		return self._content()>other
# 	def __ge__(self, other):
# 		return self._content()>=other
# 	def __hash__(self):
# 		return hash(self._content())
# 	def __add__(self, other):
# 		return self._content()+other
# 	def __sub__(self, other):
# 		return self._content()-other
# 	def __mul__(self, other):
# 		return self._content()*other
# 	def __truediv__(self, other):
# 		return self._content()/other
# 	def __floordiv__(self, other):
# 		return self._content()//other
# 	def __mod__(self, other):
# 		return self._content()%other
# 	def __divmod__(self, other):
# 		return divmod(self._content(),other)
# 	def __pow__(self, other, *modulo):
# 		return pow(self._content(),float(other),*modulo)
# 	def __lshift__(self, other):
# 		return int(self._content())<<int(other)
# 	def __rshift__(self, other):
# 		return int(self._content())>>int(other)
# 	def __and__(self, other):
# 		return int(self._content())&int(other)
# 	def __xor__(self, other):
# 		return int(self._content())^int(other)
# 	def __or__(self, other):
# 		return int(self._content())|int(other)
# 	def __radd__(self, other):
# 		return other+self._content()
# 	def __rsub__(self, other):
# 		return other-self._content()
# 	def __rmul__(self, other):
# 		return other*self._content()
# 	def __rtruediv__(self, other):
# 		return other/self._content()
# 	def __rfloordiv__(self, other):
# 		return other//self._content()
# 	def __rmod__(self, other):
# 		return other%self._content()
# 	def __rdivmod__(self, other):
# 		return divmod(other,self._content())
# 	def __rpow__(self, other, *modulo):
# 		return pow(other,float(other),*modulo)
# 	def __rlshift__(self, other):
# 		return int(other)<<int(self._content())
# 	def __rrshift__(self, other):
# 		return int(other)>>int(self._content())
# 	def __rand__(self, other):
# 		return int(other)&int(self._content())
# 	def __rxor__(self, other):
# 		return int(other)^int(self._content())
# 	def __ror__(self, other):
# 		return int(other)|int(self._content())
# 	def __neg__(self):
# 		return -self._content()
# 	def __abs__(self):
# 		return abs(self._content())
# 	def __invert__(self):
# 		return 1/self._content()
# 	def __complex__(self):
# 		return complex(self._content())

# 	def save(self):
# 		# ensure that all content written
# 		for cont in self._cont:
# 			pass
# 		if self._file:
# 			with open(str(self._file),'wb') as file:
# 				file.write(ET.tostring(self._file._root,pretty_print=True, xml_declaration=True, encoding='utf-8'))
# 		else:
# 			from .. import files
# 			filenames=set((xml.base for cont in self._cont for xml in cont._xml))
# 			for filename in filenames:
# 				fileH=files.get(filename)
# 				with open(str(fileH),'wb') as file:
# 					file.write(ET.tostring(fileH._root,pretty_print=True, xml_declaration=True, encoding='utf-8'))
# 	def delete(self):
# 		if self._file is not None:
# 			files=(self._file,)
# 		else:
# 			files=(xml.base for xml in self._xml)
# 		for file in files:
# 			if self._cont._binding is not None:
# 				editor=Editor(self._cont._parent,self._file,self._undo)
# 				eval('del editor.'+self._cont.__iter__().__next__().path().rsplit('.')[-1],{'editor':editor})
# 			else:
# 				for child in self._cont._xmlchildren.values():
# 					self.__delattr__(child._name)
# 				self._cont._xml=tuple((xml for xml in self._cont._xml if xml.base!=file._file))
# 				file.delete()
# 	def set(self,value):
# 		vals=tuple(self._cont)
# 		assert len(vals)>0,'Cannot set value to non existing element'
# 		for val in vals:
# 			assert val._binding._property,'Cannot set value to non property elements'
# 			toval=val._valueType(value)
# 			if toval==val:
# 				continue
# 			if self._file is not None:
# 				assert len(val._xml)==1 and self._file==val._xml[0].base,'Cannot set splitted property when not all variants are updated'
# 			if val._binding._name=='shortName':
# 				val._parent._unsetup()
# 			for xml in val._xml:
# 				xml.text=str(toval)
# 			if val._binding._name=='shortName':
# 				val._parent._setup()
# 	def _createchild(self, cont,element,val=None,newtype=None):
# 		if isinstance(element._desttype,dict):
# 			if newtype==None:
# 				assert len(element._desttype)==1, 'Cannot create arraymember when multiple member types supported and no type selected'
# 				newtype=next(element._desttype.values().__iter__())
# 			else:
# 				newtype=next(t for t in element._desttype.values() if t.__name__==newtype)
# 		else:
# 			newtype=element._desttype
# 		files=iter((xml.base for xml in cont._xml) if self._file is None else (self._file,))
# 		newcont=_create(cont,element,next(files),val,newtype)
# 		for file in files:
# 			_complement(newcont,file)
# 		newcont._setup()
# 		return newcont
# 
# 	def __init__(self,container,file=None,undo=None):
# 		self.__dict__['_cont']=container
# 		self.__dict__['_file']=file
# 		self.__dict__['_undo']=undo
# 	def _dirshortName(self):
# 		ret=set()
# 		for c in self._cont.__iter__():
# 			ret.update(str(child.shortName) for child in c._children if isinstance(child,Group.Referrable))
# 		return ret
# 	def __dir__(self):
# 		return list(_dirmembers(self._cont) | self._dirshortName())
# 	def __str__(self):
# 		return str(self._cont)
# 	def __repr__(self):
# 		return 'Editor of '+repr(self._cont)
# 	def __delattr__(self, name):
# 		'''
# 		To be handled:
# 		delete of individual
# 		delete of array
# 		delete with file specified
# 		delete of attribute
# 		'''
# 		if self._undo:
# 			class Undo:
# 				_xml=tuple((xml.base,ET.tostring(xml)) for xml in self._cont._xml if xml.base in self._files)
# 				_file=self._file
# 				_path=self._cont.path()
# 				_name=name
# 				def redo(self,undo=None):
# 					if undo:
# 						class Redo:
# 							_path=self._path
# 							_files=self._files
# 							_name=self._name
# 							def redo(self,undo=None):
# 								Editor(eval(self._path),self._files,self._undo).__delattr__(self._name)
# 						undo.append(Redo())
# 			self._undo.append(Undo())
# 		def delcont(cont,file):
# 			if file:
# 				remaining=tuple((x for x in cont._xml if x.base!=file))
# 				if len(cont._xml)==len(remaining):
# 					return
# 			else:
# 				remaining=()
# 			if isinstance(cont,ComplexTypeBase):
# 				for element in cont._xmlchildren.values():
# 					parent=cont
# 					while not isinstance(parent,element._parenttype):
# 						parent=parent._parent
# 					children=element.__get__(parent,type(parent))
# 					for child in children:
# 						delcont(child,file)
# 			if len(remaining)==0:
# 				cont._unsetup()
# 				cont._parent._children.remove(cont)
# 				c=cont._parent.__dict__[cont._binding._childname]
# 				if isinstance(c,list):
# 					c.remove(cont)
# 				else:
# 					cont._parent.__dict__[cont._binding._childname]=ModelNone
# 				cont._parent=None
# 				cont._binding=None
# 			cont._xml=remaining
# 		for child in getattr(self._cont,name):
# 			delcont(child,self._file)
# 	def __setattr__(self,name,val):
# 		'''
# 		To be handled:
# 		set existing individual with value
# 		set non existing individual with value
# 		set multiple exiting to value
# 		set multiple existing to array of value
# 		
# 		set existing individual with element
# 		set non existing individual with element
# 		set multiple exiting to element
# 		set multiple existing to array of element
# 		
# 		handle non specified file
# 		handle specified file
# 		
# 		set shortName to value
# 		
# 		set attribute to value		
# 		'''
# 		if isinstance(self._cont,ModelList):
# 			if '_scalar' in self._cont.__dict__ or '_element' in self._cont.__dict__ and self._cont._element._numInstancesMax==1 and len(self._cont)==1:
# 				self.__dict__['_cont']=next(self._cont.__iter__())
# 		assert not isinstance(self._cont,ModelList) != isinstance(val,list), 'A list can only be assigned to a list and a scalar to a scalar'
# 		containers=list(self._cont.__iter__())
# 		values=val if isinstance(val,list) else (val,)
# 		assert len(containers)==len(values), 'Can only assign a list to a list of equal size'
# 		for cont,val in zip(containers,values):
# 			element=getattr(type(cont),name)
# 			if type(element) is Attribute:
# 				val=element._valueType(val)
# 				assert self._file is None or len(cont._xml)==1 and cont._xml[0].base==self._file,'Element attributes are not splitable, they must be same in all files'
# 				for xml in cont._xml:
# 					xml.attrib[element._xmlname]=str(val)
# 			else:
# 				child=cont.__dict__[element._childname]
# 				if not isinstance(child,list):
# 					if element._property:
# 						val=element._desttype._valueType(val)
# 						if child==ModelNone:
# 							self._createchild(cont,element,val)
# 						else:
# 							if val==child:
# 								# nothing to do. return
# 								return
# 							if child._binding._name=='shortName':
# 								cont._unsetup()
# 							for xml in child._xml:
# 								xml.text=str(val)
# 							if child._binding._name=='shortName':
# 								cont._setup()
# 	@property
# 	def __doc__(self):
# 		return self._cont.__doc__
# 	def __setitem__(self,rollno,name):
# 		djhh
# 	def __getitem__(self,key):
# 		'''
# 		To be handled:
# 		self is element array name is existing short name
# 		self is element array with only one type and name is string=shortName
# 		self is element array with mutiple types and type specified and name is string=shortName
# 		self is element array with mutiple types and name is tuple, type and shortName
# 		'''
# 		if not isinstance(self._cont, ModelList) or '_scalar' in self._cont.__dict__:
# 			raise TypeError(f'{type(next(self._cont.__iter__()))} is not subscriptable')
# 		cont=list(self._cont.__iter__())
# 		if isinstance(key,int):
# 			if key==-1 or key==len(cont):
# 				element=self._cont.__dict__['_element']
# 				instance=self._cont.__dict__['_instance']
# 				assert not element._property, 'Operation will result in creation of a property element without value specified'
# 				assert element._numInstancesMax > len(cont),'Max number of children reached'
# 				newtype=self._cont.__dict__.get('_selected',None)
# 				res=self._createchild(instance,element,newtype=newtype)
# 				return Editor(res,self._file,self._undo)
# 			assert key >=0 and key < len(cont),'Index out of range'
# 			return Editor(cont[key],self._file,self._undo)
# 		else:
# 			assert isinstance(key,str),f'Cannot index element with {type(key)}' 
# 			if self._cont!=ModelNone:
# 				dest=self._cont[key]
# 				if dest!=ModelNone:
# 					return Editor(dest,self._file,self._undo)
# 			binding=self._cont.__dict__['_element']
# 			instance=self._cont.__dict__['_instance']
# 			assert binding._numInstancesMax > len(cont),'Max number of children reached'
# 			newtype=self._cont.__dict__.get('_selected',None)
# 			res=self._createchild(instance,binding,newtype=newtype)
# 			self._createchild(res,type(res).shortName,key)
# 			return Editor(res,self._file,self._undo)
# 
# 	def __getattr__(self,name):
# 		'''
# 		To be handled:
# 		name is existing short name
# 		name is element
# 		name is attribute
# 		name is element array
# 		'''
# 		cont=getattr(self._cont,name)
# 		if callable(cont):#callable(element):
# 			def call(*args,**kwargs):
# 				ret=getattr(self._cont,name)(*args,**kwargs)
# 				if self._file is None:
# 					return Editor(ret,None,self._undo)
# 				def generator():
# 					for r in ret:
# 						_complement(r, self._file)
# 						yield r
# 				l=ModelList(generator)
# 				if not isinstance(ModelList,ret):
# 					l._scalar=True
# 				elif '_selected' in ret.__dict__:
# 					l._element=ret._element
# 					l._instance=ret._instance
# 					l._selected=ret._selected
# 				return Editor(l,self._file,self._undo)
# 			return call
# 		if isinstance(self._cont,ModelList):
# 			if name=='select':
# 				return Select(self._cont,self._file,self._undo)
# 			if '_scalar' in self._cont.__dict__ or '_element' in self._cont.__dict__ and self._cont._element._numInstancesMax==1 and len(self._cont)==1:
# 				self.__dict__['_cont']=next(self._cont.__iter__())
# 		#if isinstance(cont,Group.Referrable) and cont.shortName==name:
# 		if name in self._dirshortName():
# 			def generator():
# 				if self._file is not None:
# 					_complement(cont,self._file)
# 				for c in cont:
# 					yield c
# 			l=ModelList(generator)
# 			if len(cont)==1:
# 				l._scalar=True
# 			return Editor(l,self._file,self._undo)
# 		if not isinstance(self._cont,ModelList):
# 			element=getattr(type(self._cont),name)
# 			if isinstance(element,Element):
# 				res=getattr(self._cont,name)
# 				if res is ModelNone and element._property:
# 					return ModelNone
# 				def generator():
# 					res=getattr(self._cont,name)
# 					if res is ModelNone:
# 						res=self._createchild(self._cont, element)
# 					else:
# 						if self._file is not None:
# 							_complement(res, self._file)
# 					yield res
# 				res=ModelList(generator)
# 				res._scalar=True
# 				return Editor(res,self._file,self._undo)
# 			elif isinstance(element,Attribute):
# 				return getattr(self._cont,name)
# 			else:
# 				res=getattr(self._cont,name)
# 				res._element=element
# 				res._instance=self._cont
# 				return Editor(res,self._file,self._undo)
# 		else:
# 			cont=list(self._cont.__iter__())
# 			def generator():
# 				for i in cont:
# 					element=getattr(type(i),name)
# 					a=getattr(i,name)
# 					if isinstance(element,Elements):
# 						for aa in a:
# 							if self._file is not None:
# 								_complement(aa,self._file)
# 							yield aa
# 					elif a==ModelNone:
# 						# create container
# 						assert not element._property, 'Operation will result in creation of a property child without content specified'
# 						if not self._file:
# 							assert element._splitable or len(i._xml)==1,'Operation will result in a creation of a child to a splited parent without file specified'
# 						newcont=element._desttype()
# 						newcont._parent=i
# 						newcont._binding=element
# 						i._children.append(newcont)
# 						i.__dict__[element._childname]=newcont
# 						for file in (xml.base for xml in i._xml if self._file is None or xml.base==self._file):
# 							_complement(newcont,file)
# 					else:
# 						if self._file is not None:
# 							_complement(a,self._file)
# 						yield a
# 			if len(cont)>0:
# 				generator.__doc__=getattr(type(cont[0]),name).__doc__
# 			return Editor(ModelList(generator),self._file,self._undo)
