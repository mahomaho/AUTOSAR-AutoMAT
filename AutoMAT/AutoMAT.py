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
_modified={}
argv=None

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

class ModelList (list):
	def next(self, function, *args, **kwargs):
		return next(x for x in self if function(x, *args, **kwargs))

	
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
	
	def foreach(self, function, *args, **kwargs):
		ret = type(self)()
		for x in self:
			try:
				res = function(self,*args, **kwargs)
#				if hasattr(res,'__iter__'):
				if type(res) == type(self):
					res.extend(res)
				else:
					ret.append(res)
			except:pass
		return ret
	
	def __getattr__(self, name):
		if len(self) == 0:
			return self
		try:
			if callable(getattr(self[0],name)):
				def on_all(*args, **kwargs):
					ret = type(self)()
					for obj in self:
						try:
							res = getattr(obj, name)(*args, **kwargs)
#							if hasattr(res,'__iter__'):
							if type(res) == type(self):
								res.extend(res)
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



def _xml2name(xml):
	if hasattr(xml, 'SHORT_NAME'):
		return xml.SHORT_NAME.value()
	#return xml._element().name().localName().replace('-', '_')
	return xml._element().name().localName().replace('-', '_')

def _parent(parent):
	if parent._ExpandedName is not None:
		return parent
	else:
		return parent._parent

def _cleanup(oc):
	xml = oc.value
	if hasattr(xml, 'SHORT_NAME'):
		typedictionary[xml._ExpandedName.localName()].remove(xml)
		del _parent(xml._parent)._subs[xml.SHORT_NAME.value()]
		for r in xml._refs:
			r._dest = None
		del xml._refs
	elif type(oc) is pyxb.binding.basis.NonElementContent:
		return
	elif not oc.elementDeclaration.isPlural():
		del xml._parent._subs[_xml2name(xml)]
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
	xml._file = parent._file[:]
	if xml._ContentTypeTag is xml._CT_SIMPLE:
		if not elementDeclaration.isPlural():
			parent._subs[elementDeclaration.id()] = xml
		if 'DEST' in xml._AttributeMap.keys():
			dest = autosar.getRef(xml.value())
			if dest is not None:
				dest = dest.pyxb()
				dest._refs.append(xml)
			xml._dest = dest
		return
	elif hasattr(xml, 'SHORT_NAME'):
		typedictionary[xml._ExpandedName.localName()].append(xml)
		xml._refs = []
		name = xml.SHORT_NAME.value()
		prevref = _parent(parent)
		if name in prevref._subs.keys():
			print('Model error: SHORT_NAME is not unique:' + name)
		prevref._subs[name] = xml
	else:
		if not elementDeclaration.isPlural():
			parent._subs[elementDeclaration.id()] = xml
	for oc in xml.orderedContent():
		if type(oc) != pyxb.binding.basis.NonElementContent:
			_setMetadata(oc.value, oc.elementDeclaration, xml)

def _model(xml):
	if xml._ContentTypeTag is xml._CT_SIMPLE:
		if hasattr(xml, 'DEST'):
			return _model_ref(xml)
		return _model_simple(xml)
#	elif xml._ExpandedName is None:
#		return _model_plural(xml)
	else:
		return _model_container(xml)

class _modelbase(object):
	_xml = None
	def __init__(self,xml):
		self._xml = xml
	def __repr__(self):
		return f'{str(self.value())}[{self.type_name()}@{self.abspath()}]'
	def pyxb(self):
		return self._xml
	def parent(self):
		if(self._xml._parent is None):
			return None
		return _model(_parent(self._xml._parent))
	def name(self):
		return _xml2name(self._xml)
	def type_name(self):
		return self._xml._element().name().localName()
	def default(self, value):
		# for handling of invalid values, if empty array, default will return value
		return self
	def __eq__(self,val):
		return self._xml == val._xml
	def references(self):
		return ModelList(_model(x) for x in self._xml._refs)
	def abspath(self):
		names=[]
		
		next = self._xml
		while next._parent is not None:
			if next._ExpandedName is not None:
				if hasattr(next, 'SHORT_NAME'):
					names.append(next.SHORT_NAME.value())
					next = _parent(next._parent)
				else:
					name = _xml2name(next)
					node = getattr(next._parent,name)
					if type(node) is pyxb.binding.content._PluralBinding:
						names.append(f'{name}[{node._PluralBinding__list.index(next)}]')
					else:
						names.append(name)
					next = next._parent
			else:
				names.append(_xml2name(next))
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
	
	def remove(self,undo=None):
		# remove object from model
		oc = next(x for x in self._xml._parent.orderedContent() if x.value == self._xml)
		parent = self._xml._parent
		for f in self._xml._file:
			_modified[f]=True
		_cleanup(oc)
		if undo is not None:
			class Undo():
				_pos = parent.orderedContent().index(oc)
				_xml = _model(parent).abspath()
				_name = oc.elementDeclaration.id()
				_dom = self._xml.toDOM()
				_redo = []
				def redo(self):
					class Redo():
						_xml = self._xml+'/'+self._name
						_redo = []
						def redo(self):
							xml = autosar.getRef(self._xml)
							xml.remove(self.redo)
					self._redo.append(Redo())
					xml = autosar.getRef(self._xml).pyxb()
					e = next(x for x in xml._ElementMap.values() if x.id() == self._name)
					restored = e.elementBinding().typeDefinition().Factory(_dom_node=self._dom, _from_xml=True)
					e.setOrAppend(xml,restored)
					_setMetadata(restored, e, xml)
					return xml
			undo.append(Undo())
		parent.orderedContent().remove(oc)
		if oc.elementDeclaration.isPlural():
			getattr(parent,oc.elementDeclaration.id()).remove(self._xml)
		else:
			setattr(parent,oc.elementDeclaration.id(),None)
	
#	def factory(self, value=None, DEST=None):
#		if value is None:
#			xml = self._xml.Factory()
#		elif 'DEST' in self._xml._AttributeMap.keys():
#			if issubclass(type(value), _modelbase):
#				dest = value._xml
#				val = value.abspath()
#			else:
#				val = value
#				ref = autosar.getRef(value)
#				if ref is not None:
#					dest = ref._xml
#				else:
#					dest = None
#			xml = self._xml.Factory(val)
#			xml._dest = dest
#			if dest is not None:
#				dest._refs.append(xml)
#				if DEST is None:
#					DEST = dest._ExpandedName.localName()
#			if DEST is not None:
#				xml.DEST = DEST
#			else:
#				raise AssertionError('Creating reference object without DEST, required attribute, value:' + val)
#		elif self._xml._ContentTypeTag is self._xml._CT_MIXED:
#			xml = self._xml.Factory()
#			xml.orderedContent().append(pyxb.binding.basis.NonElementContent(value))
#		else:
#			xml = self._xml.Factory(value)
#		xml._file = []
#		xml._refs = []
#		xml._parent = None
#		if xml._ExpandedName is not None or xml._ContentTypeTag == xml._CT_SIMPLE:
#			xml._subs = {}
#		return _model(xml)
	
	def copy(self, to):
		# todo: fix all _refs etc when copying
		source = self._xml
		res = source
		depth = 0
		while source._parent is not None:
			depth = depth + 1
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
		
		import AUTOSAR
		dest = AUTOSAR.CreateFromDOM(res.toDOM(None,None,'AUTOSAR'))
		while depth > 0:
			dest = next(x.value for x in dest.orderedContent() if x.value._ContentTypeTag != "SIMPLE")
			depth = depth - 1
		return _model(dest)
	
	def set_attribute(self,attribute,value):
		setattr(self._xml,attribute, value)
		for f in self._xml._file:
			_modified[f]=True
		return self
	
#	def edit(self):
#		class _edit(object):
#			_xml = None
#			_ElementMaps = None
#			def model(self):
#				if len(self._ElementMaps) == 0:
#					return _model(self._xml)
#				raise AssertionError('Edit is not pointing towards an existing value')
#			def __init__(self,xml,elementmaps = []):
#				self._xml = xml
#				self._ElementMaps = elementmaps
#			def save(self, filename):
#				source = self._xml
#				res = source
#				depth = 0
#				while source._parent is not None:
#					mod = source._parent.Factory()
#					oc=next(x for x in source._parent.orderedContent() if x.value == source)
#					eb = next(x for x in mod._ElementMap.values() if x.id() == oc.elementDeclaration.id())
#					eb.setOrAppend(mod,res)
#					try:
#						eb = next(x for x in mod._ElementMap.values() if x.id() == 'SHORT_NAME')
#						eb.setOrAppend(mod,source._parent.SHORT_NAME.value())
#					except: pass
#					res = mod
#					source = source._parent				
#				bds=pyxb.utils.domutils.BindingDOMSupport()
#				from pyxb.namespace.builtin import XMLSchema_instance as xsi
#				from pyxb.namespace import XMLNamespaces as xmlns
#				bds.declareNamespace(xsi)
#				
#				dom= res.toDOM(bds,None,'AUTOSAR')
#				bds.addAttribute(dom.documentElement, xsi.createExpandedName('schemaLocation'), "http://autosar.org/schema/r4.0 AUTOSAR_4-2-2.xsd")
#				dom.documentElement.setAttributeNS(xmlns.uri(), 'xmlns:xsi', xsi.uri())
#				xml=dom.toprettyxml('  ', '\n', encoding="utf-8")
#				import re
#				xml = re.sub(b'\<([a-zA-Z0-9]+)\s*/\>',b'<\g<1>></\g<1>>',xml)
#				with open(filename,"wb") as f:
#					f.write(xml)
#			
#			def remove(self,undo=None):
#				if len(self._ElementMaps) > 0:
#					raise AssertionError('removing nonexisting content')
#				if self._xml._ExpandedName is None:
#					raise AssertionError('cannot remove element')
#				# remove object from model
#				oc = next(x for x in self._xml._parent.orderedContent() if x.value == self._xml)
#				parent = self._xml._parent
#				_cleanup(oc)
#				if undo:
#					class Undo:
#						_oc = oc
#						_pos = parent.orderedContent().index(oc)
#						_xml = _model(self._xml).abspath()
#						def redo(self):
#							xml = autosar.getRef(self._xml)
#							xml.edit().set(xml)
#				parent.orderedContent().remove(oc)
#				if oc.elementDeclaration.isPlural():
#					getattr(parent,oc.elementDeclaration.id()).remove(self._xml)
#				else:
#					getattr(parent,oc.elementDeclaration.id()).reset()
#				self._ElementMaps.append(oc.elementDeclaration)
#				self._xml = parent
#				return self
#			
#			def factory(self, value=None, DEST=None):
#				if len(self._ElementMaps) > 0:
#					m = self._ElementMaps[0].elementBinding().typeDefinition()
#				else:
#					m = self._xml
#				if value is None:
#					xml = m.Factory()
#				elif 'DEST' in m._AttributeMap.keys():
#					if issubclass(type(value), _modelbase):
#						dest = value._xml
#						val = value.abspath()
#					else:
#						val = value
#						ref = autosar.getRef(value)
#						if ref is not None:
#							dest = ref._xml
#						else:
#							dest = None
#					xml = m.Factory(val)
#					xml._dest = dest
#					if dest is not None:
#						dest._refs.append(xml)
#						if DEST is None:
#							DEST = dest._ExpandedName.localName()
#					if DEST is not None:
#						xml.DEST = DEST
#					else:
#						raise AssertionError('Creating reference object without DEST, required attribute, value:' + val)
#				elif m._ContentTypeTag is m._CT_MIXED:
#					xml = m.Factory()
#					xml.orderedContent().append(pyxb.binding.basis.NonElementContent(value))
#				else:
#					xml = m.Factory(value)
#				xml._file = []
#				xml._refs = []
#				xml._parent = None
#				if xml._ExpandedName is not None or xml._ContentTypeTag == xml._CT_SIMPLE:
#					xml._subs = {}
#				return _model(xml)
#			
#			def copy(self):
#				# todo: fix all _refs etc when copying
#				source = self._xml
#				res = source
#				depth = 0
#				while source._parent is not None:
#					depth = depth + 1
#					mod = source._parent.Factory()
#					oc=next(x for x in source._parent.orderedContent() if x.value == source)
#					eb = next(x for x in mod._ElementMap.values() if x.id() == oc.elementDeclaration.id())
#					eb.setOrAppend(mod,res)
#					try:
#						eb = next(x for x in mod._ElementMap.values() if x.id() == 'SHORT_NAME')
#						eb.setOrAppend(mod,source._parent.SHORT_NAME.value())
#					except: pass
#					res = mod
#					source = source._parent				
#				
#				import AUTOSAR
#				dest = AUTOSAR.CreateFromDOM(res.toDOM(None,None,'AUTOSAR'))
#				while depth > 0:
#					dest = next(x.value for x in dest.orderedContent() if x.value._ContentTypeTag != "SIMPLE")
#					depth = depth - 1
#				return _model(dest)
#			
#			def set_attribute(self,attribute,value):
#				setattr(self._xml,attribute, value)
#				return self
#			
#			def set(self, value=None,shortName=None,DEST=None):
#				if len(self._ElementMaps) == 0:
#					# references
#					if _xml2name(self._xml) == 'SHORT_NAME':
#						# changing name, update _subs container
#						if value in self._xml._parent._parent._parent._subs.keys():
#							raise AssertionError('Shortname not unique')
#						del self._xml._parent._parent._parent._subs[self._xml.value()]
#						self._xml._setValue(value)
#						if value in self._xml._parent._parent._parent._subs.keys():
#							print('error: SHORT_NAME is not unique: ' + value)
#						self._xml._parent._parent._parent._subs[value] = self._xml._parent
#						return self
#					if not issubclass(type(value), _modelbase):
#						if self._xml._ContentTypeTag == self._xml._CT_MIXED:
#							remove = list(oc for oc in self._xml.orderedContent() if type(oc) == pyxb.binding.basis.NonElementContent)
#							for r in remove:
#								self._xml.orderedContent().remove(r)
#							self._xml.orderedContent().append(pyxb.binding.basis.NonElementContent(value))
#							return self
#						elif self._xml._ContentTypeTag == self._xml._CT_SIMPLE:
#							self._xml._setValue(value)
#							return self
#						else:
#							raise AssertionError('cannot set a non element type object to this element')
#					self.remove()
#				if shortName is not None:
#					#ensure that shortName validates
#					self.SHORT_NAME._ElementMaps[-1].elementBinding().compatibleValue(shortName)
#				if value is not None and self._ElementMaps[-1].elementBinding().typeDefinition()._ContentTypeTag != 'MIXED' :
#					# validate arguments before creating new containers
#					self._ElementMaps[-1].elementBinding().compatibleValue(value)
#				while len(self._ElementMaps) > 1:
#					edit = _edit(self._xml,[self._ElementMaps[0]]).set()
#					self._ElementMaps.pop(0)
#					self._xml = edit._xml
#				# one level remains, fix that
#				if not self._ElementMaps[0].isPlural() and getattr(self._xml, self._ElementMaps[0].id()) is not None:
#					# value exists, update elementmaps and call set again
#					self._xml = getattr(self._xml, self._ElementMaps[0].id())
#					self._ElementMaps = []
#					self.set(value)
#					return self
#				if value is not None and issubclass(type(value), _modelbase) and 'DEST' not in self._ElementMaps[0].elementBinding().typeDefinition()._AttributeMap.keys():
#					x = value._xml
#				else:
#					x = self.factory(value, DEST=DEST)._xml
#					
#				self._ElementMaps[0].setOrAppend(self._xml, x)
#				x._parent = self._xml
#				parent = _model(x).parent()._xml
#				if parent is not None:
#					subs = parent._subs
#				else:
#					# dummy subs to make the code compile
#					subs = {}
#				if x._ContentTypeTag is not x._CT_ELEMENT_ONLY or x._ExpandedName is not None:
#					if hasattr(x, 'SHORT_NAME'):
#						if x.SHORT_NAME is None:
#							# add SHORT_NAME to x
#							if shortName is None:
#								shortName = self._ElementMaps[0].id()
#							_edit(x).SHORT_NAME.set(shortName)
#						name = x.SHORT_NAME.value()
#						if name in parent._subs:
#							print('Model error: SHORT_NAME is not unique:' + name)
#						subs[name] = x
#						subs = x._subs
#					else:
#						if not self._ElementMaps[0].isPlural():
#							# set subs in parent if parent exists
#							subs[self._ElementMaps[0].id()] = x
#						subs = x._subs
#				for e in x._ElementMap.values():
#					if e.isPlural():
#						subs[e.id()+'s']=getattr(x,e.id())
#				self._xml = x
#				self._ElementMaps = []
#				return self
#
#			def __dir__(self):
#				if len(self._ElementMaps) == 0:
#					ret = ['remove','set','copy','save','factory']
#					if len(self._xml._AttributeMap) > 0:
#						ret.append('set_attribute')
#					em = self._xml._ElementMap.values()
#				else:
#					ret = ['set','factory']
#					em = self._ElementMaps[-1].elementBinding().typeDefinition()._ElementMap.values()
#				for e in em:
#					if e.elementBinding().typeDefinition()._ExpandedName is None and e.elementBinding().typeDefinition()._ContentTypeTag is e.elementBinding().typeDefinition()._CT_ELEMENT_ONLY:
#						for ee in e.elementBinding().typeDefinition()._ElementMap.values():
#							ret.append(ee.id()+'s')
#					else:
#						if e.isPlural():
#							ret.append(e.id()+'s')
#						else:
#							ret.append(e.id())
#				return ret
#			def __getattr__(self, nam):
#				if len(self._ElementMaps) == 0:
#					em = self._xml._ElementMap.values()
#				else:
#					em = self._ElementMaps[-1].elementBinding().typeDefinition()._ElementMap.values()
#				for e in em:
#					if e.elementBinding().typeDefinition()._ExpandedName is None and e.elementBinding().typeDefinition()._ContentTypeTag is e.elementBinding().typeDefinition()._CT_ELEMENT_ONLY:
#						for ee in e.elementBinding().typeDefinition()._ElementMap.values():
#							if nam == ee.id()+'s':
#								if len(self._ElementMaps) == 0 and getattr(self._xml, e.id()) is not None:
#									return _edit(getattr(self._xml, e.id()),[ee])
#								else:
#									return _edit(self._xml,self._ElementMaps+[e,ee])
#					else:
#						if e.isPlural():
#							if e.id()+'s' == nam:
#								return _edit(self._xml,self._ElementMaps+[e])
#						elif e.id() == nam:
#							if len(self._ElementMaps) == 0 and getattr(self._xml, e.id()) is not None:
#								return _edit(getattr(self._xml, e.id()))
#							else:
#								return _edit(self._xml,self._ElementMaps+[e])
#				raise AttributeError
#		
#		return _edit(self.pyxb())
	
class _model_simple(_modelbase):
	def __dir__(self):
		return [x for x in itertools.chain(_model_simple.__dict__.keys(), _modelbase.__dict__.keys()) if not x.startswith('_')]
	def value(self):
		try:
			return self.pyxb().value()
		except:
			return ModelList()
	def set(self, value,undo=None,**kwargs):
		if not set(kwargs.keys()).issubset(self._xml._AttributeMap.keys()):
			raise AssertionError('argument not an attribute to node.')
		self._xml._CompatibleValue(value)
		if undo is not None:
			class Undo():
				_xml = None
				_dom = None
				_redo = None
				def __init__(self, model):
					self._xml = model.abspath()
					self._dom = model.pyxb().toDOM()
					self._redo = []
				def redo(self):
					xml = autosar.getRef(self._xml).pyxb()
					self._redo.append(Undo(_model(xml)))
					xml.reset()
					xml.__init__(_dom_node=self._dom)
					for f in xml._file:
						_modified[f]=True
					return xml
			undo.append(Undo(self))
		if self._xml._element().name().localName() == 'SHORT-NAME':
			# changing name, update _subs container
			if value in self._xml._parent._parent._parent._subs.keys():
				raise AssertionError('Shortname not unique')
			del self._xml._parent._parent._parent._subs[self._xml.value()]
			self._xml._parent._parent._parent._subs[value] = self._xml._parent
		for attr, val in kwargs.items():
			self.set_attribute(attr, val)
		for f in self._xml._file:
			_modified[f]=True
		self._xml._setValue(value)
		return self

class _model_ref(_model_simple):
	def __dir__(self):
		return [x for x in itertools.chain(type(self).__dict__.keys(), _model_simple.__dict__.keys(), _modelbase.__dict__.keys()) if not x.startswith('_')]
	def dest(self):
		if self.pyxb()._dest is None:
			return ModelList()
		return _model(self.pyxb()._dest)
	def set(self, value,**kwargs):
		if issubclass(type(value), _modelbase):
			newval = value.abspath()
			newdest = value._xml
		else:
			newval = value
			newdest = autosar.getRef(value)
			if newdest is not None:
				newdest = newdest.pyxb()
		if 'DEST' in kwargs.keys():
			if newdest is not None and kwargs['DEST'] != newdest._ExpandedName.localName():
				raise AssertionError('Invalid DEST')
		else:
			if newdest is None:
				raise AssertionError('Missing DEST for non present destination')
			else:
				kwargs['DEST'] = newdest._ExpandedName.localName()
		_model_simple.set(self, newval, **kwargs)
		# remove old dest
		if self._xml._dest is not None:
			self._xml._dest._refs.remove(self._xml)
			self._xml._dest = None
		if newdest is not None:
			newdest._refs.append(self._xml)
			self._dest = newdest
		return self

class _model_container(_modelbase):
	def value(self): # get mixed data
		return pyxb.binding.datatypes.string(next((x.value for x in self._xml.orderedContent() if type(x) == pyxb.binding.basis.NonElementContent), ''))
	def set(self, value=None,undo=None,**kwargs):
		#todo validate all before starting to change things
		if undo is not None:
			class Undo():
				_xml = None
				_dom = None
				_redo = None
				def __init__(self, model):
					self._xml = model.abspath()
					self._dom = model.pyxb().toDOM()
					self._redo = []
				def redo(self):
					xml = autosar.getRef(self._xml).pyxb()
					self._redo.append(Undo(_model(xml)))
					for oc in xml.orderedContent():
						_cleanup(oc)
					xml.reset()
					xml.__init__(_dom_node=self._dom)
					for oc in xml.orderedContent():
						if type(oc) is not pyxb.binding.basis.NonElementContent:
							_setMetadata(oc.value, oc.elementDeclaration, xml)
					return xml
			undo.append(Undo())				
		for f in self._xml._file:
			_modified[f]=True
		if value is not None:
			if self._xml._ContentTypeTag == self._xml._CT_MIXED:
				remove = list(oc for oc in self._xml.orderedContent() if type(oc) is pyxb.binding.basis.NonElementContent)
				for r in remove:
					self._xml.orderedContent().remove(r)
				self._xml.orderedContent().append(pyxb.binding.basis.NonElementContent(value))
			else:
				raise AssertionError('cannot set a non element type object to this element')
		for name, val in kwargs.items():
			if name in self._xml._AttributeMap.keys():
				self.set_attribute(name, val)
			elif name in self._xml._subs.keys():
				getattr(self, name).set(val)
			else:
				self.create(name, val)
		return self

	def create(self, name, value=None, **kwargs):
		e = next(x for x in self._xml._ElementMap.values() if x.id() == name)
		if value is None:
			obj = e.elementBinding().typeDefinition().Factory()
		else:
			obj = e.elementBinding().typeDefinition().Factory(value)
		obj._parent = self._xml
		obj._subs = OrderedDict()
		obj._file = self._xml._file[:]
		if hasattr(obj, 'SHORT_NAME'):
			obj._refs = []
			if 'SHORT_NAME' not in kwargs.keys():
				kwargs['SHORT_NAME'] = name
			if kwargs['SHORT_NAME'] in _parent(self._xml)._subs.keys():
				raise AssertionError('SHORT_NAME is not unique')
			_model(obj).create('SHORT_NAME', kwargs['SHORT_NAME'])
			_parent(self._xml)._subs[kwargs['SHORT_NAME']] = obj
			del kwargs['SHORT_NAME']
			typedictionary[obj._ExpandedName.localName()].append(obj)
		if e.isPlural():
			e.append(self._xml, obj)
		else:
			if name in self._xml._subs.keys():
				raise AssertionError('Trying to create an already existing node')
			e.set(self._xml, obj)
			self._xml._subs[name] = obj
		ret = _model(obj)
		if len(kwargs) > 0:
			# use the set function to set eventual attributes and properties
			ret.set(value, **kwargs)
		for f in self._xml._file:
			_modified[f]=True
		return ret
	def conf(self):
		return _model_conf(self.pyxb(), self.DEFINITION_REF.pyxb()._dest)
	def __dir__(self):
		ret=list(x for x in itertools.chain(type(self).__dict__.keys(), _modelbase.__dict__.keys()) if not x.startswith('_') and x not in ['value','conf','set'])
		ret.extend(self._xml._subs.keys())
		if self._xml._ContentTypeTag == self._xml._CT_MIXED:
			ret.extend(('value','set'))
		elif hasattr(self._xml, 'DEFINITION_REF'):
			ret.append('conf')
		for e in self._xml._ElementMap.values():
			if e.isPlural() or e.id() not in ret:
				if e.isPlural():
					ret.append(e.id())
				ret.append('create_'+e.id())
		return ret
	def __getattr__(self,name):
		if name in self._xml._subs.keys():
			return _model(self._xml._subs[name])
		elif hasattr(self._xml, name) and type(getattr(self._xml, name)) is pyxb.binding.content._PluralBinding:
			return ModelList(_model(x) for x in getattr(self._xml, name))
		elif name.startswith('create_') and hasattr(self._xml, name[7:]) and (getattr(self._xml, name[7:]) is None or type(getattr(self._xml, name[7:])) is pyxb.binding.content._PluralBinding):
			return lambda **kwargs : self.create(name[7:], **kwargs)
		raise AttributeError


def _model_conf(model,_def):
	#todo typecheck
#	if hasattr(AUTOSAR.ECUC_DEFINITION_ELEMENT__SUBTYPES_ENUM, type(_def).__name__):
	if type(_def).__name__ in _modelbase_conf._supported_parap_types:
		return globals()['_model_conf_'+type(_def).__name__](model,_def)
	raise AssertionError('conf type '+type(_def).__name__+' not supported')

class _editable_conf(object):
	_def = None
	_conf = None
	_depth = None
	def __init__(self,_conf, _def, depth=0):
		self._conf = _conf
		self._def = _def
		self._depth = depth
	def __dir__(self):
		if self._depth == 0:
			ret=['set','remove','factory','copy']
		else:
			ret=['set','factory']
		for name,d in ((x,val) for x, val in self._def._subs.items() if type(val).__name__ in _modelbase_conf._supported_parap_types):
			if  _modelbase_conf._upperMultiplicity(d) == 1:
				ret.append(name)
			else:
				ret.append(name+'s')
		return ret
	def __getattr__(self, name):
		for key,d in ((x,val) for x, val in self._def._subs.items() if type(val).__name__ in _modelbase_conf._supported_parap_types):
			if  _modelbase_conf._upperMultiplicity(d) == 1 and key == name: 
				if self._depth == 0:
					try:
						conf = next(x._parent for x in d._refs if x._parent._parent._parent == self._conf)
						return _editable_conf(conf,d)
					except:pass
				return _editable_conf(self._conf,d,self._depth+1)
			elif key+'s' == name:
				return _editable_conf(self._conf,d,self._depth+1)
		raise AttributeError
	def remove(self):
		if self._depth == 0:
			newconf = self._conf._parent._parent
			# do restet
			_model(self._conf).edit().remove()
			self._conf = newconf
			self._depth = 1
			return self
		raise AttributeError
	def set(self, val=None, shortName=None, DEST=None):
		if self._depth == 1:
			conf = _model_conf(self._conf, self._def)
			if shortName is None:
				shortName = self._def.SHORT_NAME.value()
			conf.create(shortName=shortName)
			self._conf = conf._conf
			self._depth = 0
		elif self._depth > 1:
			raise AssertionError('cannot create conf when parent is missing')
		if issubclass(type(val), _modelbase_conf):
			self._conf = _model(self._conf).edit().set(val.config(),DEST=DEST)._xml
			self._depth = 0
		else:
			_model_conf(self._conf, self._def)._set(val,DEST=DEST)
		return self
				
	def copy(self):
		if self._depth != 0:
			raise AssertionError('config not exists on this level')
		return _model_conf(_model(self._conf).edit().copy()._xml, self._def)

class _modelbase_conf(object):
	_supported_parap_types = ['ECUC_SYMBOLIC_NAME_REFERENCE_DEF','ECUC_CHOICE_REFERENCE_DEF','ECUC_BOOLEAN_PARAM_DEF','ECUC_INTEGER_PARAM_DEF','ECUC_FLOAT_PARAM_DEF','ECUC_ENUMERATION_PARAM_DEF','ECUC_PARAM_CONF_CONTAINER_DEF','ECUC_CHOICE_CONTAINER_DEF','ECUC_MODULE_DEF','ECUC_REFERENCE_DEF','ECUC_FOREIGN_REFERENCE_DEF','ECUC_STRING_PARAM_DEF']
	_confcontainer=None
	_def = None
	_conf = None
	def __init__(self,model,_def):
		self._conf = model
		self._def = _def
		
	def definition(self):
		if self._def is None:
			raise AttributeError
		return _model(self._def)
	def default(self, value):
		return self
	def __eq__(self,val):
		return self._conf == val._conf
	def _get_module(self):
		conf = self._conf
		from AUTOSAR import ECUC_MODULE_CONFIGURATION_VALUES
		while type(conf) is not ECUC_MODULE_CONFIGURATION_VALUES:
			conf = conf._parent
		return _model_conf(conf, conf.DEFINITION_REF._dest)
	def config(self):
		if self._conf is None:
			raise AttributeError
		return _model(self._conf)
	def type_name(self):
		self.definition().SHORT_NAME.value()
	def _set(self,value=None, DEST=None):
		# function overridden in subclasses, default function only accept None and does nothing
		if value is not None:
			raise AssertionError('basetype cannot set a value')
		return self
	def _create(self,shortName=None):
		value = getattr(_model(self._conf).edit(), self._confcontainer).set(shortName=shortName)
		self._conf = value._xml
		# set default value
		try:
			value.set(self._def.DEFAULT_VALUE.value())
		except:pass
		value.DEFINITION_REF.set(_model(self._def))
		return self
	@staticmethod
	def _upperMultiplicity(definition):
		if not hasattr(definition, 'UPPER_MULTIPLICITY'):
			return 1
		d= _model(definition)
		if _str2bool(d.UPPER_MULTIPLICITY_INFINITE.value().default('false')):
			return float("inf")
		return int(d.UPPER_MULTIPLICITY.value().default('1'))
	def __dir__(self):
		ret=['definition','config','edit']
		for name,val in self._def._subs.items():					
			if type(val).__name__ in _modelbase_conf._supported_parap_types:
				for conf in val._refs:
					if conf._parent._parent._parent is self._conf:
						#found
						if _modelbase_conf._upperMultiplicity(val) == 1:
							ret.append(name)
						else:
							ret.append(name+'s')
						break
		return ret
	
	def __repr__(self):
		if hasattr(self, 'value'):
			return f'{self.value()}[{self.definition().abspath()}]'
		else:
			return f'[{self.definition().abspath()}]'
	def __getattr__(self, name):
		if name in self._def._subs and _modelbase_conf._upperMultiplicity(self._def._subs[name]) == 1:
			p = self._def._subs[name]
			# found
			try:
				conf = next(x._parent for x in p._refs if x._parent._parent._parent == self._conf)
				return _model_conf(conf,p)
			except:
				return ModelList()
		elif name[-1] == 's' and name[:-1] in self._def._subs and _modelbase_conf._upperMultiplicity(self._def._subs[name[:-1]]) > 1:
			p = self._def._subs[name[:-1]]
			# found
			conf = ModelList(_model_conf(x._parent,p) for x in p._refs if x._parent._parent._parent == self._conf)
			return conf
		else:
			raise AttributeError

	def edit(self):
		return _editable_conf(self._conf, self._def)

class _model_conf_ECUC_MODULE_DEF(_modelbase_conf):
	_confcontainer='ECUC_MODULE_CONFIGURATION_VALUESs'

class _model_conf_ECUC_CHOICE_CONTAINER_DEF(_modelbase_conf):
	_confcontainer='ECUC_CONTAINER_VALUEs'

class _model_conf_ECUC_PARAM_CONF_CONTAINER_DEF(_modelbase_conf):
	_confcontainer='ECUC_CONTAINER_VALUEs'
	def SymbolicName(self):
		mod = self._get_module()
		if _modelbase_conf._upperMultiplicity(mod.definition().REFINED_MODULE_DEF_REF.dest().pyxb()) > 1:
			bswimpl = mod.config().MODULE_DESCRIPTION_REF.dest()
			name = mod.definition().SHORT_NAME.value() + '_' + bswimpl.VENDOR_ID.value().default('') + '_' + bswimpl.VENDOR_API_INFIX.value().default('') + 'Conf_'+ self._def.SHORT_NAME.value() + '_' + self._conf.SHORT_NAME.value()
		else:
			name = mod.definition().SHORT_NAME.value() + 'Conf_' + self._def.SHORT_NAME.value() + '_' + self._conf.SHORT_NAME.value()
		symbolic = next((val  for name, val in self._def._subs.items() if type(val) is not pyxb.binding.content._PluralBinding and 'SYMBOLIC_NAME_VALUE' in val._subs.keys() and _model(val._subs['SYMBOLIC_NAME_VALUE']).value().lower() in ('true','1')), None)
		if symbolic is None:
			raise AssertionError('No symbolic value for element')
		return (name,getattr(self,symbolic.SHORT_NAME.value()).value().default(''))
		
		

class _model_conf_ECUC_BOOLEAN_PARAM_DEF(_modelbase_conf):
	_confcontainer='ECUC_NUMERICAL_PARAM_VALUEs'
	def __dir__(self):
		ret=list(x for x in itertools.chain(type(self).__dict__.keys(),_modelbase_conf.__dict__.keys()) if x[0] != '_')
		return ret
	def isTrue(self):
		try:
			if _str2bool(self.config().VALUE.value()):
				return True
		except:pass
		return False
	def isFalse(self):
		try:
			if not _str2bool(self.config().VALUE.value()):
				return True
		except:pass
		return False
	def value(self):
		try:
			return pyxb.binding.datatypes.boolean(_str2bool(self.config().VALUE.value()))
		except:
			return ModelList()
	def _set(self, value, DEST=None):
		self.config().edit().VALUE.set(str(int(value)))
	def __getattr__(self, name):
		raise AttributeError

class _model_conf_ECUC_INTEGER_PARAM_DEF(_modelbase_conf):
	_confcontainer='ECUC_NUMERICAL_PARAM_VALUEs'
	def __dir__(self):
		ret=list(x for x in itertools.chain(type(self).__dict__.keys(),_modelbase_conf.__dict__.keys()) if x[0] != '_')
		return ret
	def value(self):
		try:
			return pyxb.binding.datatypes.int(int(self.config().VALUE.value(),0))
		except:
			return ModelList()
	def _set(self, value, DEST=None):
		self.config().edit().VALUE.set(str(value))
	def __getattr__(self, name):
		raise AttributeError

class _model_conf_ECUC_ENUMERATION_PARAM_DEF(_modelbase_conf):
	_confcontainer='ECUC_TEXTUAL_PARAM_VALUEs'
	def __dir__(self):
		ret=list(x for x in itertools.chain(type(self).__dict__.keys(),_modelbase_conf.__dict__.keys()) if x[0] != '_')
		ret.extend('is' + x for x in self.definition().LITERALS.ECUC_ENUMERATION_LITERAL_DEFs.SHORT_NAME.value())
		return ret
	def value(self):
		try:
			return pyxb.binding.datatypes.string(self._conf.VALUE.value())
		except:
			return ModelList()
	def _set(self, value, DEST=None):
		self.config().edit().VALUE.set(value)
	def __getattr__(self, name):
		if name.startswith('is') and name[2:] in self.definition().LITERALS.ECUC_ENUMERATION_LITERAL_DEFs.SHORT_NAME.value():
			def test_val():
				try:
					return self.config().VALUE.value() == name[2:]
				except:
					return False
			return test_val
		raise AttributeError

class _model_conf_ECUC_STRING_PARAM_DEF(_modelbase_conf):
	_confcontainer='ECUC_TEXTUAL_PARAM_VALUEs'
	def __dir__(self):
		ret=list(x for x in itertools.chain(type(self).__dict__.keys(),_modelbase_conf.__dict__.keys()) if x[0] != '_')
		return ret
	def value(self):
		try:
			return pyxb.binding.datatypes.string(self._conf.VALUE.value())
		except:
			return ModelList()
	def _set(self, value, DEST=None):
		self.config().edit().VALUE.set(value)
	def __getattr__(self, name):
		raise AttributeError

class _model_conf_ECUC_FLOAT_PARAM_DEF(_modelbase_conf):
	_confcontainer='ECUC_NUMERICAL_PARAM_VALUEs'
	def __dir__(self):
		ret=list(x for x in itertools.chain(type(self).__dict__.keys(),_modelbase_conf.__dict__.keys()) if x[0] != '_')
		return ret
	def value(self):
		try:
			return pyxb.binding.datatypes.float(float(self._conf.VALUE.value()))
		except:
			return ModelList()
	def _set(self, value, DEST=None):
		self.config().edit().VALUE.set(str(value))
	def __getattr__(self, name):
		raise AttributeError

class _model_conf_ECUC_REFERENCE_DEF(_modelbase_conf):
	_confcontainer='ECUC_REFERENCE_VALUEs'
	def __dir__(self):
		ret=list(x for x in itertools.chain(type(self).__dict__.keys(),_modelbase_conf.__dict__.keys()) if x[0] != '_')
		return ret
	def value(self):
		try:
			return self._conf.VALUE_REF.value()
		except:
			return ModelList()
	def dest(self):
		return self.config().VALUE_REF.dest()
	def _set(self, value, DEST=None):
		if issubclass(type(value), str):
			val = value
		else:
			if issubclass(type(value), _modelbase_conf):
				val = value.config()
			elif issubclass(type(value), _modelbase):
				val = value
			else:
				raise AssertionError('unsupported type')
			# validate that target type is correct 
		self.config().edit().VALUE_REF.set(val, DEST=DEST)
class _model_conf_ECUC_FOREIGN_REFERENCE_DEF(_model_conf_ECUC_REFERENCE_DEF):
	pass
class _model_conf_ECUC_CHOICE_REFERENCE_DEF(_model_conf_ECUC_REFERENCE_DEF):
	pass
class _model_conf_ECUC_SYMBOLIC_NAME_REFERENCE_DEF(_model_conf_ECUC_REFERENCE_DEF):
	pass