# This file is part of the AutoMAT distribution (https://bitbucket.com/mahomaho/AutoMAT).
# Copyright (c) 2019 Mattias Holmqvist.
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

import pyxb
from collections import defaultdict, OrderedDict
import itertools
import xml
import os
import AUTOSAR
import re
from multiprocessing import allow_connection_pickling

autosar=None
delete_callbacks = []
create_callbacks = []
set_callbacks = []

def _str2bool(v):
	v = v.lower()
	if v in ('true', '1'):
		return True
	elif v in ('false', '0'):
		return False
	else:
		print(f'Error: Invalid boolean value "{v}"')
		return False

class ModelList (list):
	def __init__(self,*args):
		list.__init__(self, *args)
		if self.__len__() > 0:
			first=self.__iter__().__next__()
			if hasattr(first,'__iter__') and not isinstance(first, str):
				if isinstance(first, ModelList):
					ret=self.foreach(lambda e: e)
				else:
					ret=self.foreach(lambda e: ModelList(e))
				self.clear()
				self.extend(ret)
	def next(self, function, *args, **kwargs):
		return next((x for x in self if function(x, *args, **kwargs)), ModelList())

	def append(self, *args, **kwargs):
		list.append(self, *args, **kwargs)
		return self
	def select(self, function, *args, **kwargs):
		ret = ModelList()
		for x in self:
			try:
				if function(x, *args, **kwargs):
					ret.append(x)
			except:
				pass
				
		return ret
	
	def __call__(self, *args, **kwargs):
		if len(self) == 0:
			return self
		raise TypeError("''ModelList' object is not callable")
	
	def default(self, arg):
		if len(self) == 0:
			return arg
		return self
	
	def isNone(self):
		return len(self) == 0
	
	def foreach(self, function, *args, **kwargs):
		ret = type(self)()
		for x in self:
			try:
				res = function(x,*args, **kwargs)
#				if hasattr(res,'__iter__'):
#				if type(res) == type(self):
				if hasattr(res,'__iter__') and not isinstance(res, str):
					ret.extend(res)
				else:
					ret.append(res)
			except:pass
		return ret
	def sort(self,key=None, reverse=False):
		list.sort(self,key=key,reverse=reverse)
		return self
		
	def __hash__(self):
		if len(self) == 0:
			return None.__hash__()
		else:
			raise TypeError('unhashable type: ModelList')
	def __add__(self,other):
		res=ModelList(self)
		res.extend(other)
		return res
	def __getitem__(self, n):
		if isinstance(n,slice):
			return ModelList(super().__getitem__(n))
		if isinstance(n,int) and n < len(self):
			return super().__getitem__(n)
		return ModelList()
	
	def __getattr__(self, name):
		if len(self) == 0:
			return ModelList()
		try:
			attr = getattr(self[0],name)
			if not isinstance(attr, ModelList) and callable(attr):
				def on_all(*args, **kwargs):
					ret = ModelList()
					for obj in self:
						try:
							res = getattr(obj, name)(*args, **kwargs)
							if hasattr(res,'__iter__') and not isinstance(res, str):
#							if issubclass(type(res), ModelList):
								ret.extend(res)
							else:
								ret.append(res)
						except: pass
					return ret
				return on_all
		except:pass
		ret = type(self)()
		for x in self:
			try:
				res = getattr(x,name)
				if type(res) == type(self):
					ret.extend(res)
				else: ret.append(res)
			except: pass
		return ret

	def __dir__(self):
		ret = list(x for x in itertools.chain(ModelList.__dict__.keys(), dir(list)) if not x.startswith('_'))
		for x in self:
			ret.extend(dir(x))
		return list(set(ret))

class NamedContainerList(ModelList):
	def __getitem__(self, name):
		if isinstance(name, int):
			return super().__getitem__(name)
		return self.next(lambda e:e.name()==name)

class FileInfo():
	fileName=None
	modified=False
	_abspath=None
	_fileInfos={}
	def __init__(self,name):
		self.fileName=name
		try:
			self._abspath=os.path.abspath(name)
		except NameError as e:
			f=open(name,'w+')
			self._abspath=os.path.abspath(name)
			f.close()
		assert(self._abspath not in self._fileInfos)
		self._fileInfos[self._abspath]=self
	@staticmethod
	def get(name):
		try:
			abspath=os.path.abspath(name)
			if abspath not in FileInfo._fileInfos:
				return FileInfo(name)
			else:
				return FileInfo._fileInfos[abspath]
		except NameError as e:
			return FileInfo(name)
		
#	def __eq__(self,other):
#		if type(other) == FileInfo:
#			return id(self) == id(other)
#		return self._abspath==os.path.abspath(other)
#	def __hash__(self):
#		return hash(self._abspath)
	def __str__(self):
		return self.fileName

class modeleditorlist():
	_model=None
	_fileInfo=None
	_undo=None
	_arg=None
	def __init__(self,model,undo,fileInfo,arg):
		self.__dict__['_model']=model
		self.__dict__['_arg']=arg
		self.__dict__['_undo']=undo
		self.__dict__['_fileInfo']=fileInfo
	def __getattr__(self,name):
		siblings=getattr(self._model,self._arg)
		if siblings.isNone():
			return ModelList()
		return getattr(siblings.foreach(lambda e:modeleditor(e,undo=self._undo,file=self._fileInfo)),name)
	def __setattr__(self,name,val):
		siblings=getattr(self._model,self._arg)
		for e in siblings:
			setattr(modeleditor(e,file=self._fileInfo,undo=self._undo),name,val)
	def __delattr__(self,name):
		siblings=getattr(self._model,self._arg)
		for e in siblings:
			delattr(modeleditor(e,file=self._fileInfo,undo=self._undo),name)
	def model(self):
		return getattr(self._model,self._arg)
	def __getitem__(self,key):
		siblings=getattr(self._model,self._arg)
		if isinstance(key,int):
			if key < len(siblings):
				if key > -len(siblings):
					if self._fileInfo is not None:
						for sibling in siblings[:key]:
							if self._fileInfo not in sibling._content:
								sibling._addfile(undo=self._undo,fileInfo=self._fileInfo)
					sibling=siblings[key]
				elif key==-len(siblings):
					# add new container first in list
					raise AssertionError('not implemented yet')
					#return self.insert(0)
				else:
					raise ValueError('Index out of range')
			elif key==len(siblings):
				# add new container first in list
				if self._fileInfo is not None:
					fileInfos=(self._fileInfo,)
				else:
					fileInfos=self._content.keys()
				for fileInfo in fileInfos:
					for sibling in siblings[:key]:
						if fileInfo not in sibling._content:
							sibling._addfile(undo=self._undo,fileInfo=fileInfo)
				return modeleditor(self._model,file=self._fileInfo,undo=self._undo,property=self._arg)
			else:
				raise ValueError('Index out of range')
		elif not issubclass(self._model.type(self._arg),model_namedcontainer):
			raise AttributeError('this is not a list of named containers, index must be integer')
		else:
			sibling=siblings[key]
			if sibling.isNone():
				# create namedContainer with name key
				sibling=self._model._create(self._arg,undo=self._undo,fileInfo=self._fileInfo,val=key)
		return modeleditor(sibling,file=self._fileInfo,undo=self._undo)

	def __setitem__(self,key,val):
		siblings=getattr(self._model,self._arg)
		if not isinstance(key,int) or key < len(siblings) and key > -len(siblings):
			self._model[key]._set(self._undo,self._fileInfo,val)
		elif key==len(siblings):
			setattr(modeleditor(self._model,file=self._fileInfo,undo=self._undo),self._arg,val)
		else:
			raise ValueError('index out of range')
	def __delitem__(self,key):
		siblings=getattr(self._model,self._arg)
		modeleditor(siblings[key],undo=self._undo,file=self._fileInfo).delete()
	def __iter__(self):
		siblings=getattr(self._model,self._arg)
		return siblings.foreach(lambda e:modeleditor(e,file=self._fileInfo,undo=self._undo)).__iter__()
	def __len__(self):
		return len(getattr(self._model,self._arg))
	def __repr__(self):
		ret= f'<arrayeditor{"" if self._fileInfo is None else " of "+self._fileInfo.fileName}> {self._model.__repr__()}'
		return ret

class modeleditor():
	_model=None
	_fileInfo=None
	_undo=None
	_property=None
	def __dir__(self):
		if self._property is not None:
			ret=dir(self._model.type(self._property))
		else:
			ret=dir(self._model.type())			
		if self._property is None:
			if isinstance(self._model, model_namedcontainer):
				ret+=list(self._model._subs.keys())
		return ret
	def __init__(self,_model,undo=None,file=None,property=None):
		self.__dict__['_model']=_model
		self.__dict__['_undo']=undo
		self.__dict__['_property']=property
		if file is not None:
			if not isinstance(file,FileInfo):
				file=FileInfo.get(file)
			self.__dict__['_fileInfo']=file
			if self._fileInfo not in _model._content:
				if self._fileInfo not in autosar._content:
					# file does not exist, add it
					if undo is not None:
						class UndoCreate():
							_file=file.fileName
							def redo(self,undo=None):
								autosar.edit(file=self._file,undo=undo).delete()
						undo.append(UndoCreate())
					newroot=AUTOSAR.AUTOSAR_()
					newroot._setNamespaceContext(AUTOSAR.Namespace)
					autosar._merge(newroot,self._fileInfo)
				items=[]
				if hasattr(_model,'SHORT_NAME') and not _model.SHORT_NAME.isNone():
					mod=_model.SHORT_NAME
				else:
					mod=_model
				while self._fileInfo not in mod._content:
					items.append(mod)
					mod=mod._parent
				for m in reversed(items):
					if not isinstance(m,model_namedcontainer) and m._content.values().__iter__().__next__().elementDeclaration.isPlural():
						for sibling in getattr(m.enclosing_container(),m.type_name()):
							if sibling is m:
								break
							if self._fileInfo not in sibling._content:
								sibling._addfile(undo=self._undo,fileInfo=self._fileInfo)
					m._addfile(undo=self._undo,fileInfo=self._fileInfo)
	def model(self):
		if self._property is None:
			return self._model
		else:
			return getattr(self._model,self._property)
	def delete(self):
		self._clearproperty()
		if self.type_name()=='SHORT_NAME':
			raise AssertionError('Cannot delete a container SHORT_NAME, it is a required property')
		#if isinstance(self._model,model_container):
		#	for sibling in self._model._siblings:
		#		if self._fileInfo is None or self._fileInfo in sibling._content:
		#			modeleditor(sibling, undo=self._undo, file=self._fileInfo).delete() 
		if self._fileInfo is None:
			content=self._model._content.items()
		else:
			content=((self._fileInfo,self._model._content[self._fileInfo]),)
		for fileInfo,oc in content:
			parent=self._model._parent._content[fileInfo].value
			if self._undo is not None:
				class Undo():
					_pos = parent.orderedContent().index(oc)
					_path = self._model.enclosing_container().abspath()
					_name = oc.elementDeclaration.id()
					_dom = oc.value.toDOM() #todo: convert to xml instead
					_file=fileInfo.__str__()
					def redo(self, undo=None):
						model = autosar.getRef(self._path)
						fileInfo=FileInfo.get(self._file)
						xml=model._content[fileInfo].value
						e = next(x for x in xml._ElementMap.values() if x.id() == self._name)
						restored = e.elementBinding().typeDefinition().Factory(_dom_node=self._dom, _from_xml=True)
						restored._setNamespaceContext(AUTOSAR.Namespace)
						e.setOrAppend(xml,restored)
						# move to correct index
						oc = next(x for x in xml.orderedContent() if x.value == restored)
						xml.orderedContent().remove(oc)
						xml.orderedContent().insert(self._pos, oc)
						model._merge_or_set_sibling(oc,fileInfo)
						if undo is not None:
							class Redo():
								_path = model.abspath()
								_file=fileInfo.__str__()
								def redo(self, undo=None):
									xml = autosar.getRef(self._path)
									xml.edit(undo,self._file).delete()
							undo.append(Redo())
				self._undo.append(Undo())
			self._model._remove(fileInfo)
			fileInfo.modified=True
	def __setattr__(self,name,val):
		if self._property is None:
			modelclass=self._model.type()
		else:
			modelclass=self._model.type(self._property)
		if type(val) is modelclass:
			raise AssertionError('not implemented yet')
		elif name in modelclass._pyxb._AttributeMap:
			self._clearproperty()
			if self._fileInfo is not None and len(self._model._content)>1:
				raise AssertionError('Cannot set attribute to merged element when file is specified')
			self._model._set_attribute(name,self._undo,val)
			return
		if issubclass(modelclass,modelbase_value):
			if name=='value':
				if self._property is not None:
					model=getattr(self._model,self._property)
					if type(model) is ModelList:
						model=self._model._create(self._property,self._undo,self._fileInfo,val)
					else:
						model._set(self._undo,self._fileInfo,val)
					self.__dict__['_model']=model
					self.__dict__['_property']=None
				else:
					self._model._set(self._undo,self._fileInfo,val)
				return
			elif issubclass(modelclass,model_ref) and name=='dest':
				if isinstance(val,modeleditor):
					val=val.model()
				if type(val).__name__ not in modelclass.dest_types():
					raise AssertionError('invalid dest type')
				self.value=val.abspath()
				self.DEST=type(val).__name__.replace('_','-')
				return
		raise AssertionError('Invalid argument')
	def _clearproperty(self):
		if self._property is not None:
			res=getattr(self._model,self._property)
			if type(res) is ModelList:
				#either unset property or array element, add container
				res=self._model._create(self._property,undo=self._undo,fileInfo=self._fileInfo)
			elif self._fileInfo is not None:
				if self._fileInfo not in res._content:
					# add file to parents
					modeleditor(res,undo=self._undo,file=self._fileInfo)
			self.__dict__['_model']=res
			self.__dict__['_property']=None
	def __getattr__(self,name):
		# test if name in _model
		try:
			self._clearproperty()
		except Exception as e:
			if hasattr(self._model.type(),self._property):
				return ModelList()
			else:
				raise e
		ret=getattr(self._model,name)
		if isinstance(ret,ModelList):
			try:
				ed=self._model._ed(name)
				if ed.isPlural():
					return modeleditorlist(self._model,self._undo,self._fileInfo,name)
				elif len(ret)==0:
					return modeleditor(self._model,self._undo,self._fileInfo,name)
			except:
				return ret
		elif isinstance(ret,modelbase):
			if isinstance(self._model,model_ref) and name=='dest':
				return ret
			return modeleditor(ret,self._undo,self._fileInfo)
		else:
			return ret
	def __delattr__(self,name):
		self._clearproperty()
		if name in self._model.__dir__():
			self.__dict__['_property']=name
			self.delete()
	def save(self):
		'''Save all files of current object'''
		self._clearproperty()
		fileInfos=self._model._content.keys() if self._fileInfo is None else (self._fileInfo,)
		bds=pyxb.utils.domutils.BindingDOMSupport()
		from pyxb.namespace.builtin import XMLSchema_instance as xsi
		from pyxb.namespace import XMLNamespaces as xmlns
		bds.declareNamespace(xsi)
		for fileInfo in fileInfos:
			if fileInfo.modified and fileInfo.fileName != None:
				print(f'Saving content to file {fileInfo._abspath}')
				root=autosar._content[fileInfo].value
				dom=root.toDOM(bds,None,'AUTOSAR')
				dom.documentElement.setAttributeNS(xmlns.uri(), 'xmlns:xsi', xsi.uri())
				bds.addAttribute(dom.documentElement, xsi.createExpandedName('schemaLocation'), "http://autosar.org/schema/r4.0 AUTOSAR_4-2-2.xsd")
				xml=dom.toprettyxml('  ', '\n', encoding="utf-8")
				import re
				xml = re.sub(b'\<([a-zA-Z0-9]+)\s*/\>',b'<\g<1>></\g<1>>',xml)
				with open(fileInfo.fileName,"wb") as f:
					f.write(xml)
				fileInfo.modified=False
	def __repr__(self):
		ret= f'<editor{"" if self._fileInfo is None else " of "+self._fileInfo.fileName}> {self._model.__repr__()}'
		return ret

class modelbase(object):
	__slots__=('_content','_parent')
	#_content=None
	#_parent=None
	def __init__(self,oc,parent):
		self._content=oc
		self._parent=parent
		if parent is not None:
			parent._siblings.append(self)
		self._instances.append(self)			
		for c in create_callbacks:c(self)

	def __dir__(self):
		ret=set()
		for base in type(self).__mro__: # loop over all classes inherited to self
			ret.update(set(name for name in base.__dict__.keys() if not name.startswith('_')))
		return list(ret)+self.attributes()
	def _remove(self,fileInfo):
		if isinstance(self,model_container):
			self.siblings().foreach(lambda e:e._remove(fileInfo))
		if len(self._content) > 1:
			if isinstance(self, model_mixed) and fileInfo in self._values:
					del self._values[fileInfo]
			del self._content[fileInfo]
		else:
			for d in delete_callbacks:d(self)
			self._instances.remove(self)
			if isinstance(self, model_ref):
				if not self._dest.isNone():
					self._dest._refs.remove(self)
			elif isinstance(self,model_namedcontainer):
				self._missingDests[self.abspath()]=ModelList(self._refs)
				for ref in self._refs:
					ref._dest=ModelList()
				if isinstance(self, model_namedcontainer):
					del self.parent()._subs[self.name()]
			parentxml=self._parent._content[fileInfo].value
			oc=self._content[fileInfo]
			parentxml.orderedContent().remove(oc)
			if oc.elementDeclaration.isPlural():
				getattr(parentxml,oc.elementDeclaration.id()).remove(oc.value)
			else:
				setattr(parentxml,oc.elementDeclaration.id(),None)
			self._parent._siblings.remove(self)
			self._parent=None
			
	def _merge(self, oc,fileInfo):
		self._content[fileInfo]=oc
		#oc.value._file=file
	def _create(self,name,undo,fileInfo,val=None):
		if fileInfo is not None:
			fileInfos=(fileInfo,)
		else:
			fileInfos=self._content.keys()
		ocs={}
		cls=self.type(name)
		ed=self._ed(name)
		for fileInfo in fileInfos:
			parentxml=self._content[fileInfo].value
			if val is None:
				xml=ed.elementBinding().typeDefinition().Factory()
			elif issubclass(cls,model_mixed):
				xml=ed.elementBinding().typeDefinition().Factory()
				if val is not None:
					nec=pyxb.binding.basis.NonElementContent(cls._value2string(val))
					xml.orderedContent().append(nec)
			elif issubclass(cls,modelbase_value):
				xml=ed.elementBinding().compatibleValue(cls._value2string(val))
			elif issubclass(cls,model_namedcontainer):
				xml=ed.elementBinding().compatibleValue(str(val))
			xml._setNamespaceContext(AUTOSAR.Namespace)
			fileInfo.modified=True
			ed.setOrAppend(parentxml,xml)
			oc = next(oc for oc in parentxml.orderedContent() if oc.value is xml)
			ocs[fileInfo]=oc
		sibling=cls(ocs,self)
		if undo is not None:
			class Undo():
				_path=sibling.abspath()
				_file=fileInfo.fileName
				_name=name
				def redo(self,undo=None):
					editor(autosar.getref(self._path),file=self._file,undo=undo).delete()
			undo.append(Undo())
			#todo: call create callback
		return sibling
	def _addfile(self,undo,fileInfo):
		ed=self._parent._ed(self.type_name())
		parentxml=self._parent._content[fileInfo].value
		if self._pyxb._ContentTypeTag is self._pyxb._CT_SIMPLE:
			# clone another container
			#dom=next(iter(self._content.values())).value.toDOM()
			#xml=self._pyxb.Factory(_dom_node=dom,_from_xml=True)
			xml=self._pyxb.Factory(next(iter(self._content.values())).value.value())
		elif isinstance(self,model_namedcontainer):
			xml=ed.elementBinding().compatibleValue(str(self.name()))
			try:
				self.SHORT_NAME._content[fileInfo]=xml.orderedContent()[-1]
			except Exception as e:
				raise e
		elif self._pyxb._ContentTypeTag is self._pyxb._CT_MIXED:
			xml=self._pyxb.Factory()
			try:
				nec=pyxb.binding.basis.NonElementContent(next(iter(self._values.values())).value)
				xml.orderedContent().append(nec)
				self._values[fileInfo]=nec
			except:
				# no content to move
				pass
		else:
			xml=self._pyxb.Factory()
		fromxml=next(iter(self._content.values())).value
		for name in self.attributes():
			if name!='UUID':
				setattr(xml,name,getattr(fromxml,name))
		xml._setNamespaceContext(AUTOSAR.Namespace)
		ed.setOrAppend(parentxml,xml)
		oc = next(oc for oc in parentxml.orderedContent() if oc.value == xml)
		self._content[fileInfo]=oc
		fileInfo.modified=True
		if undo is not None:
			class Undo():
				_path=self.abspath()
				_file=self._fileInfo.fileName
				def redo(self,undo=None):
					modeleditor(autosar.getRef(self._path),undo=undo,file=file).delete()
			undo.append(Undo())

	def _set(self,undo,fileInfo,val):
		if type(val) is type(self):
			raise AssertionError('not implemented yet')
		if fileInfo is not None:
			if isinstance(self,model_mixed) and (len(self._values)>1 or fileInfo not in self._values) or \
			 	not isinstance(self,model_mixed) and (len(self._content)>1 or fileInfo not in self._content):
				if self.value!=val:
					raise AssertionError('Cannot set content to merged model without changing content of all files')
				if fileInfo not in self._content:
					# copy content to file
					self._addfile(undo, fileInfo)
				if self.value==val:
					return
			fileInfos=(fileInfo,)
		else:
			fileInfos=self._content.keys()
		for fileInfo in fileInfos:
			xml=self._content[fileInfo].value
			if undo is not None:
				class Undo():
					_path=self.abspath()
					_xml=xml.toxml()
					_file=fileInfo.fileName
					def redo(self,undo=None):
						editor=modeleditor(autosar.getRef(self._path),undo=undo,file=self._file)
						xml=self._pyxb.Factory(_dom_node=self._xml, _from_xml=True)
						self._remove(fileInfo)
						etc
			if isinstance(self,model_mixed):
				valobj=self._values.get(fileInfo,None)
				if valobj is None:
					nec=pyxb.binding.basis.NonElementContent(self._value2string(val))
					xml.orderedContent().append(nec)
					self._values[fileInfo]=nec
				else:
					# is this ok? Do I need to delete the current object and create a new one?
					valobj._Content__value=self._value2string(val)
			else:
				xml._setValue(self._value2string(val))
			fileInfo.modified=True
		#todo: call set callback
	def _set_attribute(self,name,undo,val):
		if undo is not None:
			class Undo():
				_path=self.abspath()
				_val=getattr(self,name)
				_par=name
				def redo(self,undo=None):
					setattr(modeleditor(autosar.getRef(self._path),undo=undo),self._par,self._val)
			undo.append(Undo())
		for fileInfo,oc in self._content.items():
			ed=self._ed(name).set(oc.value,str(val))
			fileInfo.modified=True
	def __repr__(self):
		ret= f'**<{self.type_name()}@{self.abspath()}>**'
		return ret
	@classmethod
	def _xml_type(cls):
		return cls._pyxb
	@classmethod
	def _ed(cls,name):
		return getattr(cls._pyxb,f'_{cls._pyxb.__name__}__{name}')
	def parent(self):
		parent=self._parent
		while parent is not None:
			if isinstance(parent,model_namedcontainer):
				return parent
			parent=parent._parent
		return ModelList()
	def enclosing_container(self):
		if self._parent is None:
			return ModelList()
		return self._parent
	def type_name(self):
		return next(iter(self._content.values())).elementDeclaration.id()
	@classmethod
	def type(cls):
		return cls
	def edit(self,undo=None,file=None):
		return modeleditor(self,undo,file)
	def default(self, value):
		# for handling of invalid values, if empty array, default will return value
		return self
	def isNone(self):
		return False
	def abspath(self):
		names=[]
		model=self
		while not isinstance(model,model_namedcontainer):
			parent=model._parent
			if parent is None:
				# missing parent, root after the model type name
				names.append(model.type_name())
				model=ModelList()
				break
			firsted=next(iter(model._content.values())).elementDeclaration
			if not firsted.isPlural():
				names.append(firsted.id())
			else:
				subs=getattr(parent,firsted.id())
				try:
					idx=subs.index(model)
				except ValueError as e:
					# cannot this may happend when debugging during model buildup
					idx='Index not found'
				names.append(f'{firsted.id()}[{idx}]')
			assert(isinstance(parent,modelbase))
			model=parent
		while not model.isNone():
			if isinstance(model,model_rootcontainer):
				names.append('')
				break
			names.append(model.name())
			model=model.parent()
		return '/'.join(reversed(names))
	def attributes(self):
		return ModelList(x.id() for x in self._pyxb._AttributeMap.values())
	def __getattr__(self,name):
		if name in self._content.values().__iter__().__next__().value._AttributeMap:
			return getattr(self._content.values().__iter__().__next__().value,name)
		raise AttributeError(f'No argument named {name}')



class modelbase_value(object):
	__slots__=()
	def __repr__(self):
		return f'"{str(self.value)}"**<{self.type_name()}@{self.abspath()}>**'
	def _merge(self, oc,fileInfo):
		if oc.value.value() != next(iter(self._content.values())).value.value():
			print(f'Error: cannot merge simple content with different values @{self.abspath()} ({oc.value.value()} != {self.value})')
		else:
			super()._merge(oc,fileInfo)
	@property
	def value(self):
		return next(iter(self._content.values())).value.value()

class model_enum(modelbase,modelbase_value):
	__slots__=()
	def __dir__(self):
		return super().__dir__() + list('is'+re.sub(r'[^a-zA-Z0-9_]','_',x) for x in self.values())
	def __getattr__(self,name):
		if name[0:2] == 'is':
			return lambda : re.sub(r'[^a-zA-Z0-9_]','_',self.value) == name[2:]
		raise AttributeError
	@classmethod
	def values(cls):
		return ModelList(cls._pyxb._TypeDefinition.values())
	@classmethod
	def default_val(cls):
		return cls.values[0]
	@classmethod
	def _value2string(cls, value):
		#assert value in cls._pyxb._TypeDefinition.values()
		return str(value)
	
class model_boolean(modelbase,modelbase_value):
	__slots__=()
	class bool_val():
		_val=None
		def __init__(self,val):
			self._val=_str2bool(str(val))
		def __bool__(self):
			return self._val
		def __repr__(self):
			return self._val.__repr__()
		def default(self,value):
			return self
		def isNone(self):
			return False
	@property
	def value(self):
		return model_boolean.bool_val(modelbase_value.value.fget(self))
	@classmethod
	def default_val(cls):
		return model_boolean.bool_val(False)
	@classmethod
	def _value2string(cls, value):
		#assert value in (True,False)
		return ('false','true')[value]

class model_real(modelbase,modelbase_value):
	__slots__=()
	#_TypeDefinition inherits pyxb.binding.datatypes._fp
	@classmethod
	def default_val(cls):
		return pyxb.binding.datatypes._fp(0)
	@classmethod
	def _value2string(cls, value):
		assert isinstance(value, float)
		return str(value)

class model_integer(modelbase,modelbase_value):
	__slots__=()
	@property
	def value(self):
		return pyxb.binding.datatypes.int(modelbase_value.value.fget(self),0)
	@classmethod
	def default_val(cls):
		return model_integer.int_val(0)
	@classmethod
	def _value2string(cls, value):
		assert isinstance(value, int)
		return str(value)
	
class model_string(modelbase,modelbase_value):
	__slots__=()
	@classmethod
	def default_val(cls):
		return pyxb.binding.datatypes.string('')
	@classmethod
	def _value2string(cls, value):
		return str(value)
	def _set(self,undo,fileInfo,val):
		if self.type_name()=='SHORT_NAME':
			def rename(self):
				if isinstance(self,model_namedcontainer):
					for _ref in self._refs:
						_ref._dest=ModelList()
						self._missingDests[_ref.value].append(_ref)
					self._refs=self._missingDests.pop(self.abspath(),ModelList())
					for _ref in self._refs:
						_ref._dest=self
				for sibling in self._siblings:
					if isinstance(sibling,model_container):
						rename(sibling)
			if type(val) is type(self):
				name=val.value
			else:
				name=str(val)
			del self._parent.parent()._subs[self.value]
			self._parent.parent()._subs[name]=self._parent
			super()._set(undo,fileInfo,val)
			rename(self._parent)
		else:
			super()._set(undo,fileInfo,val)
	
class model_ref(modelbase,modelbase_value):
	__slots__=('_dest')
	#_dest=None
	def __init__(self,oc,parent):
		super().__init__(oc,parent)
		self._dest=autosar.getRef(self.value)
		if not self._dest.isNone():
			self._dest._refs.append(self)
		else:
			try:
				getattr(autosar_r4p0,next(iter(self._content.values())).value.DEST.replace('-','_'))._missingDests[value].append(self)
			except:
				#invalid DEST value, ignore dest
				#print(f'Error: invalid DEST value {next(iter(oc.values())).value.DEST}')
				pass
	def _set_attribute(self,name,undo,val):
		if undo is not None:
			class Undo():
				_path=self.abspath()
				_val=getattr(self,name)
				_par=name
				def redo(self,undo=None):
					setattr(modeleditor(autosar.getRef(self._path),undo=undo),self._par,self._val)
			undo.append(Undo())
		if name is 'DEST':
			val.replace('_','-')
			if self._dest.isNone():
				try:
					missingDests=getattr(autosar_r4p0,next(iter(self._content.values())).value.DEST.replace('-','_'))._missingDests
					missingDests[self.value].remove(self)
					if len(missingDests[self.value])==0:
						del missingDests[self.value]
				except:
					# no dests to remove
					pass
				try:
					getattr(autosar_r4p0,val.replace('-','_'))._missingDests[self.value].append(self)
				except:
					#invalid DEST value, ignore dest
					#print(f'Error: invalid DEST value {next(iter(oc.values())).value.DEST}')
					pass
		for fileInfo,oc in self._content.items():
			ed=self._ed(name).set(oc.value,str(val))
			fileInfo.modified=True
	def _set(self,undo,fileInfo,val):
		if type(val) is type(self):
			super()._set(undo,fileInfo,val)
		if fileInfo is not None:
			if len(self._content)>1 or fileInfo not in self._content:
				if self.value!=val:
					raise AssertionError('Cannot set content to merged model without changing content of all files')
				if fileInfo not in self._content:
					# copy content to file
					self._addfile(undo, fileInfo)
			fileInfos=(fileInfo,)
		else:
			fileInfos=self._content.keys()
		if self.value==val:
			return
		new_dest=autosar.getRef(val)
		if not self._dest.isNone():
			self._dest._refs.remove(self)
		else:
			try:
				missingDests=getattr(autosar_r4p0,next(iter(self._content.values())).value.DEST.replace('-','_'))._missingDests
				missingDests[self.value].remove(self)
				if len(missingDests[self.value])==0:
					del missingDests[self.value]
			except:
				# no dests to remove
				pass
		if new_dest.isNone():
			try:
				missingDests=getattr(autosar_r4p0,next(iter(self._content.values())).value.DEST.replace('-','_'))._missingDests
				missingDests[val].append(self)
			except:
				# no dests to remove
				pass
		else:
			new_dest._refs.append(self)
		self._dest=new_dest
		for fileInfo in fileInfos:
			xml=self._content[fileInfo].value
			xml._setValue(str(val))
			fileInfo.modified=True
		#todo: call set callback
	@property
	def dest(self):
		return self._dest
	@classmethod
	def dest_types(cls):
		return ModelList(re.sub(r'[^a-zA-Z0-9_]','_',t) for t in cls._xml_type()._AttributeMap['DEST'].dataType().values())
	@classmethod
	def values(cls):
		ret=ModelList()
		for t in cls.dest_types().foreach(lambda e:getattr(autosar_r4p0,e)):
			ret.extend(t.instances)
		return ret
	@classmethod
	def default_val(cls):
		return cls.values[0]
	def dest_name(self):
		return self.value.rsplit('/',1)[-1]
	def dest_type_name(self):
		return re.sub(r'[^a-zA-Z0-9_]','_',next(iter(self._content.values())).value.DEST)
	@classmethod
	def _value2string(cls, value):
		return str(value)
		
class model_container(modelbase):
	__slots__=('_siblings',)
	#_siblings=None
	def _set_sibling(self,oc):
		name=oc.values().__iter__().__next__().elementDeclaration.id()
		getattr(type(self),name)(oc,self)
	
	def _merge_or_set_sibling(self,o,fileInfo):
		if hasattr(o.value,'UUID'):
			parent=self
			while not isinstance(parent, model_namedcontainer):
				parent=parent._parent
			name=o.value.SHORT_NAME.value()
			if name in parent._siblings:
				parent._subs[name]._merge(o,fileInfo)
			else:
				getattr(type(self),o.elementDeclaration.id())(o,self)
		elif o.elementDeclaration.isPlural():
			self._set_sibling({fileInfo:o})
		else:
			sibling=ModelList(self._siblings).next(lambda e:e.type_name() == o.elementDeclaration.id())
			if sibling == ModelList():
				self._set_sibling({fileInfo:o})
			else:
				sibling._merge(o,fileInfo)
	def _merge(self, oc,fileInfo):
		super()._merge(oc,fileInfo)
		sorted=defaultdict(list)
		for o in oc.value.orderedContent():
			if type(o) is pyxb.binding.basis.NonElementContent:
				continue
			elif hasattr(o.value,'UUID'):
				parent=self
				while not isinstance(parent, model_namedcontainer):
					parent=parent._parent
				name=o.value.SHORT_NAME.value()
				if name in parent._siblings:
					parent._subs[name]._merge(o,fileInfo)
				else:
					getattr(type(self),o.elementDeclaration.id())(o,self)
			elif o.elementDeclaration.isPlural():
				sorted[o.elementDeclaration.id()].append(o)
				self._set_sibling({fileInfo:o})
			else:
				sibling=ModelList(self._siblings).next(lambda e:e.type_name() == o.elementDeclaration.id())
				if sibling == ModelList():
					self._set_sibling({fileInfo:o})
				else:
					sibling._merge(o,fileInfo)
		for name,o in sorted.items():
			array=getattr(self,name)
			for idx,oc in enumerate(o):
				if idx < len(array):
					array[idx]._merge(oc,fileInfo)
				else:
					getattr(type(self),name)({fileInfo:oc},self)
	def __init__(self,oc,parent):
		self._siblings=list()
		modelbase.__init__(self,oc,parent)
		if len(oc) > 1:
			sorted=defaultdict(list)
			for file,content in oc.items():
				for o in content.value.orderedContent():
					if type(o) is pyxb.binding.basis.NonElementContent:
						continue
					sorted[o.elementDeclaration.id()].append((file,o))
			for name,os in sorted.items():
				if hasattr(os[0][1].value,'UUID'):
					sortedByName=defaultdict(dict)
					for file,o in os:
						sortedByName[o.value.SHORT_NAME.value()][file]=o
					for oss in sortedByName.values():
						getattr(type(self),name)(oss,self)
				elif os[0][1].elementDeclaration.isPlural():
					sortedByFile=defaultdict(list)
					for file,o in os:
						sortedByFile[file].append(o)
					idx=0
					while True:
						oc={}
						for file,o in sortedByFile.items():
							if len(o)>idx:
								oc[file]=o[idx]
						if len(oc)==0:
							break
						getattr(type(self),name)(oc,self)
						idx+=1
					#for file,o in sortedByFile.items():
					#	getattr(type(self),name)({file:o},self)
				else:
					#merge
					merged={}
					for file,o in os:
						merged[file]=o
					getattr(type(self),name)(merged,self)
		else:
			file,content=next(iter(oc.items()))
			for o in content.value.orderedContent():
				if type(o) is pyxb.binding.basis.NonElementContent:
					continue
				else:
					getattr(type(self),o.elementDeclaration.id())({file:o},self)
	@classmethod
	def type(cls,name=None):
		if name is None:
			return cls
		return getattr(cls,name)
	@classmethod
	def default_val(cls,property):
		return getattr(cls,property).default_val()		

	def conf(self):
		return model_conf(self)
	def siblings(self):
		return ModelList(self._siblings)
	def sibling_type_names(self):
		return ModelList([x.id() for x in self._xml_type()._ElementMap.values()])
	def __dir__(self):
		ret = super().__dir__() + list(set(s.type_name() for s in self._siblings))
		if 'DEFINITION_REF' not in ret:
			ret.remove('conf')
		return ret

	def __getattr__(self,name):
		ret=ModelList(x for x in self._siblings if x.type_name()==name)
		if len(ret) > 0:
			if next(iter(ret[0]._content.values())).elementDeclaration.isPlural():
				if isinstance(ret[0],model_namedcontainer):
					return NamedContainerList(ret)
				return ret
			else:
				return ret[0]
		else:
			if name in self.sibling_type_names():
				return ModelList()
		return super().__getattr__(name)

class model_namedcontainer(model_container):
	__slots__=('_subs','_refs','_ecuc')
	#_subs=None
	#_refs=None
	def __init__(self, oc, parent):
		self._subs=OrderedDict()
		self._parent=parent
		self._content=oc
		path=self.abspath()
		self._refs=self._missingDests.pop(path,ModelList())
		for ref in self._refs:
			ref._dest=self
		self.parent()._subs[next(iter(oc.values())).value.SHORT_NAME.value()]=self
		super().__init__(oc,parent)
			
	def references(self):
		return self._refs
	@property
	def ecuc(self):
		if hasattr(self,'_ecuc'):
			return self._ecuc
		name=self.type_name()
		if name in modelbase_conf._supported_parap_types:
			self._ecuc=type(self.name(),(eval('model_conf_'+name),),{'__module__':'autosar_ecuc'+self.parent().abspath().replace('/','.'),'_def':self,'__doc__':self.DESC.L_2[0].value.default('')+'\n\n'+self.INTRODUCTION.P.L_1[0].value.default('')})
			return self._ecuc
		raise AssertionError('conf type '+name+' not supported')
	def name(self):
		return next(iter(self._content.values())).value.SHORT_NAME.value()
	#def getRef(self,path):
	#	AssertionError('Error: relative paths not implemented')
	def __dir__(self):
		ret = super().__dir__()+list(self._subs)
		typename=self.type_name()
		if not typename.startswith('ECUC_') or not typename.endswith('_DEF'):
			ret.remove('ecuc')
		return ret
	def __getattr__(self,name):
		ret=self._subs.get(name,None)
		if ret is None:
			ret=super().__getattr__(name)
		return ret

class model_rootcontainer(model_namedcontainer):
	__slots__=()
	class _orderedContentSim():
		value=None
		def __init__(self,xml):
			self.value=xml
	def _merge(self, xml,file):
		super()._merge(self._orderedContentSim(xml),file)
	def __init__(self,xmls):
		global autosar
		assert(autosar is None)
		autosar=self
		self._subs=OrderedDict()
		self._refs=ModelList()
		xmlcontent={}
		for x in xmls:
			xmlcontent[FileInfo(x[1])]=self._orderedContentSim(x[0])
		model_container.__init__(self,xmlcontent,None)
	def getRef(self,path):
			if '/' != path[0]:
				print('Error: relative paths not implemented')
				return ModelList()
			path = path[1:].split('/')
			current = self
			for name in path:
				if name not in current._subs:
					return ModelList()
				current = current._subs[name]
			return current
	def type_name(self):
		return 'AUTOSAR'
	def name(self):
		return 'AUTOSAR'

class model_mixed(model_container,modelbase_value):
	__slots__=('_values')
	#_values=None
	def __repr__(self):
		return f'"{str(self.value)}"**<{self.type_name()}@{self.abspath()}>**'
	def __init__(self,ocs,parent):
		self._values={}
		for fileInfo,oc in ocs.items():
			val=next((o for o in oc.value.orderedContent() if type(o) == pyxb.binding.basis.NonElementContent), None)
			if val!=None:
				if len(self._values) > 0:
					# validate same content
					if self.value != val.value:
						print(f'Error: cannot merge container {self.abspath()} since content differs in different files {self.value}({next(iter(self._values.keys())).__str__()}) != {val.value}({fileInfo.__str__()})')
						continue
				self._values[fileInfo]=val
				continue
		model_container.__init__(self,ocs,parent)
		
	def _merge(self, oc,fileInfo):
		val=next((o for o in oc.value.orderedContent() if type(o) == pyxb.binding.basis.NonElementContent), None)
		if val!=None:
			if val.value != next(iter(self._values.values())).value:
				print(f'Error: cannot merge simple content with different values @{self.abspath()} ({oc.value.value()} != {self.value})')
				return
			self._values[fileInfo]=oc
		super()._merge(oc,fileInfo)
	@property
	def value(self): # get mixed data
		if len(self._values) == 0:
			return ModelList()
		return pyxb.binding.datatypes.string(next(iter(self._values.values())).value)
	@classmethod
	def _value2string(cls,val):
		return str(val)
	@classmethod
	def default_val(cls):
		return pyxb.binding.datatypes.string('')

class model_mixed_boolean(model_mixed):
	__slots__=()
	@property
	def value(self):
		return model_boolean.bool_val(model_mixed._value(self))
	@classmethod
	def default_val(cls):
		return model_boolean.bool_val('true')

class model_mixed_real(model_mixed):
	__slots__=()
	@property
	def value(self):
		return pyxb.binding.datatypes._fp(model_mixed._value(self))
	@classmethod
	def default_val(cls):
		return pyxb.binding.datatypes._fp(0.0)

class model_mixed_integer(model_mixed):
	__slots__=()
	@property
	def value(self):
		return pyxb.binding.datatypes.int(model_mixed._value(self),0)
	@classmethod
	def default_val(cls):
		return pyxb.binding.datatypes.int(1)

class _autosar_typebase(type):
	_instances=None
	def __init__(cls,*vargs,**kwargs):
		cls._instances=ModelList()
		if issubclass(cls,model_namedcontainer):
			cls._missingDests=defaultdict(ModelList)
	def __dir__(cls):
		ret=set()
		for base in cls.__mro__: # loop over all classes inherited to self
			for name in base.__dict__.keys():
				if not name.startswith('_'):
					ret.add(name)
		for e in cls._pyxb._ElementMap.values():
			ret.add(e.id())
		ret.add('instances')
		return list(ret)
	def __getattr__(cls,name):
		if name=='instances':
			return ModelList(cls._instances)
		#raise AttributeError(f'missing attribute {name}')
		asr_class=getattr(cls._pyxb,f'_{cls._pyxb.__name__}__{name}').elementBinding().typeDefinition()
		namespace=type(cls)
		if asr_class._ExpandedName is not None:
			ret=getattr(autosar_r4p0,asr_class.__name__)
		else:

			if asr_class._ContentTypeTag is pyxb.binding.basis.complexTypeDefinition._CT_SIMPLE:
				if asr_class._TypeDefinition is AUTOSAR.REF__SIMPLE:
					base_class=model_ref
				elif issubclass(asr_class._TypeDefinition, pyxb.binding.basis.enumeration_mixin):
					base_class=model_enum
				elif issubclass(asr_class._TypeDefinition, pyxb.binding.datatypes._fp):
					base_class=model_real
				elif asr_class._TypeDefinition in (AUTOSAR.INTEGER__SIMPLE,AUTOSAR.POSITIVE_INTEGER__SIMPLE) or issubclass(asr_class._TypeDefinition, pyxb.binding.datatypes.integer):
					base_class=model_integer
				elif asr_class._TypeDefinition is AUTOSAR.BOOLEAN__SIMPLE:
					base_class=model_boolean
				else:
					base_class=model_string
			else:
				if asr_class._ContentTypeTag is pyxb.binding.basis.complexTypeDefinition._CT_ELEMENT_ONLY:
					if hasattr(asr_class,'UUID'):
						base_class=model_namedcontainer
					else:
						base_class=model_container
				elif asr_class._ContentTypeTag is pyxb.binding.basis.complexTypeDefinition._CT_MIXED:
					base_class=model_mixed
				else:
					raise AssertionError('Not supported content')
			#ret=autosar_typebase(name,(base_class,),{'__module__':cls.__module__+'.'+cls.__name__,'__doc__':asr_class.__doc__,'_pyxb':asr_class})
			#setattr(namespace, name, ret)

			metaclass=type(name,(_autosar_typebase,),{'__module__':'autosar_r4p0_metaclass.'+cls.__module__+'.'+cls.__name__})
			ret=metaclass(name,(base_class,object),{'__module__':cls.__module__+'.'+cls.__name__,'__doc__':asr_class.__doc__,'_pyxb':asr_class,'__slots__':()})
		p=property(lambda x:ret,None,None,getattr(cls._pyxb,name).__doc__)
		setattr(namespace, name, p)
		return ret
	
class _autosar_r4p0():
	import AUTOSAR
	
	def __getattr__(self,name):
		if name=='instances':
			return ModelList(self._instances)
		asr_class=getattr(AUTOSAR,name)
		if asr_class._ExpandedName is None:
			raise AttributeError(f'Classname {name} is invalid')
		if asr_class._ContentTypeTag is pyxb.binding.basis.complexTypeDefinition._CT_SIMPLE:
			if asr_class._TypeDefinition is AUTOSAR.REF__SIMPLE:
				base_class=model_ref
			elif issubclass(asr_class._TypeDefinition, pyxb.binding.basis.enumeration_mixin):
				base_class=model_enum
			elif issubclass(asr_class._TypeDefinition, pyxb.binding.datatypes._fp):
				base_class=model_real
			elif asr_class._TypeDefinition in (AUTOSAR.INTEGER__SIMPLE,AUTOSAR.POSITIVE_INTEGER__SIMPLE) or issubclass(asr_class._TypeDefinition, pyxb.binding.datatypes.integer):
				base_class=model_integer
			elif asr_class._TypeDefinition is AUTOSAR.BOOLEAN__SIMPLE:
				base_class=model_boolean
			else:
				base_class=model_string
		else:
			if asr_class._ContentTypeTag is pyxb.binding.basis.complexTypeDefinition._CT_ELEMENT_ONLY:
				if hasattr(asr_class,'UUID'):
					base_class=model_namedcontainer
				elif name=='AUTOSAR':
					name='AUTOSAR'
					base_class=model_rootcontainer
				else:
					base_class=model_container
			elif asr_class._ContentTypeTag is pyxb.binding.basis.complexTypeDefinition._CT_MIXED:
				base_class=model_mixed
			else:
				raise AssertionError('Not supported content')
			

		namespace=self
		metaclass=type(name,(_autosar_typebase,),{'__module__':'autosar_r4p0_metaclass'})
		ret=metaclass(name,(base_class,),{'__module__':'autosar_r4p0','__doc__':asr_class.__doc__,'_pyxb':asr_class,'__slots__':()})
		setattr(namespace, name, ret)
		return ret

_metaclass=type('AUTOSAR',(_autosar_typebase,),{'__module__':'autosar_r4p0_metaclass'})
autosar_r4p0=_autosar_r4p0()
autosar_r4p0.AUTOSAR=_metaclass('AUTOSAR',(model_rootcontainer,),{'__module__':'autosar_r4p0','_pyxb':AUTOSAR.AUTOSAR_,'__slots__':()})


# add an operator default to pyxb.binding.basis.simpleTypeDefinition returning the object unmodified for fault handling
def _default(self, val):
	return self
pyxb.binding.basis.simpleTypeDefinition.default = _default
def _isNone(self):
	return False
pyxb.binding.basis.simpleTypeDefinition.isNone = _isNone

def model_conf(model):
	return model.DEFINITION_REF.dest.ecuc(model)

class modeleditorlist_conf():
	_modeleditor=None
	_property=None
	def __init__(self,editor,property):
		self.__dict__['_modeleditor']=editor
		self.__dict__['_property']=property
	def __getitem__(self,key):
		siblings=self._getconf()
		if isinstance(key,int):
			if key < len(siblings):
				if key > -len(siblings):
					sibling=siblings[key]
				elif key==-len(siblings):
					# add new container first in list
					raise AssertionError('not implemented yet')
					#return self.insert(0)
				else:
					raise ValueError('Index out of range')
			elif key==len(siblings):
				# add new container first in list
				return modeleditor_conf(self._modeleditor,property=self._property)
			else:
				raise ValueError('Index out of range')
		else:
			res=getattr(self._modeleditor._model.conf(),self._property).next(lambda e:e.name()==key)
			if res.isNone():
				rettype=self._modeleditor._model.conf().type(self._property)
				if not issubclass(rettype,modelbase_conf_containerbase):
					raise AttributeError('this is not a list of named containers, index must be integer')
				else:
					# create namedContainer with name key
					sibling=self._modeleditor.conf().type(self._property)._create(self._property,self._modeleditor,val=key)
			else:
				sibling=modeleditor(res.config(),undo=self._modeleditor._undo,file=self._modeleditor._fileInfo)
		return modeleditor_conf(sibling)
	def _getconf(self):
		_def=self._modeleditor._model.DEFINITION_REF.dest
		rettype=getattr(_def.ecuc,self._property)
		if _def.type_name()=='ECUC_MODULE_DEF':
			editor=self._modeleditor.CONTAINERS
		else:
			editor=getattr(self._modeleditor,rettype._confgroup)
		return getattr(editor,rettype._confcontainer)
	def __iter__(self):
		return iter(modeleditor_conf(x) for x in self._getconf())
	def __repr__(self):
		ret= f'<arrayconfeditor{"" if self._modeleditor._fileInfo is None else " of "+self._modeleditor._fileInfo.fileName}> {self._modeleditor._model.__repr__()}.{self._property}'
		return ret

class modeleditor_conf():
	_modeleditor=None
	_property=None
	def __init__(self,editor,property=None):
		self.__dict__['_modeleditor']=editor
		self.__dict__['_property']=property
		if editor._fileInfo is not None:
			# ensure that defs are set in the specified file
			i=editor._model
			while editor._fileInfo not in i.DEFINITION_REF._content:
				modeleditor(i.DEFINITION_REF,undo=editor._undo,file=editor._fileInfo)
				if isinstance(i,autosar_r4p0.ECUC_MODULE_CONFIGURATION_VALUES):
					break
				i=i.parent()
	def _clearproperty(self):
		if self._property is not None:
			conf=self._modeleditor._model.conf()
			res=getattr(conf,self._property)
			if type(res) is ModelList:
				#either unset property or array element, add container
				editor=conf.type(self._property)._create(self._property,self._modeleditor)
			else:
				editor=modeleditor(res.config().DEFINITION_REF,undo=self._undo,file=self._fileInfo).enclosing_container()
			self.__dict__['_modeleditor']=editor
			self.__dict__['_property']=None
	def default(self, value):
		# for handling of invalid values, if empty array, default will return value
		return self
	def isNone(self):
		return False
	def __dir__(self):
		ret=[x for x in modeleditor_conf.__dict__.keys() if not x.startswith('_')]
		try:
			self._clearproperty()
		except:
			return ret+self._modeleditor.conf().type(self._property).__dir__()
		if not hasattr(self._modeleditor,'SHORT_NAME'):
			ret.remove('rename')
		return list(set(ret+list(self._modeleditor._model.DEFINITION_REF.dest._subs.keys())+self._modeleditor.conf().__dir__()))
	def rename(self,name):
		self._clearproperty()
		self._modeleditor.SHORT_NAME.value=name
		return self
	def __getattr__(self, name):
		try:
			self._clearproperty()
		except:
			return getattr(self._modeleditor.conf().type(self._property),name)
		conf=self._modeleditor._model.conf()
		res=getattr(conf,name)
		if isinstance(res,ModelList):
			try:
				if conf.upperMultiplicity(name) > 1:
					return modeleditorlist_conf(self._modeleditor,name)
				elif len(res)==0:
					return modeleditor_conf(self._modeleditor,name)
			except:
				return res
#		elif isinstance(res,modelbase_conf): listretur
			
			
			
			
		elif isinstance(res,modelbase_conf):
			if isinstance(conf,model_conf_referencebase) and name=='dest':
				return res
			editor=modeleditor(res.config(),undo=self._modeleditor._undo,file=self._modeleditor._fileInfo)
			editor.DEFINITION_REF  #ensure that def is merged to this file
			return modeleditor_conf(editor)
		else:
			return res
# 		_def=mydef._subs[type_name]
# 		uppermultiplicity=conf.upperMultiplicity(type_name)
# 		confclass=eval('model_conf_'+_def.type_name())
# 		if issubclass(confclass,modelbase_conf_containerbase):
# 			def on_call(name):
# 				subs=ModelList(x._parent for x in _def._refs if x._parent._parent._parent == self._modeleditor._model)
# 				if name in subs.name():
# 					return modeleditor_conf(modeleditor(subs.next(lambda e:e.name()==name),undo=self._modeleditor._undo,file=self._modeleditor._fileInfo))
# 				elif uppermultiplicity <= len(subs):
# 					raise AssertionError('Error: upper multiplicity already reached')
# 				if mydef.type_name() == 'ECUC_MODULE_DEF':
# 					group=self._modeleditor.CONTAINERS()
# 				else:
# 					group=self._modeleditor.SUB_CONTAINERS()
# 				container=getattr(group,confclass._confcontainer)(name)
# 				container.DEFINITION_REF(_def)
# 				return modeleditor_conf(container)
# 		elif issubclass(confclass,model_conf_referencebase):
# 			if issubclass(confclass,model_conf_ECUC_INSTANCE_REFERENCE_DEF):
# 				def on_call(value):
# 					if not isinstance(value,autosar_r4p0.SW_COMPONENT_PROTOTYPE):
# 						value=autosar.getRef(str(value))
# 					CONTEXT_ELEMENT_REF=value.references().enclosing_container().select(lambda e:e.type() is autosar_r4p0.COMPONENT_IN_SYSTEM_INSTANCE_REF).CONTEXT_COMPOSITION_REF.dest
# 					subs=list(x._parent for x in _def._refs if x._parent._parent._parent == self._modeleditor._model)
# 					if uppermultiplicity <= len(subs):
# 						if uppermultiplicity==1:
# 							param=modeleditor(subs[0],undo=self._modeleditor._undo,file=self._modeleditor._fileInfo)
# 							param.DEFINITION_REF(_def)
# 							for contElem in CONTEXT_ELEMENT_REF:
# 								param.VALUE_IREF().CONTEXT_ELEMENT_REF(contElem)
# 							param.VALUE_IREF().TARGET_REF(value)
# 							return modeleditor_conf(param)
# 						raise AssertionError('Error: upper multiplicity already reached')
# 					group=getattr(self._modeleditor,confclass._confgroup)()
# 					param=getattr(group,confclass._confcontainer)()
# 					param.DEFINITION_REF(_def)
# 					for contElem in CONTEXT_ELEMENT_REF:
# 						param.VALUE_IREF().CONTEXT_ELEMENT_REF(contElem)
# 					param.VALUE_IREF().TARGET_REF(value)
# 					return modeleditor_conf(param)
# 			else:
# 				def on_call(value,DEST=None):
# 					subs=list(x._parent for x in _def._refs if x._parent._parent._parent == self._modeleditor._model)
# 					if DEST is None:
# 						if issubclass(confclass,model_conf_ECUC_REFERENCE_DEF):
# 							value=value.config()
# 					if uppermultiplicity <= len(subs):
# 						if uppermultiplicity==1:
# 							param=modeleditor(subs[0],undo=self._modeleditor._undo,file=self._modeleditor._fileInfo)
# 							getattr(param,confclass._value_name)(value,DEST)
# 							return modeleditor_conf(param)
# 						raise AssertionError('Error: upper multiplicity already reached')
# 					group=getattr(self._modeleditor,confclass._confgroup)()
# 					param=getattr(group,confclass._confcontainer)()
# 					param.DEFINITION_REF(_def)
# 					getattr(param,confclass._value_name)(value,DEST)
# 					return modeleditor_conf(param)
# 		else:
# 			def on_call(value):
# 				subs=list(x._parent for x in _def._refs if x._parent._parent._parent == self._modeleditor._model)
# 				if uppermultiplicity <= len(subs):
# 					if uppermultiplicity==1:
# 						param=modeleditor(subs[0],undo=self._modeleditor._undo,file=self._modeleditor._fileInfo)
# 						getattr(param,confclass._value_name)(param._model.conf()._value2string(value))
# 						return modeleditor_conf(param)
# 					raise AssertionError('Error: upper multiplicity already reached')
# 				group=getattr(self._modeleditor,confclass._confgroup)()
# 				param=getattr(group,confclass._confcontainer)()
# 				param.DEFINITION_REF(_def)
# 				getattr(param,confclass._value_name)(param._model.conf()._value2string(value))
# 				return modeleditor_conf(param)
# 		return on_call
	def __setattr__(self,name,val):
		conf=self._modeleditor._model.conf()
		if self._property is None:
			modelclass=conf.type()
		else:
			modelclass=conf.type(self._property)
		if type(val) is modelclass:
			raise AssertionError('not implemented yet')
		if issubclass(modelclass,model_conf_parambase) or (issubclass(modelclass,model_conf_referencebase) and name=='value'):
			if self._property is not None:
				#conf=self._modeleditor._model.conf()
				res=getattr(conf,self._property)
				if type(res) is ModelList:
					#either unset property or array element, add container
					editor=modelclass._create(self._property,self._modeleditor,val)
				else:
					editor=res._set(self._modeleditor,val)
				self.__dict__['_modeleditor']=editor
				self.__dict__['_property']=None
			else:
				conf._set(self._modeleditor,val)
			return
		elif issubclass(modelclass,model_conf_referencebase) and name=='dest':
			if isinstance(val,modeleditor):
				val=val.model()
			elif isinstance(val,modeleditor_conf):
				val=val._modeleditor._model.conf()
			if type(val).__name__ not in modelclass.dest_types():
				raise AssertionError('invalid dest type')
			if self._property is not None:
				#conf=self._modeleditor._model.conf()
				res=getattr(conf,self._property)
				if type(res) is ModelList:
					#either unset property or array element, add container
					editor=modelclass._create(self._property,self._modeleditor,val)
				else:
					editor=res._set(self._modeleditor,value)
				self.__dict__['_modeleditor']=editor
				self.__dict__['_property']=None
			else:
				conf._set(self._modeleditor,val)
			return				
		raise AssertionError('Invalid argument')
		
	def save(self):
		self._clearproperty()
		self._modeleditor.save()
		return self;
	def delete(self):
		if self._property is not None:
			delattr(self._modeleditor,self._property)
		else:
			self._modeleditor.delete()
	def __repr__(self):
		self._clearproperty()
		return f'<confeditor{"" if self._modeleditor._fileInfo is None else " of "+self._modeleditor._fileInfo.fileName}> {self._modeleditor._model.conf().__repr__()}'
	
class modelbase_conf():
	_supported_parap_types = ('ECUC_INSTANCE_REFERENCE_DEF','ECUC_SYMBOLIC_NAME_REFERENCE_DEF','ECUC_CHOICE_REFERENCE_DEF','ECUC_BOOLEAN_PARAM_DEF','ECUC_INTEGER_PARAM_DEF','ECUC_FLOAT_PARAM_DEF','ECUC_ENUMERATION_PARAM_DEF','ECUC_PARAM_CONF_CONTAINER_DEF','ECUC_CHOICE_CONTAINER_DEF','ECUC_MODULE_DEF','ECUC_REFERENCE_DEF','ECUC_FOREIGN_REFERENCE_DEF','ECUC_STRING_PARAM_DEF','ECUC_FUNCTION_NAME_DEF','ECUC_LINKER_SYMBOL_DEF')
	_def=ModelList()
	_confcontainer=None
	_xml=None
	def __init__(self,model):
		self._xml= model
	@classmethod
	def __dir__(cls):
		ret=set()
		for base in cls.__mro__: # loop over all classes inherited to self
			for name in base.__dict__.keys():
				if not name.startswith('_'):
					ret.add(name)
		return list(ret)
	def __hash__(self):
		return self._xml.__hash__() ^ 0x55555555
	def abspath(self):
		return self._xml.abspath()
	def parent(self):
		p=self._xml.parent()
		if hasattr(p,'DEFINITION_REF'):
			return p.conf()
		return ModelList()
	@classmethod
	def definition(cls):
		return cls._def
	def default(self, value):
		return self
	def isNone(self):
		return False
	def _get_module(self):
		conf = self._xml
		while conf.type_name() is not 'ECUC_MODULE_CONFIGURATION_VALUES':
			conf = conf._parent
		return conf.conf()
	def config(self):
		return self._xml
	@classmethod
	def type_name(cls):
		return cls.__name__
	@classmethod
	def type(cls,name=None):
		if name is None:
			return cls
		else:
			return getattr(cls.definition(),name).ecuc
	def name(self):
		return self._xml.name() if isinstance(self._xml,model_namedcontainer) else self.type_name()
	def edit(self,undo=None,file=None):
		return modeleditor_conf(self._xml.edit(undo=undo,file=file))
	@classmethod
	def lowerMultiplicity(cls,name=None):
		d= cls.definition()
		if name is not None:
			d = getattr(d, name)
		return int(d.LOWER_MULTIPLICITY.value.default('0'),0)
	@classmethod
	def upperMultiplicity(cls,name=None):
		d= cls.definition()
		if name is not None:
			d = getattr(d, name)
		if _str2bool(d.UPPER_MULTIPLICITY_INFINITE.value.default('false')):
			return float("inf")
		return int(d.UPPER_MULTIPLICITY.value.default('1'),0)
	def siblings(self):
		return ModelList()

class _modelbase_conf_containerbase_metaclass(type):
	def __dir__(cls):
		ret=set()
		for base in cls.__mro__: # loop over all classes inherited to self
			for name in base.__dict__.keys():
				if not name.startswith('_'):
					ret.add(name)
		return list(ret)+list(cls.definition()._subs.keys())
	def __getattr__(cls, name):
		return getattr(cls.definition(),name).ecuc

class modelbase_conf_containerbase(modelbase_conf,metaclass=_modelbase_conf_containerbase_metaclass):
	_confgroup='SUB_CONTAINERS'
	def __dir__(self):
		return super().__dir__()+list(self._xml._subs.keys())+list(set(self._xml.siblings().select(lambda e:isinstance(e,model_container)).siblings().select(lambda e,_def:e.DEFINITION_REF.dest.parent() == _def,self._def).conf().type_name()))
	def __getattr__(self, name):
		if name in self._xml._subs:
			return self._xml._subs[name].conf()
		if name in self._def._subs:
			if self.upperMultiplicity(name) == 1:
				p = self._def._subs[name]
				# found
				try:
					conf = next(x._parent for x in p._refs if x._parent._parent._parent == self._xml)
					return model_conf(conf)
				except:
					return ModelList()
			else:
				p = self._def._subs[name]
				# found
				conf = ModelList(model_conf(x._parent) for x in p._refs if x._parent._parent._parent == self._xml)
				return conf
		else:
			raise AttributeError
	def __repr__(self):
		return f'{self.abspath()}**<{self.definition().abspath()}>**'
	def siblings(self):
		return self._xml.siblings().select(lambda e:isinstance(e,model_container)).siblings().select(lambda e,_def:e.DEFINITION_REF.dest.parent() == _def,self._def).conf()
	@classmethod
	def sibling_type_names(cls):
		return ModelList(cls.definition()._subs.keys())
	def count(self,name):
		p = self.definition()._subs[name]
		# found
		conf = list(0 for x in p._refs if x._parent._parent._parent == self._xml)
		return len(conf)
	@classmethod
	def _create(cls,name,parenteditor,val=None):
		parentconf=parenteditor.model().conf()
		if isinstance(parentconf,model_conf_ECUC_MODULE_DEF):
			editor=parenteditor.CONTAINERS
		else:
			editor=getattr(parenteditor,cls._confgroup)
		editor=getattr(editor,cls._confcontainer)[val if val is not None else name]
		editor.DEFINITION_REF.dest=cls.definition()
		return editor
# 		subs=ModelList(x._parent for x in _def._refs if x._parent._parent._parent == self._modeleditor._model)
# 		if name in subs.name():
# 			return modeleditor_conf(modeleditor(subs.next(lambda e:e.name()==name),undo=self._modeleditor._undo,file=self._modeleditor._fileInfo))
# 		elif uppermultiplicity <= len(subs):
# 			raise AssertionError('Error: upper multiplicity already reached')
# 		if mydef.type_name() == 'ECUC_MODULE_DEF':
# 			group=self._modeleditor.CONTAINERS()
# 		else:
# 			group=self._modeleditor.SUB_CONTAINERS()
# 		container=getattr(group,confclass._confcontainer)(name)
# 		container.DEFINITION_REF(_def)
# 		return modeleditor_conf(container)
			
class model_conf_ECUC_MODULE_DEF(modelbase_conf_containerbase):
	_confcontainer='ECUC_MODULE_CONFIGURATION_VALUES'

class model_conf_ECUC_CHOICE_CONTAINER_DEF(modelbase_conf_containerbase):
	_confcontainer='ECUC_CONTAINER_VALUE'

class model_conf_ECUC_PARAM_CONF_CONTAINER_DEF(modelbase_conf_containerbase):
	_confcontainer='ECUC_CONTAINER_VALUE'
	def SymbolicName(self):
		symbolic = next((val  for val in self._def._subs.values() if hasattr(val,'SYMBOLIC_NAME_VALUE') and val.SYMBOLIC_NAME_VALUE.value is True), None)
		if symbolic is None:
			raise AssertionError('No symbolic value for element')
		mod = self._get_module()
		if modelbase_conf._upperMultiplicity(mod.definition().REFINED_MODULE_DEF_REF.dest.pyxb()) > 1:
			bswimpl = mod.config().MODULE_DESCRIPTION_REF.dest
			name = mod.definition().SHORT_NAME.value + '_' + bswimpl.VENDOR_ID.value.default('') + '_' + bswimpl.VENDOR_API_INFIX.value.default('') + 'Conf_'+ self._def.SHORT_NAME.value + '_' + self._xml.SHORT_NAME.value
		else:
			name = mod.definition().SHORT_NAME.value + 'Conf_' + self._def.SHORT_NAME.value + '_' + self._xml.SHORT_NAME.value
		return (name,getattr(self,symbolic.SHORT_NAME.value).value.default(''))
		
		
class model_conf_parambase(modelbase_conf):
	_confgroup='PARAMETER_VALUES'
	_value_name='VALUE'
	def __repr__(self):
		return f'{self.value.default("")}**<{self.definition().abspath()}>**'
	@classmethod
	def _value2string(cls,value):
		return str(value)
	@staticmethod
	def _string2value(_string):
		return pyxb.binding.datatypes.string(_string)
	@property
	def value(self):
		try:
			return self._string2value(self.config().VALUE.value)
		except Exception as e:
			return ModelList()
	@classmethod
	def sibling_type_names(cls):
		return ModelList()
	@classmethod
	def default_val(cls):
		try:
			d= cls.definition()
			return cls._string2value(d.DEFAULT_VALUE.value.default(d.default_val('DEFAULT_VALUE')))
		except:
			# e.g. ECUC_STRING_PARAM_DEF has no property DEFAULT_VALUE, just return an none in those cases
			return ModelList()
	def __getattr__(self, name):
		raise AttributeError
	@classmethod
	def _create(cls,name,parenteditor,val):
		parentconf=parenteditor.model().conf()
		editor=getattr(parenteditor,cls._confgroup)
		editor=getattr(editor,cls._confcontainer)
		editor=editor[len(editor.model())]
		editor.DEFINITION_REF.dest=cls.definition()
		getattr(editor,cls._value_name).value=cls._value2string(val)
		return editor
	def _set(self,editor,val):
		getattr(editor,self._value_name).value=self._value2string(val)
		return editor
class model_conf_ECUC_BOOLEAN_PARAM_DEF(model_conf_parambase):
	_confcontainer='ECUC_NUMERICAL_PARAM_VALUE'
	@classmethod
	def _value2string(cls,value: bool) -> str:
		return str(_str2bool(str(value)))
	@staticmethod
	def _string2value(_string):
		return model_boolean.bool_val(_string)
	def isTrue(self):
		return self.value.default(False)
	def isFalse(self):
		return not self.value.default(True)

class model_conf_ECUC_FLOAT_PARAM_DEF(model_conf_parambase):
	_confcontainer='ECUC_NUMERICAL_PARAM_VALUE'
	@staticmethod
	def _string2value(_string):
		return pyxb.binding.datatypes.float(_string)
	@classmethod
	def min(cls):
		return pyxb.binding.datatypes.float(cls.definition().MIN.value.default('-inf'))
	@classmethod
	def max(cls):
		return pyxb.binding.datatypes.float(cls.definition().MAX.value.default('inf'))
	@classmethod
	def _value2string(cls, value):
		assert value >= cls.min() and value <= cls.max()
		return str(value)

class model_conf_ECUC_INTEGER_PARAM_DEF(model_conf_ECUC_FLOAT_PARAM_DEF):
	_confcontainer='ECUC_NUMERICAL_PARAM_VALUE'
	@classmethod
	def _value2string(cls, value):
		value=int(value)
		assert value >= cls.min() and value <= cls.max()
		return str(value)
	@staticmethod
	def _string2value(_string):
		return pyxb.binding.datatypes.int(int(_string,0))

class model_conf_ECUC_ENUMERATION_PARAM_DEF(model_conf_parambase):
	_confcontainer='ECUC_TEXTUAL_PARAM_VALUE'
	@classmethod
	def __dir__(cls):
		return super().__dir__() + list('is' + x for x in cls.definition().LITERALS.ECUC_ENUMERATION_LITERAL_DEF.name())
	@classmethod
	def _value2string(cls, value):
		if value not in cls.definition().LITERALS.ECUC_ENUMERATION_LITERAL_DEF.SHORT_NAME.value:
			raise AssertionError('Trying to set enum with not supported value')
		return value
	@classmethod
	def default_val(cls):
		return cls.definition().DEFAULT_VALUE.value.default(cls.values()[0])
	@staticmethod
	def _string2value(_string):
		return pyxb.binding.datatypes.string(_string)
	def __getattr__(self, name):
		if name.startswith('is') and name[2:] in self.definition().LITERALS.ECUC_ENUMERATION_LITERAL_DEF.SHORT_NAME.value:
			def test_val():
				try:
					return self.config().VALUE.value == name[2:]
				except:
					return False
			return test_val
		raise AttributeError
	@classmethod
	def values(cls):
		return cls.definition().LITERALS.ECUC_ENUMERATION_LITERAL_DEF.name()

class model_conf_ECUC_STRING_PARAM_DEF(model_conf_parambase):
	_confcontainer='ECUC_TEXTUAL_PARAM_VALUE'
class model_conf_ECUC_FUNCTION_NAME_DEF(model_conf_parambase):
	_confcontainer='ECUC_TEXTUAL_PARAM_VALUE'
class model_conf_ECUC_LINKER_SYMBOL_DEF(model_conf_parambase):
	_confcontainer='ECUC_TEXTUAL_PARAM_VALUE'

class model_conf_referencebase(modelbase_conf):
	_confcontainer='ECUC_REFERENCE_VALUE'
	_confgroup='REFERENCE_VALUES'
	_value_name='VALUE_REF'
	@property
	def value(self):
		return self.config().VALUE_REF.value
	@property
	def dest(self):
		return self.config().VALUE_REF.dest.conf()
	def __repr__(self):
		return f'{self.value.default("")}**<{self.definition().abspath()}>**'
	@classmethod
	def default_val(cls):
		return cls.values()[0]
	@classmethod
	def sibling_type_names(cls):
		return ModelList()
	def __getattr__(self, name):
		raise AttributeError
	@classmethod
	def _string2value(cls,_string):
		return eval('autosar'+_string.replace('/','.')).conf()
	@classmethod
	def _create(cls,name,parenteditor,val):
		parentconf=parenteditor.model().conf()
		editor=getattr(parenteditor,cls._confgroup)
		editor=getattr(editor,cls._confcontainer)
		editor=editor[len(editor.model())]
		editor.DEFINITION_REF.dest=cls.definition()
		return editor._model.conf()._set(editor,val)

class model_conf_ECUC_REFERENCE_DEF(model_conf_referencebase):
	@classmethod
	def dest_types(cls):
		return ModelList([cls.definition().DESTINATION_REF.dest_name()])
	@classmethod
	def values(cls):
		dest = cls.definition().DESTINATION_REF.dest
		if dest.isNone():
			return ModelList()
		dest_mod=dest
		while dest_mod.type_name() != 'ECUC_MODULE_DEF':
			dest_mod = dest_mod._parent
		mods=dest_mod.references().select(lambda e:e.type_name()=='REFINED_MODULE_DEF_REF').enclosing_container()
		relpath=dest.abspath()[len(dest_mod.abspath()):].replace('/','.')
		dests=mods.foreach(lambda e:eval('e'+relpath))
		dests.append(dest)
		return dests.references().select(lambda e:e.type_name()=='DEFINITION_REF').enclosing_container().conf()
	def _set(self,editor,val):
		if isinstance(val,str):
			val=self._string2value(val)
		if not isinstance(val,modelbase_conf):
			raise AssertionError('invalid dest type')
		getattr(editor,self._value_name).dest=val.config()
		#getattr(editor,self._value_name).value=self._value2string(val)
		return editor
class model_conf_ECUC_FOREIGN_REFERENCE_DEF(model_conf_referencebase):
	@property
	def dest(self):
		return self.config().VALUE_REF.dest
	@classmethod
	def dest_types(cls):
		#todo return types
		import AUTOSAR
		return ModelList(getattr(AUTOSAR,f"{cls.definition().DESTINATION_TYPE.value.replace('-','_')}__SUBTYPES_ENUM").items()).value().replace('-','_')
	@classmethod
	def values(cls):
		ret=ModelList()
		for t in cls.dest_types().foreach(lambda e:getattr(autosar_r4p0,e)):
			ret.extend(t.instances)
		return ret
	def _set(self,editor,val):
		if isinstance(val,str):
			val=self._string2value(val)
		if not isinstance(val,modelbase):
			raise AssertionError('invalid dest type')
		getattr(editor,self._value_name).dest=val
		#getattr(editor,self._value_name).value=self._value2string(val)
		return editor
class model_conf_ECUC_CHOICE_REFERENCE_DEF(model_conf_referencebase):
	@classmethod
	def dest_types(cls):
		return cls.definition().DESTINATION_REFS.DESTINATION_REF.value
	@classmethod
	def values(cls):
		dests=ModelList()
		for dest in cls.definition().DESTINATION_REFS.DESTINATION_REF.dest:
			dest_mod=dest
			while dest_mod.type_name() != 'ECUC_MODULE_DEF':
				dest_mod = dest_mod._parent
			mods=dest_mod.references().select(lambda e:e.type_name()=='REFINED_MODULE_DEF_REF').enclosing_container()
			relpath=dest.abspath()[len(dest_mod.abspath()):].replace('/','.')
			dests.extend(mods.foreach(lambda e:eval('e'+relpath)))
			dests.append(dest)
		return dests.references().select(lambda e:e.type_name()=='DEFINITION_REF').enclosing_container().conf()
	def _set(self,editor,val):
		if isinstance(val,str):
			val=self._string2value(val)
		if not isinstance(val,modelbase_conf):
			raise AssertionError('invalid dest type')
		getattr(editor,self._value_name).dest=val.config()
		#getattr(editor,self._value_name).value=self._value2string(val)
		return editor
class model_conf_ECUC_SYMBOLIC_NAME_REFERENCE_DEF(model_conf_referencebase):
	@classmethod
	def dest_types(cls):
		return ModelList([cls.definition().DESTINATION_REF.value])
	@classmethod
	def values(cls):
		dest = cls.definition().DESTINATION_REF.dest
		dest_mod=dest
		while dest_mod.type_name() != 'ECUC_MODULE_DEF':
			dest_mod = dest_mod._parent
		mods=dest_mod.references().select(lambda e:e.type_name()=='REFINED_MODULE_DEF_REF').enclosing_container()
		relpath=dest.abspath()[len(dest_mod.abspath()):].replace('/','.')
		dests=mods.foreach(lambda e:eval('e'+relpath))
		dests.append(dest)
		return dests.references().select(lambda e:e.type_name()=='DEFINITION_REF').enclosing_container().conf()
	def _set(self,editor,val):
		if isinstance(val,str):
			val=self._string2value(val)
		if not isinstance(val,modelbase_conf):
			raise AssertionError('invalid dest type')
		getattr(editor,self._value_name).dest=val.config()
		#getattr(editor,self._value_name).value=self._value2string(val)
		return editor
class model_conf_ECUC_INSTANCE_REFERENCE_DEF(model_conf_referencebase):
	_confcontainer='ECUC_INSTANCE_REFERENCE_VALUE'
	_confgroup='REFERENCE_VALUES'
	_value_name='VALUE_IREF'
	@classmethod
	def dest_types(cls):
		return ModelList((getattr(autosar_r4p0,cls.definition().DESTINATION_TYPE.value.replace('-','_')),))
	@classmethod
	def values(cls):
		return getattr(autosar_r4p0,cls.definition().DESTINATION_TYPE.value.replace('-','_')).instances
	@property
	def value(self):
		return self.config().VALUE_IREF.TARGET_REF.value
	@property
	def dest(self):
		return self.config().VALUE_IREF.TARGET_REF.dest
	def contexts(self):
		return self.config().VALUE_IREF.CONTEXT_ELEMENT_REF.dest
	#self.config().VALUE_IREF.TARGET_REF.dest.references().parent().next(lambda e:e.type() is autosar_r4p0.COMPONENT_IN_SYSTEM_INSTANCE_REF and e.CONTEXT_COMPOSITION_REF.dest is self.config().VALUE_IREF.CONTEXT_ELEMENT_REF[0].dest)
	def __repr__(self):
		return f'({self.value},{self.contexts.abspath()}**<{self.definition().abspath()}>**'
	def __getattr__(self, name):
		raise AttributeError
	@classmethod
	def _string2value(cls,_string):
		return _string
	def _set(self,editor,val):
		raise AssertionError('not implemented yet')
		if isinstance(val,str):
			val=self._string2value(val)
		if not isinstance(val,modelbase_conf):
			raise AssertionError('invalid dest type')
		CONTEXT_ELEMENT_REF=val.references().enclosing_container().select(lambda e:e.type() is autosar_r4p0.COMPONENT_IN_SYSTEM_INSTANCE_REF).CONTEXT_COMPOSITION_REF.dest
		# delete all old instances
		del editor.VALUE_IREF
		for idx,contElem in enumerate(CONTEXT_ELEMENT_REF):
			editor.VALUE_IREF.CONTEXT_ELEMENT_REF[idx].dest=contElem
		editor.VALUE_IREF.TARGET_REF.dest=val
		#getattr(editor,self._value_name).dest=val.config()
		return editor
# 	def set(self,value,DEST=None):
# 		if DEST is not None:
# 			getattr(self._modeleditor,self._modeleditor._model.DEFINITION_REF.dest.ecuc._value_name)(value,DEST)
# 		else:
# 			if isinstance(self._modeleditor._model,autosar_r4p0.ECUC_INSTANCE_REFERENCE_VALUE):
# 				if not isinstance(value,autosar_r4p0.SW_COMPONENT_PROTOTYPE):
# 					value=autosar.getRef(str(value))
# 				CONTEXT_ELEMENT_REF=value.references().enclosing_container().select(lambda e:e.type() is autosar_r4p0.COMPONENT_IN_SYSTEM_INSTANCE_REF).CONTEXT_COMPOSITION_REF.dest
# 				# delete all old instances
# 				self._modeleditor.VALUE_IREF().delete()
# 				for contElem in CONTEXT_ELEMENT_REF:
# 					self._modeleditor.VALUE_IREF().CONTEXT_ELEMENT_REF(contElem)
# 				self._modeleditor.VALUE_IREF().TARGET_REF(value)
# 			else:
# 				getattr(self._modeleditor,self._modeleditor._model.DEFINITION_REF.dest.ecuc._value_name)(value)
# 		return self

