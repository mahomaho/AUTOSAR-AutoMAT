# This file is part of the AutoMAT distribution (https://github.com/mahomaho/AUTOSAR-AutoMAT).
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

from collections import defaultdict
import functools
import inspect
import math
import types, sys
import bisect
import itertools as _itertools

import cython


from . import _xmlbridge
# Re-export the cdef bases so the rest of the runtime imports `XmlBase`
# from `complexbase` as before — the actual class lives in `_xmlbridge`.
from ._xmlbridge import XmlBase, MixedXmlBase
# Typed view of the bridge base, so the load path writes its fields and calls its cpdef methods directly
if cython.compiled:
	from cython.cimports.AutoMAT._xmlbridge import XmlBase as _XmlBaseT
else:
	_XmlBaseT = XmlBase
_element_children = _xmlbridge.element_children

from .support import *
# Warning by name: Cython binds a name it only gets from a star import to the builtin of that name.
from .support import _worse, _worstFinding, Warning




# Late-bound by AutoMAT/__init__.py once autosar_r4p0 has finished loading.
# We cannot import them at module level here because autosar_r4p0 imports
# complexbase.
Group = None
autosar_r4p0 = None
# `autosar` is the root AUTOSAR instance, `edit` / `files` are submodules.
# All four are late-bound by AutoMAT/__init__.py to avoid inner imports on
# every reference resolution / editor() / _delete() / etc. call.
autosar = None
edit = None
files = None

# Global path → Referrable dict, maintained by `_setup_Referrable` /
# `_unsetup_Referrable` / `_setxml_Referrable` / `_unload_Referrable` in
# modelMethods.py. Every reference resolution (`ModelReference.ref()`,
# editor path lookup in edit.py) reads this dict at call time, so renames
# and reloads are reflected immediately without tracking "pending" refs.
# Kept module-level (not on `ModelReference`) so external accesses cost
# one attribute lookup (`complexbase._byPath`) instead of two
# (`complexbase.ModelReference._byPath`), and accesses inside this
# module's methods resolve via bare-name module-scope lookup.
_byPath = {}

# Reverse index: path → list[ModelReference] pointing at that path.
# Maintained by `ModelReference._setxml` (append), `ModelReference._unload`
# (remove), and `_set_ModelReference` in edit.py (move on value change).
# Keyed by the ref's stored text (`val()`), NOT by the current resolved
# target — so dangling refs (pointing at a path no longer in the model)
# still appear under their stored path. `references_Referrable` reads
# this dict via `str(self)` (the Referrable's current absolute path).
from collections import defaultdict as _defaultdict
_refsByPath = _defaultdict(list)

# --- Load-issue capture ---------------------------------------------------
# Structured mirror of the diagnostic print()s emitted while xml content is
# bound to the model. The console line stays the human-readable channel; this
# registry is the machine channel an application reads after a load to present
# what was dropped or ignored (accessors re-exported alongside the collision
# registry in modelMethods.py). For kinds where saving would destroy the
# content, `xml_str` holds the offending subtree serialized BEFORE
# remove_from_parent(); for merely-ignored content the file still holds it,
# so nothing is captured.
_load_issues = []

class LoadIssue:
	__slots__ = ('kind', 'message', 'file', 'line', 'path', 'name', 'tag', 'xml_str')
	def __init__(self, kind, message, file=None, line=None, path=None, name=None, tag=None, xml_str=None):
		self.kind = kind
		self.message = message
		self.file = file
		self.line = line
		self.path = path
		self.name = name
		self.tag = tag
		self.xml_str = xml_str
	def __repr__(self):
		return f'LoadIssue({self.kind!r}, file={self.file!r}, path={self.path!r}, tag={self.tag!r})'

def _issue(kind, message, file=None, line=None, path=None, name=None, tag=None, xml=None):
	# Print and record a tolerated load problem; `xml` is the Node about to be dropped, or None
	print(message)
	if path is not None and not isinstance(path, str):
		path = str(path)
	xml_str = None
	if xml is not None:
		s = xml.tostring()
		xml_str = s.decode('utf-8') if isinstance(s, bytes) else str(s)
	_load_issues.append(LoadIssue(kind, message,
		file=str(file) if file is not None else None,
		line=line, path=path, name=name,
		tag=str(tag) if tag is not None else None,
		xml_str=xml_str))

def _valuesInFiles(container, value):
	# Each file's value, so the files that differ can be told from those that agree
	return '; '.join(f'{node.base}:{node.sourceline}: {value(node)}' for node in container._nodes())

def _xmlText(node):
	# A whole chapter would flood the log; the file and line lead to the rest
	s = node.tostring().decode('utf-8')
	return s if len(s) <= 300 else s[:300] + '...'

def _membersInFiles(instance, element, grouped):
	# Each file's number of members, so the files that differ can be told from those that agree
	counts = []
	for node in instance._nodes():
		group = node.find_local(element._xmlname) if grouped else node
		if group is None:
			continue
		tags, members = _element_children(group)
		if not grouped:
			members = [m for t, m in zip(tags, members) if instance._xmlchildren.get(t, (None,))[0] is element]
			if not members:
				continue
		counts.append(f'{group.base}:{(group if grouped else members[0]).sourceline}: {len(members)}')
	return '; '.join(counts)

def _memberIdentity(node):
	# What tells the members of an ordered collection apart, which has no split key: their tag, value or reference, and name or label
	return (node.tag, (node.text or '').strip(), node.findtext_local('SHORT-NAME'), node.findtext_local('SHORT-LABEL'))

def _orderInFiles(instance, element, grouped):
	# Each file's members in order by name or label, so the file whose members or order differ can be found
	listed = []
	for node in instance._nodes():
		group = node.find_local(element._xmlname) if grouped else node
		if group is None:
			continue
		tags, members = _element_children(group)
		if not grouped:
			members = [m for t, m in zip(tags, members) if instance._xmlchildren.get(t, (None,))[0] is element]
			if not members:
				continue
		names = [m.findtext_local('SHORT-NAME') or m.findtext_local('SHORT-LABEL') or (m.text or '').strip() or m.local_name for m in members[:10]]
		listed.append(f'{group.base}:{(group if grouped else members[0]).sourceline}: {", ".join(names)}{", ..." if len(members) > 10 else ""} ({len(members)})')
	return '; '.join(listed)

def getLoadIssues():
	return list(_load_issues)

def clearLoadIssues():
	_load_issues.clear()

class ContainerBase:
	# All instance storage (`__xml`, `_parent`, `_binding`,
	# `_aggregations`) lives on XmlBase. In compiled mode these are
	# `cdef public object` slots declared in complexbase.pxd; in
	# raw-Python mode the pxd is ignored and XmlBase has no __slots__,
	# so instances get a __dict__ that holds them. Either way,
	# ContainerBase adds no storage of its own — `__slots__=()` keeps
	# it that way and avoids the multi-base-layout conflict that arose
	# when ContainerBase declared its own __slots__ as siblings to
	# XmlBase in the generated type's bases.
	__slots__=()
	_atpMixed=False
	def _setup(self):
		self._instances.add(self)
	def _unload(self):
		# Base teardown only — the per-type generated `_unload` (emitted
		# by AutoMAT2p0.py on every cclass type) has already recursed
		# into children and cleared each binding's cdef slot before
		# chaining up here. `del` won't work on cdef public slots, so
		# reset to None.
		self._instances.discard(self)
		self._binding = None
		self._parent = None
		self._xml_clear()
		self._aggregations = None
	def _unsetup(self):
		self._instances.discard(self)
	def _setxml(self,xml,binding,parent):
		return _leaf_setxml(self, xml, binding, parent, None, None)
	@classmethod
	def _sortxml(cls, xml):
		return
	def _appendxml(self,xml):
		mismatch = self._text() != xml.text or not self._node().attribs_equal(xml)
		self._xmlappend(xml)
		if mismatch:
			if self._node().attribs_equal(xml):
				values = _valuesInFiles(self, lambda node: repr(node.text))
			else:
				values = _valuesInFiles(self, lambda node: f'{node.text!r} {node.attrib_dict()}')
			_issue('split_different_content',
				f'Error: splitted container {self} with different content in files: {values}. Will be deleted when saved.',
				file=xml.base, line=xml.sourceline, path=self, xml=xml)
			return self._delete(None)

	def __iter__(self):
		return singleiterator(self)
	def __getitem__(self,key):
		return self._subscript(key)
	def _subscript(self,key):
		# A single (non-list) container indexes as a 1-element array:
		# [0]/[-1] -> self; a string key must match the shortName. Kept as a
		# named method (not just __getitem__) so the cdef anchor
		# `_xmlbridge.XmlBase` can materialise the C-level subscript slot by
		# delegating here -- a @cython.cclass does not inherit a pure-Python
		# base's __getitem__ slot, so the slot must live on XmlBase itself.
		if isinstance(key,int):
			assert key==0 or key==-1,f'{self.__repr__()} is not an array'
			return self
		assert isinstance(self,Group.Referrable),f'Trying to index {self.__repr__()} with {key} which is not possible'
		assert self.shortName.val()==key,f'Cannot index {self.__repr__()} with {key}'
		return self
	def __len__(self):
		return 1
	def __bool__(self):
		return True
	def editor(self,file=None):
		if file is not None:
			file=files.get(file)
		return edit.Editor(self,file)
	def aggregations(self):
		return ()
	def children(self):
		return ()
	def _name_parts(self):
		names=[]
		cont=self
		while cont._parent is not ModelNone:
			if isinstance(cont,Group.Referrable):
				# Fast path: cached absolute path on the Referrable (set
				# by modelMethods._setxml_Referrable / _setup_Referrable).
				# Avoids walking the parent chain reading shortNames.
				cached = cont._path
				if cached:
					# Cached path is e.g. '/A/B/C'. Append segments in
					# child-first order so the caller's reversed() join
					# yields top-to-bottom path.
					names.extend(reversed(cached[1:].split('/')))
					return names
				while True:
					shortname = cont.shortName.val()
					if not shortname:
						# try to read shortName in xml file if read point is before the shortName is read interpreted from xml file
						shortname = cont._node().findtext_by_qname(
							'http://autosar.org/schema/r4.0', 'SHORT-NAME')
						if not shortname:
							# unnamed container, refer to it with the non shortName based name instead
							break
					names.append(shortname)
					cont = cont._parent
					if not isinstance(cont,Group.Referrable):
						if cont._parent is ModelNone:
							return names
						cont = cont._parent
			if isinstance(cont._binding, Element):
				# Single-child binding — `getattr(parent, name)` would
				# just return cont itself; the name alone is enough.
				names.append(cont._binding._name)
			elif cont._parent._atpMixed:
				# Mixed content keeps all roles in one sequence, so the index is the child's position within its own role
				names.append(cont._binding._name+'['+str(next(i for i, c in enumerate(getattr(cont._parent,cont._binding._name)) if c is cont))+']')
			else:
				# Multi-child binding — index into the backing list.
				names.append(cont._binding._name+'['+str(getattr(cont._parent,cont._binding._name)._list.index(cont))+']')
			cont=cont._parent
		return names
	def __str__(self):
		return '/'+'/'.join(reversed(self._name_parts()))
	def __repr__(self):
		return 'autosar.'+ '.'.join(reversed(self._name_parts()))
	def parent(self):
		"Return parent to this container."
		return self._parent
	def file(self):
		"Return list of files in arxml where this container is defined."
		def generator():
			yield from self.files()
		return ModelList(generator)

	def file_line(self):
		"Return list of file and line in arxml where this container is defined."
		def generator():
			for base, line in self.file_lines():
				if base:
					if line:
						yield f'{base}:{line}'
					else:
						yield base
		return ModelList(generator)

	def model(self):
		"Return the automat container model representing this object"
		return self
	def _xml0(self):
		"First xml node of this container, or None when it has none."
		try:
			return next(iter(self._nodes()))
		except Exception:
			nodes = getattr(self, "_xml", None)
			if nodes:
				return nodes[0]
			return None
	def _xmls(self):
		return list(self._nodes())
	def _get_position(self, in_file):
		"Character offset pugixml recorded for this container's xml in in_file, -1 when the container has no xml there that was parsed from the file"
		file = files.get(in_file)
		for xml in self._nodes():
			if file == xml.base:
				return xml.offset
		return -1
	def _set_position(self, character_no, in_file):
		"Make pugixml report character_no for this container's xml in in_file; the file's parse buffer must hold the container's tag name at that offset"
		file = files.get(in_file)
		for xml in self._nodes():
			if file == xml.base:
				xml.set_offset(character_no)
				return
		raise ValueError(f'{self} has no xml in {file}')
	def attributes(self):
		"Return the attributes belonging to this container."
		return sorted(attrib._name for attrib in self._attribs)
	def binding(self):
		"Return the binding aggregation for this container to its parent"
		return self._binding._aggregation(self._parent)
	def validate(self):
		"Run validation for this container: None if valid, else its most severe finding (an Error, Warning or Info)."
		try:
			validator = self._validator
		except:
			return
		return _worstFinding(validator, self)
	def __dir__(self):
		ret=[]
		for d in object.__dir__(self):
			if d[0]!='_' and getattr(self,d):
				ret.append(d)
		return ret

	def _prune_file(self, selectedFile):
		# Recursively drop selectedFile's contributors from the MODEL (keep other files); model-only, no xml removal. Shared with _delete so the editor split reuses the recursion while preserving the pruned file's xml.
		xmls=[xml for xml in self._nodes() if xml.base!=selectedFile]
		if len(xmls)==0:
			self._del()
		if len(xmls)==self._xmlcount():
			return
		self._set_xml(xmls[0] if len(xmls) == 1 else xmls)
		if isinstance(self,ComplexTypeBase):
			walkups = getattr(type(self), '_walkup_variants', None)
			for element in self._aggregation_descriptors:
				if walkups is not None and isinstance(element, Element):
					# Singular walk-ups keep one copy per variant but the public accessor returns only variant[0]'s -- prune every variant's copy or a dangling _c_node survives File.delete. Plural walk-ups fall through: their storage on the owner already aggregates all variants.
					variant_name = walkups.get(element._name)
					if variant_name is not None:
						getter = '_inParent_' + element._name
						for variant in getattr(self, variant_name):
							c = getattr(variant, getter)()
							if c is not ModelNone:
								c._prune_file(selectedFile)
						continue
				c=getattr(self,element._name)
				if isinstance(c,ElementList):
					for child in c._list[:]:
						child._prune_file(selectedFile)
				elif c is not ModelNone:
					c._prune_file(selectedFile)

	def _delete(self,selectedFile):
		# Capture parent and binding BEFORE _del()/_updatemodel — _del
		# routes through _unload which deletes the _parent / _binding
		# slots. Reading them later (the empty-group cleanup branches
		# below) would AttributeError on the now-torn-down container.
		parent=self._parent
		binding=self._binding
		# A deleted split-key field re-keys its element once the xml is gone; the ancestor is found while this container still knows its parent
		rekeyed = edit._keyed_ancestor(parent) if binding is not None and binding._splitkeyContributor and selectedFile is None and parent else None
		if selectedFile is None:
			xmls = list(self._nodes())
			self._del()
			self._set_xml(None)
		else:
			xml=next((xml for xml in self._nodes() if xml.base==selectedFile),None)
			if xml is None:
				return
			self._prune_file(selectedFile)
		if not parent:
			if selectedFile:
				selectedFile.delete()
			else:
				files.deleteallfiles()
		else:
			if selectedFile is None:
				for xml in xmls:
					parentxml = xml.getparent()
					base = xml.base
					xml.remove_from_parent()
					files.modified(base)
					if parentxml.child_count() == 0 and isinstance(binding,DictElements):
						# grouped values with empty group, delete group
						parentxml.remove_from_parent()
				if rekeyed is not None:
					edit._rekey(rekeyed)
			else:
				parentxml = xml.getparent()
				xml.remove_from_parent()
				files.modified(selectedFile)
				if parentxml.child_count() == 0 and isinstance(binding,DictElements):
					# grouped values with empty group, delete group
					parentxml.remove_from_parent()

# `_parent` / `_binding` / `_aggregations` / `_children` live as
# `cdef public object` slots on XmlBase (see complexbase.pxd). Direct
# assignment `self._parent = parent` goes through the cdef setter in
# compiled mode and through the __slots__ descriptor in raw-Python
# mode — both are descriptor calls, so the previous pre-bound
# `_set_parent = ContainerBase._parent.__set__` shortcut no longer
# wins anything and has been removed (it would also fail at import
# time in compiled mode where ContainerBase has __slots__=()).


def _mixedKey(mixedtype, element, node):
	"""The key a child of mixed content merges by across files, sorting first by its values: the split key of its role,
	else the short name of an identifiable child; None for a child with neither, which only merges with the same content."""
	exprs = getattr(mixedtype, '_mixedkey_' + element._name, None)
	if exprs:
		return tuple(_splitval(node, expr) for expr in exprs), element._name
	desttype = element._desttype
	if isinstance(desttype, type) and hasattr(desttype, 'shortName'):
		return (node.findtext_local('SHORT-NAME') or '',), element._name
	return None


def _storageHost(parent, binding):
	"""The container that stores `parent`'s child of `binding`: a walk-up binding keeps it on the variant below `parent`."""
	if not binding._inParent:
		return parent
	variant = (getattr(type(parent), '_walkup_variants', None) or {}).get(binding._name) or binding._inParent
	return getattr(parent, variant)[0]


def _texts(node, children):
	"""The text of mixed content `node` around its element `children`, without the whitespace that lays the file out."""
	return [node.text.strip()] + [child.tail.strip() for child in children]


def _detachChild(parent, binding, child):
	"""Take `child` out of `parent`'s storage of `binding`, leaving its xml and its own state as they are. Returns
	what _reattachChild needs to put it back at the same place, None when `child` is not stored there."""
	setter = None
	if isinstance(binding, Element) and getattr(parent, binding._name) is child:
		setter = getattr(_storageHost(parent, binding), '_set_' + binding._name)
		setter(ModelNone)
	if parent._atpMixed:
		# Mixed content keeps the children of all its roles in one list, a single one in its slot too
		store = parent._children
	elif setter is not None:
		return None, -1, setter
	else:
		store = getattr(parent, binding._name)._list
	for i, c in enumerate(store):
		if c is child:
			del store[i]
			return store, i, setter
	if setter is not None:
		setter(child)
	return None


def _reattachChild(child, token):
	"""Put `child` back where _detachChild took it from."""
	store, i, setter = token
	if store is not None:
		store.insert(i, child)
	if setter is not None:
		setter(child)

@cython.cfunc
@cython.locals(base=_XmlBaseT)
def _leaf_setxml(obj, xml, binding, parent, validate, instances):
	# `xml` is the Node being bound; read it directly. `validate` and `instances` are the type's, or None to look them up here.
	base = cython.cast(_XmlBaseT, obj)
	base._binding = binding
	base._parent = parent
	base._set_xml(xml)
	text = xml.text
	try:
		if validate is None:
			validate = obj._valueType._validate
		validate(text)
	except:
		_issue('invalid_value',
			f'Error: Invalid value {text} will be deleted when saved at {str(obj)} in file {xml.base}:{xml.sourceline}',
			file=xml.base, line=xml.sourceline, path=obj, name=binding._name, xml=xml)
		xml.remove_from_parent()
		_detachChild(parent, binding, obj)
		return False
	if instances is None:
		instances = obj._instances
	instances.add(obj)
	return True


def _withArticle(word):
	return ('an ' if word[:1] in 'AEIOU' else 'a ') + word

class ValueTypeBase():
	__slots__=()
	def _xmlstr(self):
		try:
			return self._text()
		except:
			return ''
	def val(self):
		ret=self._text()
		assert ret is not None
		return ret

class ModelReference(ValueTypeBase):
	_missingReferences = {}
	"""This primitive denotes a name based reference. For detailed syntax see the xsd.pattern.

* first slash (relative or absolute reference) [optional]
* Identifier  [required]
* a sequence of slashes and Identifiers [optional]

This primitive is used by the meta-model tools to create the references."""
	__slots__ = ()
	_valueType=None  # set to SimpleTypes.Ref after import
	_basetype=str
	def _setxml(self,xml,binding,parent):
		# Register self in the reverse-lookup dict so `target.references()`
		# can find me. Done after super() so the xml's text is in place
		# and `self.val()` returns the stored path.
		if not super()._setxml(xml,binding,parent):
			return False
		_refsByPath[self.val()].append(self)
		# A DEST naming no class this reference may point to is kept as
		# written (the file saves unchanged) but reported: reading `DEST`
		# gives ModelNone for it, so the target type is unknown.
		dests = getattr(type(self), '_dests', None)
		dest = xml.attr_get('DEST')
		if dests is not None and dest is not None and dest not in dests:
			_issue('invalid_dest',
				f'Error: Invalid DEST {dest} at {str(self)} in file {xml.base}:{xml.sourceline}, kept as written',
				file=xml.base, line=xml.sourceline, path=self, name=binding._name)
		return True
	def _unload(self):
		# Remove self from the reverse-lookup dict before super clears
		# xml — val() must still be readable here. `del` (not pop) so a
		# missing entry surfaces as a real bug.
		path = self.val()
		bucket = _refsByPath[path]
		if len(bucket) == 1:
			del _refsByPath[path]
		else:
			bucket.remove(self)
		super()._unload()
	def _valuepath(self):
		"get absolute path to reference if possible, else throw exeption"
		cont=self._xmlstr()
		if cont[0]!='/':
			return cont.rsplit('.',1)[-1]
		return 'autosar'+cont.replace('/','.')
	def validate(self):
		"Run validation for this container: None if valid, else its most severe finding (an Error, Warning or Info); a reference to a kind of item it may not point to is a Warning."
		if not self.ref():
			return Error(f'Referred model ({self.val()}) not loaded')
		finding = super().validate()
		problem = self.kindProblem()
		if problem:
			return _worse(finding, Warning(problem))
		return finding
	def kindProblem(self):
		"""Why this resolved reference points to a kind of item it may not point to, or None.

		The allowed kinds are the reference's `_dests` (from the schema). In
		this order: the target is of a kind the reference may not point to;
		the stored DEST names a kind it may not point to; the DEST names
		another kind than the target is. An unset or dangling reference gives
		None - that is the not-loaded error, not this."""
		dests = getattr(type(self), '_dests', None)
		target = self.ref()
		if not dests or not target:
			return None
		try:
			name = target.shortName.val()
		except AttributeError:
			name = None
		name = name or str(target)
		kind = _withArticle(type(target).__name__)
		if not isinstance(target, tuple(dests.values())):
			allowed = sorted(cls.__name__ for cls in dests.values())
			if len(allowed) == 1:
				listed = _withArticle(allowed[0])
			else:
				listed = 'one of ' + ', '.join(allowed[:5]) + (', ...' if len(allowed) > 5 else '')
			return f'Wrong kind of item: {name} is {kind}; this reference may only point to {listed}.'
		dest = self._node().attr_get('DEST')
		if dest is not None and dest not in dests:
			return f'Invalid DEST: {dest} is not a kind this reference may point to; {name} is {kind}.'
		if dest is not None and not isinstance(target, dests[dest]):
			return f'Wrong DEST: it names {_withArticle(dests[dest].__name__)}, but {name} is {kind}.'
		return None
	def ref(self):
		# Path-dict lookup at call time — reflects the current model
		# state, so renames and reloads are transparent. Empty val()
		# (unset ref) returns ModelNone via dict miss. `_byPath` is the
		# module-level dict at the top of this file.
		return _byPath.get(self.val(), ModelNone)

class EnumTypeBase(ValueTypeBase):
	_basetype=str
	def val(self):
		return self._valueType(self._text())

class StringTypeBase(ValueTypeBase):
	_basetype=str

class IntegerTypeBase(ValueTypeBase):
	_basetype=int
	def val(self):
		return int(self._text(),0)

class BooleanTypeBase(ValueTypeBase):
	_basetype=int
	def val(self):
		x=self._text()
		if x in ('true','1'):
			return True
		assert x in ('false','0')
		return False

class FloatTypeBase(ValueTypeBase):
	_basetype=float
	def val(self):
		return float(self._text())

class NumericalTypeBase(ValueTypeBase):
	def val(self):
		return self._valueType(self._text())
	@property
	def _basetype(self):
		try:
			return self.val().valuetype()
		except:
			return float

class ValArrayTypeBase(ValueTypeBase):
	from . import simplebase as _simplebase
	_basetype = _simplebase.SimpleArrayElement
	_AR_NS = 'http://autosar.org/schema/r4.0'
	def val(self):
		AR = self._AR_NS
		def generator(node):
			# `node` is a Node; walk its element children.
			for child in node.iterchildren():
				tag = child.tag
				if tag == '{http://autosar.org/schema/r4.0}VG':
					yield [v for v in generator(child)]
				elif tag == '{http://autosar.org/schema/r4.0}VT':
					yield child.inner_text()
				elif tag == '{http://autosar.org/schema/r4.0}VF':
					t = child.inner_text()
					try:
						yield int(t,0)
					except ValueError:
						yield float(t)
				elif tag == '{http://autosar.org/schema/r4.0}V':
					t = child.text
					try:
						yield int(t,0)
					except ValueError:
						yield float(t)
				elif tag == '{http://autosar.org/schema/r4.0}VTF':
					# Its own VF or VT
					vf = list(child.iterchildren_qname(AR, 'VF'))
					vt = list(child.iterchildren_qname(AR, 'VT'))
					# The schema allows both and neither: kept, only not read as a value
					if vf:
						if len(vf) > 1:
							raise AssertionError('Invalid data content')
						if vt:
							raise ValueError('A VTF holds one VF or one VT')
						t = vf[0].inner_text()
						try:
							yield int(t,0)
						except ValueError:
							yield float(t)
					elif vt:
						if len(vt) > 1:
							raise AssertionError('Invalid data content')
						yield vt[0].inner_text()
					else:
						raise ValueError('A VTF holds one VF or one VT')
		vals = list(generator(self._node()))
		return self._basetype(vals)

	def _setxml(self,xml,binding,parent):
		super()._setxml(xml,binding,parent)
		# A flat list of plain numbers always converts, so only other content needs val() as the check
		if type(self)._basetype is ValArrayTypeBase._simplebase.SimpleArrayElement and _xmlbridge.plain_number_children(self._node()):
			return
		try:
			self.val()
		except AssertionError:
			_issue('invalid_content',
				f'Error: Invalid content will be deleted when saved at {str(self)} in file {xml.base}:{xml.sourceline}',
				file=xml.base, line=xml.sourceline, path=self, name=binding._name, xml=xml)
			self._instances.discard(self)
			xml.remove_from_parent()
			_detachChild(parent, binding, self)
			return
		except ValueError as e:
			# The schema allows it, as text among numbers or groups of different lengths: it is kept, only val() cannot read it as one array
			_issue('unreadable_values',
				f'Warning: The values at {str(self)} in file {xml.base}:{xml.sourceline} are kept but cannot be read as one array: {e}',
				file=xml.base, line=xml.sourceline, path=self, name=binding._name)
	def _set(self,selectedFile,value):
		val = self._valueType(value)
		for child in self.children()[:]:
			child.editor(selectedFile).delete()
		def setter(model, val):
			for subval in val:
				if isinstance(subval, (float,int)):
					model.v.append(subval)
				elif isinstance(subval, str):
					model.vt.append(subval)
				else:
					vg = getattr(model,'vg').append()
					setter(vg,subval)
		setter(self.editor(selectedFile), val)



class GroupBase(object):
	__slots__=()
	def __getattr__(self, name):
		if name.startswith("_inParent_") or name.startswith("_aggregation_"):
			raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")
		in_parent = f"_inParent_{name}"
		method = getattr(type(self), in_parent, None)
		if method is not None:
			try:
				return method(self)
			except AttributeError:
				return None
		aggr = f"_aggregation_{name}"
		method = getattr(type(self), aggr, None)
		if method is not None:
			try:
				return method(self)
			except (AttributeError, AssertionError):
				return ModelList(lambda: iter([]))
		raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")

	@classmethod
	def instances(cls):
		# _instances is a set (O(1) add/remove); callers expect a list
		# they can iterate / index, so materialise here.
		if issubclass(cls,ContainerBase):
			return list(cls._instances)
		ret=[]
		for subclass in cls.__subclasses__():
			if issubclass(subclass,ContainerBase):
				ret.extend(subclass._instances)
		return ret

class Aggregations():
	__slots__=('_parent',)
	def __init__(self,parent):
		self._parent = parent
	def __getitem__(self, key):
		return self._parent._aggregation_descriptors[key]._aggregation(self._parent)
	def __len__(self):
		return len(self._parent._aggregation_descriptors)
	def __getattr__(self, val):
		return getattr(self._parent, '_aggregation_' + val)()
	def __dir__(self):
		return [e._name for e in self._parent._aggregation_descriptors]
	def __repr__(self):
		return repr(self._parent)+'.aggregations()'
	def __iter__(self):
		for a in self._parent._aggregation_descriptors:
			yield a._aggregation(self._parent)
	def index(self,value, *args, **kwargs):
		return next(idx for idx, val in enumerate(self.__iter__()) if val == value)
	def __contains__(self,val):
		try:
			next((e for e in self if e==val))
			return True
		except:
			return False
	def __bool__(self):
		return bool(self._parent._aggregation_descriptors)


class EcucAggregations(ModelList):
	__slots__=('_parent', '_definition')
	def __init__(self,parent):
		self._parent = parent
		self._definition = self._parent.definition.ref()
		if isinstance(self._definition, autosar_r4p0.EcucChoiceContainerDef):
			def generator():
				for e in self._definition.choice:
					yield _createEcucAggregation(self._parent,e)
		elif isinstance(self._definition, autosar_r4p0.EcucModuleDef):
			def generator():
				for e in self._definition.container:
					yield _createEcucAggregation(self._parent,e)
		elif isinstance(self._definition, autosar_r4p0.EcucParamConfContainerDef):
			def generator():
				for e in self._definition.subContainer + self._definition.parameter + self._definition.reference:
					yield _createEcucAggregation(self._parent,e)
		else:
			generator = ().__iter__
		super().__init__(generator)
	def __getattr__(self, val):
		e = getattr(self._definition, val, None)
		if isinstance(e, Group.EcucDefinitionElement):
			return _createEcucAggregation(self._parent, e)
		# `val` is either absent on the refined def or resolves to
		# something that isn't an Ecuc definition element. Mirror the
		# refined→base walk that EcucContainerValue.__getattr__ does so
		# a name dropped by the refinement (but still present on the
		# base def) returns ModelNone. A true typo still raises.
		# Walk up to find the enclosing module def. `cont` may be ModelNone from the start
		# (the module definition ARXML was not loaded, so self._definition is unresolved) or
		# become ModelNone mid-walk; ModelNone.parent() is ModelNone, so guard the loop with
		# its falsiness to avoid an infinite walk, then treat "no module def" as unknown attr.
		cont = self._definition
		while cont and not isinstance(cont, autosar_r4p0.EcucModuleDef):
			cont = cont.parent()
		if not isinstance(cont, autosar_r4p0.EcucModuleDef):
			raise AttributeError(f'{val} is not a valid aggregation to {self._parent}')
		autosardef_base = cont.refinedModuleDef.ref()
		if not autosardef_base:
			raise AttributeError(f'{val} is not a valid aggregation to {self._parent}')
		# Single dict lookup against the global path → object table.
		# The refined definition's path within `cont` (the module def)
		# mirrors 1:1 onto the base def's children, so:
		#   <base_module>._path + <relative_path_under_refined_module> + /val
		# is the absolute path of the equivalent base definition.
		rel = self._definition._path[len(cont._path):]
		target = _byPath.get(autosardef_base._path + rel + '/' + val)
		if not isinstance(target, Group.EcucDefinitionElement):
			raise AttributeError(f'{val} is not a valid aggregation to {self._parent}')
		return ModelNone
	def __dir__(self):
		if isinstance(self._definition, autosar_r4p0.EcucChoiceContainerDef):
			return [e.shortName.val() for e in self._definition.choice]
		elif isinstance(self._definition, autosar_r4p0.EcucModuleDef):
			return [e.shortName.val() for e in self._definition.container]
		elif isinstance(self._definition, autosar_r4p0.EcucParamConfContainerDef):
			return [e.shortName.val() for e in self._definition.subContainer + self._definition.parameter + self._definition.reference]
		else:
			return []
	def __repr__(self):
		return repr(self._parent)+'.ecucAggregations()'

class ComplexTypeBase(ContainerBase):
	__slots__=()
	def children(self):
		def generator():
			for a in self._aggregation_descriptors:
				elist=getattr(self,a._name)
				if isinstance(elist, ModelList):
					for e in elist:
						yield e
				elif elist:
					yield elist
		return ModelList(generator)
	def _setup(self):
		self._instances.add(self)
		# Iterate the public aggregations, not `_xmlchildren`: walk-up
		# (`_inParent`) bindings live only on the *-Def parent's
		# aggregation list now, so visiting them through the parent's
		# @property reaches the conditional's storage transparently and
		# no consumer-side `_inParent` check is needed.
		for element in self._aggregation_descriptors:
			element._setup(self)
	def _unload(self):
		# The per-type generated `_unload` (emitted by AutoMAT2p0.py)
		# already recursed into each binding's children and cleared the
		# cdef storage slot before chaining up here. Base teardown only.
		# `del` won't work on XmlBase's cdef public slots — reset to None.
		super()._unsetup()
		self._binding = None
		self._xml_clear()
		self._aggregations = None
		if self._parent is ModelNone:
			# The model root rests at _parent=ModelNone/_path='' between loads (the invariants AutoMAT/__init__ established); leaving None instead sends _name_parts past the root and keeps the next load's children out of _byPath.
			self._path = ''
			return
		self._parent = None
	def _unsetup(self):
		self._instances.remove(self)
		# See _setup above for rationale on iterating
		# `_aggregation_descriptors` instead of `_xmlchildren`.
		for element in self._aggregation_descriptors:
			element._unsetup(self)
	@classmethod
	def _sortxml(cls, node):
		# `node` is a Node. Reorder this element's children into schema
		# order (stable by `_xmlchildren` key), dropping unknown tags and
		# empty DictElements groups, recursing into each child. Comments are
		# kept: each anchors to the element that follows it and moves with
		# it through the reorder; trailing comments stay last in the parent.
		if cls._atpMixed:
			return
		xmlchildren = cls._xmlchildren
		items = []  # (key, [anchored comments], childNode) in document order
		pending = []  # comments awaiting their next element sibling
		for child, is_element in list(node.iterchildren_all()):
			if not is_element:
				pending.append(child)
				continue
			try:
				element, key = xmlchildren[child.tag]
			except KeyError:
				child.remove_from_parent()
				continue
			if isinstance(element, DictElements):
				# Empty means no children at all -- a group holding only
				# comments is kept (dropping it would delete the comments).
				if next(child.iterchildren_all(), None) is None:
					child.remove_from_parent()
					continue
				element._sortxml(child)
			else:
				element._desttype._sortxml(child)
			items.append((key, pending, child))
			pending = []
		# Stable sort by schema key, then re-append in order (append_child
		# unlinks + re-adds within the same document).
		items.sort(key=lambda kc: kc[0])
		for _key, comments, child in items:
			for c in comments:
				node.append_child(c)
			node.append_child(child)
		for c in pending:
			node.append_child(c)
	def _setxml(self,xml,binding,parent):
		_complex_setxml(self, xml, binding, parent, None)
	def _appendxml(self,xml):
		if not self._node().attribs_equal(xml) and xml.getparent() is not None:
			# ignore errors in root container == schema reference differences
			_issue('split_different_attributes',
				f'Warning: splitted container {self} with different attributes in file {xml.base}:{xml.sourceline} ({xml.attrib_dict()} vs {self._node().attrib_dict()}).',
				file=xml.base, line=xml.sourceline, path=self)
		self._xmlappend(xml)
		# Lazy-allocate: most containers have no Elements (multi) children.
		children = None
		xmlchildren = self._xmlchildren
		# Same single-vs-multi dispatch as _setxml: Element/DictElements go
		# straight to _appendxmldata (no list build), Elements is batched so
		# its _appendxmls can sort/merge across all xml contributors at once.
		# Snapshot (see _setxml): the KeyError branch removes the current node in place.
		tags, nodes = _element_children(xml)
		for i in range(len(nodes)):
			tag = tags[i]
			child = nodes[i]
			try:
				element,_=xmlchildren[tag]
			except KeyError:
				_issue('unexpected_element',
					f'Error: Unexpected element {tag} in file {child.base} line {child.sourceline}. Will be deleted if file saved',
					file=child.base, line=child.sourceline, path=self, tag=tag, xml=child)
				child.remove_from_parent()
				# ignore unexpected children
				continue
			etype = type(element)
			if etype is Elements:
				if children is None:
					children = defaultdict(list)  # ordered since python 3.7
				children[element].append(child)
				continue
			if etype is Element:
				cython.cast(Element, element)._appendxmldata(self, child)
			else:
				element._appendxmldata(self, child)
		if children is None:
			return
		for element, childs in children.items():
			element._appendxmls(self,childs)
	def aggregations(self):
		# Aggregations is a thin __slots__=('_parent',) wrapper — cheaper to
		# build than to cache (the cache slot would cost one machine-word per
		# ContainerBase instance, a real expense across million-node models).
		return Aggregations(self)

@cython.cfunc
@cython.locals(base=_XmlBaseT, tags=list, nodes=list, i=cython.Py_ssize_t, entry=tuple)
def _complex_setxml(obj, xml, binding, parent, instances):
	# `instances` is the type's instance set, or None to look it up here.
	base = cython.cast(_XmlBaseT, obj)
	base._binding = binding
	base._parent = parent
	base._set_xml(xml)
	if instances is None:
		instances = obj._instances
	instances.add(obj)
	# Lazy-allocate: most containers have no Elements (multi) children, so
	# the defaultdict is wasted. Allocate only when one is actually seen.
	children = None
	xmlchildren = obj._xmlchildren
	# Single-child descriptors (Element, DictElements) are dispatched
	# immediately via _setxmldata; only multi-child Elements need batching
	# because Elements._setxmls sorts/group-keys across the full xml list.
	# `type(...) is Elements` (strict) so DictElements lands in the
	# immediate path despite subclassing Elements.
	# The child list is a snapshot: the error branch below removes the current node in place.
	tags, nodes = _element_children(base._node())
	for i in range(len(nodes)):
		tag = tags[i]
		child = nodes[i]
		entry = xmlchildren.get(tag)
		if entry is None:
			_issue('unexpected_element',
				f'Error: Unexpected element {tag} in file {child.base} line {child.sourceline}. Will be deleted if file saved',
				file=child.base, line=child.sourceline, path=obj, tag=tag, xml=child)
			child.remove_from_parent()
			continue
		element = entry[0]
		etype = type(element)
		if etype is Elements:
			if children is None:
				children = defaultdict(list)
			children[element].append(child)
			continue
		# Element or DictElements: handle one xml at a time. The casts make these direct C calls.
		if etype is Element:
			cython.cast(Element, element)._setxmldata(obj, child)
		elif etype is DictElements:
			cython.cast(DictElements, element)._setxmldata(obj, child)
		else:
			element._setxmldata(obj, child)
	if children is None:
		return
	for element, xmlchilds in children.items():
		element._setxmls(obj, xmlchilds)

# Per type, how its `_setxml` runs during a load: (1, None, instances) generic container or (2, validate, instances) generic leaf, both called directly in C; (0, None, None) its own `_setxml`
_setxml_plans = {}
_COMPLEX_SETXML = ComplexTypeBase._setxml
_LEAF_SETXML = ContainerBase._setxml

@cython.cfunc
def _setxml_plan(cls):
	f = getattr(cls, '_setxml', None)
	vt = getattr(cls, '_valueType', None)
	if f is _COMPLEX_SETXML:
		plan = (1, None, getattr(cls, '_instances', None))
	elif f is _LEAF_SETXML and isinstance(vt, type) and hasattr(vt, '_validate'):
		plan = (2, vt._validate, getattr(cls, '_instances', None))
	else:
		plan = (0, None, None)
	_setxml_plans[cls] = plan
	return plan

@cython.cfunc
@cython.locals(plan=tuple)
def _setxml_any(obj, xml, binding, parent):
	cls = type(obj)
	plan = _setxml_plans.get(cls)
	if plan is None:
		plan = _setxml_plan(cls)
	kind = plan[0]
	if kind == 1:
		return _complex_setxml(obj, xml, binding, parent, plan[2])
	if kind == 2:
		return _leaf_setxml(obj, xml, binding, parent, plan[1], plan[2])
	return obj._setxml(xml, binding, parent)


class MixedStringBase(ComplexTypeBase):
	# `_children` storage lives on MixedXmlBase (cdef public slot in
	# complexbase.pxd) — generated type classes whose MRO pulls in
	# MixedStringBase / MixedBase use `MixedXmlBase` as their first
	# base, so the slot is always available. In raw-Python mode the
	# pxd is ignored and `_children` lives in instance __dict__ (XmlBase
	# has no __slots__ in raw mode, so the dict exists by default).
	__slots__=()
	def __init__(self):
		self._children = []
		super().__init__()
	def _setxml(self, xml, binding, parent):
		self._binding = binding
		self._parent = parent
		self._set_xml(xml)
		self._instances.add(self)
		self._children.clear()
		xmlchildren = self._xmlchildren
		# Snapshot (see ComplexTypeBase._setxml): the KeyError branch removes the current node.
		tags, nodes = _element_children(self._node())
		for i in range(len(nodes)):
			tag = tags[i]
			child = nodes[i]
			try:
				element,_=xmlchildren[tag]
			except KeyError:
				_issue('unexpected_element',
					f'Error: Unexpected element {tag} in file {child.base} line {child.sourceline}. Will be deleted if file saved',
					file=child.base, line=child.sourceline, path=self, tag=tag, xml=child)
				child.remove_from_parent()
				continue
			childobj=element._desttype()
			self._children.append(childobj)
			if isinstance(element, Element):
				# A single role, as the label of a value group, reads from its slot
				getattr(self, '_set_' + element._name)(childobj)
			_setxml_any(childobj, child,element,self)
	def _appendxml(self,xml):
		# Mixed content split over files merges when every file holds the same content (one entry listing all files), by the keys of its children, or child by child when they have none; else differing content is rejected like a differing leaf value
		if self._node().tostring() != xml.tostring():
			if self._mergeKeyed(xml) or self._mergeByPlace(xml):
				return
			self._xmlappend(xml)
			_issue('split_different_content',
				f'Error: splitted container {self} with different mixed-string content in files: {_valuesInFiles(self, _xmlText)}. Will be deleted when saved.',
				file=xml.base, line=xml.sourceline, path=self, xml=xml)
			return self._delete(None)
		self._xmlappend(xml)
		# Same content means the same children in the same order: each child takes its copy in this file, so an edit of a child reaches every file
		tags, nodes = _element_children(xml)
		for child, node in zip(self._children, nodes):
			child._appendxml(node)
	def _mergeKeyed(self, xml):
		"""Merge the content another file holds by the keys of the children, keeping the order of both files: a child of
		the other file not here goes, in key order, among the children between the last child both hold and the next one.
		False, with nothing changed, when a child of either has no key, or for text, whose words are its content."""
		tags, nodes = _element_children(xml)
		if not isinstance(self, MixedBase) or not self._children or not nodes:
			return False
		xmlchildren = self._xmlchildren
		incoming = []
		for i in range(len(nodes)):
			entry = xmlchildren.get(tags[i])
			if entry is None:
				return False
			key = _mixedKey(type(self), entry[0], nodes[i])
			if key is None:
				return False
			incoming.append((key, entry[0], nodes[i]))
		keys = []
		for child in self._children:
			key = _mixedKey(type(self), child._binding, child._node())
			if key is None:
				return False
			keys.append(key)
		self._xmlappend(xml)
		last = -1
		pending = []
		for key, element, node in incoming:
			found = next((i for i in range(last + 1, len(keys)) if keys[i] == key), None)
			if found is None:
				pending.append((key, element, node))
				continue
			last = self._injectKeyed(pending, keys, last, found)
			pending = []
			self._children[last]._appendxml(node)
		self._injectKeyed(pending, keys, last, len(keys))
		return True
	def _mergeByPlace(self, xml):
		"""Merge the content another file holds child by child, each with the child at its place as containers merge; False, with nothing changed, when the files hold other children or text."""
		tags, nodes = _element_children(xml)
		here = self._node()
		mine_tags, mine = _element_children(here)
		if not isinstance(self, MixedBase) or len(nodes) != len(self._children) or list(mine_tags) != list(tags) or len(mine) != len(self._children):
			return False
		if _texts(here, mine) != _texts(xml, nodes):
			return False
		self._xmlappend(xml)
		# A differing value deletes itself from the children while they merge
		for child, node in list(zip(self._children, nodes)):
			child._appendxml(node)
		return True
	def _injectKeyed(self, pending, keys, last, end):
		"""Put the children of `pending` among the children after `last` and before `end`, each before the first of them
		with a greater key. Returns where the child at `end` is then."""
		for key, element, node in pending:
			at = next((i for i in range(last + 1, end) if keys[i] > key), end)
			childobj = element._desttype()
			self._children.insert(at, childobj)
			keys.insert(at, key)
			_setxml_any(childobj, node, element, self)
			end += 1
		return end
	def children(self):
		def generator():
			for c in self._children:
				yield c
		return ModelList(generator)
	def mixedstring(self):
		def generator():
			text=self._text()
			yield text.strip() if text else ''
			for child in self.children():
				yield child
				tail=child._node().tail
				yield tail.strip() if tail else ''
		return ModelList(generator)
	@classmethod
	def _sortxml(cls, xml):
		# Mixed content keeps its order, which is its content; each child still sorts its own content, as a pin or a VTF
		for child in xml.iterchildren():
			entry = cls._xmlchildren.get(child.tag)
			if entry is not None and isinstance(entry[0]._desttype, type):
				entry[0]._desttype._sortxml(child)

class MixedBase(MixedStringBase, ValueTypeBase):
	__slots__=()
	_basetype=str
	def val(self):
		"""Inner mixed-content as ARXML string: text + serialized children."""
		return self._node().tostring().decode('utf-8')

class InstanceRefBase(ComplexTypeBase):
	__slots__=()
	def val(self):
		return str(self.iref())
	def iref(self):
		children=self.children()
		context = {}
		target = None
		for aggregation in reversed(self.aggregations()):
			if issubclass(aggregation.desttype(), ModelReference):
				assert aggregation.upperMultiplicity() == 1, f"Error in AutoMAT: instance ref {self} is invalid"
				target = aggregation[0].ref()
				break
		if not target:
			return ModelNone
		for child in children:
			if isinstance(child, ModelReference):
				ref = child.ref()
				if not ref:
					return ModelNone
				if ref is not target and  hasattr(ref, '_isOfType'):
					s = getattr(ref,ref._isOfType).ref().__repr__()
					context[s] = ref
		if not context:
			# iref without valid target or context set
			return ModelNone
		top = target.__repr__()
		sortedcontext = []
		while context:
			for s, ref in context.items():
				if top.startswith(s):
					context.pop(s)
					top = ref.__repr__()
					sortedcontext.append(ref)
					break
			else:
				return ModelNone
				# iref with context that do not link together
		sortedcontext.reverse()
		return InstanceRef(sortedcontext,target)

class PrototypeBase(ComplexTypeBase):
	__slots__=()
	def isOfType(self):
		return InstanceRef([self,],getattr(self,self._isOfType).ref())

class EcucValueTypeBase(ComplexTypeBase):
	__slots__=()
	def __bool__(self):
		return self.value.__bool__()
	def _xmlstr(self):
		try:
			return self.value._text()
		except:
			return ''
	def val(self):
		try:
			return self._valueType(self.value._text())
		except:
			#todo, should never get here, container should not exist if value is invalid
			try:
				return self.definition.ref().defaultValue.val()
			except:
				return ModelNone
	@property
	def _valueType(self):
		#try:
		deftype=type(self.definition.ref())
		#except:
		#	return ModelNone
		if deftype is autosar_r4p0.EcucBooleanParamDef:
			return autosar_r4p0.SimpleTypes.Boolean
		elif deftype is autosar_r4p0.EcucIntegerParamDef:
			return autosar_r4p0.SimpleTypes.Integer
		elif deftype is autosar_r4p0.EcucFloatParamDef:
			return autosar_r4p0.SimpleTypes.Float
		elif deftype in (autosar_r4p0.EcucEnumerationParamDef,autosar_r4p0.EcucFunctionNameDef,autosar_r4p0.EcucLinkerSymbolDef,autosar_r4p0.EcucMultilineStringParamDef,autosar_r4p0.EcucStringParamDef):
			return autosar_r4p0.SimpleTypes.VerbatimString
		elif issubclass(deftype,autosar_r4p0.Group.EcucAbstractReferenceDef):
			return autosar_r4p0.SimpleTypes.Ref
		else:
			raise AssertionError('Automat error')

	@property
	def _basetype(self):
		try:
			deftype=type(self.definition.ref())
		except:
			return ModelNone
		if deftype is autosar_r4p0.EcucBooleanParamDef:
			return bool
		elif deftype is autosar_r4p0.EcucIntegerParamDef:
			return int
		elif deftype is autosar_r4p0.EcucFloatParamDef:
			return float
		elif deftype in (autosar_r4p0.EcucEnumerationParamDef,autosar_r4p0.EcucFunctionNameDef,autosar_r4p0.EcucLinkerSymbolDef,autosar_r4p0.EcucMultilineStringParamDef,autosar_r4p0.EcucStringParamDef):
			return str
		elif issubclass(deftype,autosar_r4p0.Group.EcucAbstractReferenceDef):
			return str
		else:
			raise AssertionError('Automat error')
	
class InstanceRef():
	__slots__=('_contexts', '_target')
	def __init__(self,contexts,target):
		self._contexts=contexts
		self._target=target
	def isOfType(self):
		contexts=self._contexts[:]
		contexts.append(self._target)
		return InstanceRef(contexts,getattr(self._target,self._target._isOfType).ref())
	def context(self):
		if len(self._contexts) > 1:
			contexts = self._contexts[:-1]
			return InstanceRef(contexts, self._contexts[-1])
		else:
			return self._contexts[0]
	def __dir__(self):
		ret = list(self._target.__dir__())
		ret.append('context')
		return ret
	def __repr__(self):
		contexts=list(self._contexts)
		contexts.reverse()
		ret=self._target.__repr__()
		for context in contexts:
			targetpath=context.__repr__()
			root=getattr(context,context._isOfType).ref().__repr__()
			ret=targetpath + '.isOfType()'+ret.removeprefix(root)
		return ret
	def __getattr__(self,name):
		ret=getattr(self._target,name)
		if isinstance(ret,Group.ARObject):
			return InstanceRef(self._contexts[:],ret)
		elif isinstance(ret,ElementList):
			def generator():
				for child in ret:
					yield InstanceRef(self._contexts[:],child)
			return InstanceRefList(generator, self, ret._element)
		return ret
	def __eq__(self, other):
		if isinstance(other, str):
			other = eval(other)
		if isinstance(other, InstanceRef):
			if self._target != other._target:
				return False
			for this, theirs in zip(self._contexts, other._contexts):
				if this != theirs:
					return False
			return True
		return False
	def __hash__(self):
		return 0x48564 ^ hash(self._target) ^ hash(tuple(self._contexts))

class Aggregation(ModelList):
	__slots__=('_element', '_instance')
	@property
	def __doc__(self):
		# Element/Elements store the descriptor docstring under _doc (slot).
		try:
			return self._element._doc
		except AttributeError:
			return ''
	def upperMultiplicity(self):
		return self._element._numInstancesMax
	def lowerMultiplicity(self):
		return self._element._numInstancesMin
	def name(self):
		return self._element._name
	def parent(self):
		"Return parent to this aggregation."
		return self._instance
	def sortable(self):
		if self.upperMultiplicity()==1:
			return False
		return self._element._isOrdered
	def isProperty(self):
		return self._element._property
	def desttype(self):
		return self._element._desttype if not isinstance(self._element,DictElements) else list(self._element._desttype.values())
	def _get_desttype_class(self):
		if not isinstance(self._element._desttype,type):
			# EcucAggregation bindings carry an empty desttype dict (the Ecuc
			# DEFINITION decides the value type, not an XSD union) -- return
			# None instead of raising StopIteration, which escaped GoMAT's
			# createEditor and silently killed inline editing of Ecuc params.
			return next(iter(self._element._desttype.values()), None)
		return self._element._desttype
	def __iter__(self):
		val = getattr(self._instance, self._element._name)
		if val:
			yield val
	def __dir__(self):
		list_dir = super().__dir__()
		ret=list(e for e in list_dir if e[0]!='_')
		if self._element._property:
			desttype=self._get_desttype_class()
			if issubclass(desttype,ModelReference):
				ret.append('values')
			elif hasattr(desttype._valueType,'values'):
				ret.append('values')
			elif hasattr(desttype._valueType,'_regex'):
				ret.append('regex')
			ret.append('valuetype')
		return ret
	def __getattr__(self, val):
		if val in ('values','regex','valuetype') and self._element._property:
			desttype=self._get_desttype_class()
			if val == 'values':
				if issubclass(desttype,ModelReference):
					def values():
						ret=set()
						for group in desttype._dests.values():
							ret.update(group.instances())
						return [str(e) for e in ret]
					return values
				elif hasattr(desttype._valueType,'values'):
					return desttype._valueType.values
			elif val == 'regex' and hasattr(desttype._valueType,'_regex'):
				return lambda: desttype._valueType._regex
			elif val == 'valuetype':
				return lambda: desttype._valueType
		return ModelList.__getattr__(self, val)
	def __repr__(self):
		return self._instance.__repr__()+'.'+self.name()
	def __str__(self):
		return self._instance.__str__() +'/'+self.name()
	def __getitem__(self, key):
		child = getattr(self._instance,self._element._name)
		if key != 0:
			raise IndexError()
		if not child:
			return ModelNone
		return child
	def index(self, value):
		if getattr(self._instance,self._element._name) is not value:
			raise ValueError(f'ValueError: {value} is not aggregation')
		return 0
	def __len__(self):
		if not getattr(self._instance,self._element._name):
			return 0
		return 1
	def __hash__(self):
		return id(self)
	def __init__(self,instance,element):
		self._instance = instance
		self._element = element
		super().__init__(self.__iter__)
	def validate(self):
		"Run validation for this container: None if valid, else its most severe finding (an Error, Warning or Info)."
		if not self._instance._atpMixed:
			mult=len(self)
			if not self.lowerMultiplicity()<=mult:
				return Error('multiplicity low')
			if not mult<=self.upperMultiplicity():
				return Error('multiplicity to high')
		validator = getattr(self._instance, '_validator'+self._element._name, None)
		if not validator:
			return
		return _worstFinding(validator, self._instance, self)

def _createEcucAggregation(instance,definition):
	# Parameter and reference values without their value child (no VALUE /
	# VALUE-REF / VALUE-IREF) are treated as non-existing throughout the
	# ecuc layer -- they cannot be evaluated. Containers have no value.
	value_required = False
	if isinstance(definition, autosar_r4p0.Group.EcucContainerDef):
		if isinstance(instance, autosar_r4p0.EcucModuleConfigurationValues):
			containers = instance.container
		else:
			containers = instance.subContainer
	elif isinstance(definition, autosar_r4p0.Group.EcucParameterDef):
		containers = instance.parameterValue
		value_required = True
	elif isinstance(definition, autosar_r4p0.Group.EcucAbstractReferenceDef):
		containers = instance.referenceValue
		value_required = True
	else:
		# invalid definition
		return ModelNone
	def configured(child):
		return child.definition.ref() is definition and (not value_required or child.value)
	if not definition.upperMultiplicityInfinite.val() and definition.upperMultiplicity.val() in (1, ModelNone):
		def generator():
			ret=next((child for child in containers if configured(child)), False)
			if ret:
				yield ret
		return EcucAggregation(generator,instance,definition)
	elif definition.requiresIndex.val():
		def generator():
			for ret in sorted((child for child in containers if configured(child)), key=lambda e:e.index.val() if e.index else 0xFFFFFFFF):
				yield ret
	else:
		def generator():
			for child in containers:
				if configured(child):
					yield child
	return EcucList(generator,instance,definition)


class EcucAggregation(Aggregation):
	__slots__=('_definition',)
	__iter__ = ModelList.__iter__
	@property
	def __doc__(self):
		return self._definition.desc.l2[0].val()
	def upperMultiplicity(self):
		return 1
	def lowerMultiplicity(self):
		ret=self._definition.lowerMultiplicity.val()
		return 0 if ret==None else ret
	def name(self):
		return self._definition.shortName.val()
	def definition(self):
		return self._definition
	def parent(self):
		"Return parent to this aggregation."
		return self._instance
	def sortable(self):
		try:
			return self._definition.requiresIndex.val()
		except:
			return False
	def isProperty(self):
		return isinstance(self._definition,(Group.EcucParameterDef,Group.EcucAbstractReferenceDef))
	def desttype(self):
		return self._definition.shortName.val()
	def __eq__(self, other):
		try:
			return self._definition is other._definition and self._instance is other._instance
		except:
			return False
	def _values_general(self):
		ret=[]
		#fixa: finns redan metod, och returnerqa objekt istallet for strangar
		try:
			dests=self._definition.destination.ref()
			if not dests:
				return ret
			if isinstance(dests, ModelList):
				dests=list(dests)
			else:
				dests=[dests]
			for dest in dests[:]:
				path=[dest.shortName.val()]
				module=dest.parent()
				while type(module) is not autosar_r4p0.EcucModuleDef:
					path.append(module.shortName.val())
					module=module.parent()
				refined=module.references().parent().select.findall(lambda e: type(e) is autosar_r4p0.EcucModuleDef)
				path.reverse()
				refined=refined.select.foreach(lambda e:functools.reduce(getattr,path,e))
				dests.extend(refined)
			
			for d in dests:
				try:
					a=d.references().parent().select.findall(lambda e: isinstance(e,autosar_r4p0.Group.EcucIndexableValue))
					ret.extend(a)
				except:
					pass
		except:pass
		return ret
	def _values_EcucForeignReferenceDef(self):
		desttypexml=self._definition.destinationType.val()
		group=autosar_r4p0.Group.EcucReferenceValue.value._desttype._dests.get(desttypexml,None)
		# A destination type no reference can point to has no candidates
		return list(group.instances()) if group is not None else []
	def _values_EcucInstanceReferenceDef(self):
		# `cclass.<binding>` returns the compiled @property accessor
		# (a getset_descriptor) which has no `_desttype`. Look the bare
		# descriptor up via `_aggregation_descriptors` instead — that
		# list is populated with bare Element/Elements/DictElements
		# instances, regardless of compile mode.
		dest_cls = autosar_r4p0.Group.EcucInstanceReferenceValue.value._desttype
		target_binding = next(b for b in dest_cls._aggregation_descriptors if b._name == 'target')
		context_binding = next(b for b in dest_cls._aggregation_descriptors if b._name == 'contextElement')
		desttypexml=self._definition.destinationType.val()
		group=target_binding._desttype._dests.get(desttypexml,None)
		contexttypexml=self._definition.destinationContext.val()
		contextgroup=context_binding._desttype._dests.get(contexttypexml,None)
		# Candidates are made for a context of one element only: a context chain (types separated by spaces) or a type no
		# instance reference can point to has none
		if group is None or contextgroup is None:
			return []
		dests=set()
		dests.update(group.instances())
		contexts=set()
		contexts.update(contextgroup.instances())
		ret=[]
		for context in contexts:
			isOfType=context.isOfType().model().__repr__()
			for dest in dests:
				if dest.__repr__().startswith(isOfType):
					ret.append(InstanceRef([context,],dest))
		return ret

	def __hash__(self):
		return id(self._instance) ^ id(self._definition) ^ 0x11223344
	def __init__(self,generator,instance,definition):
		ModelList.__init__(self,generator)
		self._instance=instance
		self._definition=definition
	def _resolve_property(self, val):
		deftype=type(self._definition)
		if isinstance(self._definition,autosar_r4p0.Group.EcucAbstractReferenceDef):
			if val == 'values':
				if deftype is autosar_r4p0.EcucForeignReferenceDef:
					return self._values_EcucForeignReferenceDef
				elif deftype is autosar_r4p0.EcucReferenceDef:
					return self._values_general
				elif deftype is autosar_r4p0.EcucSymbolicNameReferenceDef:
					return self._values_general
				elif deftype is autosar_r4p0.EcucChoiceReferenceDef:
					return self._values_general
				elif deftype is autosar_r4p0.EcucInstanceReferenceDef:
					return self._values_EcucInstanceReferenceDef
				elif deftype is autosar_r4p0.EcucUriReferenceDef:
					return lambda: []
			elif val == 'valuetype':
				return lambda: str
		else:
			if val == 'defaultValue':
				if deftype is autosar_r4p0.EcucAddInfoParamDef:
					return lambda: ''
				return self._definition.defaultValue.val
			elif val == 'valuetype':
				if deftype is autosar_r4p0.EcucAddInfoParamDef:
					return lambda: str
				elif deftype is autosar_r4p0.EcucBooleanParamDef:
					return lambda: bool
				elif deftype is autosar_r4p0.EcucIntegerParamDef:
					return lambda: int
				elif deftype is autosar_r4p0.EcucFloatParamDef:
					return lambda: float
				elif deftype in (autosar_r4p0.EcucEnumerationParamDef,autosar_r4p0.EcucFunctionNameDef,autosar_r4p0.EcucLinkerSymbolDef,autosar_r4p0.EcucMultilineStringParamDef,autosar_r4p0.EcucStringParamDef):
					return lambda: str
			elif val == 'values':
				if deftype is autosar_r4p0.EcucBooleanParamDef:
					return lambda: ['true','false']
				elif deftype is autosar_r4p0.EcucEnumerationParamDef:
					return lambda: list((name.val() for name in self._definition.literal.shortName))
			elif val == 'regex':
				if deftype is autosar_r4p0.EcucLinkerSymbolDef:
					# see TPS_ECUC_02030
					return lambda: '[a-zA-Z][a-zA-Z0-9_.$%]{0,254}'
				elif deftype is autosar_r4p0.EcucFunctionNameDef:
					# see TPS_ECUC_06075
					return lambda: '[a-zA-Z_][a-zA-Z0-9_]*'
				elif hasattr(self._definition, 'regularExpression') and self._definition.regularExpression:
					return self._definition.regularExpression.val
		return None
	def __getattr__(self, val):
		if val in ('values','regex','valuetype','defaultValue') and self.isProperty():
			result = self._resolve_property(val)
			if result is not None:
				return result
		return ModelList.__getattr__(self, val)
	def __dir__(self):
		ret=list(e for e in object.__dir__(self) if e[0]!='_')
		if self.isProperty():
			for attr in ('values','regex','valuetype','defaultValue'):
				if self._resolve_property(attr) is not None:
					ret.append(attr)
		return ret
	def __bool__(self):
		# Parameter/reference values without their value child are treated
		# as non-existing, mirroring _createEcucAggregation's generators.
		required = self.isProperty()
		for ref in self._definition.references():
			child = ref.parent()
			if child.parent() is self._instance and (not required or child.value):
				return True
		return False
	def __getitem__(self, key):
		if key != 0:
			raise IndexError()
		for ref in self._definition.references():
			if ref.parent().parent() is self._instance:
				return ref.parent()
		raise IndexError()
	def index(self, value):
		for ref in self._definition.references():
			if ref.parent().parent() is self._instance:
				if ref.parent() is value:
					return 0
				break
		raise ValueError(f'ValueError: {value} is not aggregation')
	def __len__(self):
		for ref in self._definition.references():
			if ref.parent().parent() is self._instance:
				return 1
		return 0
	def validate(self):
		"Run validation for this container: None if valid, else its most severe finding (an Error, Warning or Info)."
		if self._definition==None:
			return Error('missing or not loaded module definition')
		if self.isProperty():
			mult=sum(1 for ref in self._definition.references().parent() if ref.parent() is self._instance and ref.value)
		else:
			mult=sum(1 for ref in self._definition.references().parent() if ref.parent() is self._instance)
		if not (self.lowerMultiplicity()<=mult or \
			self.lowerMultiplicity() == 1 and hasattr(self._definition,'defaultValue') and self._definition.defaultValue or \
			isinstance(self._definition, Group.EcucParameterDef) and self._definition.withAuto.val()):
			return Error('multiplicity low')
		if mult>self.upperMultiplicity():
			if self.upperMultiplicity() > 1:
				return Error('multiplicity to high')
			else:
				return Error('Value specified multiple times: ' + str(self.select.foreach(lambda e:e.file_line())))
		val_conds = getattr(self._definition,'_validationCondGrouped',None)
		if val_conds:
			return _worstFinding(val_conds, self)


class ElementList(Aggregation):
	__slots__=('_selected','_list')
	__iter__ = ModelList.__iter__
	@property
	def __doc__(self):
		try:
			return self._element._doc
		except AttributeError:
			return ''
	def __dir__(self):
		ret=super().__dir__()
		if self._selected is None and type(self._element._desttype) is dict and len(self._element._desttype) > 1:
			ret.extend((e.__name__ for e in self._element._desttype.values()))
		return ret
	def __init__(self,instance,element):
		self._selected=None
		self._list=[]
		self._instance=instance
		self._element=element
		ModelList.__init__(self, generator=self._list.__iter__)
	def _unload(self):
		for child in self._list:
			child._unload()
		# Drop the slot values so the ElementList wrapper itself is
		# also GC-friendly (its _instance back-pointer to the parent
		# would otherwise keep the parent alive).
		del self._selected
		del self._list
		del self._instance
		del self._element
	def __getattr__(self,val):
		if self._selected is None and type(self._element._desttype) is dict:
			subtype=next((e for e in self._element._desttype.values() if e.__name__==val),None)
			if subtype is not None:
				def generator():
					for e in self._list:
						if type(e) is subtype:
							yield e
				ret=ElementList(self._instance, self._element)
				ModelList.__init__(ret,generator)
				ret._selected=subtype
				return ret
		return Aggregation.__getattr__(self,val)
	def __hash__(self):
		return id(self._instance) ^ id(self._element) ^ 0x32103210
	def editor(self,file=None):
		if file is not None:
			file=files.get(file)
		return edit.Editor(self,file)
	def __getitem__(self, key):
		if isinstance(key,str):
			for e in self:
				if e.shortName.val() == key:
					return e
			raise IndexError(f'{key} is not in {self}')
		if self._selected is None:
			try:
				return self._list[key]
			except:
				return ModelNone
		# Subtype-filtered view: materialise so negative indices and slices work like a
		# plain list (islice rejects negative starts with a ValueError).
		if isinstance(key, slice):
			return ModelList(list(self)[key].__iter__)
		lst = list(self)
		if key < 0:
			key += len(lst)
		return lst[key] if 0 <= key < len(lst) else ModelNone
	def index(self, value):
		if self._selected is None:
			return self._list.index(value)
		return next(idx for idx, val in enumerate(self) if val == value)
	def __len__(self):
		if self._selected is None:
			return len(self._list)
		return sum(1 for x in self)
	def __bool__(self):
		if self._selected is None:
			return bool(self._list)
		return ModelList.__bool__(self)
	def __repr__(self):
		ret=super().__repr__()
		if self._selected is not None:
			return ret+'.'+self._selected.__name__
		return ret
	def __str__(self):
		ret=super().__str__()
		if self._selected is not None:
			ret += '/' + self._selected.__name__
		return ret

class MixedElementList(Aggregation):
	# Runtime variant used when `instance._atpMixed` is True. Children come
	# from the instance's own `_children` list filtered by desttype.
	__slots__=('_selected',)
	__iter__ = ModelList.__iter__
	__len__ = ModelList.__len__
	__bool__ = ModelList.__bool__

	def __init__(self,instance,element):
		self._selected=None
		self._instance=instance
		self._element=element
		desttype=element._desttype
		if isinstance(desttype, type):
			# Elements: single desttype class
			def generator():
				for c in instance._children:
					if isinstance(c, desttype):
						yield c
		else:
			# DictElements: dict {xmltag: cls} — filter by any value class
			def generator():
				types=tuple(desttype.values()) if desttype else ()
				for c in instance._children:
					if isinstance(c, types):
						yield c
		ModelList.__init__(self, generator)
	def __getitem__(self, key):
		if isinstance(key,str):
			for e in self:
				if e.shortName.val() == key:
					return e
			raise IndexError(f'{key} is not in {self}')
		# Materialise so int (incl. negative) and slice index like a plain list; islice
		# rejects negative starts. Mixed lists are short, so the snapshot is cheap.
		lst = list(self)
		if isinstance(key, slice):
			return ModelList(lst[key].__iter__)
		try:
			return lst[key]
		except IndexError:
			return ModelNone
	def index(self, value):
		return next(idx for idx, val in enumerate(self) if val == value)
	def __len__(self):
		return sum(1 for x in self)

class EcucList(EcucAggregation):
	__slots__=()
	def __dir__(self):
		ret=ModelList.__dir__(self)
		return ret
	@property
	def __doc__(self):
		return super().__doc__
	def upperMultiplicity(self):
		return math.inf if self._definition.upperMultiplicityInfinite.val() else self._definition.upperMultiplicity.val()
	def __getattr__(self,val):
		if self._definition.upperMultiplicity.val()==1 and len(self)==1:
			return getattr(next(self.__iter__()),val)
		return super().__getattr__(val)
		#return ModelList.__getattr__(self,val)
	def __getitem__(self,key):
		vals=tuple(self.__iter__())
		if len(vals) == 0:
			raise IndexError(f'Cannot get item from empty list at {self}')
		if isinstance(key,int):
			return vals[key]
		elif isinstance(key,slice):
			vals=vals[key]
			def generator():
				for val in vals:
					yield val
			return EcucList(generator, self._instance, self._definition)
		else:
			return next((i for i in vals if isinstance(i,Group.Referrable) and i.shortName.val()==key),ModelNone)
	def __getitem__(self, key):
		if isinstance(key,str):
			for e in self:
				if e.shortName.val() == key:
					return e
			#todo raise index error
			return ModelNone
			raise IndexError(f'{key} is not in {self}')
		return ModelList.__getitem__(self,key)
	def editor(self,file=None):
		if file is not None:
			file=files.get(file)
		return edit.Editor(self,file)
	def index(self, value):
		return ModelList.index(self,value)
	def __len__(self):
		return ModelList.__len__(self)
	def __repr__(self):
		return repr(self._instance)+'.'+self._definition.shortName.val()
	def __str__(self):
		return str(self._instance)+'/'+self._definition.shortName.val()
		
class InstanceRefList(ModelList):
	"""Generator-backed list of `InstanceRef` synthetic children.

	Built by `InstanceRef.__getattr__` when a model attribute resolves to
	an ElementList — each child is wrapped in an InstanceRef carrying the
	enclosing context. Unlike ElementList there is no `_list` and no
	splittable/ordered merge; the underlying generator is consumed each
	iteration. `_selected` mirrors the subtype-filtering pattern.
	"""
	__slots__=('_selected','_instance','_element')
	def __init__(self, generator, instance, element):
		ModelList.__init__(self, generator)
		self._selected=None
		self._instance=instance
		self._element=element
	@property
	def __doc__(self):
		try:
			return self._element._doc
		except AttributeError:
			return ''
	def __getattr__(self,val):
		if self._selected is None and type(self._element._desttype) is dict:
			subtype=next(iter(e for e in self._element._desttype.values() if e.__name__==val),None)
			if subtype is not None:
				def generator():
					for e in self._g():
						if type(e.model()) is subtype:
							yield e
				ret=InstanceRefList(generator, self._instance, self._element)
				ret._selected=subtype
				return ret
		return ModelList.__getattr__(self,val)
	


@cython.cclass
class Element:
	"""Singular-aggregation descriptor.

	One instance per binding (e.g. `Identifiable.shortName`). Metadata as
	typed cdef slots; per-parent Aggregations are built lazily by
	`_aggregation`.

	`_inParent`: attribute name on the parent (str) when the binding's
	qualifiedName-class differs from the XSD group it's physically
	declared in (atpVariation conditionals pull bindings from a
	*-Content group whose qualifiedName points at a *-Def parent);
	None otherwise. When set, consumers walk `me._parent` once before
	processing.
	"""
	_numInstancesMax=1
	_isOrdered = False
	_splitkey = ()
	_contentKey = False
	# `_desttype` is set externally by `_setup_desttypes()` (e.g.
	# `Identifiable.shortName._desttype = SimpleTypes.Identifier`) so it
	# stays `public`. The remaining slots are only assigned by `__init__`
	# / `__set_name__` (both Cython-level methods on this cclass), so
	# `readonly` suffices — Python-side mutation isn't intended.
	_owner               = cython.declare(object,        visibility='public')
	_name                = cython.declare(str,           visibility='readonly')
	_property            = cython.declare(cython.bint,   visibility='readonly')
	_numInstancesMin     = cython.declare(cython.Py_ssize_t, visibility='readonly')
	_splitkeyContributor = cython.declare(cython.bint,   visibility='readonly')
	_xmlname             = cython.declare(str,           visibility='readonly')
	_desttype            = cython.declare(object,        visibility='public')
	_doc                 = cython.declare(str,           visibility='readonly')
	_inParent            = cython.declare(str,           visibility='readonly')
	# Per-binding method names, built once instead of per loaded node
	_setname             = cython.declare(str)
	_aggrname            = cython.declare(str)
	_inparentname        = cython.declare(str)
	@cython.final
	def __get__(self, instance, owner):
		if instance is None:
			self._owner = owner
			return self
		raise AttributeError(
			f"Element binding {self._name!r} accessed via instance; "
			"instance-side access must go through the type's @property")
	@cython.final
	def _setup(self, parent):
		child = getattr(parent, self._name)
		if child:
			child._setup()
	@cython.final
	def _unload(self, parent):
		child = getattr(parent, self._name)
		if child:
			child._unload()
	@cython.final
	def _unsetup(self, parent):
		child = getattr(parent, self._name)
		if child:
			child._unsetup()
	def __init__(self,
			property: cython.bint,
			numInstancesMin: cython.Py_ssize_t,
			splitkeyContributor: cython.bint,
			xmlname: str,
			doc: str,
			inParent: object):
		self._property            = property
		self._numInstancesMin     = numInstancesMin
		self._splitkeyContributor = splitkeyContributor
		self._xmlname             = xmlname
		self._desttype            = None
		self._doc                 = doc
		self._inParent            = inParent
	def __set_name__(self, owner: object, name: str):
		self._name = name
		self._setname = '_set_' + name
		self._aggrname = '_aggregation_' + name
		self._inparentname = '_inParent_' + name
	@cython.ccall
	def _setxmldata(self, instance, xml):
		# Single xml (a Node) — caller streams one at a time. Reject
		# duplicates within the same file. For walk-up bindings the
		# variant has no public `<name>` attribute; use
		# `_inParent_<name>()` to read the variant's local storage.
		if self._inParent:
			existing = getattr(instance, self._inparentname)()
		else:
			existing = getattr(instance, self._name)
		if existing:
			_issue('multiple_contributors_single_file',
				f'Error: sub-container {instance.__str__()}/{self._name} has multiple contributors in single file. {xml.base}:{xml.sourceline} will be deleted if saved.',
				file=xml.base, line=xml.sourceline, path=instance, name=self._name, xml=xml)
			xml.remove_from_parent()
			return
		childobj = self._desttype()
		getattr(instance, self._setname)(childobj)
		# Walk-up: storage lives on `instance` (the variant), but the
		# child's logical parent is the variant's owner (the props).
		# Pre-refactor behaviour — every script that reads `child.parent()`
		# or walks `cont._parent` expects the owner here. See
		# `automattests/swdatadefprops/test.py::ChildParentContract`.
		_setxml_any(childobj, xml, self, instance._parent if self._inParent else instance)
	@cython.ccall
	def _appendxmldata(self, instance, xml):
		# Same walk-up gating as _setxmldata. `xml` is a Node.
		if self._inParent:
			existing = getattr(instance, self._inparentname)()
		else:
			existing = getattr(instance, self._name)
		if not existing:
			self._setxmldata(instance, xml)
			return
		existing._appendxml(xml)
	@cython.final
	def _aggregation(self, instance):
		# Delegate to the type class's per-binding `_aggregation_<name>`
		# method, which lazy-creates and caches the Aggregation wrapper
		# in the `__aggr_<name>` cdef slot. cclass instances have no
		# `__dict__`, so the previous `instance.__dict__[cache]` cache
		# would fail when compiled.
		return getattr(instance, self._aggrname)()


# Splitkey exprs are bare local names (no `{ns}`) in the AUTOSAR
# namespace. `.` means the element's own text; a plain name is a
# direct child; an `a/b/c` path descends through children and reads
# the leaf's text (e.g. instanceRef keys like `VALUE-IREF/TARGET-REF`).
@cython.cfunc
def _splitval(node, expr):
	if expr == '.':
		return node.text or ''
	if expr.endswith('*'):
		# Every occurrence, joined, as the context references of an instance reference
		segs = expr[:-1].split('/')
		cur = node
		for seg in segs[:-1]:
			cur = cur.find_local(seg)
			if cur is None:
				return ''
		tags, nodes = _element_children(cur)
		return '/'.join((n.text or '') for t, n in zip(tags, nodes) if t.rsplit('}', 1)[-1] == segs[-1])
	if '/' in expr:
		segs = expr.split('/')
		cur = node
		for seg in segs[:-1]:
			cur = cur.find_local(seg)
			if cur is None:
				return ''
		return cur.findtext_local(segs[-1]) or ''
	return node.findtext_local(expr) or ''

@cython.cclass
class Elements:
	"""Plural-aggregation descriptor (and base for DictElements)."""
	# Same `readonly` policy as Element — only `_desttype` is set
	# externally (by `_setup_desttypes()`).
	_owner               = cython.declare(object,        visibility='public')
	_name                = cython.declare(str,           visibility='readonly')
	_property            = cython.declare(cython.bint,   visibility='readonly')
	_numInstancesMin     = cython.declare(cython.Py_ssize_t, visibility='readonly')
	_splitkeyContributor = cython.declare(cython.bint,   visibility='readonly')
	_splitkey            = cython.declare(tuple,         visibility='readonly')
	_isOrdered           = cython.declare(cython.bint,   visibility='readonly')
	_numInstancesMax     = cython.declare(cython.Py_ssize_t, visibility='readonly')
	_xmlname             = cython.declare(str,           visibility='readonly')
	_desttype            = cython.declare(object,        visibility='public')
	_doc                 = cython.declare(str,           visibility='readonly')
	_inParent            = cython.declare(str,           visibility='readonly')
	_contentKey          = cython.declare(cython.bint,   visibility='readonly')
	# Built once instead of per loaded node
	_aggrname            = cython.declare(str)
	@cython.final
	def __get__(self, instance, owner):
		if instance is None:
			self._owner = owner
			return self
		raise AttributeError(
			f"Elements binding {self._name!r} accessed via instance; "
			"instance-side access must go through the type's @property")
	def __init__(self,
			_property: cython.bint,
			numInstancesMin: cython.Py_ssize_t,
			splitkeyContributor: cython.bint,
			splitkey: tuple,
			isOrdered: cython.bint,
			numInstancesMax: cython.Py_ssize_t,
			xmlname: str,
			doc: str,
			inParent: object,
			contentKey: cython.bint = False):
		self._property            = _property
		self._numInstancesMin     = numInstancesMin
		self._splitkeyContributor = splitkeyContributor
		self._splitkey            = splitkey
		# all Elements of non atpMixed type are actually ordered
		self._isOrdered           = isOrdered
		self._numInstancesMax     = numInstancesMax
		self._xmlname             = xmlname
		self._desttype            = None
		self._doc                 = doc
		self._inParent            = inParent
		# The key is the members' content, not an identity: members with equal content are allowed
		self._contentKey          = contentKey
	def __set_name__(self, owner: object, name: str):
		self._name = name
		self._aggrname = '_aggregation_' + name
	@cython.final
	def _aggregation(self, instance):
		return getattr(instance, self._name)
	@cython.final
	def _setup(self,parent):
		children=getattr(parent, self._name)
		if children:
			for child in children._list:
				child._setup()
	@cython.final
	def _unsetup(self,parent):
		children=getattr(parent, self._name)
		if children:
			for child in children._list:
				child._unsetup()
	@cython.final
	def _unload(self, parent):
		children=getattr(parent, self._name)
		if children:
			children._unload()
	@cython.final
	def _key_gen(self, xml, childtype=None):
		# `xml` is either a Node (from `iterchildren()` walks) or an
		# XmlBase container. Normalise to a Node so the splitkey reads
		# use one API.
		if isinstance(xml, _xmlbridge.XmlBase):
			node = xml._node()
		else:
			node = xml
		sk = self._splitkey
		if len(sk) == 1:
			k = _splitval(node, sk[0])
			if childtype is None:
				return k.lower()
			return (k + ',' + childtype.__name__).lower()
		parts = [_splitval(node, expr) for expr in sk]
		if childtype:
			parts.append(childtype.__name__)
		return ','.join(parts).lower()
	def _sortxml(self, xml):
		# NOTE: NOT @cython.final — DictElements overrides this method.
		self._desttype._sortxml(xml)
	@cython.final
	def _appendxmls(self,instance,xmls):
		# `xmls` is a list of Node (collected by the caller's child walk).
		children=getattr(instance, self._name)._list
		if not children:
			self._setxmls(instance,xmls)
			return
		if self._splitkey:
			# Splittable Elements: same splitkey identifies the same logical
			# child across files, so merge by key (mirror of
			# DictElements._appendxmldata) rather than zipping by position.
			# (splitkey ⇒ unordered is enforced by the generator.)
			desttype = self._desttype
			# Merge an incoming node into an existing child only when its splitkey is
			# UNAMBIGUOUS -- exactly one such child already and exactly one incoming
			# node with that key (a genuine cross-file split of one element). A
			# degenerate key (repeated in the existing children or the incoming set)
			# can't be matched, so every occurrence is KEPT as its own child (warned,
			# never dropped) -- merging unrelated elements would combine and then
			# delete their conflicting content.
			entries = []
			seen = {}
			incoming_count = defaultdict(int)
			for xml in xmls:
				key = self._key_gen(xml, desttype)
				first = seen.setdefault(key, xml)
				if first is not xml:
					_issue('duplicate_splitkey_kept',
						f'Warning: multiple children {str(instance)}/{self._name} with same splitkey {key!r}: first at {first.base}:{first.sourceline}, also {xml.base}:{xml.sourceline} (kept)',
						file=xml.base, line=xml.sourceline, path=instance, name=self._name)
				incoming_count[key] += 1
				entries.append((key, xml))
			existing_by_key = defaultdict(list)
			for c in children:
				existing_by_key[c._splitkey_cache].append(c)
			for key, xml in entries:
				bucket = existing_by_key.get(key)
				# Members equal in content are interchangeable, so on a content key they pair up in order
				if bucket and (self._contentKey or (len(bucket) == 1 and incoming_count[key] == 1)):
					bucket.pop(0)._appendxml(xml)
					continue
				if len(children) >= self._numInstancesMax:
					_issue('too_many_children',
						f'Error: To many children in {str(instance)}/{self._name}. {xml.base}:{xml.sourceline} will be ignored',
						file=xml.base, line=xml.sourceline, path=instance, name=self._name)
					continue
				idx = bisect.bisect_left(children, key, key=lambda e: e._splitkey_cache)
				childobj=desttype()
				children.insert(idx,childobj)
				# Walk-up: parent the new child to the owner, not the variant.
				_setxml_any(childobj, xml,self,instance._parent if self._inParent else instance)
				childobj._splitkey_cache = key
			return
		if self._isOrdered and (len(children) != len(xmls) or any(_memberIdentity(x) != _memberIdentity(c._node()) for x, c in zip(xmls, children))):
			_issue('ordered_collection_member_mismatch',
				f'Error: Ordered collection {str(instance)}/{self._name} in multiple files with different members or order: {_orderInFiles(instance, self, False)}. The members in {xmls[0].base} will be ignored.',
				file=xmls[0].base, line=xmls[0].sourceline, path=instance, name=self._name)
			return
		if len(children) != len(xmls):
			_issue('collection_member_mismatch',
				f'Error: Collection {str(instance)}/{self._name} in multiple files with different number of members: {_membersInFiles(instance, self, False)}. The members in {xmls[0].base} will be ignored.',
				file=xmls[0].base, line=xmls[0].sourceline, path=instance, name=self._name)
			return
		# Snapshot: a leaf/mixed child rejects conflicting cross-file content by
		# deleting itself from `children`, which would shift the live list mid-zip
		# and skip the next member (leaving it un-merged).
		for xml, child in zip(xmls, list(children)):
			child._appendxml(xml)
	@cython.final
	def _setxmls(self,instance,xmls):
		# `xmls` is a list of Node (collected by the caller's child walk).
		children=getattr(instance, self._name)._list
		desttype = self._desttype
		if self._splitkey:
			# Splittable Elements: create children in key-sorted order (mirror of
			# DictElements._setxmldata splitkey branch).
			# (splitkey ⇒ unordered is enforced by the generator.)
			# Pass `desttype` so the key shape matches what `_appendxmls` later
			# computes when merging another file's contribution — both sides agree
			# on the cache layout. Duplicate splitkeys are KEPT (warned, not
			# dropped): a degenerate key (no distinguishing field) would otherwise
			# collapse distinct members and lose data. `sorted` is stable, so
			# same-key entries retain document order.
			entries = []
			seen = {}
			for xml in xmls:
				key = self._key_gen(xml, desttype)
				first = seen.setdefault(key, xml)
				if first is not xml:
					_issue('duplicate_splitkey_kept',
						f'Warning: multiple children {str(instance)}/{self._name} with same splitkey {key!r}: first at {first.base}:{first.sourceline}, also {xml.base}:{xml.sourceline} (kept)',
						file=xml.base, line=xml.sourceline, path=instance, name=self._name)
				entries.append((key, xml))
			parent_for_child = instance._parent if self._inParent else instance
			for key, xml in sorted(entries, key=_entry_key):
				if len(children) >= self._numInstancesMax:
					_issue('too_many_children',
						f'Error: To many children in {str(instance)}/{self._name}. {xml.base}:{xml.sourceline} will be ignored',
						file=xml.base, line=xml.sourceline, path=instance, name=self._name)
					continue
				childobj=desttype()
				children.append(childobj)
				_setxml_any(childobj, xml,self,parent_for_child)
				childobj._splitkey_cache = key
			return
		if len(xmls) > self._numInstancesMax:
			_issue('too_many_children',
				f'Error: To many children in {str(instance)}/{self._name}. {xmls[0].base+":"+str([xml.sourceline for xml in xmls[self._numInstancesMax:]])} will be ignored',
				file=xmls[0].base, path=instance, name=self._name)
			xmls= xmls[:self._numInstancesMax]
		parent_for_child = instance._parent if self._inParent else instance
		for xml in xmls:
			childobj=desttype()
			children.append(childobj)
			_setxml_any(childobj, xml,self,parent_for_child)

# Sort keys at module level: a cpdef method cannot hold lambdas
def _entry_key(e):
	return e[0]

def _class_name(e):
	return e.__class__.__name__


@cython.cclass
class DictElements(Elements):
	@cython.final
	def _sortxml(self, node):
		# `node` is a Node (the group element). Recurse into each child
		# (dropping unknown tags); then, for unordered groups, stable-sort
		# the children by splitkey. Comments anchor to the element that
		# follows them and travel with it through the sort (see
		# ComplexTypeBase._sortxml); trailing comments stay last.
		items = []  # ([anchored comments], childNode) in document order
		pending = []
		for child, is_element in list(node.iterchildren_all()):
			if not is_element:
				pending.append(child)
				continue
			try:
				childtype = self._desttype[child.tag]
			except KeyError:
				child.remove_from_parent()
				continue
			childtype._sortxml(child)
			items.append((pending, child))
			pending = []
		if not self._isOrdered and len(items) > 1:
			def keyfn(item):
				child = item[1]
				try:
					return self._key_gen(child, self._desttype[child.tag])
				except Exception:
					return 'z'
			items.sort(key=keyfn)
			for comments, child in items:
				for c in comments:
					node.append_child(c)
				node.append_child(child)
			for c in pending:
				node.append_child(c)
	@cython.final
	def _appendxmldata(self, instance, xmlgroup):
		# Per-xml variant of _appendxmls. Either populate fresh or merge a
		# single xmlgroup into the existing children. `_aggregation_<name>()`
		# routes uniformly for walk-up variants (no public `<name>`) and
		# non-walk-up containers (lazy-creating the ElementList).
		children = getattr(instance, self._aggrname)()._list
		if not children:
			self._setxmldata(instance, xmlgroup)
			return
		desttype = self._desttype
		if self._splitkey:
			# Collect every incoming node in document order (duplicates kept). A
			# duplicate splitkey is warned, never dropped -- see _setxmls.
			entries = []
			seen = {}
			incoming_count = defaultdict(int)
			# Snapshot (see ComplexTypeBase._setxml): the KeyError branch removes the current node.
			tags, nodes = _element_children(xmlgroup)
			for i in range(len(nodes)):
				tag = tags[i]
				xml = nodes[i]
				try:
					childtype = desttype[tag]
				except KeyError:
					_issue('unexpected_element',
						f'Error: unexpected element {tag}  in file {xml.base} line {xml.sourceline}. Will be deleted if file saved',
						file=xml.base, line=xml.sourceline, path=instance, name=self._name, tag=tag, xml=xml)
					xml.remove_from_parent()
					continue
				key = self._key_gen(xml, childtype)
				first = seen.setdefault(key, xml)
				if first is not xml:
					_issue('duplicate_splitkey_kept',
						f'Warning: multiple children {str(instance)}/{self._name} with same splitkey {key!r}: first at {first.base}:{first.sourceline}, also {xml.base}:{xml.sourceline} (kept)',
						file=xml.base, line=xml.sourceline, path=instance, name=self._name)
				incoming_count[key] += 1
				entries.append((key, xml, childtype))
			# Non-ordered: merge an incoming node into an existing child only when its
			# splitkey is unambiguous (exactly one such child, exactly one incoming
			# with that key -- a genuine cross-file split). A degenerate key can't be
			# matched, so every occurrence is KEPT as its own child, not dropped and
			# not force-merged. See Elements._appendxmls.
			existing_by_key = defaultdict(list)
			for c in children:
				existing_by_key[c._splitkey_cache].append(c)
			for key, xml, childtype in entries:
				bucket = existing_by_key.get(key)
				# Members equal in content are interchangeable, so on a content key they pair up in order
				if bucket and (self._contentKey or (len(bucket) == 1 and incoming_count[key] == 1)):
					bucket.pop(0)._appendxml(xml)
					continue
				if len(children) >= self._numInstancesMax:
					_issue('too_many_children',
						f'Error: To many children in {str(instance)}/{self._name}. {xmlgroup.base}:{xmlgroup.sourceline} will be ignored',
						file=xmlgroup.base, line=xmlgroup.sourceline, path=instance, name=self._name)
					continue
				idx = bisect.bisect_left(children, key, key=lambda e: e._splitkey_cache)
				childobj=childtype()
				children.insert(idx,childobj)
				_setxml_any(childobj, xml,self,instance._parent if self._inParent else instance)
				childobj._splitkey_cache = key
			return
		xmlchildren=tuple(xmlgroup.iterchildren())
		if self._isOrdered and (len(xmlchildren) != len(children) or any(_memberIdentity(x) != _memberIdentity(c._node()) for x, c in zip(xmlchildren, children))):
			# An ordered collection is not split over files: a repeat must hold the same members in the same order (TPS_GST_00447)
			_issue('ordered_collection_member_mismatch',
				f'Error: Ordered collection {str(instance)}/{self._name} in multiple files with different members or order: {_orderInFiles(instance, self, True)}. The members in {xmlgroup.base} will be ignored.',
				file=xmlgroup.base, line=xmlgroup.sourceline, path=instance, name=self._name)
			return
		if len(xmlchildren) != len(children):
			_issue('collection_member_mismatch',
				f'Error: Collection {str(instance)}/{self._name} in multiple files with different number of members: {_membersInFiles(instance, self, True)}. The members in {xmlgroup.base} will be ignored.',
				file=xmlgroup.base, line=xmlgroup.sourceline, path=instance, name=self._name)
			return
		# Snapshot: see Elements._appendxmls -- a leaf/mixed child that rejects
		# conflicting content deletes itself from `children` mid-zip, which would
		# shift the live list and skip the next member.
		for xmlchild, child in zip(xmlchildren, list(children)):
			child._appendxml(xmlchild)
	@cython.ccall
	def _setxmldata(self, instance, xmlgroup):
		# Single xmlgroup. Refuse a duplicate group within the same file.
		# `_aggregation_<name>()` routes uniformly for walk-up variants and
		# non-walk-up containers (see _appendxmldata above).
		children = getattr(instance, self._aggrname)()._list
		if children:
			_issue('multiple_contributors_single_file',
				f'Error: sub-container {instance.__str__()}/{self._name} has multiple contributor sets in single file. {xmlgroup.base}:{xmlgroup.sourceline} will be deleted if saved.',
				file=xmlgroup.base, line=xmlgroup.sourceline, path=instance, name=self._name, xml=xmlgroup)
			xmlgroup.remove_from_parent()
			return
		desttype = self._desttype
		# Walk-up: children parent to the variant's owner, not the variant.
		parent_for_child = instance._parent if self._inParent else instance
		if self._splitkey:
			# Collect every child in document order (duplicates kept). A duplicate
			# splitkey is warned, never dropped -- a degenerate key would otherwise
			# collapse distinct members and lose data (e.g. an array [1,1,1] -> [1]).
			entries = []
			seen = {}
			# Snapshot (see ComplexTypeBase._setxml): the KeyError branch removes the current node.
			tags, nodes = _element_children(xmlgroup)
			for i in range(len(nodes)):
				tag = tags[i]
				xml = nodes[i]
				try:
					childtype = desttype[tag]
				except KeyError:
					_issue('unexpected_element',
						f'Error: unexpected element {tag}  in file {xml.base} line {xml.sourceline}. Will be deleted if file saved',
						file=xml.base, line=xml.sourceline, path=instance, name=self._name, tag=tag, xml=xml)
					xml.remove_from_parent()
					continue
				key = self._key_gen(xml, childtype)
				first = seen.setdefault(key, xml)
				if first is not xml:
					_issue('duplicate_splitkey_kept',
						f'Warning: multiple children {str(instance)}/{self._name} with same splitkey {key!r}: first at {first.base}:{first.sourceline}, also {xml.base}:{xml.sourceline} (kept)',
						file=xml.base, line=xml.sourceline, path=instance, name=self._name)
				entries.append((key, xml, childtype))
			# Key-sorted; stable, so same-key entries stay in document order
			for key, child, childtype in sorted(entries, key=_entry_key):
				if len(children) >= self._numInstancesMax:
					_issue('too_many_children',
						f'Error: To many children in {str(instance)}/{self._name}. {child.base}:{child.sourceline} will be ignored',
						file=child.base, line=child.sourceline, path=instance, name=self._name)
					continue
				childobj=childtype()
				children.append(childobj)
				_setxml_any(childobj, child,self,parent_for_child)
				childobj._splitkey_cache = key
			return

		# Snapshot (see ComplexTypeBase._setxml): the KeyError branch removes the current node.
		tags, nodes = _element_children(xmlgroup)
		for i in range(len(nodes)):
			tag = tags[i]
			xml = nodes[i]
			try:
				childtype = desttype[tag]
			except KeyError:
				_issue('unexpected_element',
					f'Error: unexpected element {tag}  in file {xml.base} line {xml.sourceline}. Will be deleted if file saved',
					file=xml.base, line=xml.sourceline, path=instance, name=self._name, tag=tag, xml=xml)
				xml.remove_from_parent()
				continue
			if len(children) >= self._numInstancesMax:
				_issue('too_many_children',
					f'Error: To many children in {str(instance)}/{self._name}. {xml.base}:{xml.sourceline} will be ignored',
					file=xml.base, line=xml.sourceline, path=instance, name=self._name)
				continue
			childobj=childtype()
			children.append(childobj)
			_setxml_any(childobj, xml,self,parent_for_child)
		if not self._isOrdered:
			children.sort(key=_class_name)


@cython.cclass
class Attribute:
	# Non-data descriptor for an XML attribute on the container.
	# `obj.<name>` returns the XML attribute value coerced via _valueType,
	# or ModelNone if absent. Generator emits
	# `<name> = complexbase.Attribute(...)` as a class attribute.
	_property=True
	_numInstancesMax=1
	# All slots set by `__init__` / `__set_name__` (Cython-level
	# methods) — no external mutation, so `readonly` is enough.
	_name             = cython.declare(str,           visibility='readonly')
	_numInstancesMin  = cython.declare(cython.Py_ssize_t, visibility='readonly')
	_valueType        = cython.declare(object,        visibility='readonly')
	_xmlname          = cython.declare(str,           visibility='readonly')
	_required         = cython.declare(cython.bint,   visibility='readonly')
	_doc              = cython.declare(str,           visibility='readonly')
	def __init__(self,
			valuetype: object,
			xmlname: str,
			required: cython.bint,
			doc: str = ''):
		self._numInstancesMin=int(required)
		self._valueType=valuetype
		self._xmlname   =xmlname
		self._required  =required
		self._doc       =doc
	def __set_name__(self, owner: object, name: str):
		self._name=name
	@cython.final
	def __get__(self, instance, owner):
		# Cython forbids default values on special methods on cclass;
		# `owner` is always supplied by the descriptor protocol.
		if instance is None:
			return self
		val = instance._node().attr_get(self._xmlname)
		if val is not None:
			# A stored value the type does not accept (an unknown enum
			# literal such as a misspelled DEST, a malformed number) reads
			# as absent rather than raising, which would fail every reader,
			# getattr with a default included.  The XML keeps the value.
			try:
				return self._valueType(val)
			except (KeyError, ValueError, AssertionError):
				return ModelNone
		return ModelNone
