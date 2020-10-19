from lxml import etree as ET
from automat2p0.support.complexbase import *
from automat2p0.support.support import *
from copy import deepcopy

def _dirmembers(cont):
	ret=set()
	for c in cont.__iter__():
		ret.update((d for d in object.__dir__(c) if d[0]!='_'))
	return ret

def _getparent(cont,element):
	parentlist=(cont,)
	while True:
		nextlist=[]
		for parent in parentlist:
			if isinstance(parent,ComplexTypeBase):
				xmlname=next((xmlname for xmlname,e in parent._xmlchildren.items() if e is element),None)
				if xmlname is not None:
					break
				nextlist.extend(parent._children)
		if xmlname is not None:
			break
		assert len(nextlist)>0,'Parent does not exist, create it first'
		parentlist=nextlist
		#todo: ensure file in parent
	return parent,xmlname

def _complement(cont,file):
	if file in (xml.base for xml in cont._xml):
		return
	if cont._parent is None:
		create.file
		return
	assert cont._binding._splitable, 'current action will result in creation of a container split for a non splitable container'

	val=None
	if len(cont._xml) > 0:
		val=cont._xml[0]
	newcont=_create(cont._parent,cont._binding,file,val,type(cont))
	cont._appendxml(e)
	
def _create(parent,element,file,val=None,newtype=None):
	# find xml parent
	xmlparent,xmlname=_getparent(parent,element)
	_complement(xmlparent,file)
	parentxml=next((xml for xml in xmlparent._xml if xml.base==file))
	if isinstance(element,Elements):
		# add eventual group
		if isinstance(element._desttype,dict):
			assert newtype is not None,'Cannot create child to node where multiple types are supported without type specified'
			if parentxml.find(xmlname,AR) is None:
				parentxml=ET.SubElement(parentxml,xmlname)
			newxml=ET.SubElement(parentxml,next((xname for xname,atype in element._desttype.items() if atype is newtype)))
		else:
			newtype=element._desttype
			newxml=ET.SubElement(parentxml,xmlname)
	else:
		newtype=element._desttype
		newxml=ET.SubElement(parentxml,xmlname)
	if val is not None:
		if type(val) is ET._Element:
			newxml.text=val.add_text
			newxml.attrib=deepcopy(val.attrib)
			for key in element._splitkey:
				root=key.split('.')[0]
				elem=cont.__dict__[key]
				xmlname=next(xmlname for xmlname,e in cont._xmlchildren.items() if e is elem)
				subelement=val.find(xmlname,AR)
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
	e._setxml(newxml,element,parent)
	return e
		
	
class Editor(object):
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
				type(cont)._instances.remove(cont)
				if isinstance(cont,ModelReference):
					cont._dests[cont.DEST]._references[cont._value()].remove(cont.path())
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
			xmls=child._xml
			delcont(child,self._file)
			for xml in xmls:
				if not self._file or xml.base==self._file:
					xml.getparent().remove(xml)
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
		if isinstance(key,int):
			cont=list(self._cont.__iter__())
			if key==-1 or key==len(cont):
				element=self._cont.__dict__['_element']
				instance=self._cont.__dict__['_instance']
				assert not element._simple, 'Operation will result in creation of a simple element without value specified'
				assert element._numInstancesMax > len(cont)
				newtype=self._cont.__dict__.get('_selected',None)
				res=self._createchild(instance,element,newtype=newtype)
				return Editor(res,self._file,self._undo)
			assert key >=0 and key < len(cont),'Index out of range'
			return Editor(cont[key],self._file,self._undo)
		elif '_selected' in self._cont.__dict__:
			fdhh
		else:
			asdf
	def __getattr__(self,name):
		'''
		To be handled:
		name is existing short name
		name is element
		name is attribute
		name is element array
		'''
		if name in self._dirshortName():
			cont=getattr(self._cont,name)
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
				first=self._cont
			else:
				first=next(self._cont.__iter__(),None)
				assert first is not None, 'Cannot get attribute from empty list'
		else:
			first=self._cont
		element=getattr(type(first),name)
		if callable(element):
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
		elif type(element) is Attribute:
			return getattr(self._cont,name)
		elif not isinstance(self._cont,ModelList):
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
				if self._file is not None:
					def generator():
						res=getattr(self._cont,name)
						for i in res:
							_complement(i, self._file)
							yield i
					res=ModelList(generator)
				else:
					res=getattr(self._cont,name)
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
			generator.__doc__=getattr(type(cont[0]),name).__doc__
			return Editor(ModelList(generator),self._file,self._undo)
