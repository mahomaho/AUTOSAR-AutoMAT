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
		else:
			newxml.text=str(val)
# 	def setbase(child):
# 		child.__dict__['base']=file
# 		for subchild in child.iterchildren():
# 			setbase(subchild)
# 	setbase(newxml)
	e=newtype()
	childref=parent.__dict__[element._childname]
	if type(childref) is list:
		childref.append(e)
	else:
		parent.__dict__[element._childname]=e
	e._setxml(newxml,element,parent)
	return e
		
	
class Editor(object):
	def save(self):
		if self._file:
			with open(str(self._file),'wb') as file:
				file.write(ET.tostring(self._file._root,pretty_print=True, xml_declaration=True, encoding='utf-8'))
		else:
			from .. import files
			filenames=set((xml.base for cont in self._cont for xml in cont._xml))
			for filename in filenames:
				fileH=files.get(filename)
				with open(str(fileH),'wb') as file:
					file.write(ET.tostring(fileH._root,pretty_print=True, xml_declaration=True, encoding='utf-8'))
	def delete(self):
		if self._file is not None:
			files=(self._file,)
		else:
			files=(xml.base for xml in self._xml)
		for file in files:
			if self._cont._binding is not None:
				editor=Editor(self._cont._parent,self._file,self._undo)
				eval('del editor.'+self._cont.__iter__().__next__().path().rsplit('.')[-1],{'editor':editor})
			else:
				for child in self._cont._xmlchildren.values():
					self.__delattr__(child._name)
				self._cont._xml=tuple((xml for xml in self._cont._xml if xml.base!=file._file))
				file.delete()
	def _createchild(self, cont,element,val=None,newtype=None):
		if isinstance(element._desttype,dict):
			if newtype==None:
				assert len(element._desttype)==1, 'Cannot create arraymember when multiple member types supported and no type selected'
				newtype=next(element._desttype.values().__iter__())
			else:
				newtype=next(t for t in element._desttype.values() if t.__name__==newtype)
		else:
			newtype=element._desttype
		files=iter(xml.base for xml in cont._xml if self._file is None or xml.base==self._file)
		newcont=_create(cont,element,next(files),val,newtype)
		for file in files:
			_complement(newcont,file)
		newcont._setup()
		if type(cont.__dict__[element._childname]) is not list:
			cont.__dict__[element._childname]=newcont
		else:
			cont.__dict__[element._childname].append(newcont)
		return newcont

	def __init__(self,container,file=None,undo=None):
		self.__dict__['_cont']=container
		self.__dict__['_file']=file
		self.__dict__['_undo']=undo
	def _dirshortName(self):
		ret=set()
		for c in self._cont.__iter__():
			ret.update(str(child.shortName) for child in c._children if isinstance(child,Group.Referrable))
		return ret
	def __dir__(self):
		return list(_dirmembers(self._cont) | self._dirshortName())
	def __str__(self):
		return str(self._cont)
	def __repr__(self):
		return 'Editor of '+repr(self._cont)
	def __delattr__(self, name):
		'''
		To be handled:
		delete of individual
		delete of array
		delete with file specified
		delete of attribute
		'''
		if self._undo:
			class Undo:
				_xml=tuple((xml.base,ET.tostring(xml)) for xml in self._cont._xml if xml.base in self._files)
				_file=self._file
				_path=self._cont.path()
				_name=name
				def redo(self,undo=None):
					if undo:
						class Redo:
							_path=self._path
							_files=self._files
							_name=self._name
							def redo(self,undo=None):
								Editor(eval(self._path),self._files,self._undo).__delattr__(self._name)
						undo.append(Redo())
			self._undo.append(Undo())
		def delcont(cont,file):
			if file:
				remaining=tuple((x for x in cont._xml if x.base!=file))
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
						delcont(child,file)
			if len(remaining)==0:
				cont._unsetup()
				cont._parent._children.remove(cont)
				c=cont._parent.__dict__[cont._binding._childname]
				if isinstance(c,list):
					c.remove(cont)
				else:
					cont._parent.__dict__[cont._binding._childname]=ModelNone
				cont._parent=None
				cont._binding=None
			cont._xml=remaining
		for child in getattr(self._cont,name):
			delcont(child,self._file)
	def __setattr__(self,name,val):
		'''
		To be handled:
		set existing individual with value
		set non existing individual with value
		set multiple exiting to value
		set multiple existing to array of value
		
		set existing individual with element
		set non existing individual with element
		set multiple exiting to element
		set multiple existing to array of element
		
		handle non specified file
		handle specified file
		
		set shortName to value
		
		set attribute to value		
		'''
		assert not isinstance(self._cont,ModelList) or '_scalar' in self._cont.__dict__ != isinstance(val,list), 'A list can only be assigned to a list and a scalar to a scalar'
		containers=list(self._cont.__iter__())
		values=val if isinstance(val,list) else (val,)
		assert len(containers)==len(values), 'Can only assign a list to a list of equal size'
		if name=='shortName':
			#todo: update all references
			sgfd
		for cont,val in zip(containers,values):
			element=getattr(type(cont),name)
			if type(element) is Attribute:
				val=element._simpletype(val)
				assert self._file is None or len(cont._xml)==1,'Element attributes are not splitable, they must be same in all files'
				for xml in cont._xml:
					xml.attrib[element._xmlname]=str(val)
			else:
				child=cont.__dict__[element._childname]
				if not isinstance(child,list):
					if element._simple:
						val=element._desttype._simpleType(val)
						if child==ModelNone:
							self._createchild(cont,element,val)
						else:
							if val==child:
								# nothing to do. return
								return
							for xml in child._xml:
								xml.text=str(val)
	@property
	def __doc__(self):
		return self._cont.__doc__
	def __setitem__(self,rollno,name):
		djhh
	def __getitem__(self,key):
		'''
		To be handled:
		self is element array name is existing short name
		self is element array with only one type and name is string=shortName
		self is element array with mutiple types and type specified and name is string=shortName
		self is element array with mutiple types and name is tuple, type and shortName
		'''
		if not isinstance(self._cont, ModelList) or '_scalar' in self._cont.__dict__:
			raise TypeError(f'{type(next(self._cont.__iter__()))} is not subscriptable')
		cont=list(self._cont.__iter__())
		if isinstance(key,int):
			if key==-1 or key==len(cont):
				element=self._cont.__dict__['_element']
				instance=self._cont.__dict__['_instance']
				assert not element._simple, 'Operation will result in creation of a simple element without value specified'
				assert element._numInstancesMax > len(cont),'Max number of children reached'
				newtype=self._cont.__dict__.get('_selected',None)
				res=self._createchild(instance,element,newtype=newtype)
				return Editor(res,self._file,self._undo)
			assert key >=0 and key < len(cont),'Index out of range'
			return Editor(cont[key],self._file,self._undo)
		else:
			assert isinstance(key,str),f'Cannot index element with {type(key)}' 
			if self._cont!=ModelNone:
				dest=self._cont[key]
				if dest!=ModelNone:
					return Editor(dest,self._file,self._undo)
			binding=self._cont.__dict__['_element']
			instance=self._cont.__dict__['_instance']
			assert binding._numInstancesMax > len(cont),'Max number of children reached'
			newtype=self._cont.__dict__.get('_selected',None)
			res=self._createchild(instance,binding,newtype=newtype)
			self._createchild(res,type(res).shortName,key)
			return Editor(res,self._file,self._undo)

	def __getattr__(self,name):
		'''
		To be handled:
		name is existing short name
		name is element
		name is attribute
		name is element array
		'''
		cont=getattr(self._cont,name)
		if callable(cont):#callable(element):
			def call(*args,**kwargs):
				ret=getattr(self._cont,name)(*args,**kwargs)
				if self._file is None:
					return Editor(ret,None,self._undo)
				def generator():
					for r in ret:
						_complement(r, self._file)
						yield r
				l=ModelList(generator)
				if not isinstance(ModelList,ret):
					l._scalar=True
				elif '_selected' in ret.__dict__:
					l._element=ret._element
					l._instance=ret._instance
					l._selected=ret._selected
				return Editor(l,self._file,self._undo)
			return call
		elif isinstance(cont,Group.Referrable) and cont.shortName==name:
			def generator():
				if self._file is not None:
					_complement(cont,self._file)
				for c in cont:
					yield c
			l=ModelList(generator)
			if len(cont)==1:
				l._scalar=True
			return Editor(l,self._file,self._undo)
		if isinstance(self._cont,ModelList):
			if '_scalar' in self._cont.__dict__:
				self.__dict__['_cont']=next(self._cont.__iter__())
				#iscallable=callable(getattr(self._cont,name))
			else:
				if name=='select':
					return Editor(self._cont.select,self._file,self._undo)
				#first=next(self._cont.__iter__(),None)
				#if first is not None
				#assert first is not None, 'Cannot get attribute from empty list'
		#else:
			#iscallable=callable(getattr(self._cont,name))
		#element=getattr(type(first),name)
		#elif type(element) is Attribute:
		#	return getattr(self._cont,name).todoChangeToGenericWithElements
		if not isinstance(self._cont,ModelList):
			element=getattr(type(self._cont),name)
			if isinstance(element,Element):
				res=getattr(self._cont,name)
				if res is ModelNone and element._simple:
					return ModelNone
				def generator():
					res=getattr(self._cont,name)
					if res is ModelNone:
						res=self._createchild(self._cont, element)
					else:
						if self._file is not None:
							_complement(res, self._file)
					yield res
				res=ModelList(generator)
				res._scalar=True
				return Editor(res,self._file,self._undo)
			else:
				res=getattr(self._cont,name)
				res._element=element
				res._instance=self._cont
				return Editor(res,self._file,self._undo)
		else:
			cont=list(self._cont.__iter__())
			def generator():
				for i in cont:
					element=getattr(type(i),name)
					a=getattr(i,name)
					if isinstance(element,Elements):
						for aa in a:
							if self._file is not None:
								_complement(aa,self._file)
							yield aa
					elif a==ModelNone:
						# create container
						assert not element._simple, 'Operation will result in creation of a simple child without content specified'
						if not self._file:
							assert element._splitable or len(i._xml)==1,'Operation will result in a creation of a child to a splited parent without file specified'
						newcont=element._desttype()
						newcont._parent=i
						newcont._binding=element
						i._children.append(newcont)
						i.__dict__[element._childname]=newcont
						for file in (xml.base for xml in i._xml if self._file is None or xml.base==self._file):
							_complement(newcont,file)
					else:
						if self._file is not None:
							_complement(a,self._file)
						yield a
			if len(cont)>0:
				generator.__doc__=getattr(type(cont[0]),name).__doc__
			return Editor(ModelList(generator),self._file,self._undo)
