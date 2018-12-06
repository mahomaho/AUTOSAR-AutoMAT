import pyxb
from collections import defaultdict

autosar=None
typedictionary=None

def _str2bool(v):
	v = v.lower()
	if v in ('true', '1'):
		return True
	elif v in ('false', '0'):
		return False
	raise ValueError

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
		ret = ModelList.__dict__.keys() + dir(list)
		for x in self:
	 		ret.extend(dir(x))
		return list(set(ret))

# add an operator default to pyxb.binding.basis.simpleTypeDefinition returning the object unmodified for fault handling
def _default(self, val):
	return self
pyxb.binding.basis.simpleTypeDefinition.default = _default

def _xml2name(xml):
	if hasattr(xml, 'SHORT_NAME') and xml.SHORT_NAME is not None:
		return xml.SHORT_NAME.value()
	#return xml._element().name().localName().replace('-', '_')
	return xml._diagnosticName().split('}')[1].replace('-', '_')


def _model(xml):
	if xml._ContentTypeTag == xml._CT_SIMPLE:
		if hasattr(xml, 'DEST'):
			return _model_ref(xml)
		return _model_simple(xml)
	else:
		return _model_container(xml)

class _modelbase(object):
	_xml = None
	def __init__(self,xml):
		self._xml = xml
	def pyxb(self):
		return self._xml
	def parent(self):
		if self._xml._parent is None:
			return None
		if self._xml._parent._ExpandedName is not None:
			parent = self._xml._parent
		else:
			parent = self._xml._parent._parent
		return _model(parent)
	def name(self):
		return _xml2name(self._xml)
	def default(self, value):
		# for handling of invalid values, if empty array, default will return value
		return self
	def __eq__(self,val):
		return self._xml == val._xml
	def references(self):
		return ModelList(_model(x) for x in self._xml._refs)
	def abspath(self):
		names=[]
		next = self
		while(next.pyxb()._parent is not None):
			names.append(next.name())
			next = next.parent()
		return '/'+'/'.join(reversed(names))
	def _cleanup(self):
		if self._xml._ExpandedName is not None or self._xml._ContentTypeTag == self._xml._CT_SIMPLE:
			self.parent()._xml._subs[self.name()].remove(self._xml)
			if len(self.parent()._xml._subs[self.name()]) == 0:
				del self.parent()._xml._subs[self.name()]
		for r in self._xml._refs:
			r._dest = None
		del self._xml._refs
		#del self._xml._parent
		del self._xml._file
		for oc in self._xml.orderedContent():
			if type(oc) != pyxb.binding.basis.NonElementContent:
				_model(oc.value)._cleanup()
			
	def edit(self):
		class _edit(object):
			_xml = None
			_ElementMaps = None
			def __init__(self,xml,elementmaps = []):
				self._xml = xml
				self._ElementMaps = elementmaps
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
				xml=dom.toprettyxml('  ', '\n', None)
				import re
				xml = re.sub('\<([a-zA-Z0-9]+)\s*/\>','<\g<1>></\g<1>>',xml)
				with open(filename,"w+") as f:
					f.write(xml)
			
			def remove(self):
				if len(self._ElementMaps) > 0:
					raise AssertionError('removing nonexisting content')
				if self._xml._ExpandedName is None:
					raise AssertionError('cannot remove element')
				_model(self._xml)._cleanup()
				# remove object from model
				oc = next(x for x in self._xml._parent.orderedContent() if x.value == self._xml)
				self._xml._parent.orderedContent().remove(oc)
				if oc.elementDeclaration.isPlural():
					getattr(self._xml._parent,oc.elementDeclaration.id()).remove(self._xml)
				else:
					getattr(self._xml._parent,oc.elementDeclaration.id()).reset()
				self._ElementMaps.append(oc.elementDeclaration)
				self._xml = self._xml._parent
				return self
			
			def factory(self, value=None, DEST=None):
				if len(self._ElementMaps) > 0:
					m = self._ElementMaps[0].elementBinding().typeDefinition()
				else:
					m = self._xml
				if value is None:
					xml = m.Factory()
				elif 'DEST' in m._AttributeMap.keys():
					if issubclass(type(value), _modelbase):
						dest = value._xml
						val = value.abspath()
					else:
						val = value
						ref = autosar.getRef(value)
						if ref is not None:
							dest = ref._xml
						else:
							dest = None
					xml = m.Factory(val)
					xml._dest = dest
					if dest is not None:
						dest._refs.append(xml)
						if DEST is None:
							DEST = dest._ExpandedName.localName()
					if DEST is not None:
						xml.DEST = DEST
					else:
						raise AssertionError('Creating reference object without DEST, required attribute')
				else:
					xml = m.Factory(value)
				xml._file = []
				xml._refs = []
				xml._parent = None
				if xml._ExpandedName is not None or xml._ContentTypeTag == xml._CT_SIMPLE:
					xml._subs = defaultdict(list)
				return _model(xml)
			
			def copy(self):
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
				return self
			
			def set(self, value=None,shortName=None,DEST=None):
				if len(self._ElementMaps) == 0:
					# references
					if 'DEST' in self._xml._AttributeMap.keys():
						# remove old dest
						if hasattr(self._xml, '_dest') and self._xml._dest is not None:
							self._xml._dest._refs.remove(self._xml)
							self._xml._dest = None
						if issubclass(type(value), _modelbase):
							newval = value.abspath()
							newdest = value._xml
						else:
							newval = value
							newdest = autosar.getRef(value)._xml
						self._xml._setValue(newval)
						self._xml._dest = newdest
						if DEST is not None:
							self._xml.DEST = DEST
						if newdest is not None:
							newdest._refs.append(self._xml)
							if DEST is None and newdest._ExpandedName is not None:
								self._xml.DEST = newdest._ExpandedName.localName()
						return self
					if _xml2name(self._xml) == 'SHORT_NAME':
						# changing name, update _subs container
						self._xml._parent._parent._parent._subs[self._xml.value()].remove(self._xml._parent)
						if len(self._xml._parent._parent._parent._subs[self._xml.value()]) == 0:
							# remove sub type since no more exists with this name
							del self._xml._parent._parent._parent._subs[self._xml.value()]
						self._xml._setValue(value)
						self._xml._parent._parent._parent._subs[value].append(self._xml._parent)
						return self
					if not issubclass(type(value), _modelbase):
						if self._xml._ContentTypeTag == self._xml._CT_MIXED:
							remove = list(oc for oc in self._xml.orderedContent() if type(oc) == pyxb.binding.basis.NonElementContent)
							for r in remove:
								self._xml.orderedContent().remove(r)
							self._xml.orderedContent().append(pyxb.binding.basis.NonElementContent(value))
							return self
						elif self._xml._ContentTypeTag == self._xml._CT_SIMPLE:
							self._xml._setValue(value)
							return self
						else:
							raise AssertionError('cannot set a non element type object to this element')
					self.remove()
				while len(self._ElementMaps) > 1:
					edit = _edit(self._xml,[self._ElementMaps[0]]).set()
					self._ElementMaps.pop(0)
					self._xml = edit._xml
				# one level remains, fix that
				if self._ElementMaps[0].id() == 'SHORT_NAME' and self._xml.SHORT_NAME is not None:
					# shortname is autocreated, set it and call set again
					self._xml = self._xml.SHORT_NAME
					self._ElementMaps = []
					return self.set(value)
				if value is not None and issubclass(type(value), _modelbase) and 'DEST' not in self._ElementMaps[0].elementBinding().typeDefinition()._AttributeMap.keys():
					x = value._xml
				else:
					x = self.factory(value, DEST=DEST)._xml
					
				self._ElementMaps[0].setOrAppend(self._xml, x)
				x._parent = self._xml
				if x._ExpandedName is not None or x._ContentTypeTag == x._CT_SIMPLE:
					if hasattr(x, 'SHORT_NAME') and x.SHORT_NAME is None:
						# add SHORT_NAME to x
						if shortName is None:
							shortName = self._ElementMaps[0].id()
						eb = next(eb for eb in x._ElementMap.values() if eb.id() == 'SHORT_NAME')
						_edit(x, [eb]).set(shortName)
						# append SHORT_NAME to x subs
						x._subs['SHORT_NAME'].append(x.SHORT_NAME)
					parent = _model(x).parent()._xml
					# set subs in parent if parent exists
					if parent is not None:
						parent._subs[_xml2name(x)].append(x)
				self._xml = x
				self._ElementMaps = []
				return self

			def __dir__(self):
				if len(self._ElementMaps) == 0:
					ret = ['remove','set','copy','save','factory']
					if len(self._xml._AttributeMap) > 0:
						ret.append('set_attribute')
				elif self._ElementMaps[-1].elementBinding().typeDefinition()._ExpandedName is not None:
					ret = ['set','factory']
				elif 'DEST' in self._ElementMaps[-1].elementBinding().typeDefinition()._AttributeMap.keys():
					ret = ['set']
				else:
					ret = []
				if len(self._ElementMaps) == 0:
					em = self._xml._ElementMap.values()
				else:
					em = self._ElementMaps[-1].elementBinding().typeDefinition()._ElementMap.values()
				ret.extend(x.id() for x in em)
				return ret
			def __getattr__(self, nam):
				if len(self._ElementMaps) == 0:
					if self._xml._ContentTypeTag == self._xml._CT_SIMPLE:
						raise AttributeError
					xml = getattr(self._xml,nam)
					if xml is not None and type(xml) != pyxb.binding.content._PluralBinding:
						return _edit(xml)
					elementmap = self._xml._ElementMap.values()
				else:
					elementmap = self._ElementMaps[-1].elementBinding().typeDefinition()._ElementMap.values()
				for e in elementmap:
					if nam == e.id():
						em=[]
						em.extend(self._ElementMaps)
						em.append(e)
						return _edit(self._xml, em)
				raise AttributeError
		
		return _edit(self.pyxb())
	
class _model_simple(_modelbase):
	def __dir__(self):
		return [x for x in _model_simple.__dict__.keys() + _modelbase.__dict__.keys() if not x.startswith('_')]
	def value(self):
		return self.pyxb().value()
	def _cleanup(self):
		self.parent()._xml._subs[self.name()].remove(self._xml)
		if len(self.parent()._xml._subs[self.name()]) == 0:
			del self.parent()._xml._subs[self.name()]
		for r in self._xml._refs:
			r._dest = None
		del self._xml._refs
		del self._xml._file

class _model_ref(_model_simple):
	def __dir__(self):
		return [x for x in type(self).__dict__.keys() + _model_simple.__dict__.keys() + _modelbase.__dict__.keys() if not x.startswith('_')]
	def dest(self):
		return _model(self.pyxb()._dest)
	def _cleanup(self):
		self.parent()._xml._subs[self.name()].remove(self._xml)
		if len(self.parent()._xml._subs[self.name()]) == 0:
			del self.parent()._xml._subs[self.name()]
		self._xml._dest._refs.remove(self._xml)
		del self._xml._dest
		for r in self._xml._refs:
			r._dest = None
		del self._xml._refs
		del self._xml._file

class _model_container(_modelbase):
	def __dir__(self):
		ret=list(x for x in type(self).__dict__.keys() + _modelbase.__dict__.keys() if not x.startswith('_') and x not in ['value','conf'])
		for oc in self._xml.orderedContent():
			if oc.value._ContentTypeTag == oc.value._CT_ELEMENT_ONLY and oc.value._ExpandedName is None:
				for ocp in oc.value.orderedContent():
					if hasattr(ocp.value, 'SHORT_NAME'):
						ret.append(ocp.value.SHORT_NAME.value())
					ret.append(ocp.elementDeclaration.id()+'s')
			else:
				ret.append(oc.elementDeclaration.id())
		ret = list(set(ret))
		if self._xml._ContentTypeTag == self._xml._CT_MIXED:
			ret.append('value')
		elif hasattr(self._xml, 'DEFINITION_REF'):
			ret.append('conf')
		return ret
	def value(self): # get mixed data
		return pyxb.binding.datatypes.string(next(x for x in self._xml.orderedContent() if type(x) == pyxb.binding.basis.NonElementContent).value)
	def conf(self):
		return _model_conf(self.pyxb(), self.DEFINITION_REF.pyxb()._dest)
	def __getattr__(self,name):
		for oc in self._xml.orderedContent():
			if oc.value._ContentTypeTag == oc.value._CT_ELEMENT_ONLY and oc.value._ExpandedName is None:
				for ocp in oc.value.orderedContent():
					if hasattr(ocp.value, 'SHORT_NAME') and ocp.value.SHORT_NAME.value() == name:
						return _model(ocp.value)
			else:
				if oc.elementDeclaration.id() == name:
					return _model(oc.value)
		for e in self._xml._ElementMap.values():
			if e.elementBinding().typeDefinition()._ExpandedName is None and e.elementBinding().typeDefinition()._ContentTypeTag == e.elementBinding().typeDefinition()._CT_ELEMENT_ONLY:
				cont = getattr(self._xml, e.id())
				if cont is not None:
					for em in cont._ElementMap.values():
						if em.id()+'s' == name:
							return ModelList(_model(x) for x in getattr(cont, em.id()))
				else:
					for em in e.elementBinding().typeDefinition()._ElementMap.values():
						if em.id()+'s' == name:
							return ModelList()
					
			elif e.id() == name:
				return ModelList()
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
		for name,d in ((x,val[0]) for x, val in self._def._subs.items() if type(val[0]).__name__ in _modelbase_conf._supported_parap_types):
			if  d.UPPER_MULTIPLICITY is not None and _model(d.UPPER_MULTIPLICITY).value() == '1':
				ret.append(name)
			else:
				ret.append(name+'s')
		return ret
	def __getattr__(self, name):
		for key,d in ((x,val[0]) for x, val in self._def._subs.items() if type(val[0]).__name__ in _modelbase_conf._supported_parap_types):
			if  d.UPPER_MULTIPLICITY is not None and _model(d.UPPER_MULTIPLICITY).value() == '1'and key == name: 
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
			conf._create(shortName=shortName)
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
	_supported_parap_types = ['ECUC_BOOLEAN_PARAM_DEF','ECUC_INTEGER_PARAM_DEF','ECUC_FLOAT_PARAM_DEF','ECUC_ENUMERATION_PARAM_DEF','ECUC_PARAM_CONF_CONTAINER_DEF','ECUC_MODULE_DEF','ECUC_REFERENCE_DEF','ECUC_FOREIGN_REFERENCE_DEF','ECUC_STRING_PARAM_DEF']
	_confcontainer=None
	_confparentcontainer=None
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
	def config(self):
		if self._conf is None:
			raise AttributeError
		return _model(self._conf)
	def _set(self,value=None, DEST=None):
		# function overridden in subclasses, default function only accept None and does nothing
		if value is not None:
			raise AssertionError('basetype cannot set a value')
		return self
	def _create(self,shortName=None):
		parent=getattr(_model(self._conf).edit(), self._confparentcontainer)
		value = getattr(parent, self._confcontainer).set(shortName=shortName)
		self._conf = value._xml
		# set default value
		try:
			value.set(self._def.DEFAULT_VALUE.value())
		except:pass
		value.DEFINITION_REF.set(_model(self._def))
		return self
		
	def __dir__(self):
		ret=['definition','config','edit']
		for name,d in ((x,val[0]) for x, val in self._def._subs.items() if type(val[0]).__name__ in _modelbase_conf._supported_parap_types and len([conf for conf in val[0]._refs if conf._parent._parent._parent == self._conf]) != 0):
			if  d.UPPER_MULTIPLICITY is not None and _model(d.UPPER_MULTIPLICITY).value() == '1':
				ret.append(name)
			else:
				ret.append(name+'s')
		return ret

	def __getattr__(self, name):
		if name in self._def._subs and self._def._subs[name][0].UPPER_MULTIPLICITY is not None and _model(self._def._subs[name][0].UPPER_MULTIPLICITY).value() == '1':
			p = self._def._subs[name][0]
			# found
			try:
				conf = next(x._parent for x in p._refs if x._parent._parent._parent == self._conf)
				return _model_conf(conf,p)
			except:
				return ModelList()
		elif name[-1] == 's' and name[:-1] in self._def._subs and (self._def._subs[name[:-1]][0].UPPER_MULTIPLICITY is None or _model(self._def._subs[name[:-1]][0].UPPER_MULTIPLICITY).value() > '1'):
			p = self._def._subs[name[:-1]][0]
			# found
			conf = ModelList(_model_conf(x._parent,p) for x in p._refs if x._parent._parent._parent == self._conf)
			return conf
		else:
			raise AttributeError

	def edit(self):
		return _editable_conf(self._conf, self._def)

class _model_conf_ECUC_MODULE_DEF(_modelbase_conf):
	_confcontainer='ECUC_MODULE_CONFIGURATION_VALUES'
	_confparentcontainer='ELEMENTS'

class _model_conf_ECUC_PARAM_CONF_CONTAINER_DEF(_modelbase_conf):
	_confcontainer='ECUC_CONTAINER_VALUE'
	#_confparentcontainer='CONTAINERS' #SUB_CONTAINERS
	def _create(self,shortName=None):
		edit = _model(self._conf).edit()
		if hasattr(edit, 'SUB_CONTAINERS'):
			parent=getattr(edit, 'SUB_CONTAINERS')
		elif hasattr(edit, 'CONTAINERS'):
			parent=getattr(edit, 'CONTAINERS')
		else:
			raise AssertionError('invalid parent to ECUC_PARAM_CONF_CONTAINER_DEF')
		value = getattr(parent, self._confcontainer).set(shortName=shortName)
		self._conf = value._xml
		# set default value
		#if hasattr(self._def, 'DEFAULT_VALUE') and self._def.DEFAULT_VALUE is not None:
		#	value.set(self._def.DEFAULT_VALUE.value())
		value.DEFINITION_REF.set(_model(self._def))
		return self

class _model_conf_ECUC_BOOLEAN_PARAM_DEF(_modelbase_conf):
	_confcontainer='ECUC_NUMERICAL_PARAM_VALUE'
	_confparentcontainer='PARAMETER_VALUES'
	def __dir__(self):
		ret=list(x for x in type(self).__dict__.keys()+_modelbase_conf.__dict__.keys() if x[0] != '_')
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
		return pyxb.binding.datatypes.boolean(_str2bool(self.config().VALUE.value()))
	def _set(self, value, DEST=None):
		self.config().edit().VALUE.set(str(int(value)))
	def __getattr__(self, name):
		raise AttributeError

class _model_conf_ECUC_INTEGER_PARAM_DEF(_modelbase_conf):
	_confcontainer='ECUC_NUMERICAL_PARAM_VALUE'
	_confparentcontainer='PARAMETER_VALUES'
	def __dir__(self):
		ret=list(x for x in type(self).__dict__.keys()+_modelbase_conf.__dict__.keys() if x[0] != '_')
		return ret
	def value(self):
		return pyxb.binding.datatypes.int(int(self.config().VALUE.value(),0))
	def _set(self, value, DEST=None):
		self.config().edit().VALUE.set(str(value))
	def __getattr__(self, name):
		raise AttributeError

class _model_conf_ECUC_ENUMERATION_PARAM_DEF(_modelbase_conf):
	_confcontainer='ECUC_TEXTUAL_PARAM_VALUE'
	_confparentcontainer='PARAMETER_VALUES'
	def __dir__(self):
		ret=list(x for x in type(self).__dict__.keys()+_modelbase_conf.__dict__.keys() if x[0] != '_')
		ret.extend('is' + x for x in self.definition().LITERALS.ECUC_ENUMERATION_LITERAL_DEFs.SHORT_NAME.value())
		return ret
	def value(self):
		return pyxb.binding.datatypes.string(self.config().VALUE.value())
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
	_confcontainer='ECUC_TEXTUAL_PARAM_VALUE'
	_confparentcontainer='PARAMETER_VALUES'
	def __dir__(self):
		ret=list(x for x in type(self).__dict__.keys()+_modelbase_conf.__dict__.keys() if x[0] != '_')
		return ret
	def value(self):
		return pyxb.binding.datatypes.string(self.config().VALUE.value())
	def _set(self, value, DEST=None):
		self.config().edit().VALUE.set(value)
	def __getattr__(self, name):
		raise AttributeError

class _model_conf_ECUC_FLOAT_PARAM_DEF(_modelbase_conf):
	_confcontainer='ECUC_NUMERICAL_PARAM_VALUE'
	_confparentcontainer='PARAMETER_VALUES'
	def __dir__(self):
		ret=list(x for x in type(self).__dict__.keys()+_modelbase_conf.__dict__.keys() if x[0] != '_')
		return ret
	def value(self):
		return pyxb.binding.datatypes.float(float(self.config().VALUE.value()))
	def _set(self, value, DEST=None):
		self.config().edit().VALUE.set(str(value))
	def __getattr__(self, name):
		raise AttributeError

class _model_conf_ECUC_REFERENCE_DEF(_modelbase_conf):
	_confcontainer='ECUC_REFERENCE_VALUE'
	_confparentcontainer='REFERENCE_VALUES'
	def __dir__(self):
		ret=list(x for x in type(self).__dict__.keys()+_modelbase_conf.__dict__.keys() if x[0] != '_')
		return ret
	def value(self):
		return self.config().VALUE_REF.value()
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