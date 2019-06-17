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

autosar=None
typedictionary=None
_typedictionary=None
_modified={}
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
			first=self[0]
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
		ret = type(self)()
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

# add an operator default to pyxb.binding.basis.simpleTypeDefinition returning the object unmodified for fault handling
def _default(self, val):
	return self
pyxb.binding.basis.simpleTypeDefinition.default = _default
def _isNone(self):
	return False
pyxb.binding.basis.simpleTypeDefinition.isNone = _isNone

def _xml2name(xml):
	if 'UUID' in xml._AttributeMap:
		return xml.SHORT_NAME.value()
	#return xml._element().name().localName().replace('-', '_')
	return xml._element().name().localName().replace('-', '_')

def _parent(parent):
	while 'UUID' not in parent._AttributeMap and parent._parent is not None:
		parent=parent._parent
	return parent

def _model_sort_key(oc):
	if type(oc) is pyxb.binding.basis.NonElementContent:
		return '_'
	else:
		return _model(oc.value).name().lower()

def _cleanup(oc):
	xml = oc.value
	if type(oc) is pyxb.binding.basis.NonElementContent:
		return
	elif 'UUID' in xml._AttributeMap:
		_typedictionary[xml._element().name().localName()].remove(xml)
		del _parent(xml._parent)._subs[xml.SHORT_NAME.value()]
		for r in xml._refs:
			r._dest = None
		del xml._refs
	if xml._ContentTypeTag is not xml._CT_SIMPLE:
		for oc1 in xml.orderedContent():
			_cleanup(oc1)
	del xml._subs
	if hasattr(xml, '_dest'):
		if xml._dest is not None:
			xml._dest._refs.remove(xml)
		del xml._dest
	del xml._file
	del xml._parent

def _setMetadata(xml, elementDeclaration, parent):
	xml._refs = []
	xml._parent = parent
	xml._subs = OrderedDict()
	if len(parent._file) > 1:
		xml._file=[]
	else:
		xml._file = parent._file[:]
	if xml._ContentTypeTag is xml._CT_SIMPLE:
		if 'DEST' in xml._AttributeMap:
			dest = autosar.getRef(xml.value())
			if dest is not None:
				dest = dest.pyxb()
				dest._refs.append(xml)
			xml._dest = dest
		return
	elif 'UUID' in xml._AttributeMap:
		_typedictionary[xml._element().name().localName()].append(xml)
		xml._refs = []
		name = xml.SHORT_NAME.value()
		prevref = _parent(parent)
		if name in prevref._subs.keys():
			print('Model error: SHORT_NAME is not unique:' + name)
		prevref._subs[name] = xml
	for oc in xml.orderedContent():
		if type(oc) != pyxb.binding.basis.NonElementContent:
			_setMetadata(oc.value, oc.elementDeclaration, xml)

def _model(xml):
	if xml._ContentTypeTag is xml._CT_SIMPLE:
		from AUTOSAR import REF__SIMPLE
		if xml._TypeDefinition is REF__SIMPLE:
		#if hasattr(xml, 'DEST'):
			return _model_ref(xml)
		elif issubclass(xml._TypeDefinition, pyxb.binding.basis.enumeration_mixin):
			return _model_enum(xml)
		return _model_simple(xml)
	else:
		return _model_container(xml)

class _modelbase(object):
	_xml = None
	def __init__(self,xml):
		self._xml = xml
	def __repr__(self):
		return f'{str(self.value())}**<{self.type_name()}@{self.abspath()}>**'
	def __hash__(self):
		return self._xml.__hash__() ^ 0xAAAAAAAA
	def pyxb(self):
		return self._xml
	def parent(self):
		if(self._xml._parent is None):
			return None
		return _model(_parent(self._xml._parent))
	def enclosing_container(self):
		return _model(self._xml._parent)
	def name(self):
		return _xml2name(self._xml)
	def type_name(self):
		return self._xml._element().name().localName()
	def default(self, value):
		# for handling of invalid values, if empty array, default will return value
		return self
	def isNone(self):
		return False
	def __eq__(self,val):
		return hasattr(val,'_xml') and self._xml == val._xml
	def abspath(self):
		names=[]
		
		next = self._xml
		while next._parent is not None and 'UUID' not in next._AttributeMap:
			name = _xml2name(next)
			node = getattr(next._parent,name)
			if type(node) is pyxb.binding.content._PluralBinding:
				names.append(f'{name}[{node._PluralBinding__list.index(next)}]')
			else:
				names.append(name)
			next = next._parent
		while next is not None:
			if 'UUID' in next._AttributeMap:
				names.append(next.SHORT_NAME.value()) 
			next = next._parent
		return '/'+'/'.join(reversed(names))
	def save(self, filename):
		source = self._xml
		res = source
		depth = 0
		while source._parent is not None:
			mod = source._parent.Factory()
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
	
	def delete(self,undo=None):
		# delete object from model
		oc = next(x for x in self._xml._parent.orderedContent() if x.value == self._xml)
		parent = self._xml._parent
		for f in self._xml._file:
			_modified[f]=True
		if delete_callback is not None:
			delete_callback(self)
		_cleanup(oc)
		if undo is not None:
			class Undo():
				_pos = parent.orderedContent().index(oc)
				_xml = _model(parent).abspath()
				_name = oc.elementDeclaration.id()
				_dom = self._xml.toDOM()
				def redo(self, undo=None):
					xml = autosar.getRef(self._xml).pyxb()
					e = next(x for x in xml._ElementMap.values() if x.id() == self._name)
					restored = e.elementBinding().typeDefinition().Factory(_dom_node=self._dom, _from_xml=True)
					e.setOrAppend(xml,restored)
					# move to correct index
					oc = next(x for x in xml.orderedContent() if x.value == restored)
					xml.orderedContent().remove(oc)
					xml.orderedContent().insert(self._pos, oc)
					_setMetadata(restored, e, xml)
					model=_model(restored)
					if undo is not None:
						class Redo():
							_xml = model.abspath()
							def redo(self, undo=None):
								xml = autosar.getRef(self._xml)
								xml.delete(undo=undo)
						undo.append(Redo())
					if create_callback is not None: create_callback(model)
			undo.append(Undo())
		parent.orderedContent().remove(oc)
		if oc.elementDeclaration.isPlural():
			getattr(parent,oc.elementDeclaration.id()).remove(self._xml)
		else:
			setattr(parent,oc.elementDeclaration.id(),None)
		
	def copy_to(self, to, undo=None):
		e=self._xml._parent._ElementMap[self._xml._element().name()]
		cp=self._xml.Factory(_dom_node=self._xml.toDOM(), _from_xml=True)
		if e.isPlural():
			e.append(to._xml,cp)
		elif e.value(to._xml) is None:
			e.set(to._xml,cp)
		else:
			raise AssertionError('Cannot copy since element already exists')
		_setMetadata(cp, e, to._xml)
		model = _model(cp)
		if undo is not None:
			class Undo():
				_xml = model.abspath()
				def redo(self, undo=None):
					xml = autosar.getRef(self._xml)
					xml.delete(undo=undo)
			undo.append(Undo())
		if create_callback is not None: create_callback(model)
		return model
	
	def set_attribute(self,attribute,value):
		setattr(self._xml,attribute, value)
		for f in self._xml._file:
			_modified[f]=True
		return self
	
class _model_simple(_modelbase):
	def __dir__(self):
		return [x for x in itertools.chain(_model_simple.__dict__.keys(), _modelbase.__dict__.keys()) if not x.startswith('_')]
	def value(self):
		try:
			return self.pyxb().value()
		except:
			return ModelList()
	def _set(self, value, **kwargs):
		if not set(kwargs.keys()).issubset(self._xml._AttributeMap.keys()):
			raise AssertionError('argument not an attribute to node.')
		for attr, val in kwargs.items():
			self.set_attribute(attr, val)
		if self._xml._element().name().localName() == 'SHORT-NAME':
			# changing name, update _subs container
			parent = self._xml._parent._parent
			oc = next(oc for oc in parent.orderedContent() if oc.value == self._xml._parent)
			_cleanup(oc)
			self._xml._setValue(value)
			_setMetadata(oc.value, oc.elementDeclaration, parent)
			parent.orderedContent().sort(key=_model_sort_key)

		else:
			self._xml._setValue(value)
		return self
	def siblings(self):
		return ModelList()

	def set(self, value,undo=None,**kwargs):
		for f in self._xml._file:
			_modified[f]=True
		if undo is not None:
			class Undo():
				_xml = None
				_dom = None
				def __init__(self,model):
					self._xml = model.abspath()
					self._dom = model._xml.toDOM()
				def redo(self, undo=None):
					xml = autosar.getRef(self._xml)
					if undo is not None:
						undo.append(Undo(xml))
					if xml._xml._element().name().localName() == 'SHORT-NAME':
						# changing name, update _subs container
						parent = xml._xml._parent._parent
						oc = next(oc for oc in parent.orderedContent() if oc.value == xml._xml._parent)
						_cleanup(oc)
						xml._xml.reset()
						xml._xml.__init__(_dom_node=self._dom)
						_setMetadata(oc.value, oc.elementDeclaration, parent)
					else:
						xml._xml.reset()
						xml._xml.__init__(_dom_node=self._dom)
			redo = Undo(self)
			self._set(value, **kwargs)
			undo.append(redo)
		else:
			self._set(value, **kwargs)
		if set_callback is not None: set_callback(self)
		return self

class _model_enum(_model_simple):
	def __dir__(self):
		import re
		return [x for x in itertools.chain(_model_simple.__dict__.keys(), _modelbase.__dict__.keys(),_model_enum.__dict__.keys()) if not x.startswith('_')] + ['is'+re.sub(r'[^a-zA-Z0-9_]','_',x) for x in self.values()]
	def __getattr__(self,name):
		if name[0:2] == 'is':
			import re
			return lambda : re.sub(r'[^a-zA-Z0-9_]','_',self.value()) == name[2:]
		raise AttributeError
	def values(self):
		return ModelList(self._xml._TypeDefinition.values())

class _model_ref(_model_simple):
	def __dir__(self):
		return [x for x in itertools.chain(type(self).__dict__.keys(), _model_simple.__dict__.keys(), _modelbase.__dict__.keys()) if not x.startswith('_')]
	def dest(self):
		if self.pyxb()._dest is None:
			return ModelList()
		return _model(self.pyxb()._dest)
	def _set(self, value, **kwargs):
		if issubclass(type(value), _modelbase):
			newval = value.abspath()
			newdest = value._xml
		else:
			newval = value
			newdest = autosar.getRef(value)
			if newdest is not None:
				newdest = newdest.pyxb()
		if 'DEST' in kwargs.keys():
			if newdest is not None and kwargs['DEST'] != newdest._element().name().localName():
				raise AssertionError('Invalid DEST')
		else:
			if newdest is None:
				raise AssertionError('Missing DEST for non present destination')
			else:
				kwargs['DEST'] = newdest._element().name().localName()
		_model_simple._set(self, newval, **kwargs)
		# remove old dest
		if self._xml._dest is not None:
			self._xml._dest._refs.remove(self._xml)
			self._xml._dest = None
		if newdest is not None:
			newdest._refs.append(self._xml)
			self._xml._dest = newdest

	def set(self, value,undo=None,**kwargs):
		for f in self._xml._file:
			_modified[f]=True
		if undo is not None:
			class Undo():
				_xml = None
				_value = None
				_DEST = None
				def __init__(self,model):
					self._xml = model.abspath()
					self._value = model.value()
					self._DEST = model.pyxb().DEST
				def redo(self, undo=None):
					xml = autosar.getRef(self._xml)
					xml.set(self._value,undo=undo,DEST=self._DEST)
			redo = Undo(self)
			self._set(value,**kwargs)
			undo.append(redo)
		else:
			self._set(value,**kwargs)
		if set_callback is not None: set_callback(self)
		return self
	def dest_types(self):
		return ModelList(self._xml._AttributeMap['DEST'].dataType().values())
	def dest_name(self):
		return self.value().split('/')[-1]
	def dest_type_name(self):
		return self._xml.DEST

class _model_container(_modelbase):
	def value(self): # get mixed data
		return pyxb.binding.datatypes.string(next((x.value for x in self._xml.orderedContent() if type(x) == pyxb.binding.basis.NonElementContent), ''))
	def _set(self, value,**kwargs):
		if value is not None:
			if self._xml._ContentTypeTag != self._xml._CT_MIXED:
				raise AssertionError('cannot set a non element type object to this element')
			remove = list(oc for oc in self._xml.orderedContent() if type(oc) is pyxb.binding.basis.NonElementContent)
			for r in remove:
				self._xml.orderedContent().remove(r)
			self._xml.orderedContent().append(pyxb.binding.basis.NonElementContent(value))
		for name, val in kwargs.items():
			if name in self._xml._AttributeMap.keys():
				self.set_attribute(name, val)
			elif name in self.__dir__():
				getattr(self, name)._set(val)
			else:
				#will call on_create, crash
				self._create(name, val)
		return self
	def set(self, value=None,undo=None,**kwargs):
		#todo validate all before starting to change things
		for f in self._xml._file:
			_modified[f]=True
		if undo is not None:
			class Undo():
				_xml = None
				_dom = None
				def __init__(self, model):
					self._xml = model.abspath()
					self._dom = model.pyxb().toDOM()
				def _set_dom(self,xml):
					parent = xml._xml._parent
					oc = next(oc for oc in parent.orderedContent() if oc.value == xml._xml)
					_cleanup(oc)
					xml._xml.reset()
					xml._xml.__init__(_dom_node=self._dom)
					_setMetadata(oc.value, oc.elementDeclaration, parent)
				def redo(self, undo=None):
					xml = autosar.getRef(self._xml)
					if undo is not None:
						redo = Undo(xml)
						self._set_dom(xml)
						undo.append(redo)
					else:
						self._set_dom(xml)
					if set_callback is not None: set_callback(xml)
			undo.append(Undo(self))
		self._set(value,**kwargs)
		if set_callback is not None: set_callback(self)
		return self
	def set_property(self, name, value=None, undo=None, **kwargs):
		e = next(x for x in self._xml._ElementMap.values() if x.id() == name)
		if e.isPlural():
			if not issubclass(type(value), ModelList):
				raise AssertionError('can only set set plural element with ModelList')
			if undo is not None:
				undo = GroupedUndo(undo)
			getattr(self,name).delete(undo=undo)
			for val in value:
				self.create(name,value=val,undo=undo,**kwargs)
		elif e.value(self._xml) is None:
			self.create(name,value,undo,**kwargs)
		else:
			_model(e.value(self._xml)).set(value,undo=undo,**kwargs)
		return self
	def _create(self, name, value=None,**kwargs):
		e = next(x for x in self._xml._ElementMap.values() if x.id() == name)
		setValue = False
		if value is None:
			obj = e.elementBinding().typeDefinition().Factory()
		elif 'DEST' in e.elementBinding().typeDefinition()._AttributeMap.keys():
			obj = e.elementBinding().typeDefinition().Factory('aaa') # aaa is a dummy value fulfilling validation
			obj._dest = None
			setValue = True
		elif e.elementBinding().typeDefinition()._ContentTypeTag == 'MIXED':
			obj = e.elementBinding().typeDefinition().Factory()
			setValue = True
		else:
			obj = e.elementBinding().typeDefinition().Factory(value)
		# set the element binding for the new object to be able to set its value and get name
		bindning = self._xml._ElementBindingDeclForName(e.name())
		obj._setElement(bindning[0])
		obj._parent = self._xml
		obj._subs = OrderedDict()
		if len(self._xml._file) > 1:
			obj._file=[]
		else:
			obj._file = self._xml._file[:]
		if 'UUID' in obj._AttributeMap:
			obj._refs = []
			if 'SHORT_NAME' not in kwargs.keys():
				kwargs['SHORT_NAME'] = name
			if kwargs['SHORT_NAME'] in _parent(self._xml)._subs.keys():
				raise AssertionError('SHORT_NAME is not unique')
			_model(obj)._create('SHORT_NAME', kwargs['SHORT_NAME'])
			_parent(self._xml)._subs[kwargs['SHORT_NAME']] = obj
			del kwargs['SHORT_NAME']
			_typedictionary[obj._element().name().localName()].append(obj)
		ret = _model(obj)
		if len(kwargs) > 0 or setValue:
			# use the set function to set eventual attributes and properties
			ret._set(value, **kwargs)
		if e.isPlural():
			e.append(self._xml, obj)
			self._xml.orderedContent().sort(key=_model_sort_key)
		else:
			if getattr(self._xml,name) is not None:
				raise AssertionError('Trying to create an already existing node')
			e.set(self._xml, obj)
		return ret
		
	def create(self, name, value=None, undo=None, **kwargs):
		obj = self._create(name,value,**kwargs)
		for f in obj._xml._file:
			_modified[f]=True
		if undo is not None:
			class Undo():
				_xml = obj.abspath()
				def redo(self, undo=None):
					xml = autosar.getRef(self._xml)
					xml.delete(undo=undo)
			undo.append(Undo())
		if create_callback is not None: create_callback(obj)
		return obj
	def conf(self):
		return _model_conf(self.pyxb())
	def references(self):
		try:
			return ModelList(_model(x) for x in self._xml._refs)
		except:
			return ModelList()
	def siblings(self):
		return ModelList(self._xml.orderedContent()).value.foreach(lambda e:_model(e))
	def __dir__(self):
		ret=list(x for x in itertools.chain(type(self).__dict__.keys(), _modelbase.__dict__.keys()) if not x.startswith('_') and x not in ['value','conf','set'])
		ret.extend(self._xml._subs.keys())
		if self._xml._ContentTypeTag == self._xml._CT_MIXED:
			ret.extend(('value','set'))
		elif hasattr(self._xml, 'DEFINITION_REF'):
			ret.append('conf')
		for e in self._xml._ElementMap.values():
			if e.isPlural():
				ret.append('create_'+e.id())
				if len(getattr(self._xml, e.id())) > 0:
					ret.append(e.id())
			else:
				if getattr(self._xml, e.id()) is not None:
					ret.append(e.id())
				else:
					ret.append('create_'+e.id())
		return ret
	def __getattr__(self,name):
		if name in self._xml._subs.keys():
			return _model(self._xml._subs[name])
		elif hasattr(self._xml, name):
			subs = getattr(self._xml, name)
			if type(subs) is pyxb.binding.content._PluralBinding:
				return ModelList(_model(x) for x in subs)
			elif subs is None:
				return ModelList()
			else:
				return _model(subs)
		elif name.startswith('set_'):
			return lambda *args, **kwargs : self.set_property(name[4:], *args, **kwargs)
		elif name.startswith('create_') and hasattr(self._xml, name[7:]) and (getattr(self._xml, name[7:]) is None or type(getattr(self._xml, name[7:])) is pyxb.binding.content._PluralBinding):
			return lambda *args, **kwargs : self.create(name[7:], *args, **kwargs)
		raise AttributeError


def _model_conf(model, _def=None):
	#todo typecheck
#	if hasattr(AUTOSAR.ECUC_DEFINITION_ELEMENT__SUBTYPES_ENUM, type(_def).__name__):
	if _def is None:
		_def = model.DEFINITION_REF._dest
	name=type(_def).__name__
	if name in _modelbase_conf._supported_parap_types:
		return globals()['_model_conf_'+name](model,_def)
	raise AssertionError('conf type '+name+' not supported')

class _modelbase_conf(_modelbase):
	_supported_parap_types = ['ECUC_SYMBOLIC_NAME_REFERENCE_DEF','ECUC_CHOICE_REFERENCE_DEF','ECUC_BOOLEAN_PARAM_DEF','ECUC_INTEGER_PARAM_DEF','ECUC_FLOAT_PARAM_DEF','ECUC_ENUMERATION_PARAM_DEF','ECUC_PARAM_CONF_CONTAINER_DEF','ECUC_CHOICE_CONTAINER_DEF','ECUC_MODULE_DEF','ECUC_REFERENCE_DEF','ECUC_FOREIGN_REFERENCE_DEF','ECUC_STRING_PARAM_DEF']
	_confcontainer=None
	_def = None
	def __init__(self,xml,_def):
		_modelbase.__init__(self, xml)
		self._def = _def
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
		return int(d.LOWER_MULTIPLICITY.value().default('0'))
	def upperMultiplicity(self,name=None):
		d= self.definition()
		if name is not None:
			d = getattr(d, name)
		if _str2bool(d.UPPER_MULTIPLICITY_INFINITE.value().default('false')):
			return float("inf")
		return int(d.UPPER_MULTIPLICITY.value().default('1'))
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
