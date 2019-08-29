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

autosar=None
typedictionary=defaultdict(list)
argv=None
delete_callback = None
create_callback = None
set_callback = None

def _str2bool(v):
	v = v.lower()
	if v in ('true', '1'):
		return True
	elif v in ('false', '0'):
		return False
	raise ValueError

def _toBool(self):
	try:
		return pyxb.binding.datatypes.boolean(_str2bool(self))
	except:
		return ModelList()
pyxb.binding.datatypes.string.toBool = _toBool

#pyxb.binding.basis.enumeration_mixin.__dir__ = xxx
#pyxb.binding.basis.enumeration_mixin.__getattr__ = xxx
# can get data element type for simple elements from: xml._element().typeDefinition()

class GroupedUndo(list):
	def __init__(self,undo):
		list.__init__(self)
		undo.append(self)
	def redo(self,undo=None):
		if undo is not None:
			undo = GroupedUndo(undo)
		for _redo in self:
			_redo.redo(undo=undo)

class ModelList (list):
	def __init__(self,*args):
		list.__init__(self, *args)
		if self.__len__() > 0:
			first=self.__iter__().__next__()
			if hasattr(first,'__iter__') and not issubclass(type(first), str):
				if type(first) is ModelList:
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
				if hasattr(res,'__iter__') and not issubclass(type(res), str):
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
		if n < len(self):
			return super(ModelList, self).__getitem__(n)
		return ModelList()
	
	def __getattr__(self, name):
		if len(self) == 0:
			return ModelList()
		try:
			attr = getattr(self[0],name)
			if not issubclass(type(attr), ModelList) and callable(attr):
				def on_all(*args, **kwargs):
					ret = ModelList()
					for obj in self:
						try:
							res = getattr(obj, name)(*args, **kwargs)
							if hasattr(res,'__iter__') and not issubclass(type(res), str):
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

class modeleditor(object):
	_model=None
	_fileInfo=None
	_undo=None
	def __init__(self,_model,undo=None,file=None):
		self._model=_model
		self._undo=undo
		if file is not None:
			if type(file) is FileInfo:
				self._fileInfo=file
				return
			model=_model
			containers=[]
			self._fileInfo=FileInfo.get(file)
			while True:
				if self._fileInfo in model._content:
					#file=model._content.value._file.next(lambda e:e==file)
					break
				parent=model.enclosing_container()
				if parent.isNone():
					if undo is not None:
						class UndoCreate():
							_file=file
							def redo(self,undo=None):
								autosar.edit(file=self._file.__str__(),undo=undo).delete()
						undo.append(UndoCreate())
					import AUTOSAR
					model._merge(AUTOSAR.AUTOSAR_(),self._fileInfo)
					break
				containers.append(model)
				model=parent
			if model != _model:
				editor=modeleditor(model,undo,self._fileInfo)
				for container in containers.__reversed__():
					if issubclass(type(container),model_namedcontainer):
						editor=getattr(editor,container.type_name())(container.name())			
					else:
						editor=getattr(editor,container.type_name())()			
	def __dir__(self):
		ret=[x for x in self.__dict__.keys() if not x.startswith('_')]
		return ret+self._model.sibling_type_names()
	def __getattr__(self, name):
		firstFileInfo,firstcontent=next(iter(self._model._content.items()))
		e=ModelList(firstcontent.value._ElementMap.values()).next(lambda e:e.id()==name)
		if e == ModelList():
			raise AttributeError
		def on_call_container():
			if e.isPlural():
				if self._fileInfo is None:
					if self._model._isMerged():
						AssertionError('Error: Cannot create plural subcontainer if container is merged and no file is specified')
					fileInfo,parent=next(iter(self._model._content.items()))
				else:
					fileInfo=self._fileInfo
					parent=self._model._content[fileInfo]
				xml=e.elementBinding().typeDefinition()()
				e.append(parent.value,xml)
				oc = next(oc for oc in parent.value.orderedContent() if oc.value == xml)
				sibling=model_container({fileInfo:oc}, self._model)
				if self._undo is not None:
					class Undo():
						_path=sibling.abspath()
						def redo(self,undo=None):
							modeleditor(autosar.getRef(self._path),undo=undo).delete()
					self._undo.append(Undo())
			elif name in self._model.__dir__():
				sibling=ModelList(self._model._siblings).next(lambda e:e.type_name()==name)
				if self._fileInfo is None or self._fileInfo in sibling._content:
					return modeleditor(sibling,self._undo,self._fileInfo)
				parent=self._model._content[self._fileInfo]
				xml=e.elementBinding().typeDefinition()()
				e.set(parent.value,xml)
				oc = next(oc for oc in parent.value.orderedContent() if oc.value == xml)
				sibling._merge(oc,self._fileInfo)
				if self._undo is not None:
					class Undo():
						_file=self._fileInfo.__str__()
						_path=sibling.abspath()
						def redo(self,undo=None):
							modeleditor(autosar.getRef(self._path),undo=undo,file=self._file).delete()
					self._undo.append(Undo())
			else:
				if self._fileInfo is None:
					content=self._model._content.items()
				else:
					content=((self._fileInfo,self._model._content[self._fileInfo]),)
				ocs={}
				for fileInfo,parent in content:
					xml=e.elementBinding().typeDefinition()()
					e.set(parent.value,xml)
					oc = next(oc for oc in parent.value.orderedContent() if oc.value == xml)
					ocs[fileInfo]=oc
				sibling=model_container(ocs, self._model)
				if self._undo is not None:
					class Undo():
						_path=sibling.abspath()
						def redo(self,undo=None):
							modeleditor(autosar.getRef(self._path),undo=undo).delete()
					self._undo.append(Undo())
			return modeleditor(sibling,self._undo,self._fileInfo)
		if e.elementBinding().typeDefinition()._ContentTypeTag is pyxb.binding.basis.complexTypeDefinition._CT_SIMPLE:
			def on_call(value):
				contenttype=e.elementBinding().typeDefinition()._TypeDefinition
				if contenttype is AUTOSAR.BOOLEAN__SIMPLE:
					#todo: fix an assert that only boolean values are written #assert(isinstance())
					value=str(value).lower()
					if value not in ('true','false'):
						raise AssertionError('Error: boolean parameters must be set with boolean value')
				elif contenttype in (AUTOSAR.INTEGER__SIMPLE,AUTOSAR.POSITIVE_INTEGER__SIMPLE) or issubclass(contenttype, pyxb.binding.datatypes.integer):
					value=str(value)
					int(value,0)
				elif issubclass(contenttype, pyxb.binding.datatypes._fp):
					float(value)
					value=str(value)
				os={}
				if e.isPlural():
					if self._model._isMerged():
						if self._fileInfo is None:
							raise AssertionError('Error: Cannot append plural property to merged parent without specifying file name')
						fileInfo=self._fileInfo
					else:
						if self._fileInfo==None:
							fileInfo=firstFileInfo
						else:
							fileInfo=self._fileInfo
					xml=self._model._content[fileInfo].value
					o=ModelList(xml.orderedContent()).select(lambda e:e.elementBinding.id()==name)[-1]
					os[fileInfo]=o
				else:
					sibling=ModelList(self._model._siblings).next(lambda e:e.type_name()==name)
					if sibling != ModelList():
						editor=modeleditor(sibling,undo=self._undo,file=self._fileInfo)
						editor.set(value)
						return editor
					if self._fileInfo is None:
						content=self._model._content.items()
					else:
						content=((self._fileInfo,self._model._content[self._fileInfo]),)
					for fileInfo,oc in content:
						e.set(oc.value,value)
						o=ModelList(oc.value.orderedContent()).next(lambda e:e.elementDeclaration.id()==name)
						os[fileInfo]=o
				self._model._set_sibling(os)
				sibling=self._model._siblings[-1]
				if self._undo is not None:
					class Undo():
						_path=sibling.abspath()
						def redo(self,undo=None):
							modeleditor(autosar.getRef(self._path),undo=undo).delete()
					self._undo.append(Undo())
				return modeleditor(sibling,undo=self._undo,file=self._fileInfo)
			from AUTOSAR import REF__SIMPLE
			if e.elementBinding().typeDefinition()._TypeDefinition is REF__SIMPLE:					
				def on_call_ref(value,DEST=None):
					if DEST is None:
						DEST=value.type_name()
						val=value.abspath()
					else:
						val=value
					ret=on_call(self,value)
					try:
						ret.set_attribute('DEST',DEST)
					except Exception as e:
						if self._undo is not None:
							self._undo.pop().redo()
						raise e
					return ret
				return on_call_ref
			else:
				return on_call
		elif e.elementBinding().typeDefinition()._ContentTypeTag is pyxb.binding.basis.complexTypeDefinition._CT_MIXED:
			def on_call(value=None):
				ret=on_call_container()
				if value != None:
					ret.set(value)
			return on_call
		elif 'UUID' in e.elementBinding().typeDefinition()._AttributeMap:
			def on_call(name):
				parent=self._model
				while not issubclass(type(parent), model_namedcontainer):
					parent=parent._parent
				if name in parent._subs:
					sibling=parent._subs[name]
					if self._fileInfo is None or self._fileInfo in sibling._content:
						return modeleditor(sibling,undo=self._undo,file=None)
					xml=e.elementBinding().compatibleValue(name)
					parent=self._model._content[self._fileInfo]
					e.append(parent.value,xml)
					oc = next(oc for oc in parent.value.orderedContent() if oc.value == xml)
					sibling._merge(oc,self._fileInfo)
					if self._undo is not None:
						class Undo():
							_file=self._fileInfo.__str__()
							_path=sibling.abspath()
							def redo(self,undo=None):
								modeleditor(autosar.getRef(self._path),undo=undo,file=self._file).delete()
						undo.append(Undo())
				else:
					if self._fileInfo is None:
						content=self._model._content.items()
					else:
						content=((self._fileInfo,self._model._content[self._fileInfo]),)
					ocs={}
					for fileInfo,parent_ in content:
						xml=e.elementBinding().compatibleValue(name)
						e.append(parent_.value,xml)
						oc = next(oc for oc in parent_.value.orderedContent() if oc.value == xml)
						ocs[fileInfo]=oc
					sibling=model_namedcontainer(ocs, self._model)
					parent._subs[name]=sibling
					if self._undo is not None:
						class Undo():
							_path=sibling.abspath()
							def redo(self,undo=None):
								modeleditor(autosar.getRef(self._path),undo=undo).delete()
						self._undo.append(Undo())
				return modeleditor(sibling,self._undo,self._fileInfo)
			return on_call		
		else:
			#unnamed container
			return on_call_container

	def save(self, filename=None):
		pass
	def delete(self):
		if self._fileInfo is None:
			content=list(self._model._content.items())
		else:
			content=((self._fileInfo,self._model._content[self._fileInfo]),)
		for fileInfo,oc in content:
			parent=self._model._parent._content[fileInfo].value
			if self._undo is not None:
				class Undo():
					_pos = parent.orderedContent().index(oc)
					_path = self._model.enclosing_container().abspath()
					_name = oc.elementDeclaration.id()
					_dom = oc.value.toDOM()
					_file=fileInfo.__str__()
					def redo(self, undo=None):
						model = autosar.getRef(self._path)
						fileInfo=FileInfo.get(self._file)
						xml=model._content[fileInfo].value
						e = next(x for x in xml._ElementMap.values() if x.id() == self._name)
						restored = e.elementBinding().typeDefinition().Factory(_dom_node=self._dom, _from_xml=True)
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
			parent.orderedContent().remove(oc)
			if oc.elementDeclaration.isPlural():
				getattr(parent,oc.elementDeclaration.id()).remove(oc.value)
			else:
				setattr(parent,oc.elementDeclaration.id(),None)
	def set(self,value,DEST=None):
		if DEST is not None and type(self._model) is not model_ref:
			raise AssertionError('Error: Cannot set DEST when type is not a reference')
		if issubclass(type(self._model),model_mixed):
			if self._fileInfo is not None:
				if len(self._model._values) > 1 and self._fileInfo not in self._model._values and value!=None and self._model.value() != value:
					raise AssertionError('Error: cannot set value content without writing same value to all files with value written')
				content=((self._fileInfo,self._model._content[self._fileInfo]),)
			else:
				content=self._model._content.items()
			try:
				numUndos=0
				if self._undo is not None:
					for fileInfo,oc in content:
						oldval=None if not fileInfo in self._model._values else self._model._values[fileInfo].value
						class Undo():
							_path=self._model.abspath()
							_value=oldval
							_file=fileInfo.__str__()
							def redo(self, undo=None):
								model = autosar.getRef(self._path)
								# clear the old content
								modeleditor(model,undo=undo,file=self._file).set(self._value)
						self._undo.append(Undo())
						numUndos+=1
				for fileInfo,oc in content:
					for o in oc.value.orderedContent():
						if type(o) is pyxb.binding.basis.NonElementContent:
							if value is None:
								oc.value.orderedContent().remove(o)
							else:
								o._Content__value=str(value)
							break
					else:
						if value is not None:
							oc.value.orderedContent().append(pyxb.binding.basis.NonElementContent(value))
					fileInfo.modified=True
			except Exception as e:
				while numUndos > 0:
					undo=self._undo.pop()
					undo.redo()
					numUndos-=1
				raise e
		elif issubclass(type(self._model),modelbase_value):
			if self._model.type_name()=='SHORT_NAME':
				oldVal=self._model.value()
				parent=self._model._parent.parent()
				if value in parent._subs and value != oldVal:
					raise AssertionError(f'Error: Container with name {value} already exists')
			elif type(self._model) is model_ref:
				if DEST is None:
					DEST=value.type_name()
					value=value.abspath()
				self._model.set_attribute('DEST',DEST)
			elif type(self._model) is model_boolean:
				#todo: fix an assert that only boolean values are written #assert(isinstance())
				value=str(value).lower()
				if value not in ('true','false'):
					raise AssertionError('Error: boolean parameters must be set with boolean value')
			elif type(self._model) is model_integer:
				value=str(value)
				int(value,0)
			elif type(self._model) is model_real:
				float(value)
				value=str(value)
			if self._undo is not None:
				class Undo():
					_path=self._model.abspath()
					_value=self._model.value()
					def redo(self, undo=None):
						model = autosar.getRef(self._path)
						modeleditor(model,undo=undo).set(self._value)
				self._undo.append(Undo())
			if self._fileInfo is not None:
				if len(self._model._content) > 1:
					raise AssertionError('Error: cannot set simple content without writing same value to all files')
			try:
				for fileInfo,oc in self._model._content.items():
					oc.value._setValue(value)
					fileInfo.modified=True
			except Exception as e:
				if self._undo is not None:
					undo=self._undo.pop()
					undo.redo()
				raise e
			if self._model.type_name()=='SHORT_NAME':
				del parent._subs[oldVal]
				parent._subs[value]=self._model._parent
					
		else:
			raise AssertionError('Cannot set a value to this container')
		if set_callback is not None:
			set_callback(self._model)
		return self
	def copy(self,from_path):
		pass
	def set_attribute(self,attribute,val):
		if self._fileInfo is not None:
			content=((self._fileInfo,self._model._content[self._fileInfo]),)
		else:
			content=self._model._content.items()
		for fileInfo,oc in content:
			if self._undo is not None:
				class Undo():
					_path=self._model.abspath()
					_file=fileInfo.__str__()
					_value=getattr(oc.value,attribute)
					_attribute=attribute
					def redo(self, undo=None):
						model = autosar.getRef(self._path)
						modeleditor(model,undo=undo,file=self._file).set_attribute(attribute,self._value)
				self._undo.append(Undo())
			setattr(oc.value,attribute, val)
			fileInfo.modified=True
locked=False
class modelbase(object):
	_content=None
	_parent=None
	#isPlural=False
	def __init__(self,oc,parent):
		self._content=oc
		self._parent=parent
		if parent is not None:
			parent._siblings.append(self)
		global typedictionary
		typedictionary[self.type_name()].append(self)
		if create_callback is not None: create_callback(self)
	def _isMerged(self):
		return len(self._content) > 1
	def _remove(self,fileInfo):
		self.siblings().foreach(lambda e:e._remove(fileInfo))
		if len(self._content) > 1:
			if type(self) is model_mixed and fileInfo in self._values:
					del self._values[fileInfo]
			del self._content[fileInfo]
		else:
			if delete_callback is not None:
				delete_callback(self)
			global typedictionary
			types=typedictionary[self.type_name()]
			types.remove(self)
			if len(types) == 0:
				del typedictionary[self.type_name()]
			if type(self) is model_ref:
				if self._dest is not None:
					self._dest._refs.remove(self)
			elif issubclass(type(self),model_namedcontainer):
				if type(self) is model_namedcontainer:
					del self.parent()._subs[self.name()]
				for ref in self._refs:
					#todo: add to unmapped refs
					ref._dest=None
			self._parent._siblings.remove(self)
			self._parent=None
	def _merge(self, oc,fileInfo):
		self._content[fileInfo]=oc
		#oc.value._file=file
	def __repr__(self):
		global locked
		if locked:
			return f'Failed to get repr for object of type {type(self)} id {id(self)}'
		try:
			locked=True
			ret= f'**<{self.type_name()}@{self.abspath()}>**'
			locked=False
		except Exception as e:
			locked=False
			return f'got exception when trying to get repr of type {type(self)} id {id(self)}'
		return ret
	def _xml_type(self):
		return type(next(iter(self._content.values())).value)
	def parent(self):
		parent=self._parent
		while parent is not None:
			if issubclass(type(parent),model_namedcontainer):
				return parent
			parent=parent._parent
		return ModelList()
	def siblings(self):
		return ModelList()
	def sibling_type_names(self):
		return ModelList([x.id() for x in self._xml_type()._ElementMap.values()])
	def enclosing_container(self):
		if self._parent is None:
			return ModelList()
		return self._parent
	def name(self):
		return self.type_name()
	def type_name(self):
		return next(iter(self._content.values())).elementDeclaration.id()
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
		parent=self._parent
		while not isinstance(model,model_namedcontainer):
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
			parent=model._parent
		while model._parent is not None:
			names.append(model.name())
			model=model.parent()
		return '/'+'/'.join(reversed(names))

class modelbase_value():
	def __dir__(self):
		return [x for x in itertools.chain(modelbase_value.__dict__.keys(), modelbase.__dict__.keys()) if not x.startswith('_')]
	def __repr__(self):
		return f'"{str(self.value())}"**<{self.type_name()}@{self.abspath()}>**'
	def _merge(self, oc,fileInfo):
		if oc.value.value() != next(iter(self._content.values())).value():
			print(f'Error: cannot merge simple content with different values @{self.abspath()} ({oc.value.value()} != {self.value()})')
		else:
			super()._merge(oc,fileInfo)
	def value(self):
		return next(iter(self._content.values())).value.value()

class model_enum(modelbase,modelbase_value):
	def __dir__(self):
		return [x for x in itertools.chain(modelbase_value.__dict__.keys(), modelbase.__dict__.keys(),model_enum.__dict__.keys()) if not x.startswith('_')] + ['is'+re.sub(r'[^a-zA-Z0-9_]','_',x) for x in self.values()]
	def __getattr__(self,name):
		if name[0:2] == 'is':
			return lambda : re.sub(r'[^a-zA-Z0-9_]','_',self.value()) == name[2:]
		raise AttributeError
	def values(self):
		return ModelList(self._xml_type()._TypeDefinition.values())
	
class model_boolean(modelbase,modelbase_value):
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
	def value(self):
		return model_boolean.bool_val(modelbase_value.value(self))

class model_real(modelbase,modelbase_value):
	#_TypeDefinition inherits pyxb.binding.datatypes._fp
	pass

class model_integer(modelbase,modelbase_value):
	#_TypeDefinition inherits pyxb.binding.datatypes.integer or is AUTOSAR.BOOLEAN__SIMPLE
	class int_val(int):
		def default(self,value):
			return self
		def isNone(self):
			return False		
	def value(self):
		return model_integer.int_val(modelbase_value.value(self),0)
	
class model_string(modelbase,modelbase_value):
	pass
	
class model_ref(modelbase,modelbase_value):
	_dest=None
	def __dir__(self):
		return [x for x in itertools.chain(type(self).__dict__.keys(), modelbase_value.__dict__.keys(), modelbase.__dict__.keys()) if not x.startswith('_')]
	def dest(self):
		if self._dest is None:
			return ModelList()
		return self._dest
	def dest_types(self):
		return ModelList(re.sub(r'[^a-zA-Z0-9_]','_',t) for t in self._xml_type()._AttributeMap['DEST'].dataType().values())
	def dest_name(self):
		return self.value().rsplit('/',1)[-1]
	def dest_type_name(self):
		return re.sub(r'[^a-zA-Z0-9_]','_',next(iter(self._content.values())).value.DEST)
		
class model_container(modelbase):
	_siblings=None
	def _set_sibling(self,oc):
		contenttype=next(iter(oc.values())).value.__class__
		if contenttype._ContentTypeTag is pyxb.binding.basis.complexTypeDefinition._CT_SIMPLE:
			from AUTOSAR import REF__SIMPLE
			if contenttype._TypeDefinition is REF__SIMPLE:
				model_ref(oc,self)
			elif issubclass(contenttype._TypeDefinition, pyxb.binding.basis.enumeration_mixin):
				model_enum(oc,self)
			elif issubclass(contenttype._TypeDefinition, pyxb.binding.datatypes._fp):
				model_real(oc,self)
			elif contenttype._TypeDefinition in (AUTOSAR.INTEGER__SIMPLE,AUTOSAR.POSITIVE_INTEGER__SIMPLE) or issubclass(contenttype._TypeDefinition, pyxb.binding.datatypes.integer):
				model_integer(oc,self)
			elif contenttype._TypeDefinition is AUTOSAR.BOOLEAN__SIMPLE:
				model_boolean(oc,self)
			else:
				model_string(oc,self)
		elif contenttype._ContentTypeTag is pyxb.binding.basis.complexTypeDefinition._CT_ELEMENT_ONLY:
			model_container(oc,self)
		elif contenttype._ContentTypeTag is pyxb.binding.basis.complexTypeDefinition._CT_MIXED:
			model_mixed(oc,self)
	
	def _merge_or_set_sibling(self,o,fileInfo):
		if hasattr(o.value,'UUID'):
			parent=self
			while not issubclass(type(parent), model_namedcontainer):
				parent=parent._parent
			name=o.value.SHORT_NAME.value()
			if name in parent._siblings:
				parent._subs[name]._merge(o,fileInfo)
			else:
				model_namedcontainer(o,self)
		elif o.elementDeclaration.isPlural():
			self._set_sibling(ModelList(o,))
		else:
			sibling=ModelList(self._siblings).next(lambda e:e.type_name() == o.elementDeclaration.id())
			if sibling == ModelList():
				self._set_sibling({fileInfo:o})
			else:
				sibling._merge(o,fileInfo)
	def _merge(self, oc,fileInfo):
		super()._merge(oc,fileInfo)
		for o in oc.value.orderedContent():
			if type(o) is pyxb.binding.basis.NonElementContent:
				continue
			self._merge_or_set_sibling(o,fileInfo)
	def __init__(self,oc,parent):
		self._siblings=list()
		modelbase.__init__(self,oc,parent)
		if len(oc) > 1:
			sorted=defaultdict(dict)
			for file,content in oc.items():
				for o in content.value.orderedContent():
					if type(o) is pyxb.binding.basis.NonElementContent:
						continue
					sorted[o.elementDeclaration.id()][file]=o
			for os in sorted.values():
				if hasattr(next(iter(os.values())).value,'UUID'):
					sortedByName=defaultdict(dict)
					for file,o in os.items():
						sortedByName[o.value.SHORT_NAME.value()][file]=o
					for os in sortedByName.values():
						model_namedcontainer(os,self)
				elif len(os)>1:
					if next(iter(os.values())).elementDeclaration.isPlural():
						for file,o in os.items():
							self._set_sibling({file:o})
					else:
						self._set_sibling(os)
				else:
					self._set_sibling(os)
		else:
			file,content=next(iter(oc.items()))
			for o in content.value.orderedContent():
				if type(o) is pyxb.binding.basis.NonElementContent:
					continue
				elif hasattr(o.value,'UUID'):
					model_namedcontainer({file:o},self)
				else:
					self._set_sibling({file:o})
	def default_val(self,property):
		e=next(x for x in self._xml_type()._ElementMap.values() if x.id()==property)
		contenttype=e.elementBinding().typeDefinition()
		if contenttype._ContentTypeTag is pyxb.binding.basis.complexTypeDefinition._CT_SIMPLE:
			from AUTOSAR import REF__SIMPLE
			if contenttype._TypeDefinition is REF__SIMPLE:
				return property
			elif issubclass(contenttype._TypeDefinition, pyxb.binding.basis.enumeration_mixin):
				return contenttype._TypeDefinition.values()[0]
			elif issubclass(contenttype._TypeDefinition, pyxb.binding.datatypes._fp):
				return 0.0
			elif contenttype._TypeDefinition is AUTOSAR.POSITIVE_INTEGER__SIMPLE:
				return 1
			elif contenttype._TypeDefinition in (AUTOSAR.INTEGER__SIMPLE,) or issubclass(contenttype._TypeDefinition, pyxb.binding.datatypes.integer):
				return 0
			elif contenttype._TypeDefinition is AUTOSAR.BOOLEAN__SIMPLE:
				return False
			else:
				return property
		elif contenttype._ContentTypeTag is pyxb.binding.basis.complexTypeDefinition._CT_ELEMENT_ONLY:
			if hasattr(contenttype,'UUID'):
				return property
			else:
				raise AssertionError('Error: Container does not have a default value')
		elif contenttype._ContentTypeTag is pyxb.binding.basis.complexTypeDefinition._CT_MIXED:
			return property
		

#	def conf(self):
#		return _model_conf(self.pyxb())
	def siblings(self):
		return ModelList(self._siblings)
	def __dir__(self):
		ret=set(x for x in itertools.chain(model_container.__dict__.keys(), modelbase.__dict__.keys()) if not x.startswith('_'))
		ret.update(ModelList(self._siblings).type_name())
		
		if hasattr(next(iter(self._content.values())).value, 'DEFINITION_REF'):
			ret.add('conf')
		return list(ret)
	def __getattr__(self,name):
		ret=ModelList(self._siblings).select(lambda e:e.type_name()==name)
		if len(ret) > 0:
			if next(iter(ret[0]._content.values())).elementDeclaration.isPlural():
				return ret
			else:
				return ret[0]
		else:
			if name in self.sibling_type_names():
				return ModelList()
		raise AttributeError

class model_namedcontainer(model_container):
	_subs=None
	_refs=None
	def __init__(self, oc, parent):
		self._subs=OrderedDict()
		self._refs=ModelList()
		self._parent=parent
		self.parent()._subs[next(iter(oc.values())).value.SHORT_NAME.value()]=self
		super().__init__(oc,parent)
	def references(self):
		return self._refs
	def name(self):
		return next(iter(self._content.values())).value.SHORT_NAME.value()
	#def getRef(self,path):
	#	AssertionError('Error: relative paths not implemented')
	def __dir__(self):
		ret=super().__dir__() + list(x for x in self.__dict__ if not x.startswith('_')) + list(self._subs.keys())
		return list(set(ret))
	def __getattr__(self,name):
		if name in self._subs:
			return self._subs[name]
		return super().__getattr__(name)

class model_rootcontainer(model_namedcontainer):
	class _orderedContentSim():
		value=None
		def __init__(self,xml):
			self.value=xml
	def _merge(self, xml,file):
		super()._merge(self._orderedContentSim(xml),file)
	def __init__(self,xmls):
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

class model_mixed(model_container,modelbase_value):
	_values=None
	def __init__(self,ocs,parent):
		model_container.__init__(self,ocs,parent)
		self._values={}
		for fileInfo,oc in ocs.items():
			val=next((o for o in oc.value.orderedContent() if type(o) == pyxb.binding.basis.NonElementContent), None)
			if val!=None:
				if len(self._values) > 0:
					# validate same content
					if self.value() != val.value:
						print(f'Error: cannot merge container {self.abspath()} since content differs in different files {self.value()}({next(iter(self._values.keys())).__str__()}) != {val.value}({fileInfo.__str__()})')
						continue
				self._values[fileInfo]=val
				continue
		
	def _merge(self, oc,fileInfo):
		val=next((o for o in oc.value.orderedContent() if type(o) == pyxb.binding.basis.NonElementContent), None)
		if val!=None:
			if val.value != next(iter(self._values.values())).value:
				print(f'Error: cannot merge simple content with different values @{self.abspath()} ({oc.value.value()} != {self.value()})')
				return
			self._values[fileInfo]=oc
		super()._merge(oc,fileInfo)
	def __dir__(self):
		ret=super().__dir__() + list(x for x in self.__dict__ if not x.startswith('_'))
		return list(set(ret))
	def value(self): # get mixed data
		if len(self._values) == 0:
			return pyxb.binding.datatypes.string('')
		return pyxb.binding.datatypes.string(next(iter(self._values.values())).value)








# add an operator default to pyxb.binding.basis.simpleTypeDefinition returning the object unmodified for fault handling
def _default(self, val):
	return self
pyxb.binding.basis.simpleTypeDefinition.default = _default
def _isNone(self):
	return False
pyxb.binding.basis.simpleTypeDefinition.isNone = _isNone

#def _xml2name(xml):
#	if 'UUID' in xml._AttributeMap:
#		return xml.SHORT_NAME.value()
#	#return xml._element().name().localName().replace('-', '_')
#	return xml._element().name().localName().replace('-', '_')
#
#def _parent(parent):
#	while 'UUID' not in parent._AttributeMap and parent._parent is not None:
#		parent=parent._parent
#	return parent
#
#def _model_sort_key(oc):
#	if type(oc) is pyxb.binding.basis.NonElementContent:
#		return '_'
#	else:
#		return _model(oc.value).name().lower()
#
#def _cleanup(oc):
#	xml = oc.value
#	if type(oc) is pyxb.binding.basis.NonElementContent:
#		return
#	elif 'UUID' in xml._AttributeMap:
#		_typedictionary[xml._element().name().localName()].remove(xml)
#		del _parent(xml._parent)._subs[xml.SHORT_NAME.value()]
#		for r in xml._refs:
#			r._dest = None
#		del xml._refs
#	if xml._ContentTypeTag is not xml._CT_SIMPLE:
#		for oc1 in xml.orderedContent():
#			_cleanup(oc1)
#	del xml._subs
#	if hasattr(xml, '_dest'):
#		if xml._dest is not None:
#			xml._dest._refs.remove(xml)
#		del xml._dest
#	del xml._file
#	del xml._parent

#def _setMetadata(xml, elementDeclaration, parent):
#	xml._refs = []
#	xml._parent = parent
#	xml._subs = OrderedDict()
#	if len(parent._file) > 1:
#		xml._file=[]
#	else:
#		xml._file = parent._file[:]
#	if xml._ContentTypeTag is xml._CT_SIMPLE:
#		if 'DEST' in xml._AttributeMap:
#			dest = autosar.getRef(xml.value())
#			if dest is not None:
#				dest = dest.pyxb()
#				dest._refs.append(xml)
#			xml._dest = dest
#		return
#	elif 'UUID' in xml._AttributeMap:
#		_typedictionary[xml._element().name().localName()].append(xml)
#		xml._refs = []
#		name = xml.SHORT_NAME.value()
#		prevref = _parent(parent)
#		if name in prevref._subs.keys():
#			print('Model error: SHORT_NAME is not unique:' + name)
#		prevref._subs[name] = xml
#	for oc in xml.orderedContent():
#		if type(oc) != pyxb.binding.basis.NonElementContent:
#			_setMetadata(oc.value, oc.elementDeclaration, xml)

#def _model(xml):
#	return xml
#	if xml._ContentTypeTag is xml._CT_SIMPLE:
#		from AUTOSAR import REF__SIMPLE
#		if xml._TypeDefinition is REF__SIMPLE:
#		#if hasattr(xml, 'DEST'):
#			return _model_ref(xml)
#		elif issubclass(xml._TypeDefinition, pyxb.binding.basis.enumeration_mixin):
#			return _model_enum(xml)
#		return _model_simple(xml)
#	else:
#		return _model_container(xml)
#
#class _modelbase(object):
#	_xml = None
#	def __init__(self,xml):
#		self._xml = xml
#	def __repr__(self):
#		return f'{str(self.value())}**<{self.type_name()}@{self.abspath()}>**'
#	def __hash__(self):
#		return self._xml.__hash__() ^ 0xAAAAAAAA
#	def pyxb(self):
#		return self._xml
#	def parent(self):
#		if(self._xml._parent is None):
#			return None
#		return _model(_parent(self._xml._parent))
#	def enclosing_container(self):
#		return _model(self._xml._parent)
#	def name(self):
#		return _xml2name(self._xml)
#	def type_name(self):
#		return self._xml._element().name().localName()
#	def default(self, value):
#		# for handling of invalid values, if empty array, default will return value
#		return self
#	def isNone(self):
#		return False
#	def __eq__(self,val):
#		return hasattr(val,'_xml') and self._xml == val._xml
#	def abspath(self):
#		names=[]
#		
#		next = self._xml
#		while next._parent is not None and 'UUID' not in next._AttributeMap:
#			name = _xml2name(next)
#			node = getattr(next._parent,name)
#			if type(node) is pyxb.binding.content._PluralBinding:
#				names.append(f'{name}[{node._PluralBinding__list.index(next)}]')
#			else:
#				names.append(name)
#			next = next._parent
#		while next is not None:
#			if 'UUID' in next._AttributeMap:
#				names.append(next.SHORT_NAME.value()) 
#			next = next._parent
#		return '/'+'/'.join(reversed(names))
#	def save(self, filename):
#		source = self._xml
#		res = source
#		depth = 0
#		while source._parent is not None:
#			mod = source._parent.Factory()
#			oc=next(x for x in source._parent.orderedContent() if x.value == source)
#			eb = next(x for x in mod._ElementMap.values() if x.id() == oc.elementDeclaration.id())
#			eb.setOrAppend(mod,res)
#			try:
#				eb = next(x for x in mod._ElementMap.values() if x.id() == 'SHORT_NAME')
#				eb.setOrAppend(mod,source._parent.SHORT_NAME.value())
#			except: pass
#			res = mod
#			source = source._parent				
#		bds=pyxb.utils.domutils.BindingDOMSupport()
#		from pyxb.namespace.builtin import XMLSchema_instance as xsi
#		from pyxb.namespace import XMLNamespaces as xmlns
#		bds.declareNamespace(xsi)
#		
#		dom= res.toDOM(bds,None,'AUTOSAR')
#		bds.addAttribute(dom.documentElement, xsi.createExpandedName('schemaLocation'), "http://autosar.org/schema/r4.0 AUTOSAR_4-2-2.xsd")
#		dom.documentElement.setAttributeNS(xmlns.uri(), 'xmlns:xsi', xsi.uri())
#		xml=dom.toprettyxml('  ', '\n', encoding="utf-8")
#		import re
#		xml = re.sub(b'\<([a-zA-Z0-9]+)\s*/\>',b'<\g<1>></\g<1>>',xml)
#		with open(filename,"wb") as f:
#			f.write(xml)
#	
#	def delete(self,undo=None):
#		# delete object from model
#		oc = next(x for x in self._xml._parent.orderedContent() if x.value == self._xml)
#		parent = self._xml._parent
#		for f in self._xml._file:
#			_modified[f]=True
#		if delete_callback is not None:
#			delete_callback(self)
#		_cleanup(oc)
#		if undo is not None:
#			class Undo():
#				_pos = parent.orderedContent().index(oc)
#				_xml = _model(parent).abspath()
#				_name = oc.elementDeclaration.id()
#				_dom = self._xml.toDOM()
#				def redo(self, undo=None):
#					xml = autosar.getRef(self._xml).pyxb()
#					e = next(x for x in xml._ElementMap.values() if x.id() == self._name)
#					restored = e.elementBinding().typeDefinition().Factory(_dom_node=self._dom, _from_xml=True)
#					e.setOrAppend(xml,restored)
#					# move to correct index
#					oc = next(x for x in xml.orderedContent() if x.value == restored)
#					xml.orderedContent().remove(oc)
#					xml.orderedContent().insert(self._pos, oc)
#					_setMetadata(restored, e, xml)
#					model=_model(restored)
#					if undo is not None:
#						class Redo():
#							_xml = model.abspath()
#							def redo(self, undo=None):
#								xml = autosar.getRef(self._xml)
#								xml.delete(undo=undo)
#						undo.append(Redo())
#					if create_callback is not None: create_callback(model)
#			undo.append(Undo())
#		parent.orderedContent().remove(oc)
#		if oc.elementDeclaration.isPlural():
#			getattr(parent,oc.elementDeclaration.id()).remove(self._xml)
#		else:
#			setattr(parent,oc.elementDeclaration.id(),None)
#		
#	def copy_to(self, to, undo=None):
#		e=self._xml._parent._ElementMap[self._xml._element().name()]
#		cp=self._xml.Factory(_dom_node=self._xml.toDOM(), _from_xml=True)
#		if e.isPlural():
#			e.append(to._xml,cp)
#		elif e.value(to._xml) is None:
#			e.set(to._xml,cp)
#		else:
#			raise AssertionError('Cannot copy since element already exists')
#		_setMetadata(cp, e, to._xml)
#		model = _model(cp)
#		if undo is not None:
#			class Undo():
#				_xml = model.abspath()
#				def redo(self, undo=None):
#					xml = autosar.getRef(self._xml)
#					xml.delete(undo=undo)
#			undo.append(Undo())
#		if create_callback is not None: create_callback(model)
#		return model
#	
#	def set_attribute(self,attribute,value):
#		setattr(self._xml,attribute, value)
#		for f in self._xml._file:
#			_modified[f]=True
#		return self
#	
#class _model_simple(_modelbase):
#	def __dir__(self):
#		return [x for x in itertools.chain(_model_simple.__dict__.keys(), _modelbase.__dict__.keys()) if not x.startswith('_')]
#	def value(self):
#		try:
#			return self.pyxb().value()
#		except:
#			return ModelList()
#	def _set(self, value, **kwargs):
#		if not set(kwargs.keys()).issubset(self._xml._AttributeMap.keys()):
#			raise AssertionError('argument not an attribute to node.')
#		for attr, val in kwargs.items():
#			self.set_attribute(attr, val)
#		if self._xml._element().name().localName() == 'SHORT-NAME':
#			# changing name, update _subs container
#			parent = self._xml._parent._parent
#			oc = next(oc for oc in parent.orderedContent() if oc.value == self._xml._parent)
#			_cleanup(oc)
#			self._xml._setValue(value)
#			_setMetadata(oc.value, oc.elementDeclaration, parent)
#			parent.orderedContent().sort(key=_model_sort_key)
#
#		else:
#			self._xml._setValue(value)
#		return self
#	def siblings(self):
#		return ModelList()
#
#	def set(self, value,undo=None,**kwargs):
#		for f in self._xml._file:
#			_modified[f]=True
#		if undo is not None:
#			class Undo():
#				_xml = None
#				_dom = None
#				def __init__(self,model):
#					self._xml = model.abspath()
#					self._dom = model._xml.toDOM()
#				def redo(self, undo=None):
#					xml = autosar.getRef(self._xml)
#					if undo is not None:
#						undo.append(Undo(xml))
#					if xml._xml._element().name().localName() == 'SHORT-NAME':
#						# changing name, update _subs container
#						parent = xml._xml._parent._parent
#						oc = next(oc for oc in parent.orderedContent() if oc.value == xml._xml._parent)
#						_cleanup(oc)
#						xml._xml.reset()
#						xml._xml.__init__(_dom_node=self._dom)
#						_setMetadata(oc.value, oc.elementDeclaration, parent)
#					else:
#						xml._xml.reset()
#						xml._xml.__init__(_dom_node=self._dom)
#			redo = Undo(self)
#			self._set(value, **kwargs)
#			undo.append(redo)
#		else:
#			self._set(value, **kwargs)
#		if set_callback is not None: set_callback(self)
#		return self
#
#class _model_enum(_model_simple):
#	def __dir__(self):
#		import re
#		return [x for x in itertools.chain(_model_simple.__dict__.keys(), _modelbase.__dict__.keys(),_model_enum.__dict__.keys()) if not x.startswith('_')] + ['is'+re.sub(r'[^a-zA-Z0-9_]','_',x) for x in self.values()]
#	def __getattr__(self,name):
#		if name[0:2] == 'is':
#			import re
#			return lambda : re.sub(r'[^a-zA-Z0-9_]','_',self.value()) == name[2:]
#		raise AttributeError
#	def values(self):
#		return ModelList(self._xml._TypeDefinition.values())
#
#class _model_ref(_model_simple):
#	def __dir__(self):
#		return [x for x in itertools.chain(type(self).__dict__.keys(), _model_simple.__dict__.keys(), _modelbase.__dict__.keys()) if not x.startswith('_')]
#	def dest(self):
#		if self.pyxb()._dest is None:
#			return ModelList()
#		return _model(self.pyxb()._dest)
#	def _set(self, value, **kwargs):
#		if issubclass(type(value), _modelbase):
#			newval = value.abspath()
#			newdest = value._xml
#		else:
#			newval = value
#			newdest = autosar.getRef(value)
#			if newdest is not None:
#				newdest = newdest.pyxb()
#		if 'DEST' in kwargs.keys():
#			if newdest is not None and kwargs['DEST'] != newdest._element().name().localName():
#				raise AssertionError('Invalid DEST')
#		else:
#			if newdest is None:
#				raise AssertionError('Missing DEST for non present destination')
#			else:
#				kwargs['DEST'] = newdest._element().name().localName()
#		_model_simple._set(self, newval, **kwargs)
#		# remove old dest
#		if self._xml._dest is not None:
#			self._xml._dest._refs.remove(self._xml)
#			self._xml._dest = None
#		if newdest is not None:
#			newdest._refs.append(self._xml)
#			self._xml._dest = newdest
#
#	def set(self, value,undo=None,**kwargs):
#		for f in self._xml._file:
#			_modified[f]=True
#		if undo is not None:
#			class Undo():
#				_xml = None
#				_value = None
#				_DEST = None
#				def __init__(self,model):
#					self._xml = model.abspath()
#					self._value = model.value()
#					self._DEST = model.pyxb().DEST
#				def redo(self, undo=None):
#					xml = autosar.getRef(self._xml)
#					xml.set(self._value,undo=undo,DEST=self._DEST)
#			redo = Undo(self)
#			self._set(value,**kwargs)
#			undo.append(redo)
#		else:
#			self._set(value,**kwargs)
#		if set_callback is not None: set_callback(self)
#		return self
#	def dest_types(self):
#		return ModelList(self._xml._AttributeMap['DEST'].dataType().values())
#	def dest_name(self):
#		return self.value().split('/')[-1]
#	def dest_type_name(self):
#		return self._xml.DEST
#
#class _model_container(_modelbase):
#	def value(self): # get mixed data
#		return pyxb.binding.datatypes.string(next((x.value for x in self._xml.orderedContent() if type(x) == pyxb.binding.basis.NonElementContent), ''))
#	def _set(self, value,**kwargs):
#		if value is not None:
#			if self._xml._ContentTypeTag != self._xml._CT_MIXED:
#				raise AssertionError('cannot set a non element type object to this element')
#			remove = list(oc for oc in self._xml.orderedContent() if type(oc) is pyxb.binding.basis.NonElementContent)
#			for r in remove:
#				self._xml.orderedContent().remove(r)
#			self._xml.orderedContent().append(pyxb.binding.basis.NonElementContent(value))
#		for name, val in kwargs.items():
#			if name in self._xml._AttributeMap.keys():
#				self.set_attribute(name, val)
#			elif name in self.__dir__():
#				getattr(self, name)._set(val)
#			else:
#				#will call on_create, crash
#				self._create(name, val)
#		return self
#	def set(self, value=None,undo=None,**kwargs):
#		#todo validate all before starting to change things
#		for f in self._xml._file:
#			_modified[f]=True
#		if undo is not None:
#			class Undo():
#				_xml = None
#				_dom = None
#				def __init__(self, model):
#					self._xml = model.abspath()
#					self._dom = model.pyxb().toDOM()
#				def _set_dom(self,xml):
#					parent = xml._xml._parent
#					oc = next(oc for oc in parent.orderedContent() if oc.value == xml._xml)
#					_cleanup(oc)
#					xml._xml.reset()
#					xml._xml.__init__(_dom_node=self._dom)
#					_setMetadata(oc.value, oc.elementDeclaration, parent)
#				def redo(self, undo=None):
#					xml = autosar.getRef(self._xml)
#					if undo is not None:
#						redo = Undo(xml)
#						self._set_dom(xml)
#						undo.append(redo)
#					else:
#						self._set_dom(xml)
#					if set_callback is not None: set_callback(xml)
#			undo.append(Undo(self))
#		self._set(value,**kwargs)
#		if set_callback is not None: set_callback(self)
#		return self
#	def set_property(self, name, value=None, undo=None, **kwargs):
#		e = next(x for x in self._xml._ElementMap.values() if x.id() == name)
#		if e.isPlural():
#			if not issubclass(type(value), ModelList):
#				raise AssertionError('can only set set plural element with ModelList')
#			if undo is not None:
#				undo = GroupedUndo(undo)
#			getattr(self,name).delete(undo=undo)
#			for val in value:
#				self.create(name,value=val,undo=undo,**kwargs)
#		elif e.value(self._xml) is None:
#			self.create(name,value,undo,**kwargs)
#		else:
#			_model(e.value(self._xml)).set(value,undo=undo,**kwargs)
#		return self
#	def _create(self, name, value=None,**kwargs):
#		e = next(x for x in self._xml._ElementMap.values() if x.id() == name)
#		setValue = False
#		if value is None:
#			obj = e.elementBinding().typeDefinition().Factory()
#		elif 'DEST' in e.elementBinding().typeDefinition()._AttributeMap.keys():
#			obj = e.elementBinding().typeDefinition().Factory('aaa') # aaa is a dummy value fulfilling validation
#			obj._dest = None
#			setValue = True
#		elif e.elementBinding().typeDefinition()._ContentTypeTag == 'MIXED':
#			obj = e.elementBinding().typeDefinition().Factory()
#			setValue = True
#		else:
#			obj = e.elementBinding().typeDefinition().Factory(value)
#		# set the element binding for the new object to be able to set its value and get name
#		bindning = self._xml._ElementBindingDeclForName(e.name())
#		obj._setElement(bindning[0])
#		obj._parent = self._xml
#		obj._subs = OrderedDict()
#		if len(self._xml._file) > 1:
#			obj._file=[]
#		else:
#			obj._file = self._xml._file[:]
#		if 'UUID' in obj._AttributeMap:
#			obj._refs = []
#			if 'SHORT_NAME' not in kwargs.keys():
#				kwargs['SHORT_NAME'] = name
#			if kwargs['SHORT_NAME'] in _parent(self._xml)._subs.keys():
#				raise AssertionError('SHORT_NAME is not unique')
#			_model(obj)._create('SHORT_NAME', kwargs['SHORT_NAME'])
#			_parent(self._xml)._subs[kwargs['SHORT_NAME']] = obj
#			del kwargs['SHORT_NAME']
#			_typedictionary[obj._element().name().localName()].append(obj)
#		ret = _model(obj)
#		if len(kwargs) > 0 or setValue:
#			# use the set function to set eventual attributes and properties
#			ret._set(value, **kwargs)
#		if e.isPlural():
#			e.append(self._xml, obj)
#			self._xml.orderedContent().sort(key=_model_sort_key)
#		else:
#			if getattr(self._xml,name) is not None:
#				raise AssertionError('Trying to create an already existing node')
#			e.set(self._xml, obj)
#		return ret
#		
#	def create(self, name, value=None, undo=None, **kwargs):
#		obj = self._create(name,value,**kwargs)
#		for f in obj._xml._file:
#			_modified[f]=True
#		if undo is not None:
#			class Undo():
#				_xml = obj.abspath()
#				def redo(self, undo=None):
#					xml = autosar.getRef(self._xml)
#					xml.delete(undo=undo)
#			undo.append(Undo())
#		if create_callback is not None: create_callback(obj)
#		return obj
#	def conf(self):
#		return _model_conf(self.pyxb())
#	def references(self):
#		try:
#			return ModelList(_model(x) for x in self._xml._refs)
#		except:
#			return ModelList()
#	def siblings(self):
#		return ModelList(self._xml.orderedContent()).value.foreach(lambda e:_model(e))
#	def __dir__(self):
#		ret=list(x for x in itertools.chain(type(self).__dict__.keys(), _modelbase.__dict__.keys()) if not x.startswith('_') and x not in ['value','conf','set'])
#		ret.extend(self._xml._subs.keys())
#		if self._xml._ContentTypeTag == self._xml._CT_MIXED:
#			ret.extend(('value','set'))
#		elif hasattr(self._xml, 'DEFINITION_REF'):
#			ret.append('conf')
#		for e in self._xml._ElementMap.values():
#			if e.isPlural():
#				ret.append('create_'+e.id())
#				if len(getattr(self._xml, e.id())) > 0:
#					ret.append(e.id())
#			else:
#				if getattr(self._xml, e.id()) is not None:
#					ret.append(e.id())
#				else:
#					ret.append('create_'+e.id())
#		return ret
#	def __getattr__(self,name):
#		if name in self._xml._subs.keys():
#			return _model(self._xml._subs[name])
#		elif hasattr(self._xml, name):
#			subs = getattr(self._xml, name)
#			if type(subs) is pyxb.binding.content._PluralBinding:
#				return ModelList(_model(x) for x in subs)
#			elif subs is None:
#				return ModelList()
#			else:
#				return _model(subs)
#		elif name.startswith('set_'):
#			return lambda *args, **kwargs : self.set_property(name[4:], *args, **kwargs)
#		elif name.startswith('create_') and hasattr(self._xml, name[7:]) and (getattr(self._xml, name[7:]) is None or type(getattr(self._xml, name[7:])) is pyxb.binding.content._PluralBinding):
#			return lambda *args, **kwargs : self.create(name[7:], *args, **kwargs)
#		raise AttributeError
#

def _model_conf(model, _def=None):
	#todo typecheck
#	if hasattr(AUTOSAR.ECUC_DEFINITION_ELEMENT__SUBTYPES_ENUM, type(_def).__name__):
	if _def is None:
		_def = model.DEFINITION_REF._dest
	name=type(_def).__name__
	if name in _modelbase_conf._supported_parap_types:
		return globals()['_model_conf_'+name](model,_def)
	raise AssertionError('conf type '+name+' not supported')

class _modelbase_conf():
	_supported_parap_types = ['ECUC_SYMBOLIC_NAME_REFERENCE_DEF','ECUC_CHOICE_REFERENCE_DEF','ECUC_BOOLEAN_PARAM_DEF','ECUC_INTEGER_PARAM_DEF','ECUC_FLOAT_PARAM_DEF','ECUC_ENUMERATION_PARAM_DEF','ECUC_PARAM_CONF_CONTAINER_DEF','ECUC_CHOICE_CONTAINER_DEF','ECUC_MODULE_DEF','ECUC_REFERENCE_DEF','ECUC_FOREIGN_REFERENCE_DEF','ECUC_STRING_PARAM_DEF']
	_confcontainer=None
	_def = None
	_xml=None
	def __init__(self,xml,_def):
		self._def = _def
		self._xml= xml
	def __hash__(self):
		return self._xml.__hash__() ^ 0x55555555		
	def definition(self):
		return _model(self._def)
	def default(self, value):
		return self
	def _get_module(self):
		conf = self._xml
		from AUTOSAR import ECUC_MODULE_CONFIGURATION_VALUES
		while type(conf) is not ECUC_MODULE_CONFIGURATION_VALUES:
			conf = conf._parent
		return _model_conf(conf, conf.DEFINITION_REF._dest)
	def config(self):
		return _model(self._xml)
	def type_name(self):
		self.definition().SHORT_NAME.value()
	def lowerMultiplicity(self,name=None):
		d= self.definition()
		if name is not None:
			d = getattr(d, name)
		return int(d.LOWER_MULTIPLICITY.value().default('0'),0)
	def upperMultiplicity(self,name=None):
		d= self.definition()
		if name is not None:
			d = getattr(d, name)
		if _str2bool(d.UPPER_MULTIPLICITY_INFINITE.value().default('false')):
			return float("inf")
		return int(d.UPPER_MULTIPLICITY.value().default('1'),0)
	def cnt(self,name=None):
		d= self.definition()
		if name is not None:
			d = getattr(d, name)
			refs = [x for x in d._xml._refs if x._parent._parent._parent is self._xml]
		else:
			refs = [x for x in self._def._refs if x._parent._parent._parent is self._xml._parent]
		return len(refs)
	def siblings(self):
		ret = OrderedDict()
		for name,_def in self._def._subs.items():
			if  type(_def).__name__ in _modelbase_conf._supported_parap_types:
				if self.upperMultiplicity(name) > 1:
					ret[name+'s'] = ModelList(_model_conf(x._parent,_def) for x in _def._refs if x._parent._parent._parent is self._xml)
				else:
					ret[name] = next((_model_conf(x._parent,_def) for x in _def._refs if x._parent._parent._parent is self._xml), ModelList())
		return ret
	def __dir__(self):
		ret=['definition','config']
		for name,val in self._def._subs.items():					
			if type(val).__name__ in _modelbase_conf._supported_parap_types:
				for conf in val._refs:
					if conf._parent._parent._parent is self._xml:
						#found
						if _modelbase_conf.upperMultiplicity(val) == 1:
							ret.append(name)
						else:
							ret.append(name+'s')
						break
		return ret
	
	def __getattr__(self, name):
		if name in self._def._subs and _modelbase_conf._upperMultiplicity(self._def._subs[name]) == 1:
			p = self._def._subs[name]
			# found
			try:
				conf = next(x._parent for x in p._refs if x._parent._parent._parent == self._xml)
				return _model_conf(conf)
			except:
				return ModelList()
		elif name[-1] == 's' and name[:-1] in self._def._subs and _modelbase_conf._upperMultiplicity(self._def._subs[name[:-1]]) > 1:
			p = self._def._subs[name[:-1]]
			# found
			conf = ModelList(_model_conf(x._parent) for x in p._refs if x._parent._parent._parent == self._xml)
			return conf
		else:
			raise AttributeError
class _modelbase_conf_containerbase(_modelbase_conf):
	def __dir__(self):
		ret=list(set(x for x in itertools.chain(type(self).__dict__.keys(),_modelbase_conf.__dict__.keys(),_modelbase.__dict__.keys()) if x[0] != '_'))
		supported = list(name for name, x in self._def._subs.items() if type(x).__name__ in self._supported_parap_types)
		for name in supported:
			cnt = self.cnt(name)
			upper = self.upperMultiplicity(name)
			if cnt > 0:
				if upper > 1:
					ret.append(name + 's')
				else:
					ret.append(name)
			if cnt < upper:
				ret.append('create_'+ name)
		return ret
	def __getattr__(self, name):
		if name in self._def._subs and self.upperMultiplicity(name) == 1:
			p = self._def._subs[name]
			# found
			try:
				conf = next(x._parent for x in p._refs if x._parent._parent._parent == self._xml)
				return _model_conf(conf)
			except:
				return ModelList()
		elif name[-1] == 's' and name[:-1] in self._def._subs and self.upperMultiplicity(name[:-1]) > 1:
			p = self._def._subs[name[:-1]]
			# found
			conf = ModelList(_model_conf(x._parent) for x in p._refs if x._parent._parent._parent == self._xml)
			return conf
		elif name.startswith('create_') and name[7:] in self._def._subs:
			return lambda *argv, **kwargs: self.create(name[7:], *argv, **kwargs)
		else:
			raise AttributeError
	def __repr__(self):
		return f'{self.abspath()}**<{self.definition().abspath()}>**'
	def create(self,name,value=None,undo=None,**kwarg):
		if self.upperMultiplicity(name) <= self.cnt(name):
			raise AssertionError('Trying to create more elements than allowed')
		_def = getattr(self.definition(),name)
		_type = _model_conf(None, _def._xml)
		#_type = eval('_model_conf_'+_def.type_name().replace('-','_'))
		for x in _type._confgroup:
			if hasattr(self.config(), x):
				parent = getattr(self.config(), x)
				if parent == ModelList():
					parent = self.config().create(x)
				break
		if not hasattr(_type, '_value_name'):
			# this is a container
			res=parent.create(_type._confcontainer,undo=undo,SHORT_NAME=kwarg.get('SHORT_NAME', name))
			if 'SHORT_NAME' in kwarg.keys():
				del kwarg['SHORT_NAME']
		else:
			res=parent.create(_type._confcontainer,undo=undo)
		res.create('DEFINITION_REF',_def)
		if value is not None:
			if 'DEST' in kwarg.keys():
				res.create(_type._value_name, _type._value2string(value),DEST=kwarg['DEST'])
				del kwarg['DEST']
			else:
				res.create(_type._value_name, _type._value2string(value))
		if not set(kwarg.keys).issubset(_def._xml._subs.keys()):
			raise AssertionError('arguments not in container definition')
		for par in _def._xml._subs.keys():
			if par.name() in kwarg:
				res.create(par.name(),value=kwarg[par.name()])
			elif res.lowerMultiplicity(par.name()) != 0:
				res.create(par.name(),par.default_value.value().default(None))
		return res.conf()	
		
	def set(self, undo=None,**kwarg):
		if not set(kwarg.keys()).issubset(self.definition().__dir__()):
			raise AssertionError('argument not an attribute to node.')
		for param, val in kwarg.items():
			try:
				ref = getattr(self, param)
				if issubclass(type(ref), ModelList):
					raise AssertionError('Cannot set an array parameter')
				ref.set(val,undo=undo)
			except:
				self.create(param,val,undo=undo)
			
class _model_conf_ECUC_MODULE_DEF(_modelbase_conf_containerbase):
	_confcontainer='ECUC_MODULE_CONFIGURATION_VALUES'
	def create(self,name,undo=None,**kwarg):
		_def = getattr(self.definition(),name)
		_type = _model_conf(None, _def._xml)
		if _type.upperMultiplicity() <= self.cnt(name):
			raise AssertionError('Trying to create more elements than allowed')
		#_type = eval('_model_conf_'+_def.type_name().replace('-','_'))
		parent = self.config().CONTAINERS
		if parent == ModelList():
			parent = self.config().create_CONTAINERS()
		if not 'SHORT_NAME' in kwarg:
			kwarg['SHORT_NAME'] = name
		res=parent.create(_type._confcontainer,undo=undo,**kwarg)
		res.create('DEFINITION_REF',_def)
		return res.conf()		

class _model_conf_ECUC_CHOICE_CONTAINER_DEF(_modelbase_conf_containerbase):
	_confcontainer='ECUC_CONTAINER_VALUE'
	_confgroup=('CONTAINERS','SUB_CONTAINERS')

class _model_conf_ECUC_PARAM_CONF_CONTAINER_DEF(_modelbase_conf_containerbase):
	_confcontainer='ECUC_CONTAINER_VALUE'
	_confgroup=('CONTAINERS','SUB_CONTAINERS')
	def SymbolicName(self):
		mod = self._get_module()
		if _modelbase_conf._upperMultiplicity(mod.definition().REFINED_MODULE_DEF_REF.dest().pyxb()) > 1:
			bswimpl = mod.config().MODULE_DESCRIPTION_REF.dest()
			name = mod.definition().SHORT_NAME.value() + '_' + bswimpl.VENDOR_ID.value().default('') + '_' + bswimpl.VENDOR_API_INFIX.value().default('') + 'Conf_'+ self._def.SHORT_NAME.value() + '_' + self._xml.SHORT_NAME.value()
		else:
			name = mod.definition().SHORT_NAME.value() + 'Conf_' + self._def.SHORT_NAME.value() + '_' + self._xml.SHORT_NAME.value()
		symbolic = next((val  for name, val in self._def._subs.items() if type(val) is not pyxb.binding.content._PluralBinding and 'SYMBOLIC_NAME_VALUE' in val._subs.keys() and _model(val._subs['SYMBOLIC_NAME_VALUE']).value().lower() in ('true','1')), None)
		if symbolic is None:
			raise AssertionError('No symbolic value for element')
		return (name,getattr(self,symbolic.SHORT_NAME.value()).value().default(''))
		
		
class _model_conf_parambase(_modelbase_conf):
	_confgroup=('PARAMETER_VALUES',)
	_value_name='VALUE'
	def __dir__(self):
		#ret=list(set(x for x in itertools.chain(type(self).__dict__.keys(),_model_conf_parambase.__dict__.keys(), _modelbase_conf.__dict__.keys(), _modelbase.__dict__.keys()) if x[0] != '_'))
		def base_dir(base):
			ret = set(x for x in base.__dict__.keys() if x[0] != '_')
			for b in base.__bases__:
				ret=ret.union(base_dir(b))
			return ret
		ret = base_dir(type(self))
		#ret = set(x for x in type(self).__dict__.keys() if x[0] != '_')
		#for base in type(self).__bases__:
		#	set.union(base.__dir__(super(base, self).__dir__()))
			#set.union(x for x in base.__dir__(self) if x[0] != '_')
		return list(ret)
	def __repr__(self):
		return f'{self.value().default("")}**<{self.definition().abspath()}>**'
	def _value2string(self,value):
		return str(value)
	def _string2value(self,_string):
		return pyxb.binding.datatypes.string(_string)
	def value(self):
		return self._string2value(self.config().VALUE.value())
	def set(self, value, *argv, **kwargs):
		self.config().VALUE.set(self._value2string(value), *argv, **kwargs)
	def __getattr__(self, name):
		raise AttributeError

class _model_conf_ECUC_BOOLEAN_PARAM_DEF(_model_conf_parambase):
	_confcontainer='ECUC_NUMERICAL_PARAM_VALUE'
	def _value2string(self,value: bool) -> str:
		return str(int(value))
	def _string2value(self, _string):
		return pyxb.binding.datatypes.boolean(_str2bool(_string))
	def isTrue(self):
		return self.value().default(False)
	def isFalse(self):
		return not self.value().default(True)

class _model_conf_ECUC_FLOAT_PARAM_DEF(_model_conf_parambase):
	_confcontainer='ECUC_NUMERICAL_PARAM_VALUE'
	def _string2value(self, _string):
		return pyxb.binding.datatypes.float(float(_string))
	def min(self):
		return float(self.definition().MIN.value().default('-inf'))
	def max(self):
		return float(self.definition().MAX.value().default('inf'))
	def _value2string(self, value):
		assert value >= self.min() and value <= self.max()
		return float(value)

class _model_conf_ECUC_INTEGER_PARAM_DEF(_model_conf_ECUC_FLOAT_PARAM_DEF):
	_confcontainer='ECUC_NUMERICAL_PARAM_VALUE'
	def _value2string(self, value):
		assert value >= self.min() and value <= self.max()
		return str(int(value))
	def _string2value(self,_string):
		return pyxb.binding.datatypes.int(int(_string,0))

class _model_conf_ECUC_ENUMERATION_PARAM_DEF(_model_conf_parambase):
	_confcontainer='ECUC_TEXTUAL_PARAM_VALUE'
	def __dir__(self):
		ret=_model_conf_parambase.__dir__(self)
		#ret=list(x for x in itertools.chain(type(self).__dict__.keys(),_modelbase_conf.__dict__.keys()) if x[0] != '_')
		ret.extend('is' + x for x in self.definition().LITERALS.ECUC_ENUMERATION_LITERAL_DEF.name())
		return ret
	def _value2string(self, value):
		if value not in self.definition().LITERALS.ECUC_ENUMERATION_LITERAL_DEF.SHORT_NAME.value():
			raise AssertionError('Trying to set enum with not supported value')
		return value
	def _string2value(self, _string):
		if _string not in self.definition().LITERALS.ECUC_ENUMERATION_LITERAL_DEF.SHORT_NAME.value():
			return ModelList()
		return pyxb.binding.datatypes.string(_string)
	def __getattr__(self, name):
		if name.startswith('is') and name[2:] in self.definition().LITERALS.ECUC_ENUMERATION_LITERAL_DEF.SHORT_NAME.value():
			def test_val():
				try:
					return self.config().VALUE.value() == name[2:]
				except:
					return False
			return test_val
		raise AttributeError

class _model_conf_ECUC_STRING_PARAM_DEF(_model_conf_parambase):
	_confcontainer='ECUC_TEXTUAL_PARAM_VALUE'

class _model_conf_ECUC_REFERENCE_DEF(_model_conf_parambase):
	_confcontainer='ECUC_REFERENCE_VALUE'
	_confgroup=('REFERENCE_VALUES',)
	_value_name='VALUE_REF'
#	def __dir__(self):
#		ret=list(x for x in itertools.chain(type(self).__dict__.keys(),_modelbase_conf.__dict__.keys()) if x[0] != '_')
#		return ret
	def _value2string(self,value):
		return value
	def value(self):
		return self.config().VALUE_REF.value()
	def dest(self):
		return self.config().VALUE_REF.dest().conf()
	def dest_types(self):
		return ModelList([self.definition().DESTINATION_REF.value()])
	def set(self, value, *argv, **kwargs):
		destTypes = self.dest_types()
		if issubclass(type(value), _modelbase_conf):
			if value.definition().abspath() not in destTypes:
				raise AssertionError('Invalid destination')
		elif issubclass(type(value), _modelbase):
			if value.type_name() not in destTypes:
				raise AssertionError('Invalid destination')
		else:
			raise AssertionError('Currently no support to set other than model refs')
		self.config().VALUE_REF.set(value, *argv, **kwargs)
class _model_conf_ECUC_FOREIGN_REFERENCE_DEF(_model_conf_ECUC_REFERENCE_DEF):
	def dest(self):
		return self.config().VALUE_REF.dest()
	def dest_types(self):
		return ModelList([self.definition().DESTINATION_TYPE.value()])
class _model_conf_ECUC_CHOICE_REFERENCE_DEF(_model_conf_ECUC_REFERENCE_DEF):
	def dest_types(self):
		return self.definition().DESTINATION_REFS.DESTINATION_REF.value()
class _model_conf_ECUC_SYMBOLIC_NAME_REFERENCE_DEF(_model_conf_ECUC_REFERENCE_DEF):
	pass
#class _model_conf_ECUC_INSTANCE_REFERENCE_DEF(_model_conf_ECUC_REFERENCE_DEF):
#	def dest_types(self):
#		return ModelList([self.definition().DESTINATION_TYPE.value()])
