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
		if n < len(self):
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

class modeleditor_():
	_model=None
	_fileInfo=None
	_undo=None
	def __init__(self,_model,undo=None,file=None):
		self._model=_model
		self._undo=undo
		if file is not None:
			if type(file) is FileInfo:
				self._fileInfo=file
			else:
				self._fileInfo=FileInfo.get(file)
			model=_model
			containers=[]
			while True:
				if self._fileInfo in model._content:
					break
				parent=model.enclosing_container()
				if parent.isNone():
					if undo is not None:
						class UndoCreate():
							_file=file
							def redo(self,undo=None):
								autosar.edit(file=self._file.__str__(),undo=undo).delete()
						undo.append(UndoCreate())
					newroot=AUTOSAR.AUTOSAR_()
					newroot._setNamespaceContext(AUTOSAR.Namespace)
					self._fileInfo.modified=True
					model._merge(newroot,self._fileInfo)
					break
				containers.append(model)
				model=parent
			if model != _model:
				editor=modeleditor(model,undo,self._fileInfo)
				for container in containers.__reversed__():
					if isinstance(container,model_namedcontainer):
						editor=getattr(editor,container.type_name())(container.name())			
					elif isinstance(container,model_container):
						editor=getattr(editor,container.type_name())()			
					else:
						dom=next(iter(container._content.values())).value.toDOM()
						xml=container._pyxb.Factory(_dom_node=dom,_from_xml=True)
						xml._setNamespaceContext(AUTOSAR.Namespace)
						editor._model._ed(container.type_name()).setOrAppend(editor._model._content[self._fileInfo].value,xml)
						container._content[self._fileInfo]=editor._model._content[self._fileInfo].value.orderedContent()[-1]
						editor=modeleditor(container,undo,self._fileInfo)
	def default(self, value):
		# for handling of invalid values, if empty array, default will return value
		return self
	def isNone(self):
		return False
	def __dir__(self):
		ret=[x for x in self.__dict__.keys() if not x.startswith('_')]
		return ret+self._model.sibling_type_names()
	def __getattr__(self, name):
		firstFileInfo,firstcontent=next(iter(self._model._content.items()))
		sibling_type=getattr(type(self._model),name)
		e=self._model._ed(name)
		def on_call_container():
			if e.isPlural():
				if self._fileInfo is None:
					if self._model._isMerged():
						AssertionError('Error: Cannot create plural subcontainer if container is merged and no file is specified')
					fileInfo,parent=next(iter(self._model._content.items()))
				else:
					fileInfo=self._fileInfo
					parent=self._model._content[fileInfo]
				xml=sibling_type._pyxb()
				xml._setNamespaceContext(AUTOSAR.Namespace)
				e.append(parent.value,xml)
				oc = next(oc for oc in parent.value.orderedContent() if oc.value is xml)
				sibling=sibling_type({fileInfo:oc}, self._model)
				fileInfo.modified=True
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
				self._fileInfo.modified=True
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
					fileInfo.modified=True
				sibling=sibling_type(ocs, self._model)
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
					e.append(xml,str(value))
					o=ModelList(xml.orderedContent()).select(lambda e:e.elementDeclaration.id()==name)[-1]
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
						e.set(oc.value,str(value))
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
					nonlocal e
					if DEST is None:
						DEST=value.type().__name__
						val=value.abspath()
					else:
						val=value
					if not e.isPlural() and not getattr(self._model,name).isNone():
						ret=modeleditor(getattr(self._model,name),undo=self._undo,file=self._fileInfo).set(val,DEST=DEST)
					else:							
						ret=on_call(val)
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
				ret._values={}
				if value is not None:
					ret.set(value)
				return ret
			return on_call
		elif 'UUID' in e.elementBinding().typeDefinition()._AttributeMap:
			def on_call(short_name):
				parent=self._model
				while not isinstance(parent, model_namedcontainer):
					parent=parent._parent
				if short_name in parent._subs:
					sibling=parent._subs[short_name]
					if self._fileInfo is None or self._fileInfo in sibling._content:
						return modeleditor(sibling,undo=self._undo,file=None)
					xml=e.elementBinding().compatibleValue(str(short_name))
					self._fileInfo.modified=True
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
						xml=e.elementBinding().compatibleValue(str(short_name))
						fileInfo.modified=True
						e.setOrAppend(parent_.value,xml)
						oc = next(oc for oc in parent_.value.orderedContent() if oc.value == xml)
						ocs[fileInfo]=oc
					sibling=getattr(type(self._model),name)(ocs, self._model)
					parent._subs[short_name]=sibling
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

	def save(self):
		'''Save all files of current object'''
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
				
	def export(self,tofile):
		''' Export the merged object and all its siblings to the specified file'''
		source = self._xml
		res = source
		depth = 0
		while source._parent is not None:
			mod = source._parent.Factory()
			mod._setNamespaceContext(AUTOSAR.Namespace)
			oc=next(x for x in source._parent.orderedContent() if x.value == source)
			eb = next(x for x in mod._ElementMap.values() if x.id() == oc.elementDeclaration.id())
			eb.setOrAppend(mod,res)
			try:
				eb = next(x for x in mod._ElementMap.values() if x.id() == 'SHORT_NAME')
				eb.setOrAppend(mod,source._parent.SHORT_NAME.value())
			except: pass
			res = mod
			source = source._parent				
		bds=pyxb.utils.domutils.BindingDOMSupport()
		from pyxb.namespace.builtin import XMLSchema_instance as xsi
		from pyxb.namespace import XMLNamespaces as xmlns
		bds.declareNamespace(xsi)
		
		dom= res.toDOM(bds,None,'AUTOSAR')
		bds.addAttribute(dom.documentElement, xsi.createExpandedName('schemaLocation'), "http://autosar.org/schema/r4.0 AUTOSAR_4-2-2.xsd")
		dom.documentElement.setAttributeNS(xmlns.uri(), 'xmlns:xsi', xsi.uri())
		xml=dom.toprettyxml('  ', '\n', encoding="utf-8")
		import re
		xml = re.sub(b'\<([a-zA-Z0-9]+)\s*/\>',b'<\g<1>></\g<1>>',xml)
		with open(filename,"wb") as f:
			f.write(xml)
	def delete(self):
		if isinstance(self._model,model_container):
			for sibling in self._model._siblings:
				if self._fileInfo is None or self._fileInfo in sibling._content:
					modeleditor(sibling, undo=self._undo, file=self._fileInfo).delete() 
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
					_dom = oc.value.toDOM()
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
			parent.orderedContent().remove(oc)
			if oc.elementDeclaration.isPlural():
				getattr(parent,oc.elementDeclaration.id()).remove(oc.value)
			else:
				setattr(parent,oc.elementDeclaration.id(),None)
	def set(self,value,DEST=None):
		if DEST is not None and not isinstance(self._model, model_ref):
			raise AssertionError('Error: Cannot set DEST when type is not a reference')
		if isinstance(self._model,model_mixed):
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
					if fileInfo in self._model._values:
						if value is None:
							oc.value.orderedContent().remove(self._model._values[fileInfo])
							del self._model._values[fileInfo]
						else:
							self._model._values[fileInfo]._Content__value=str(value)
					elif value is not None:
						nec=pyxb.binding.basis.NonElementContent(value)
						oc.value.orderedContent().append(nec)
						self._model._values[fileInfo]=nec
					fileInfo.modified=True
			except Exception as e:
				while numUndos > 0:
					undo=self._undo.pop()
					undo.redo()
					numUndos-=1
				raise e
		elif isinstance(self._model,modelbase_value):
			if self._model.type_name()=='SHORT_NAME':
				oldVal=self._model.value()
				parent=self._model._parent.parent()
				if value in parent._subs and value != oldVal:
					raise AssertionError(f'Error: Container with name {value} already exists')
				if len(parent._refs) > 0:
					parent._missingDests[parent.abspath()]=ModelList(parent._refs)
					for ref in parent._refs:
						ref._dest=None
					parent._refs=[]
			elif isinstance(self._model, model_ref):
				if DEST is None:
					DEST=value.type_name()
					_dest=value
					value=value.abspath()
				else:
					try:
						_dest=eval('autosar'+value.replace('/','.'))
					except:
						_dest=None
				if self._model._dest is not None:
					self._model._dest._refs.remove(self._model)
					self._model._dest=None
				else:
					olddest=self._model.value()
					olddesttype=getattr(autosar_r4p0,self._model._content.values().__iter__().__next().value.DEST.replace('-','_'))
					if len(olddesttype._missingDests[olddest]) > 1:
						olddesttype._missingDests[olddest].remove(self._model)
					else:
						del olddesttype._missingDests[olddest]
				
			elif isinstance(self._model, model_boolean):
				#todo: fix an assert that only boolean values are written #assert(isinstance())
				value=str(value).lower()
				if value not in ('true','false'):
					raise AssertionError('Error: boolean parameters must be set with boolean value')
			elif isinstance(self._model, model_integer):
				value=str(value)
				int(value,0)
			elif isinstance(self._model, model_real):
				float(value)
				value=str(value)
			if self._fileInfo is not None and (self._fileInfo not in self._model._content or len(self._model._content) > 1):
				if value != str(self._model.value()):
					raise AssertionError('Cannot set different values do different files for merged simple content')
				return self
			if self._undo is not None:
				class Undo():
					_path=self._model.abspath()
					_value=self._model.value()
					_DEST=DEST
					def redo(self, undo=None):
						model = autosar.getRef(self._path)
						modeleditor(model,undo=undo).set(self._value,DEST=self._DEST)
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
				path=parent.abspath()
				if path in parent._missingDests:
					parent._refs=parent._missingDests.pop(path)
					for ref in parent._refs:
						ref._dest=parent
			elif isinstance(self._model, model_ref):
				self.set_attribute('DEST',DEST)
				if _dest is not None:
					self._model._dest=_dest 
					self._model._dest._refs.append(self._model)
				else:
					getattr(autosar_r4p0,DEST.replace('-','_'))._missingDests[value].append(self._model)
		else:
			raise AssertionError('Cannot set a value to this container')
		for s in set_callbacks:s(self._model)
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
			setattr(oc.value,attribute, val.replace('_', '-'))
			fileInfo.modified=True
locked=False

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
		getattr(siblings,name)
		siblingtype=getattr(siblings[0].type(),name)
		if callable(siblingtype) or not issubclass(siblingtype,modelbase):
			return getattr(siblings,name)
		return siblings.foreach(lambda e:getattr(modeleditor(e,file=self._fileInfo,undo=self._undo),name))
	def __setattr__(self,name,val):
		siblings=getattr(self._model,self._arg)
		for e in siblings:
			setattr(modeleditor(e,file=self._fileInfo,undo=self._undo),name,val)
	def __delattr__(self,name):
		siblings=getattr(self._model,self._arg)
		for e in siblings:
			delattr(modeleditor(e,file=self._fileInfo,undo=self._undo),name)
	def insert(self,index,*argv):
		siblings=getattr(self._model,self._arg)
		if self._fileInfo is None:
			content=self._model._content.items()
		else:
			content=((self._fileInfo,self._model._content[self._fileInfo]),)			
		if len(argv) > 1:
			ret=ModelList()
			for arg in reversed (argv):
				ret.append(self.insert(index,arg))
				return ret
		ed=self._model._ed(self._arg)
		ocs={}
		for fileInfo,oc in content:
			if len(argv)==0:
				xml=self._model._create(self._arg)
			else:
				for arg in reversed (argv[1:]):
					self.insert(index,arg)
				xml=self._model._create(self._arg,argv[0])
			ed.append(oc.value,xml)
			o=next(x for x in oc.value.orderedContent() if x.value is xml)
			ocs[fileInfo]=o
			if len(siblings)>0 and len(siblings)>index:
				oc.value.orderedContent().remove(o)
				idx=oc.value.orderedContent().index(siblings[index]._content[fileInfo])
				oc.value.orderedContent().insert(idx,o)
		partype=self._model.type(self._arg)
		ret=partype(ocs,self._model)
		if len(siblings)>0 and len(siblings)>index:
			self._model._siblings.remove(ret)
			idx=self._model._siblings.index(siblings[index])
			self._model._siblings.insert(ret,idx)
		if self._undo is not None:
			class Undo():
				_path=ret.abspath()
				def redo(selfundo=None):
					modeleditor(autosar.getRef(self._path),undo=undo).delete()
			undo.append(Undo())
		return modeleditor(ret,undo=self._undo,file=self._fileInfo)
	def get(key, default):
		if not issubclass(self._model.type(self._arg),model_namedcontainer):
			raise AttributeError('this is not a list of named containers, index must be integer')
		try:
			return self.__getitem__(key)
		except:
			return default
	def __getitem__(self,key):
		siblings=getattr(self._model,self._arg)
		if isinstance(key,int):
			if key < len(siblings):
				if key > -len(siblings):
					return modeleditor(siblings[key],file=self._fileInfo,undo=self._undo)
				elif key==-len(siblings):
					# add new container first in list
					return self.insert(0)
				else:
					raise ValueError('Index out of range')
			elif key==len(siblings):
				# add new container first in list
				return self.insert(key)
			else:
				raise ValueError('Index out of range')
		elif not issubclass(self._model.type(self._arg),model_namedcontainer):
			raise AttributeError('this is not a list of named containers, index must be integer')
		else:
			res=siblings.get(key,ModelList())
			if res.isNone():
				# create namedContainer with name key
				if self._fileInfo is None:
					content=self._model._content.items()
				else:
					content=((self._fileInfo,self._model._content[self._fileInfo]),)
				ocs={}
				ed=self._model._ed(self._arg)
				for fileInfo,parent_ in content:
					xml=ed.elementBinding().compatibleValue(str(key))
					ed.append(parent_.value,xml)
					oc = next(oc for oc in parent_.value.orderedContent() if oc.value == xml)
					ocs[fileInfo]=oc
				sibling=self._model.type(self._arg)(ocs, self._model)
				if self._undo is not None:
					class Undo():
						_path=sibling.abspath()
						def redo(self,undo=None):
							modeleditor(autosar.getRef(self._path),undo=undo).delete()
					self._undo.append(Undo())
				return modeleditor(sibling,self._undo,self._fileInfo)
			else:
				return modeleditor(res,file=self._fileInfo,undo=self._undo)

	def __setitem__(self,key,val):
		siblings=getattr(self._model,self._arg)
		if not isinstance(key,int) or key < len(siblings) and key > -len(siblings):
			modeleditor(siblings[key],file=self._fileInfo,undo=self._undo).set(val)
		elif key==len(siblings):
			self.insert(key,val)
		elif key==-len(siblings):
			self.insert(0,val)
		else:
			raise ValueError('index out of range')
	def __delitem__(self,key):
		siblings=getattr(self._model,self._arg)
		modeleditor(siblings[key],undo=self._undo,file=self._fileInfo).delete()
	def __iter__(self):
		siblings=getattr(self._model,self._arg)
		return siblings.foreach(lambda e:modeleditor(e,file=self._fileInfo,undo=self._undo)).__iter__()

class modeleditor():
	_model=None
	_fileInfo=None
	_undo=None
	_property=None
	def __dir__(self):
		ret=dir(self._model.type(self._property))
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
				if isinstance(_model,model_rootcontainer):
					if undo is not None:
						class UndoCreate():
							_file=file.fileName
							def redo(self,undo=None):
								autosar.edit(file=self._file.__str__(),undo=undo)._delete()
						undo.append(UndoCreate())
					import AUTOSAR
					newroot=AUTOSAR.AUTOSAR_()
					newroot._setNamespaceContext(AUTOSAR.Namespace)
					autosar._merge(newroot,self._fileInfo)
				else:
					path=model.abspath().replace('/','.')
					root=modeleditor(autosar,file=self._fileInfo,undo=undo)
					eval('root'+path)
	def set(self,val):
		if isinstance(val,modeleditor):
			val._clearproperty()
			val=val._model
		if hasattr(val,'__iter__'):
			raise AssertionError('Not implemented yet')
		if self._property is not None:
			model=getattr(self._model,self._property)
			if model==ModelList():
				model=self._model.type(self._property)._create(self._model,self._property,self_undo,self._fileInfo,val)
			else:
				model._set(self_undo,self._fileInfo,val)
			self.__dict__['_model']=model
			self.__dict__['_property']=None
		else:
			self._model._set(self_undo,self._fileInfo,val)
		return self
			#if val==self._model.value():
			#	# already correct value, return
			#	return
			#if len(self._model._content) > 1:
			#	# merged container
			#	if self._fileInfo is not None:
			#		raise ValueError('Cannot change value to merged container when file is specified')
			#if self._undo is not None:
			#	class Undo():
			#		_path=self._model.abspath()
			#		_val=self._model.value()
			#		
			#		def redo(self,undo=None):
			#			autosar.getRef(self._path).edit(undo=undo).set(self._val)
			#	self._undo.append(Undo())
			#for fileInfo,oc in self._model._content:
			#	if issubclass(partype,model_ref):
			#		partype._ed('DEST')(oc.value,val.type().__name__)
			#		value=str(val.abspath())
			#	else:
			#		value=self._model._value2string(val)
			#	# ensure that value is ok
			#	oc.value._CompatibleValue(value)
			#	# clear old content
			#	oc.value.reset()
			#	# set the new value
			#	oc.value.append(value)
			#	# todo, call set callback
		#elif partype._pyxb._IsMixed():
		#	oldval=self._model.value()
		#	changeval=val!=oldval
		#	if self._fileInfo is not None:
		#		if changeval and len(self._model._values) > 1 or (len(self._model._values) > 0 and self._fileInfo not in self._model._values):
		#			# merged container
		#			raise ValueError('Cannot change value to merged container when file is specified')
		#		content=((self.fileInfo,self._model._content[self.fileInfo]),)
		#	else:
		#		content=self._model._content.items()
		#	value=self._model._value2string(val)
		#	for fileInfo,oc in content:
		#		if fileInfo not in self._model._values:
		#			nec=pyxb.binding.basis.NonElementContent(val)
		#			oc.value.orderedContent().append(nec)
		#			self._model._values[fileInfo]=nec
		#			if self._undo is not None:
		#				class Undo():
		#					_path=self._model.abspath()
		#					_file=fileInfo.filename
		#					def redo(self,undo=None):
		#						model=autosar.getRef(self._path)
		#						model.edit(undo=undo,file=self._file).delete()
		#				self._undo.append(Undo())
		#		elif changeval:
		#			self._model.values[fileInfo].value=val
		#			if self._undo is not None:
		#				class Undo():
		#					_path=self._model.abspath()
		#					_file=fileInfo.filename
		#					_value=oldval
		#					def redo(self,undo=None):
		#						model=autosar.getRef(self._path)
		#						model.edit(undo=undo,file=self._file).set(self._value)
		#				self._undo.append(Undo())
		#	if changeval:
		#		#todo: call set cb
		#		pass
		else:
			raise AssertionError('Not implemented yet')
	def delete(self):
		self._clearproperty()
		if isinstance(self._model,model_container):
			for sibling in self._model._siblings:
				if self._fileInfo is None or self._fileInfo in sibling._content:
					modeleditor(sibling, undo=self._undo, file=self._fileInfo).delete() 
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
			parent.orderedContent().remove(oc)
			if oc.elementDeclaration.isPlural():
				getattr(parent,oc.elementDeclaration.id()).remove(oc.value)
			else:
				setattr(parent,oc.elementDeclaration.id(),None)
	def __setattr__(self,name,val):
		self._clearproperty()
		modeleditor(self._model,undo=self._undo,file=self._fileInfo,property=name).set(val)
	def _create(self,name):
		# object supports member with name but no member exists, add it
		subtype=self._model.type(name)
		ed=self._model._ed(name)
		if subtype._pyxb._ContentTypeTag is subtype._pyxb._CT_SIMPLE:
			return ModelList()
			#raise AttributeError('Cannot autocreate simple container without a value to set')
		if issubclass(subtype,model_namedcontainer):
			raise AttributeError('Cannot autocreate named container without a value to set')
		if self._fileInfo is None:
			fileInfos=self._model._content.items()
		else:
			fileInfos=((self._fileInfo,self._model._content[self._fileInfo]),)
		oc={}
		for fileInfo,content in fileInfos:
			xml=self._model._create(name)
			ed.set(content.value,xml)
			oc[fileInfo]=content.value.orderedContent()[-1]
		ret=subtype(oc,self._model)
		# todo: call create cb
		if self._undo is not None:
			class Undo():
				_path=ret.abspath()
				def redo(self,undo=None):
					modeleditor(autosar.getRef(path),undo=undo)._delete()
			self._undo.append(Undo())
		return ret
	def _get(self,name):
		ret=getattr(self._model,name)
		if self._fileInfo is None or self._fileInfo in ret._content:
			# no need to create model, return
			pass
		else:
			if ret._pyxb._ContentTypeTag is ret._pyxb._CT_SIMPLE:
				# clone another container
				#dom=next(iter(self._content.values())).value.toDOM()
				#xml=ret._pyxb.Factory(_dom_node=dom,_from_xml=True)
				xml=self._model._create(name,ret)
			else:
				xml=self._model._create(name)
			parentxml=self._model._content[self._fileInfo].value
			setattr(parentxml,name,xml)
			oc=parentxml.orderedContent()[-1]
			ret._content[self._fileInfo]=oc
			if self._undo is not None:
				class Undo():
					_path=ret.abspath()
					_file=self._fileInfo.fileName
					def redo(self,undo=None):
						modeleditor(autosar.getRef(self._abspath),undo=undo,file=file)._delete()
				self._undo.append(Undo())
		return ret
	def _clearproperty(self):
		if self._property is not None:
			res=getattr(self._model,self._property)
			if res==ModelList():
				ret=self._create(self._property)
			else:
				ret=self._get(self._property)
			self.__dict__['_model']=ret
			self.__dict__['_property']=None
	def __getattr__(self,name):
		# test if name in _model
		self._clearproperty()
		ret=getattr(self._model,name)
		if ret==ModelList():
			# empty array or no element set
			ed=self._model._ed(name)
			if ed.isPlural():
				return modeleditorlist(self._model,self._undo,self._fileInfo,name)
			else:
				return modeleditor(self._model,self._undo,self._fileInfo,name)
		elif isinstance(ret,ModelList):
			# plural container, return modeleditorlist
			return modeleditorlist(self._model,self._undo,self._fileInfo,name)
		elif isinstance(ret,modelbase):
			return modeleditor(self._model,self._undo,self._fileInfo,name)
		elif callable(ret):
			# name is a function, return it
			return ret
		else:
			raise AssertionError("Shoudn't reach this point")
	def __delattr__(self,name):
		pass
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

class modelbase():
	_content=None
	_parent=None
	#isPlural=False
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
			for name in base.__dict__.keys():
				if not name.startswith('_'):
					ret.add(name)
		typename=self.type_name()
		return tuple(ret)
	def _isMerged(self):
		return len(self._content) > 1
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
				if self._dest is not None:
					self._dest._refs.remove(self)
			elif isinstance(self,model_namedcontainer):
				self._missingDests[self.abspath()]=ModelList(self._refs)
				for ref in self._refs:
					ref._dest=None
				if isinstance(self, model_namedcontainer):
					del self.parent()._subs[self.name()]
			self._parent._siblings.remove(self)
			self._parent=None
	def _merge(self, oc,fileInfo):
		self._content[fileInfo]=oc
		#oc.value._file=file
	@classmethod
	def _create(cls,parent,name,undo,fileInfo,val=None):
		if fileInfo is not None:
			fileInfos=(fileInfo,)
		else:
			fileInfos=parent._content.keys()
		ocs={}
		for fileInfo in fileInfos:
			parentxml=parent._content[fileInfo].value
			ed=cls._ed(name)
			if val is None:
				xml=ed.elementBinding().typeDefinition().Factory()
			elif type(val) is cls:
				raise AssertionError('not implemented yet')
			elif issubclass(cls,model_mixed):
				xml=ed.elementBinding().typeDefinition().Factory()
				if val is not None:
					nec=pyxb.binding.basis.NonElementContent(cls._value2string(val))
					xml.orderedContent().append(nec)						
			elif issubclass(cls,model_value):
				xml=ed.elementBinding().compatibleValue(cls._value2string(val))
				if issubclass(cls,model_ref):
					setattr(xml,'DEST',str(type(val).__name__))
			elif issubclass(cls,model_namedcontainer):
				xml=ed.elementBinding().compatibleValue(str(val))
			xml._setNamespaceContext(AUTOSAR.Namespace)
			fileInfo.modified=True
			e.setOrAppend(parentxml,xml)
			oc = next(oc for oc in parentxml.orderedContent() if oc.value == xml)
			ocs[fileInfo]=oc
		sibling=getattr(type(parent),name)(ocs,parent)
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
		if self._pyxb._ContentTypeTag is ret._pyxb._CT_SIMPLE:
			# clone another container
			dom=next(iter(self._content.values())).value.toDOM()
			xml=self._pyxb.Factory(_dom_node=dom,_from_xml=True)
		elif isinstance(self,model_namedcontainer):
			xml=ed.elementBinding().compatibleValue(self.name())
			self.SHORT_NAME._content[fileInfo]=xml.orderedContent()[-1]
		else:
			xml=self._pyxb.Factory()
		xml._setNamespaceContext(AUTOSAR.Namespace)
		e.setOrAppend(parentxml,xml)
		oc = next(oc for oc in parentxml.orderedContent() if oc.value == xml)
		self._content[fileInfo]=oc
		fileInfo.modified=True
		if self._undo is not None:
			class Undo():
				_path=self.abspath()
				_file=self._fileInfo.fileName
				def redo(self,undo=None):
					modeleditor(autosar.getRef(self._abspath),undo=undo,file=file).delete()
			self._undo.append(Undo())

	def _set(self,undo,fileInfo,val):
		if hasattr(val,'__iter__'):
			raise AssertionError('notimplemented yet')
		if type(val) is type(self):
			raise AssertionError('not implemented yet')
		if fileInfo is not None:
			if len(self._content)>1 or fileInfo not in self._content:
				if self.value()!=val:
					raise AssertionError('Cannot set content to merged model without changing content of all files')
				if fileInfo not in self._content:
					# copy content to file
					self._addfile(undo, fileInfo)
				if self.value()==val:
					return
			fileInfos=(fileInfo,)
		else:
			fileInfos=parent._content.keys()
		for fileInfo in fileInfos:
			xml=self._model._content[fileInfo].value
			if isinstance(self,model_ref):
				setattr(xml,'DEST',str(type(val).__name__))
			xml.reset()
			xml.append(self._value2string(val))
			fileInfo.modified=True
		#todo: call set callback
		
# 	@classmethod
# 	def _create(cls,name,value=None):
# 		ed=cls._ed(name)
# 		typedef=ed.elementBinding().typeDefinition()
# 		if value is None:
# 			if typedef._IsSimpleTypeContent():
# 				raise TypeError('simple type object must be set with a value')
# 			xml=typedef.Factory()
# 		else:
# 			if isinstance(value,cls):
# 				# merge the pyxb model
# 				raise AssertionError('not implemented yet')
# 			else:
# 				value=getattr(cls,name)._value2string(value)
# 				if typedef._IsMixed():
# 					xml=typedef.Factory()
# 					nec=pyxb.binding.basis.NonElementContent(value)
# 					xml.orderedContent().append(nec)
# 				else:
# 					xml=ed.elementBinding().compatibleValue(value)
# 		xml._setNamespaceContext(AUTOSAR.Namespace)
# 		return xml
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

class modelbase_value():
	def __repr__(self):
		return f'"{str(self.value())}"**<{self.type_name()}@{self.abspath()}>**'
	def _merge(self, oc,fileInfo):
		if oc.value.value() != next(iter(self._content.values())).value():
			print(f'Error: cannot merge simple content with different values @{self.abspath()} ({oc.value.value()} != {self.value()})')
		else:
			super()._merge(oc,fileInfo)
	def value(self):
		return next(iter(self._content.values())).value.value()
	def _set(self,editor,val):
		if type(val) is type(self):
			super()._set(editor,val)
		else:
			if editor._fileInfo is not None:
				if len(self._content) > 1 or next(iter(self._content.keys())) != editor._fileInfo:
					raise AssertionError('Cannot write simple content to parts of the merged model')
			if editor._undo is not None:
				class Undo():
					_value=self.value()
					_path=self.abspath().replace('/','.')
					def redo(self,undo=None):
						root=editor(autosar,undo=undo)
						eval('root'+self._path+'=self._value')
			val=self._value2string(val)
			for oc in self._content.values():
				oc.value._setValue(val)

class model_enum(modelbase,modelbase_value):
	def __dir__(self):
		return super().__dir__() + tuple('is'+re.sub(r'[^a-zA-Z0-9_]','_',x) for x in self.values())
	def __getattr__(self,name):
		if name[0:2] == 'is':
			return lambda : re.sub(r'[^a-zA-Z0-9_]','_',self.value()) == name[2:]
		raise AttributeError
	@classmethod
	def values(cls):
		return ModelList(cls._pyxb._TypeDefinition.values())
	@classmethod
	def default_val(cls):
		return cls.values[0]
	@classmethod
	def _value2string(cls, value):
		assert value in cls._pyxb._TypeDefinition.values()
		return str(value)
	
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
	@classmethod
	def default_val(cls):
		return model_boolean.bool_val(False)
	@classmethod
	def _value2string(cls, value):
		assert value in (True,False)
		return ('false','true')[value]

class model_real(modelbase,modelbase_value):
	#_TypeDefinition inherits pyxb.binding.datatypes._fp
	@classmethod
	def default_val(cls):
		return pyxb.binding.datatypes._fp(0)
	@classmethod
	def _value2string(cls, value):
		assert isinstance(value, float)
		return str(value)

class model_integer(modelbase,modelbase_value):
	#_TypeDefinition inherits pyxb.binding.datatypes.integer or is AUTOSAR.BOOLEAN__SIMPLE
	class int_val(int):
		def default(self,value):
			return self
		def isNone(self):
			return False		
	def value(self):
		return model_integer.int_val(modelbase_value.value(self),0)
	@classmethod
	def default_val(cls):
		return model_integer.int_val(0)
	@classmethod
	def _value2string(cls, value):
		assert isinstance(value, int)
		return str(value)
	
class model_string(modelbase,modelbase_value):
	@classmethod
	def default_val(cls):
		return pyxb.binding.datatypes.string('')
	@classmethod
	def _value2string(cls, value):
		return str(value)
	
class model_ref(modelbase,modelbase_value):
	_dest=None
	def __init__(self,oc,parent):
		try:
			value=next(iter(oc.values())).value.value()
			global autosar
			_dest=eval('autosar'+value.replace('/', '.'))
			self._dest=_dest
			_dest._refs.append(self)
		except:
			try:
				getattr(autosar_r4p0,next(iter(oc.values())).value.DEST.replace('-','_'))._missingDests[value].append(self)
			except:
				#invalid DEST value, ignore dest
				print(f'Error: invalid DEST value {next(iter(oc.values())).value.DEST}')
		finally:
			super().__init__(oc,parent)
	def dest(self):
		if self._dest is None:
			return ModelList()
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
		return self.value().rsplit('/',1)[-1]
	def dest_type_name(self):
		return re.sub(r'[^a-zA-Z0-9_]','_',next(iter(self._content.values())).value.DEST)
	@classmethod
	def _value2string(cls, value):
		assert str(type(val)) in self.dest_types()
		return str(value.abspath())
		
class model_container(modelbase):
	_siblings=None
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
		ret = super().__dir__() + tuple(set(s.type_name() for s in self._siblings))
		if 'DEFINITION_REF' not in ret:
			ret=list(ret)
			ret.remove('conf')
			ret=tuple(ret)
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
		raise AttributeError(f'No argument named {name}')

class model_namedcontainer(model_container):
	_subs=None
	_refs=None
	def __init__(self, oc, parent):
		self._subs=OrderedDict()
		self._parent=parent
		self.parent()._subs[next(iter(oc.values())).value.SHORT_NAME.value()]=self
		super().__init__(oc,parent)
		path=self.abspath()
		self._refs=self._missingDests.pop(path,ModelList())
		for ref in self._refs:
			ref._dest=self
			
	def references(self):
		return self._refs
	@property
	def ecuc(self):
		if hasattr(self,'_ecuc'):
			return self._ecuc
		name=self.type_name()
		if name in modelbase_conf._supported_parap_types:
			self._ecuc=type(self.name(),(eval('model_conf_'+name),),{'__module__':'autosar_ecuc'+self.parent().abspath().replace('/','.'),'_def':self,'__doc__':self.DESC.L_2[0].value().default('')+'\n\n'+self.INTRODUCTION.P.L_1[0].value().default('')})
			return self._ecuc
		raise AssertionError('conf type '+name+' not supported')
	def name(self):
		return next(iter(self._content.values())).value.SHORT_NAME.value()
	#def getRef(self,path):
	#	AssertionError('Error: relative paths not implemented')
	def __dir__(self):
		ret = super().__dir__()+tuple(self._subs)
		typename=self.type_name()
		if not typename.startswith('ECUC_') or not typename.endswith('_DEF'):
			ret=list(ret)
			ret.remove('ecuc')
			ret=tuple(ret)
		return ret
	def __getattr__(self,name):
		ret=self._subs.get(name,None)
		if ret is None:
			ret=super().__getattr__(name)
		return ret

class model_rootcontainer(model_namedcontainer):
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
	_values=None
	def __repr__(self):
		return f'"{str(self.value())}"**<{self.type_name()}@{self.abspath()}>**'
	def __init__(self,ocs,parent):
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
		model_container.__init__(self,ocs,parent)
		
	def _merge(self, oc,fileInfo):
		val=next((o for o in oc.value.orderedContent() if type(o) == pyxb.binding.basis.NonElementContent), None)
		if val!=None:
			if val.value != next(iter(self._values.values())).value:
				print(f'Error: cannot merge simple content with different values @{self.abspath()} ({oc.value.value()} != {self.value()})')
				return
			self._values[fileInfo]=oc
		super()._merge(oc,fileInfo)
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
	def value(self):
		return model_boolean.bool_val(model_mixed.value(self))
	@classmethod
	def default_val(cls):
		return model_boolean.bool_val('true')

class model_mixed_real(model_mixed):
	def value(self):
		return pyxb.binding.datatypes._fp(model_mixed.value(self))
	@classmethod
	def default_val(cls):
		return pyxb.binding.datatypes._fp(0.0)

class model_mixed_integer(model_mixed):
	def value(self):
		return model_integer.int_val(model_mixed.value(self),0)
	@classmethod
	def default_val(cls):
		return model_integer.int_val('1')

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
		return tuple(ret)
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
			ret=metaclass(name,(base_class,),{'__module__':cls.__module__+'.'+cls.__name__,'__doc__':asr_class.__doc__,'_pyxb':asr_class})
		p=property(lambda x:ret,None,None,getattr(cls._pyxb,name).__doc__)
		setattr(namespace, name, p)
		return ret
	
class _autosar_r4p0():
	import AUTOSAR
	def __getattr__(self,name):
		if name=='instances':
			return ModelList(cls._instances)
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
				else:
					base_class=model_container
			elif asr_class._ContentTypeTag is pyxb.binding.basis.complexTypeDefinition._CT_MIXED:
				base_class=model_mixed
			else:
				raise AssertionError('Not supported content')
			

		namespace=self
		metaclass=type(name,(_autosar_typebase,),{'__module__':'autosar_r4p0_metaclass'})
		ret=metaclass(name,(base_class,),{'__module__':'autosar_r4p0','__doc__':asr_class.__doc__,'_pyxb':asr_class})
		setattr(namespace, name, ret)
		return ret

_metaclass=type('AUTOSAR',(_autosar_typebase,),{'__module__':'autosar_r4p0_metaclass'})
autosar_r4p0=_autosar_r4p0()
autosar_r4p0.AUTOSAR=_metaclass('AUTOSAR',(model_rootcontainer,),{'__module__':'autosar_r4p0','_pyxb':AUTOSAR.AUTOSAR_})


# add an operator default to pyxb.binding.basis.simpleTypeDefinition returning the object unmodified for fault handling
def _default(self, val):
	return self
pyxb.binding.basis.simpleTypeDefinition.default = _default
def _isNone(self):
	return False
pyxb.binding.basis.simpleTypeDefinition.isNone = _isNone

def model_conf(model):
	return model.DEFINITION_REF.dest().ecuc(model)

class modeleditor_conf():
	_modeleditor=None
	def __init__(self,editor):
		self._modeleditor=editor
		if editor._fileInfo is not None:
			# ensure that defs are set in the specified file
			if editor._fileInfo not in editor._model.DEFINITION_REF._content:
				i=editor
				while True:
					modeleditor(i._model.DEFINITION_REF,undo=editor._undo,file=editor._fileInfo)
					if isinstance(i._model,autosar_r4p0.ECUC_MODULE_CONFIGURATION_VALUES):
						break
					i=modeleditor(i._model.parent(),undo=editor._undo,file=editor._fileInfo)
	def default(self, value):
		# for handling of invalid values, if empty array, default will return value
		return self
	def isNone(self):
		return False
	def __dir__(self):
		ret=[x for x in modeleditor_conf.__dict__.keys() if not x.startswith('_')]
		if not hasattr(self._modeleditor,'SHORT_NAME'):
			ret.remove('rename')
		return ret+list(self._modeleditor._model.DEFINITION_REF.dest()._subs.keys())
	def rename(self,name):
		self._modeleditor.SHORT_NAME(name)
		return self
	def __getattr__(self, type_name):
		mydef=self._modeleditor._model.DEFINITION_REF.dest()
		conf=self._modeleditor._model.conf()
		_def=mydef._subs[type_name]
		uppermultiplicity=conf.upperMultiplicity(type_name)
		confclass=eval('model_conf_'+_def.type_name())
		if issubclass(confclass,modelbase_conf_containerbase):
			def on_call(name):
				subs=ModelList(x._parent for x in _def._refs if x._parent._parent._parent == self._modeleditor._model)
				if name in subs.name():
					return modeleditor_conf(modeleditor(subs.next(lambda e:e.name()==name),undo=self._modeleditor._undo,file=self._modeleditor._fileInfo))
				elif uppermultiplicity <= len(subs):
					raise AssertionError('Error: upper multiplicity already reached')
				if mydef.type_name() == 'ECUC_MODULE_DEF':
					group=self._modeleditor.CONTAINERS()
				else:
					group=self._modeleditor.SUB_CONTAINERS()
				container=getattr(group,confclass._confcontainer)(name)
				container.DEFINITION_REF(_def)
				return modeleditor_conf(container)
		elif issubclass(confclass,model_conf_referencebase):
			if issubclass(confclass,model_conf_ECUC_INSTANCE_REFERENCE_DEF):
				def on_call(value):
					if not isinstance(value,autosar_r4p0.SW_COMPONENT_PROTOTYPE):
						value=autosar.getRef(str(value))
					CONTEXT_ELEMENT_REF=value.references().enclosing_container().select(lambda e:e.type() is autosar_r4p0.COMPONENT_IN_SYSTEM_INSTANCE_REF).CONTEXT_COMPOSITION_REF.dest()
					subs=list(x._parent for x in _def._refs if x._parent._parent._parent == self._modeleditor._model)
					if uppermultiplicity <= len(subs):
						if uppermultiplicity==1:
							param=modeleditor(subs[0],undo=self._modeleditor._undo,file=self._modeleditor._fileInfo)
							param.DEFINITION_REF(_def)
							for contElem in CONTEXT_ELEMENT_REF:
								param.VALUE_IREF().CONTEXT_ELEMENT_REF(contElem)
							param.VALUE_IREF().TARGET_REF(value)
							return modeleditor_conf(param)
						raise AssertionError('Error: upper multiplicity already reached')
					group=getattr(self._modeleditor,confclass._confgroup)()
					param=getattr(group,confclass._confcontainer)()
					param.DEFINITION_REF(_def)
					for contElem in CONTEXT_ELEMENT_REF:
						param.VALUE_IREF().CONTEXT_ELEMENT_REF(contElem)
					param.VALUE_IREF().TARGET_REF(value)
					return modeleditor_conf(param)
			else:
				def on_call(value,DEST=None):
					subs=list(x._parent for x in _def._refs if x._parent._parent._parent == self._modeleditor._model)
					if DEST is None:
						if issubclass(confclass,model_conf_ECUC_REFERENCE_DEF):
							value=value.config()
					if uppermultiplicity <= len(subs):
						if uppermultiplicity==1:
							param=modeleditor(subs[0],undo=self._modeleditor._undo,file=self._modeleditor._fileInfo)
							getattr(param,confclass._value_name)(value,DEST)
							return modeleditor_conf(param)
						raise AssertionError('Error: upper multiplicity already reached')
					group=getattr(self._modeleditor,confclass._confgroup)()
					param=getattr(group,confclass._confcontainer)()
					param.DEFINITION_REF(_def)
					getattr(param,confclass._value_name)(value,DEST)
					return modeleditor_conf(param)
		else:
			def on_call(value):
				subs=list(x._parent for x in _def._refs if x._parent._parent._parent == self._modeleditor._model)
				if uppermultiplicity <= len(subs):
					if uppermultiplicity==1:
						param=modeleditor(subs[0],undo=self._modeleditor._undo,file=self._modeleditor._fileInfo)
						getattr(param,confclass._value_name)(param._model.conf()._value2string(value))
						return modeleditor_conf(param)
					raise AssertionError('Error: upper multiplicity already reached')
				group=getattr(self._modeleditor,confclass._confgroup)()
				param=getattr(group,confclass._confcontainer)()
				param.DEFINITION_REF(_def)
				getattr(param,confclass._value_name)(param._model.conf()._value2string(value))
				return modeleditor_conf(param)
		return on_call
					
	def save(self):
		self._modeleditor.save()
		return self;
	def delete(self):
		self._modeleditor.delete()
	def set(self,value,DEST=None):
		if DEST is not None:
			getattr(self._modeleditor,self._modeleditor._model.DEFINITION_REF.dest().ecuc._value_name)(value,DEST)
		else:
			if isinstance(self._modeleditor._model,autosar_r4p0.ECUC_INSTANCE_REFERENCE_VALUE):
				if not isinstance(value,autosar_r4p0.SW_COMPONENT_PROTOTYPE):
					value=autosar.getRef(str(value))
				CONTEXT_ELEMENT_REF=value.references().enclosing_container().select(lambda e:e.type() is autosar_r4p0.COMPONENT_IN_SYSTEM_INSTANCE_REF).CONTEXT_COMPOSITION_REF.dest()
				# delete all old instances
				self._modeleditor.VALUE_IREF().delete()
				for contElem in CONTEXT_ELEMENT_REF:
					self._modeleditor.VALUE_IREF().CONTEXT_ELEMENT_REF(contElem)
				self._modeleditor.VALUE_IREF().TARGET_REF(value)
			else:
				getattr(self._modeleditor,self._modeleditor._model.DEFINITION_REF.dest().ecuc._value_name)(value)
		return self
	def copy(self,from_path):
		self._modeleditor.copy(from_path)
		return self
	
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
		return tuple(ret)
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
		return int(d.LOWER_MULTIPLICITY.value().default('0'),0)
	@classmethod
	def upperMultiplicity(cls,name=None):
		d= cls.definition()
		if name is not None:
			d = getattr(d, name)
		if _str2bool(d.UPPER_MULTIPLICITY_INFINITE.value().default('false')):
			return float("inf")
		return int(d.UPPER_MULTIPLICITY.value().default('1'),0)
	def siblings(self):
		return ModelList()

class _modelbase_conf_containerbase_metaclass(type):
	def __dir__(cls):
		ret=set()
		for base in cls.__mro__: # loop over all classes inherited to self
			for name in base.__dict__.keys():
				if not name.startswith('_'):
					ret.add(name)
		return tuple(ret)+tuple(cls.definition()._subs.keys())
	def __getattr__(cls, name):
		return getattr(cls.definition(),name).ecuc

class modelbase_conf_containerbase(modelbase_conf,metaclass=_modelbase_conf_containerbase_metaclass):
	def __dir__(self):
		return super().__dir__() + tuple(set(self._xml.siblings().select(lambda e:isinstance(e,model_container)).siblings().select(lambda e,_def:e.DEFINITION_REF.dest().parent() == _def,self._def).conf().type_name()))
	def __getattr__(self, name):
		if name in self._def._subs and self.upperMultiplicity(name) == 1:
			p = self._def._subs[name]
			# found
			try:
				conf = next(x._parent for x in p._refs if x._parent._parent._parent == self._xml)
				return model_conf(conf)
			except:
				return ModelList()
		elif name in self._def._subs and self.upperMultiplicity(name) > 1:
			p = self._def._subs[name]
			# found
			conf = ModelList(model_conf(x._parent) for x in p._refs if x._parent._parent._parent == self._xml)
			return conf
		else:
			raise AttributeError
	def __repr__(self):
		return f'{self.abspath()}**<{self.definition().abspath()}>**'
	def siblings(self):
		return self._xml.siblings().select(lambda e:isinstance(e,model_container)).siblings().select(lambda e,_def:e.DEFINITION_REF.dest().parent() == _def,self._def).conf()
	@classmethod
	def sibling_type_names(cls):
		return ModelList(cls.definition()._subs.keys())
	def count(self,name):
		p = self.definition()._subs[name]
		# found
		conf = list(0 for x in p._refs if x._parent._parent._parent == self._xml)
		return len(conf)
			
class model_conf_ECUC_MODULE_DEF(modelbase_conf_containerbase):
	_confcontainer='ECUC_MODULE_CONFIGURATION_VALUES'

class model_conf_ECUC_CHOICE_CONTAINER_DEF(modelbase_conf_containerbase):
	_confcontainer='ECUC_CONTAINER_VALUE'

class model_conf_ECUC_PARAM_CONF_CONTAINER_DEF(modelbase_conf_containerbase):
	_confcontainer='ECUC_CONTAINER_VALUE'
	def SymbolicName(self):
		symbolic = next((val  for val in self._def._subs.values() if hasattr(val,'SYMBOLIC_NAME_VALUE') and val.SYMBOLIC_NAME_VALUE.value() is True), None)
		if symbolic is None:
			raise AssertionError('No symbolic value for element')
		mod = self._get_module()
		if modelbase_conf._upperMultiplicity(mod.definition().REFINED_MODULE_DEF_REF.dest().pyxb()) > 1:
			bswimpl = mod.config().MODULE_DESCRIPTION_REF.dest()
			name = mod.definition().SHORT_NAME.value() + '_' + bswimpl.VENDOR_ID.value().default('') + '_' + bswimpl.VENDOR_API_INFIX.value().default('') + 'Conf_'+ self._def.SHORT_NAME.value() + '_' + self._xml.SHORT_NAME.value()
		else:
			name = mod.definition().SHORT_NAME.value() + 'Conf_' + self._def.SHORT_NAME.value() + '_' + self._xml.SHORT_NAME.value()
		return (name,getattr(self,symbolic.SHORT_NAME.value()).value().default(''))
		
		
class model_conf_parambase(modelbase_conf):
	_confgroup='PARAMETER_VALUES'
	_value_name='VALUE'
	def __repr__(self):
		return f'{self.value().default("")}**<{self.definition().abspath()}>**'
	@classmethod
	def _value2string(cls,value):
		return str(value)
	@staticmethod
	def _string2value(_string):
		return pyxb.binding.datatypes.string(_string)
	def value(self):
		try:
			return self._string2value(self.config().VALUE.value())
		except Exception as e:
			return ModelList()
	@classmethod
	def sibling_type_names(cls):
		return ModelList()
	@classmethod
	def default_val(cls):
		try:
			d= cls.definition()
			return cls._string2value(d.DEFAULT_VALUE.value().default(d.default_val('DEFAULT_VALUE')))
		except:
			# e.g. ECUC_STRING_PARAM_DEF has no property DEFAULT_VALUE, just return an none in those cases
			return ModelList()
	def __getattr__(self, name):
		raise AttributeError

class model_conf_ECUC_BOOLEAN_PARAM_DEF(model_conf_parambase):
	_confcontainer='ECUC_NUMERICAL_PARAM_VALUE'
	@classmethod
	def _value2string(cls,value: bool) -> str:
		return str(_str2bool(str(value)))
	@staticmethod
	def _string2value(_string):
		return model_boolean.bool_val(_string)
	def isTrue(self):
		return self.value().default(False)
	def isFalse(self):
		return not self.value().default(True)

class model_conf_ECUC_FLOAT_PARAM_DEF(model_conf_parambase):
	_confcontainer='ECUC_NUMERICAL_PARAM_VALUE'
	@staticmethod
	def _string2value(_string):
		return pyxb.binding.datatypes.float(_string)
	@classmethod
	def min(cls):
		return pyxb.binding.datatypes.float(cls.definition().MIN.value().default('-inf'))
	@classmethod
	def max(cls):
		return pyxb.binding.datatypes.float(cls.definition().MAX.value().default('inf'))
	@classmethod
	def _value2string(cls, value):
		assert value >= cls.min() and value <= cls.max()
		return str(value)

class model_conf_ECUC_INTEGER_PARAM_DEF(model_conf_ECUC_FLOAT_PARAM_DEF):
	_confcontainer='ECUC_NUMERICAL_PARAM_VALUE'
	@classmethod
	def _value2string(cls, value):
		assert value >= cls.min() and value <= cls.max()
		return str(int(value))
	@staticmethod
	def _string2value(_string):
		return pyxb.binding.datatypes.int(int(_string,0))

class model_conf_ECUC_ENUMERATION_PARAM_DEF(model_conf_parambase):
	_confcontainer='ECUC_TEXTUAL_PARAM_VALUE'
	@classmethod
	def __dir__(cls):
		return super().__dir__() + tuple('is' + x for x in cls.definition().LITERALS.ECUC_ENUMERATION_LITERAL_DEF.name())
	@classmethod
	def _value2string(cls, value):
		if value not in cls.definition().LITERALS.ECUC_ENUMERATION_LITERAL_DEF.SHORT_NAME.value():
			raise AssertionError('Trying to set enum with not supported value')
		return value
	@classmethod
	def default_val(cls):
		return cls.definition().DEFAULT_VALUE.value().default(cls.values()[0])
	@staticmethod
	def _string2value(_string):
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
	def value(self):
		return self.config().VALUE_REF.value()
	def dest(self):
		return self.config().VALUE_REF.dest().conf()
	def __repr__(self):
		return f'{self.value().default("")}**<{self.definition().abspath()}>**'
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

class model_conf_ECUC_REFERENCE_DEF(model_conf_referencebase):
	@classmethod
	def dest_types(cls):
		return ModelList([cls.definition().DESTINATION_REF.value()])
	@classmethod
	def values(cls):
		dest = cls.definition().DESTINATION_REF.dest()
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
class model_conf_ECUC_FOREIGN_REFERENCE_DEF(model_conf_referencebase):
	def dest(self):
		return self.config().VALUE_REF.dest()
	@classmethod
	def dest_types(cls):
		#todo return types
		import AUTOSAR
		return ModelList(getattr(AUTOSAR,f"{cls.definition().DESTINATION_TYPE.value().replace('-','_')}__SUBTYPES_ENUM").items()).value().replace('-','_')
	@classmethod
	def values(cls):
		ret=ModelList()
		for t in cls.dest_types().foreach(lambda e:getattr(autosar_r4p0,e)):
			ret.extend(t.instances)
		return ret
class model_conf_ECUC_CHOICE_REFERENCE_DEF(model_conf_referencebase):
	@classmethod
	def dest_types(cls):
		return cls.definition().DESTINATION_REFS.DESTINATION_REF.value()
	@classmethod
	def values(cls):
		dests=ModelList()
		for dest in cls.definition().DESTINATION_REFS.DESTINATION_REF.dest():
			dest_mod=dest
			while dest_mod.type_name() != 'ECUC_MODULE_DEF':
				dest_mod = dest_mod._parent
			mods=dest_mod.references().select(lambda e:e.type_name()=='REFINED_MODULE_DEF_REF').enclosing_container()
			relpath=dest.abspath()[len(dest_mod.abspath()):].replace('/','.')
			dests.extend(mods.foreach(lambda e:eval('e'+relpath)))
			dests.append(dest)
		return dests.references().select(lambda e:e.type_name()=='DEFINITION_REF').enclosing_container().conf()
class model_conf_ECUC_SYMBOLIC_NAME_REFERENCE_DEF(model_conf_referencebase):
	@classmethod
	def dest_types(cls):
		return ModelList([cls.definition().DESTINATION_REF.value()])
	@classmethod
	def values(cls):
		dest = cls.definition().DESTINATION_REF.dest()
		dest_mod=dest
		while dest_mod.type_name() != 'ECUC_MODULE_DEF':
			dest_mod = dest_mod._parent
		mods=dest_mod.references().select(lambda e:e.type_name()=='REFINED_MODULE_DEF_REF').enclosing_container()
		relpath=dest.abspath()[len(dest_mod.abspath()):].replace('/','.')
		dests=mods.foreach(lambda e:eval('e'+relpath))
		dests.append(dest)
		return dests.references().select(lambda e:e.type_name()=='DEFINITION_REF').enclosing_container().conf()
class model_conf_ECUC_INSTANCE_REFERENCE_DEF(model_conf_referencebase):
	_confcontainer='ECUC_INSTANCE_REFERENCE_VALUE'
	_confgroup='REFERENCE_VALUES'
	_value_name='VALUE_IREF'
	@classmethod
	def dest_types(cls):
		return ModelList((autosar_r4p0.SW_COMPONENT_PROTOTYPE,))
	@classmethod
	def values(cls):
		return autosar_r4p0.SW_COMPONENT_PROTOTYPE.instances
	def value(self):
		return self.config().VALUE_IREF.TARGET_REF.value()
	def dest(self):
		return self.config().VALUE_IREF.TARGET_REF.dest()
	def contexts(self):
		return self.config().VALUE_IREF.CONTEXT_ELEMENT_REF.dest()
	#self.config().VALUE_IREF.TARGET_REF.dest().references().parent().next(lambda e:e.type() is autosar_r4p0.COMPONENT_IN_SYSTEM_INSTANCE_REF and e.CONTEXT_COMPOSITION_REF.dest() is self.config().VALUE_IREF.CONTEXT_ELEMENT_REF[0].dest())
	def __repr__(self):
		return f'({self.value()},{self.contexts.abspath()}**<{self.definition().abspath()}>**'
	def __getattr__(self, name):
		raise AttributeError
	@classmethod
	def _string2value(cls,_string):
		return _string

