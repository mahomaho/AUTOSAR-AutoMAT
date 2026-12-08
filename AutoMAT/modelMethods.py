# This file is part of the AutoMAT distribution (https://github.com/mahomaho/AUTOSAR-AutoMAT).
# Copyright (c) 2021 Mattias Holmqvist.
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

import re

from AutoMAT import *

from .support import *
from .support import _definitionFinding
from . import complexbase
from . import _xmlbridge as xmlbridge


def __repr__EcucParameterValue_EcucAbstractReferenceValue(self):
	try:
		assert self.definition.ref().parent() is self.parent().definition.ref()
		binding=self.ecucBinding()
		ret=self.parent().__repr__()+'.'+binding.name()
		if self.ecucBinding().upperMultiplicity()>1:
			return ret+f'[{binding.index(self)}]'
		return ret
	except:
		b = self.binding()
		return f'{self.parent().__repr__()}.{b.name()}[{b.index(self)}]'
autosar_r4p0.Group.EcucAbstractReferenceValue.__repr__=__repr__EcucParameterValue_EcucAbstractReferenceValue
autosar_r4p0.Group.EcucParameterValue.__repr__=__repr__EcucParameterValue_EcucAbstractReferenceValue

def __str___EcucParameterValue_EcucAbstractReferenceValue(self):
	try:
		assert self.definition.ref().parent() is self.parent().definition.ref()
		binding=self.ecucBinding()
		ret=self.parent().__str__()+'/'+binding.name()
		if self.ecucBinding().upperMultiplicity()>1:
			return ret+f'[{binding.index(self)}]'
		return ret
	except:
		b = self.binding()
		return f'{self.parent().__str__()}/{b.name()}[{b.index(self)}]'
autosar_r4p0.Group.EcucAbstractReferenceValue.__str__=__str___EcucParameterValue_EcucAbstractReferenceValue
autosar_r4p0.Group.EcucParameterValue.__str__=__str___EcucParameterValue_EcucAbstractReferenceValue

def ref_EcucReferenceValue(self):
	# Delegate to the inner ModelReference's ref() — which now goes
	# through the path → object dict (`_byPath`). The old `value._ref`
	# slot is no longer maintained, so reading it directly would
	# always return ModelNone.
	return self.value.ref()
autosar_r4p0.Group.EcucReferenceValue.ref=ref_EcucReferenceValue

def iref_EcucInstanceReferenceValue(self):
	context = self.value.contextElement.ref()
	target = self.value.target.ref()
	if context and target:
		return complexbase.InstanceRef(list(context),target)
	return ModelNone
autosar_r4p0.Group.EcucInstanceReferenceValue.iref=iref_EcucInstanceReferenceValue

def val_EcucInstanceReferenceValue(self):
	return self.iref().__str__()
autosar_r4p0.Group.EcucInstanceReferenceValue.val=val_EcucInstanceReferenceValue

#autosar_r4p0.Group.EcucIndexableValue #alla
#AutoMAT.autosar_r4p0.Group.EcucContainerValue #containers
#autosar_r4p0.Group.EcucAbstractReferenceValue #refar
#autosar_r4p0.Group.EcucParameterValue #values

def __dir__EcucModuleConfigurationValues(self):
	ret=super(autosar_r4p0.Group.EcucModuleConfigurationValues,self).__dir__()
	for dchild in self.definition.ref().container:
		name = dchild.shortName.val()
		if getattr(self,name):
			ret.append(name)
	return ret
autosar_r4p0.Group.EcucModuleConfigurationValues.__dir__=__dir__EcucModuleConfigurationValues
def __dir__EcucContainerValue(self):
	ret=super(autosar_r4p0.Group.EcucContainerValue,self).__dir__()
	_def=self.definition.ref()
	for dchild in _def.subContainer + _def.parameter + _def.reference:
		name = dchild.shortName.val()
		if getattr(self,name):
			ret.append(name)
	return ret
autosar_r4p0.Group.EcucContainerValue.__dir__=__dir__EcucContainerValue

def __getattr__EcucModuleConfigurationValues(self,name):
	# Named children win — shortName lookup must shadow the Ecuc
	# definition walk so e.g. `module.MyContainer` resolves like on a
	# plain Referrable.
	d = self._named_childs()
	if d:
		try:
			return d[name]
		except KeyError:
			pass
	_def=self.definition.ref()
	if not _def:
		return ModelNone
	pdef=getattr(_def,name,None)
	if not isinstance(pdef,autosar_r4p0.Group.EcucDefinitionElement):
		if getattr(_def.refinedModuleDef.ref(), name, None):
			# container exists in autosar
			return ModelNone
		raise AttributeError(name)
	if not pdef.upperMultiplicityInfinite.val() and pdef.upperMultiplicity.val() in (1,ModelNone):
		return next((child for child in self.container if child.definition.ref() is pdef),ModelNone)
	else:
		def generator():
			if pdef.requiresIndex.val():
				for child in sorted((child for child in self.container if child.definition.ref() is pdef),key=lambda e:e.index.val() if e.index else 0xFFFFFFFF):
					yield child
			else:
				for child in self.container:
					if child.definition.ref() is pdef:
						yield child
		return complexbase.EcucList(generator,self,pdef)		
autosar_r4p0.Group.EcucModuleConfigurationValues.__getattr__=__getattr__EcucModuleConfigurationValues

def __getattr__EcucContainerValue(self,name):
	# Named children win — shortName lookup must shadow the Ecuc
	# definition walk so e.g. `container.MyChild` resolves like on a
	# plain Referrable.
	d = self._named_childs()
	if d:
		try:
			return d[name]
		except KeyError:
			pass
	_def=self.definition.ref()
	if not _def:
		return ModelNone
	pdef=getattr(_def,name,None)
	if not pdef or not isinstance(pdef,autosar_r4p0.Group.EcucDefinitionElement):
		# `name` is either absent on the refined def or resolves to
		# something that isn't an Ecuc definition element. Walk the
		# refined→base chain explicitly via getattr; if `name` lands on
		# a real EcucDefinitionElement on the base, return ModelNone
		# (the parameter is valid AUTOSAR but not configured / dropped
		# from the refinement). Anything else — path missing, or final
		# attribute is non-Ecuc — raises so typos surface.
		moduledef = self.module().definition.ref()
		autosardef = moduledef.refinedModuleDef.ref()
		if not autosardef:
			raise AttributeError(f'{name} is not a valid member of {self}')
		path = [name]
		cont = _def
		while cont is not moduledef:
			path.append(cont.shortName.val())
			cont = cont.parent()
		for step in reversed(path):
			autosardef = getattr(autosardef, step, None)
			if not autosardef:
				raise AttributeError(f'{name} is not a valid member of {self}')
		if not isinstance(autosardef, autosar_r4p0.Group.EcucDefinitionElement):
			raise AttributeError(f'{name} is not a valid member of {self}')
		return ModelNone
	if not pdef.upperMultiplicityInfinite.val() and pdef.upperMultiplicity.val() in (1, ModelNone):
		if isinstance(pdef,autosar_r4p0.Group.EcucContainerDef):
			return next((child for child in self.subContainer if child.definition.ref() is pdef), ModelNone)
		elif isinstance(pdef,autosar_r4p0.Group.EcucParameterDef):
			ret=next((child for child in self.parameterValue if child.definition.ref() is pdef and child.value),False)
			if ret:
				return ret
			# getattr: EcucAddInfoParamDef is the one parameter def kind
			# without a defaultValue binding -- a plain attribute read
			# raises AttributeError for it.
			if getattr(pdef, 'defaultValue', ModelNone):
				return DefaultValueType(self,pdef)
			return ModelNone
		else:
			return next((child for child in self.referenceValue if child.definition.ref() is pdef and child.value), ModelNone)
	else:
		def generator():
			# Parameter and reference values without their value child are
			# treated as non-existing, same as the single-value branches
			# above -- they cannot be evaluated.
			if isinstance(pdef, autosar_r4p0.Group.EcucContainerDef):
				children = (child for child in self.subContainer if child.definition.ref() is pdef)
			elif isinstance(pdef, autosar_r4p0.Group.EcucParameterDef):
				children = (child for child in self.parameterValue if child.definition.ref() is pdef and child.value)
			elif isinstance(pdef, autosar_r4p0.Group.EcucAbstractReferenceDef):
				children = (child for child in self.referenceValue if child.definition.ref() is pdef and child.value)
			if pdef.requiresIndex.val():
				for ret in sorted(children, key=lambda e:e.index.val() if e.index else 0xFFFFFFFF):
					yield ret
			else:
				yield from children
		return complexbase.EcucList(generator,self,pdef)
autosar_r4p0.Group.EcucContainerValue.__getattr__=__getattr__EcucContainerValue

def references_Referrable(self):
	# Look up the reverse-index dict in complexbase by this Referrable's
	# current absolute path. Refs that stored a different (e.g. outdated)
	# path text won't appear — semantically correct: this Referrable is
	# referenced by exactly those refs that name its current path.
	return ModelList(complexbase._refsByPath.get(str(self), ()).__iter__)
autosar_r4p0.Group.Referrable.references=references_Referrable

# `__named_childs` cdef storage + `_named_childs()` accessor +
# `__getattr__` are emitted inline on each Referrable subtype / AUTOSAR
# type class by the generator (Python name mangling requires the
# storage and its readers to live in the same class body).
# `__dir__` is the only piece patched here on Group.Referrable —
# `super().__dir__()` collects everything Python would normally see
# (slots, properties, inherited bindings) and we append the keys from
# `_named_childs()` so `dir(parent)` exposes its named children.
def __dir___NamedChildHolder(self):
	return list(super(autosar_r4p0.Group.Referrable, self).__dir__()) + list(self._named_childs().keys())
autosar_r4p0.Group.Referrable.__dir__ = __dir___NamedChildHolder

# AUTOSAR isn't Referrable but its root instance holds named children
# (the top-level packages) via the same `_named_childs()` mechanism — so
# dir(autosar) should expose them too.
def __dir___AUTOSAR(self):
	return list(super(autosar_r4p0.Group.AUTOSAR, self).__dir__()) + list(self._named_childs().keys())
autosar_r4p0.Group.AUTOSAR.__dir__ = __dir___AUTOSAR

def _setup_Referrable(self):
	name=self.shortName.val()
	if name:
		# Past every container between, as on a load: an SdgCaption is two below its Referrable
		parent=self._parent
		while not isinstance(parent, (autosar_r4p0.Group.Referrable, autosar_r4p0.Group.AUTOSAR)):
			parent=parent._parent
		parent_childs = parent._named_childs()
		if name in parent_childs:
			complexbase._issue('same_path_conflict',
				f"Warning: two containers with same path {str(self)} is not supported by automat since variation points not supported. Last loaded will be ignored",
				path=self)
			lst = getattr(self._parent, self._binding._name)
			lst._list = list(c for c in lst._list if c is not self) # cannot just pop becaue calling function accesses the list and then there will be an error due to modified list while looping through it
			return
		parent_childs[name]=self
		# Cache the absolute path before recursing so descendants can
		# build their own path off `self._path` without walking up.
		# `_path` is an inline cdef slot on the named type class with
		# default None; AUTOSAR root has '' assigned in
		# AutoMAT/__init__.py.
		parent_path = parent._path
		if parent_path is not None:
			self._path = parent_path + '/' + name
	super(autosar_r4p0.Group.Referrable, self)._setup()
	# Register in the global path → Referrable dict so any
	# `ref()` lookup or editor-by-path resolution finds us. Paired
	# with the `_byPath.pop` in `_unsetup_Referrable` for renames.
	if self._path is not None:
		complexbase._byPath[self._path] = self
autosar_r4p0.Group.Referrable._setup=_setup_Referrable

def __str___Referrable(self):
	return self._path or super(autosar_r4p0.Group.Referrable, self).__str__()
autosar_r4p0.Group.Referrable.__str__=__str___Referrable


_NAMED_PARENT_TYPES = (autosar_r4p0.Group.Referrable, autosar_r4p0.Group.AUTOSAR)

# Rebound by the package to also record the collision
def _same_path_conflict(self, newval, xml, binding, _parent, parent, name):
	# Build the conflict path directly from parent._path + name —
	# str(newval) would recursively walk via _name_parts which can
	# fail when newval's ancestry isn't fully wired (e.g. a
	# previously half-set-up container with _binding=None).
	conflict_path = (parent._path or '') + '/' + name if parent._path is not None else name
	complexbase._issue('same_path_conflict',
		f"Warning: two containers with same path {conflict_path} is not supported by automat since variation points not supported. {xml.base}:{xml.sourceline} will be ignored",
		file=xml.base, line=xml.sourceline, path=conflict_path)
	# Take the rejected container out of the aggregation it was just inserted in, in place: the binding keeps inserting the file's other children into that same list and the aggregation iterates it
	list_or_self = getattr(_parent, binding._name)
	if isinstance(list_or_self, complexbase.ElementList):
		list_or_self._list.remove(self)
	else:
		getattr(_parent, '_set_' + binding._name)(ModelNone)

def _setxml_Referrable(self,xml,binding,_parent):
	# `xml` is a Node (read here before super()._setxml stores it on self).
	self._parent = _parent
	if xml is None or not hasattr(xml, 'findtext_by_qname'):
		return
	# try to read shortName in xml file if read point is before the shortName is read interpreted from xml file
	name = xml.findtext_by_qname('http://autosar.org/schema/r4.0', 'SHORT-NAME')
	if name:
		parent = _parent
		while not isinstance(parent, _NAMED_PARENT_TYPES):
			parent = parent._parent
		newval = parent._named_childs().setdefault(name, self)
		if newval is not self:
			_same_path_conflict(self, newval, xml, binding, _parent, parent, name)
			return
		# Cache absolute path before recursing so descendants compose
		# their own path off self._path in O(1). `_path` is an inline
		# cdef slot with default None.
		parent_path = parent._path
		if parent_path is not None:
			self._path = parent_path + '/' + name
	super(autosar_r4p0.Group.Referrable, self)._setxml(xml,binding,_parent)
	# Register in the global path → Referrable dict — same as
	# `_setup_Referrable` but during initial load. Paired with
	# `_unload_Referrable`'s pop.
	path = self._path or str(self)
	complexbase._byPath[path] = self
autosar_r4p0.Group.Referrable._setxml=_setxml_Referrable

def _unsetup_Referrable(self):
	super(autosar_r4p0.Group.Referrable, self)._unsetup()
	# Drop this Referrable from the global path → object dict. Done
	# BEFORE clearing `_path` because we key on the current cached
	# path. After this, `ref()` lookups for this old path return
	# ModelNone until `_setup_Referrable` re-registers under the new
	# path (e.g. rename). `del` (not `pop`) so a missing entry surfaces
	# as KeyError — that would mean setup never registered us, which
	# is a real bug worth catching.
	if self._path is not None:
		del complexbase._byPath[self._path]
	# Drop the cached absolute path — a subsequent _setup (e.g. after a
	# rename or re-attachment) will recompute it.
	self._path = None
	name=self.shortName.val()
	if name:
		parent = self._parent
		while not isinstance(parent, (autosar_r4p0.Group.Referrable, autosar_r4p0.Group.AUTOSAR)):
			parent = parent._parent
		del parent._named_childs()[name]
autosar_r4p0.Group.Referrable._unsetup=_unsetup_Referrable

def _unload_Referrable(self):
	# The generated `_unload` (e.g. ARPackage._unload) clears child
	# slots AND `self._path = None` BEFORE calling super()._unload() —
	# so by the time we get here, `self._path` is already gone. Read
	# the shortName from xml (`__shortName` was also cleared) and
	# reconstruct the absolute path from parent._path + name. Parent's
	# `_path` is still valid: in a top-down unload walk, children
	# unload BEFORE their parent's slots are cleared, so during a
	# child's `_unload_Referrable` the parent chain is intact.
	node = self._node() if self._xmlcount() else None
	name = node.findtext_by_qname('http://autosar.org/schema/r4.0', 'SHORT-NAME') if (node is not None and hasattr(node, 'findtext_by_qname')) else None
	if name:
		# Walk up past any non-Referrable intermediates (choice wrappers
		# etc.) until we hit the actual Referrable owner — or the AUTOSAR
		# root, which also owns named children but isn't itself Referrable.
		parent = self._parent
		while not isinstance(parent, (autosar_r4p0.Group.Referrable, autosar_r4p0.Group.AUTOSAR)):
			parent = parent._parent
		parent_path = parent._path
		if parent_path is not None:
			del complexbase._byPath[parent_path + '/' + name]
		del parent._named_childs()[name]
	super(autosar_r4p0.Group.Referrable, self)._unload()
autosar_r4p0.Group.Referrable._unload=_unload_Referrable

autosar_r4p0.Group.EcucIndexableValue.ecucAggregations=lambda self: complexbase.EcucAggregations(self)
autosar_r4p0.Group.EcucModuleConfigurationValues.ecucAggregations=autosar_r4p0.Group.EcucIndexableValue.ecucAggregations

def ecucBinding_EcucIndexableValue(self):
	return complexbase._createEcucAggregation(self.parent(),self.definition.ref())
autosar_r4p0.Group.EcucIndexableValue.ecucBinding=ecucBinding_EcucIndexableValue

def ecucBinding_EcucModuleConfigurationValues(self):
	def generator():
		yield self
	return complexbase.EcucAggregation(generator,self.parent(),self.definition.ref())
autosar_r4p0.Group.EcucModuleConfigurationValues.ecucBinding=ecucBinding_EcucModuleConfigurationValues

def module_EcucIndexableValue_EcucContainerValue(self):
	parent=self.parent()
	while not isinstance(parent,autosar_r4p0.EcucModuleConfigurationValues):
		parent=parent.parent()
	return parent
autosar_r4p0.Group.EcucIndexableValue.module=module_EcucIndexableValue_EcucContainerValue
autosar_r4p0.Group.EcucContainerValue.module=module_EcucIndexableValue_EcucContainerValue

def _unbounded_limit(xml):
	"""Whether a limit constrains nothing: a formula, which AutoMAT does not evaluate, or AUTOSAR's blueprint placeholder 'undefined'."""
	return (xml.text or '').strip() == 'undefined' or bool(complexbase._element_children(xml)[0])

def val_LimitValueVariationPoint(self):
	"""Numeric value of a limit, to compare as a closed bound: an open limit reads as the closest
	value inside the interval, a formula or 'undefined' as unbounded."""
	import math
	lower = self.binding().name() in ('lowerLimit','min')
	intervalType=self.intervalType
	if intervalType is autosar_r4p0.SimpleTypes.IntervalTypeEnum.infinite or _unbounded_limit(self._node()):
		return -math.inf if lower else math.inf
	val = self._valueType(self._text())
	if intervalType is autosar_r4p0.SimpleTypes.IntervalTypeEnum.open:
		# From 2**53 on every float is an integer, but not every integer is a float: there the
		# closest value inside is the next integer, below it the next float, for integer and
		# float data alike.
		if isinstance(val, int) and abs(val) >= 2**53:
			return val + 1 if lower else val - 1
		return math.nextafter(val, math.inf if lower else -math.inf)
	return val
autosar_r4p0.Group.LimitValueVariationPoint.val=val_LimitValueVariationPoint

def _setxml_LimitValueVariationPoint(self, xml, binding, parent):
	# set ahead of the super call, as the issue names the limit by its path
	self._binding = binding
	self._parent = parent
	try:
		self._valueType._validate(xml.text)
	except AssertionError:
		if complexbase._element_children(xml)[0]:
			complexbase._issue('unsupported_formula',
				f'Warning: The formula at {str(self)} in file {xml.base}:{xml.sourceline} reads as unbounded, as AutoMAT does not evaluate formulas',
				file=xml.base, line=xml.sourceline, path=self, name=binding._name)
		elif not _unbounded_limit(xml):
			complexbase._issue('invalid_value',
				f'Error: Invalid value {xml.text} will be deleted when saved at {str(self)} in file {xml.base}:{xml.sourceline}',
				file=xml.base, line=xml.sourceline, path=self, name=binding._name, xml=xml)
			xml.remove_from_parent()
			complexbase._detachChild(parent, binding, self)
			return
	super(autosar_r4p0.Group.LimitValueVariationPoint, self)._setxml(xml, binding, parent)
autosar_r4p0.Group.LimitValueVariationPoint._setxml=_setxml_LimitValueVariationPoint

def validate_EcucIndexableValue(self):
	"Run validation for this container: None if valid, else its most severe finding (an Error, Warning or Info)."
	definition=self.definition.ref()
	if definition==None:
		return Error('Definition is missing')
	if definition.parent() is not self.parent().definition.ref():
		return Error('Configuration definition is not a child of parents definition. Is the configuration modified manually?')
	if isinstance(definition, autosar_r4p0.Group.EcucParameterDef) and definition.withAuto.val():
		if not self.isAutoValue.val():
			return Error('Value without isAutoValue for property with withAuto set')
	return _definitionFinding(definition, self)
autosar_r4p0.Group.EcucIndexableValue.validate=validate_EcucIndexableValue
def validate_EcucModuleConfigurationValues(self):
	"Run validation for this container: None if valid, else its most severe finding (an Error, Warning or Info)."
	definition=self.definition.ref()
	if not definition:
		return Error('Definition is missing')
	if self.moduleDescription.ref():
		if definition not in self.moduleDescription.ref().vendorSpecificModuleDef.ref():
			return Error('The definition model is not a valid definition for the referenced implementation')
	return _definitionFinding(definition, self)
autosar_r4p0.Group.EcucModuleConfigurationValues.validate=validate_EcucModuleConfigurationValues
# EcucDefinitionElement
def _validate_EcucDefinitionElement(self,instance):
	pass
autosar_r4p0.Group.EcucDefinitionElement._validate=_validate_EcucDefinitionElement
def _validate_EcucIntegerParamDef(self,instance):
	val=instance.val()
	assert isinstance(val,int),f'Value {val} is not a valid integer'
	assert self.min==None or val >= self.min.val(), f'Value below min {self.min.val()}'
	assert self.max==None or val <= self.max.val(), f'Value above max {self.max.val()}'
autosar_r4p0.Group.EcucIntegerParamDef._validate=_validate_EcucIntegerParamDef
def _validate_EcucFloatParamDef(self,instance):
	val=instance.val()
	assert isinstance(val,float),f'Value {val} is not a valid float value'
	assert self.min==None or val >= self.min.val(), f'Value below min {self.min.val()}'
	assert self.max==None or val <= self.max.val(), f'Value above max {self.max.val()}'
autosar_r4p0.Group.EcucFloatParamDef._validate=_validate_EcucFloatParamDef
def _validate_EcucBooleanParamDef(self,instance):
	val=instance.val()
	assert isinstance(val,int) and int(val) in (0,1),f'Value {val} is not a valid boolean value'
autosar_r4p0.Group.EcucBooleanParamDef._validate=_validate_EcucBooleanParamDef
def _validate_EcucEnumerationParamDef(self,instance):
	val=instance.val()
	assert val in self.literal.shortName.val(), f'Value {val} not in valid range'
autosar_r4p0.Group.EcucEnumerationParamDef._validate=_validate_EcucEnumerationParamDef
def _validate_EcucLinkerSymbolDef(self,instance):
	val=instance.val()
	pattern='[a-zA-Z][a-zA-Z0-9_.$%]{0,254}'
	assert re.fullmatch(pattern, val), f'Value {val} does not fulfill regex {pattern}'
autosar_r4p0.Group.EcucLinkerSymbolDef._validate=_validate_EcucLinkerSymbolDef
def _validate_EcucFunctionNameDef(self,instance):
	val=instance.val()
	pattern='[a-zA-Z_][a-zA-Z0-9_]*'
	assert re.fullmatch(pattern, val), f'Value {val} does not fulfill regex {pattern}'
autosar_r4p0.Group.EcucFunctionNameDef._validate=_validate_EcucFunctionNameDef
def _validate_EcucStringParamDef_EcucMultilineStringParamDef(self,instance):
	val=instance.val()
	assert isinstance(val,str),f'Value {val} is not a valid string'
	pattern=self.regularExpression.val()
	if pattern:
		assert re.fullmatch(pattern, val), f'Value {val} does not fulfill regex {pattern}'
	assert not self.minLength or len(val) >= self.minLength.val(), f'String shorter than min length {self.minLength.val()}'
	assert not self.maxLength or len(val) <= self.maxLength.val(), f'String longer than max length {self.maxLength.val()}'
autosar_r4p0.Group.EcucStringParamDef._validate=_validate_EcucStringParamDef_EcucMultilineStringParamDef
autosar_r4p0.Group.EcucMultilineStringParamDef._validate=_validate_EcucStringParamDef_EcucMultilineStringParamDef
def _validate_EcucAbstractReferenceDef(self,instance):
	val=instance.ref()
	assert val!=None,f'referred object {instance.val()} not in loaded model'
	values=complexbase._createEcucAggregation(instance.parent(),self).values()
	if not values:
		complexbase._createEcucAggregation(instance.parent(),self).values()
	assert val in values, f'referred object not in valid list {[str(e) for e in values]}'
autosar_r4p0.Group.EcucAbstractReferenceDef._validate=_validate_EcucAbstractReferenceDef
def _validate_EcucInstanceReferenceDef(self,instance):
	val=instance.iref()
	assert val!=None,f'referred object {instance.val()} not in loaded model'
	values=complexbase._createEcucAggregation(instance.parent(),self).values()
	assert val in values, f'referred object not in valid list {[str(e) for e in values]}'
autosar_r4p0.Group.EcucInstanceReferenceDef._validate=_validate_EcucInstanceReferenceDef
def _validate_EcucChoiceContainerDef(self,instance):
	numchilds=len(instance.subContainer)
	assert numchilds==1,f'Choice container {instance} must have one and only one child, found {numchilds}, {instance.subContainer}'
autosar_r4p0.Group.EcucChoiceContainerDef._validate=_validate_EcucChoiceContainerDef


class _AUTOSAR_AggregationType(complexbase.Aggregation):
	'AutosSAR model root'
	__slots__=[]
	def __init__(self):
		def generator():
			yield autosar
		ModelList.__init__(self,generator)
	def upperMultiplicity(self):
		return 1
	def lowerMultiplicity(self):
		return 1
	def name(self):
		return 'autosar'
	def parent(self):
		"Return parent to this container."
		return ModelNone
	def sortable(self):
		return False
	def isProperty(self):
		return False
	def desttype(self):
		return autosar_r4p0.AUTOSAR
	def __dir__(self):
		return list(e for e in object.__dir__(self) if e[0] != '_')
	def __repr__(self):
		return 'autosar.binding()'
	def __str__(self):
		return repr(self)
	def __hash__(self):
		return hash(autosar) ^ hash(_AUTOSAR_AggregationType)
	def validate(self):
		"Run validation for this container: None if valid, else its most severe finding (an Error, Warning or Info)."
		pass
	def __getitem__(self, key):
		if key != 0:
			raise IndexError()
		return autosar
	def index(self, value):
		if autosar is not value:
			raise ValueError(f'ValueError: {value} is not aggregation')
		return 0
	def __len__(self):
		return 1
_AUTOSAR_Aggregation=_AUTOSAR_AggregationType()
# Patch on the Group (plain Python) — the AUTOSAR type class is now an
# @cython.cclass extension type (immutable at runtime), so the patch has
# to live one MRO step up. Instances of AUTOSAR resolve `.binding` via
# the MRO and still find it here.
autosar_r4p0.Group.AUTOSAR.binding = lambda self: _AUTOSAR_Aggregation

def _normPath(p):
	"""Case-folded, forward-slash form of a path, the key of `_file_registry` and of the per-file purges."""
	if not p:
		return ""
	return str(p).replace("\\", "/").lower()

_file_registry = {}

# --- Progress Callback Support ---
_progress_callback = None

def registerProgressCallback(callback):
	"""Register a progress callback: callback(current: int, total: int, message: str)"""
	global _progress_callback
	_progress_callback = callback

def reportProgress(current, total, message=""):
	"""Report progress to registered callback if set."""
	if _progress_callback is not None:
		try:
			_progress_callback(current, total, message)
		except Exception:
			pass

# --- Event Listeners & Batch Mode ---
batch_mode_active = False

_clear_listeners = []
_unload_listeners = []
_batch_listeners = []

def registerClearListener(cb):
	if cb not in _clear_listeners:
		_clear_listeners.append(cb)

def unregisterClearListener(cb):
	if cb in _clear_listeners:
		_clear_listeners.remove(cb)

def notifyClearListeners():
	for cb in list(_clear_listeners):
		try:
			cb()
		except Exception:
			pass

def registerUnloadListener(cb):
	if cb not in _unload_listeners:
		_unload_listeners.append(cb)

def unregisterUnloadListener(cb):
	if cb in _unload_listeners:
		_unload_listeners.remove(cb)

def notifyUnloadListeners(filename):
	for cb in list(_unload_listeners):
		try:
			cb(filename)
		except Exception:
			pass

def registerBatchListener(cb):
	if cb not in _batch_listeners:
		_batch_listeners.append(cb)

def unregisterBatchListener(cb):
	if cb in _batch_listeners:
		_batch_listeners.remove(cb)

def notifyBatchListeners(active):
	global batch_mode_active
	batch_mode_active = active
	for cb in list(_batch_listeners):
		try:
			cb(active)
		except Exception:
			pass

# --- Collision Management ---
_collisions = []

def getCollisions():
	return list(_collisions)

def clearCollisions():
	_collisions.clear()

def purgeCollisionsForFile(filepath):
	global _collisions
	norm_p = _normPath(str(filepath))
	_collisions = [
		c for c in _collisions
		if _normPath(getattr(c, "_orig_file", "")) != norm_p
		and _normPath(getattr(c, "_new_file", "")) != norm_p
	]

# --- Load Issue Management ---
# The registry itself lives in complexbase (`_load_issues`, filled by its
# `_issue()` helper at every load-time rejection site); re-exported here
# beside the collision registry so applications read both from one module.

def getLoadIssues():
	return complexbase.getLoadIssues()

def clearLoadIssues():
	complexbase.clearLoadIssues()

def purgeLoadIssuesForFile(filepath):
	import os
	norm_p = os.path.normcase(os.path.abspath(str(filepath)))
	complexbase._load_issues[:] = [
		i for i in complexbase._load_issues
		if os.path.normcase(os.path.abspath(i.file or '')) != norm_p
	]
