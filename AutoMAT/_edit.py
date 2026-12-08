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

from copy import deepcopy
import functools
import math
import bisect
import re
from xml.sax.saxutils import escape as xml_escape

from . import *
from . import autosar_r4p0
from . import files as fileH
from .autosar_r4p0 import Group, SimpleTypes
from .complexbase import *
from .support import *
from . import simplebase
from AutoMAT import complexbase
from AutoMAT import _xmlbridge as xmlbridge



def _current_name(instance, name):
	"""`name` as the binding of `instance` is named: AutoMAT before 1.0 named the reference of a ...RefConditional
	after its target type (BswModuleEntry), as scripts still write it; the binding is now named in lower camel case (bswModuleEntry)."""
	if name[:1].isupper() and isinstance(instance, ContainerBase) and type(instance).__name__.endswith('RefConditional') and getattr(type(instance), name, None) is None:
		lower = name[0].lower() + name[1:]
		if getattr(type(instance), lower, None) is not None:
			return lower
	return name

def _norm_xml_base(base):
	"""The plain path form of a node's xml:base: a file: URL is unquoted and stripped of its scheme, backslashes become slashes."""
	if not base:
		return ""
	from urllib.parse import unquote, urlparse
	if base.startswith("file:"):
		base = unquote(urlparse(base).path.lstrip("/"))
	return base.replace("\\", "/")


def _shared_complement(cont,fileO, parentxml):
	# `fileO` is the resolved File handle -- the caller looked it up once.
	# Step 2: was this container created as a side effect of complementing the parent (e.g. a splitkey path under the parent's split caught it)?
	file_str = str(fileO)
	for xml in cont._nodes():
		if file_str == xml.base:
			return xml
	# The early return above is the ONLY exit that does not graft: every
	# path below adds at least `cont`'s xml to the file, so it is certain
	# here that a save must write it.
	fileO._modified = True
	clonedxml = cont
	binding = cont._binding
	if isinstance(binding, DictElements):
		# add group — `_xmlname` is a bare local name; namespace assumed.
		xmlgroup = parentxml.find_local(binding._xmlname)
		if xmlgroup is None:
			originalgroup = clonedxml._node().getparent()
			group_attrib = originalgroup.attrib_dict() if originalgroup is not None else {}
			xmlgroup = parentxml.make_subelement_local(binding._xmlname, group_attrib)
		parentxml = xmlgroup
		if binding._isOrdered:
			# An ordered collection is not split over files (constr_2547): the whole collection goes into the file, in order, not just `cont`
			result = None
			for member in getattr(cont._parent, binding._name)._list:
				memxml = next((x for x in member._nodes() if file_str == x.base), None)
				if memxml is None:
					memnode = member._node()
					if memnode is None:
						continue
					memxml = memnode.clone_subtree()
					parentxml.append_child(memxml)
					member._appendxml(memxml)
				if member is cont:
					result = memxml
			return result
		if binding._splitkey:
			# Step 3: splittable -- emit an empty shell on `cont` (via `_xmlappend`, so a child's `_complement` finds its parent), then walk each splitkey path so the leaf's `_complement` builds the scaffolding under contxml.
			clonednode = clonedxml._node()
			if clonednode is None:
				return None
			contxml = parentxml.make_subelement(clonednode.local_name, clonednode.attrib_dict())
			contxml.set_text(clonedxml._text())
			contxml.set_tail(clonednode.tail)
			for key in binding._splitkey:
				# splitkey is a bare local path (no `{ns}`); the head segment is the first child to clone.
				head = key.split('/')[0]
				if head.endswith('*'):
					# Every occurrence is part of the key, as the context references of an instance reference
					tags, nodes = xmlbridge.element_children(clonednode)
					for tag, node in zip(tags, nodes):
						if tag.rsplit('}', 1)[-1] == head[:-1]:
							contxml.append_child(node.clone_subtree())
					continue
				split_contributor = clonednode.find_local(head)
				if split_contributor is not None:
					contxml.append_child(split_contributor.clone_subtree())
			cont._appendxml(contxml)
			return contxml
	# Step 4: non-splittable -- content must match across contributors, so deepcopy an existing xml and append it under the new file's parent; `_appendxml` then binds the existing model children to the copied subtree.
	clonednode = clonedxml._node()
	if clonednode is None:
		return None
	contxml = clonednode.clone_subtree()
	parentxml.append_child(contxml)
	cont._appendxml(contxml)
	return contxml

def _ContainerBase_complement(self,file):
	# Resolve the File handle once (callers pass a handle, an xml.base
	# string or a path); str(handle) is a plain attribute read. Hoisted for
	# the same reason as the old str(file) hoist — Rte_gen profiled 8.67M
	# per-xml re-stringifications.
	fileO = fileH.get(file)
	file_str = str(fileO)
	for xml in self._nodes():
		if file_str == xml.base:
			return xml
	binding = self._binding
	if binding._inParent:
		# A walked-up variant child (a PhysicalChannel read directly below its CanCluster) is stored under the VARIANTS/CONDITIONAL plumbing, not under the model parent's node. Complementing it straight under the parent placed PHYSICAL-CHANNELS below CAN-CLUSTER: schema-invalid, and _sortxml drops it on save, so content added to a second file was silently lost. Take the same route _createchild does: resolve the variant aggregation on the parent and complement the conditional (a splittable shell) instead.
		_variant = (getattr(type(self._parent), '_walkup_variants', None) or {}).get(binding._name) or binding._inParent
		parentxml = getattr(self._parent, _variant)[0]._complement(fileO)
	else:
		parentxml = self._parent._complement(fileO)
	return _shared_complement(self,fileO,parentxml)
ContainerBase._complement=_ContainerBase_complement

def _currentSchemaLocation():
	"""Return the schemaLocation to use when creating a new AUTOSAR root.
	Always the runtime release selected via `-R` / `AUTOSAR_RELEASE`.
	Existing files keep their own schemaLocation because `_AUTOSAR_complement`
	short-circuits when a contribution for the file already exists — only
	brand-new files reach this path."""
	return autosar_r4p0.schemaLocation

def _AUTOSAR_complement(self,file):
	# Same single handle resolution as `_ContainerBase_complement`.
	fileO=fileH.get(file)
	file=str(fileO)
	contxml = next((xml for xml in self._nodes() if file == xml.base), None)
	if contxml is not None:
		return contxml
	assert fileO._root is None, 'Automat error: file handler has a reference to xml but is not loaded into autosar'
	xsi = "http://www.w3.org/2001/XMLSchema-instance"
	doc = xmlbridge.make_doc_with_root(
		"{http://autosar.org/schema/r4.0}AUTOSAR",
		{"{" + xsi + "}schemaLocation": _currentSchemaLocation()},
		{'xsi': xsi, None: 'http://autosar.org/schema/r4.0'},
		base_url=file,
	)
	fileO._root = doc
	root_h = doc.root()
	self._xmlappend(root_h)
	fileH.modified(file)
	return root_h
autosar_r4p0.Group.AUTOSAR._complement = _AUTOSAR_complement

def _EcuC_complement(self,file):
	fileO = fileH.get(file)
	ret=_ContainerBase_complement(self,fileO)
	definition=self.definition
	if definition:
		_shared_complement(definition,fileO,ret)
	return ret
autosar_r4p0.EcucModuleConfigurationValues._complement=_EcuC_complement
autosar_r4p0.Group.EcucIndexableValue._complement=_EcuC_complement

# ECUC module/container values whose DEFINITION-REF is missing in one file but
# supplied by another (a generated values file + a defs skeleton split-merged
# by shortName -- DEFINITION-REF is not part of these containers' splitkey, so
# the skeletons merge into one model). After a cross-file merge, complement the
# definition into every contributor file that lacks it (marking that file
# modified), so a save of the def-less file persists the DEFINITION-REFs and
# makes it self-contained. Direct ComplexTypeBase call: nothing between these
# Group classes and ComplexTypeBase overrides _appendxml.
def _appendxml_EcucValue(self, xml):
	ComplexTypeBase._appendxml(self, xml)
	definition = self.definition
	if definition:
		have = {n.base for n in definition._nodes()}
		for node in self._nodes():
			if node.base not in have:
				# _shared_complement grafts and flags the file modified.
				_shared_complement(definition, fileH.get(node.base), node)
Group.EcucModuleConfigurationValues._appendxml=_appendxml_EcucValue
Group.EcucContainerValue._appendxml=_appendxml_EcucValue


def _keyed_ancestor(container):
	# The nearest container at or above this one whose list is split-keyed: the one a key field change re-keys; None up to the root, which has no binding
	while container is not None and container is not ModelNone and container._binding is not None:
		if container._binding._splitkey:
			return container
		container = container.parent()
	return None

def _variantLists(cls):
	"""The names of the lists that hold the conditionals of the variation points of `cls`."""
	return set((getattr(cls, '_walkup_variants', None) or {}).values())

def _validEmpty(newtype):
	"""Whether a value of `newtype` may be empty, as text can and a number cannot. An ECUC parameter value is a container, filled in after."""
	valuetype = getattr(newtype, '_valueType', None)
	if issubclass(newtype, EcucValueTypeBase) or not isinstance(valuetype, type) or not hasattr(valuetype, '_validate'):
		return True
	try:
		valuetype._validate('')
	except (AssertionError, ValueError, TypeError, KeyError):
		return False
	return True

def _rekey(container):
	# A contributor changed: cache the new split key and reposition, as a split-keyed list is sorted by key
	binding = container._binding
	new_key = binding._key_gen(container, type(container))
	container._splitkey_cache = new_key
	childs = getattr(container.parent(), binding._name)._list
	if container in childs and len(childs) > 1:
		others = [c for c in childs if c is not container]
		container._reposition(bisect.bisect_left(others, new_key, key=lambda e: e._splitkey_cache))

def _reposition_ContainerBase(self, index):
	"""Move this container to `index` of the list holding it, counted without it. A method of its own, so a model hook
	sees the move of a container whose split key changed."""
	childs = getattr(self.parent(), self._binding._name)._list
	childs.remove(self)
	childs.insert(index, self)
ContainerBase._reposition=_reposition_ContainerBase

def _createchild_ContainerBase(self,name,selectedFile,val=None,newtype=None):
	# Multiplicity assumed checked. Read the raw binding from `cls.__dict__[name]` over the MRO; `getattr` fires the @property/Element `__get__` (child or ModelNone), not the Element instance whose metadata we need.
	self_type = type(self)
	# The type's own bindings first: two of its groups can name different bindings alike (`trace` of Traceable is TRACE-REFS, of TraceableText TRACE), and the model reads the type's
	binding = next((b for b in getattr(self_type, '_aggregation_descriptors', ()) if b._name == name), None)
	if binding is None:
		try:
			binding = getattr(super(self_type.__mro__[0], self_type), name)
		except AttributeError:
			# Compiled Group classes don't expose every binding as a class
			# attribute (e.g. physicalChannel on *ClusterConditional). Resolve
			# the Element metadata from the instance's binding registry instead.
			binding = next((e for e, _ in self._xmlchildren.values() if e._name == name), None)
	xmls = self._nodes()
	# validate child name
	assert binding is not None,f'No child named {name} in {self.__repr__()}'
	# validate multiplicity
	if isinstance(binding, Element):
		assert not getattr(self, binding._name), f"Trying to create a subcontainer {name} to {self} but it already exists"
	else:
		elementList=getattr(self, binding._name)
		assert len(elementList._list) < binding._numInstancesMax, f"Trying to create a subcontainer {name} to {self} but max allowed {binding._numInstancesMax} is already reached"
		# The conditionals of a variation point: AutoMAT reads one, a second made the file fail to load
		assert not (elementList._list and binding._name in _variantLists(type(self))), f"Trying to create a second variant {name} of {self}: AutoMAT supports one, variation points are not supported"
	# validate type
	if newtype is None:
		if isinstance(binding, DictElements):
			#if val is None:
			if val is not None:
				# special handling: if value specified then only look at subtypes where val is supported
				desttypes = list(t for t in binding._desttype.values() if issubclass(t, (ValueTypeBase,autosar_r4p0.Group.Referrable)))
			else:
				# Mixed content, as rule arguments, is created empty like a container
				desttypes = list(t for t in binding._desttype.values() if not issubclass(t, ValueTypeBase) or issubclass(t, MixedBase))
			assert len(desttypes)==1, 'Cannot create array member when multiple member types supported and no type selected'
			newtype=desttypes[0]
		else:
			newtype=binding._desttype
			# Create with no value proceeds (was `return ModelNone`, which broke `editor.desc` chaining): an empty container or empty XML element; the value is written later by `Editor.set`/`__setattr__` via `_set_<name>`.
	# A value that cannot be empty is created with its value or not at all: created empty, it would be dropped as invalid and leave nothing in its parent
	if val is None and issubclass(newtype, ValueTypeBase) and not issubclass(newtype, MixedBase) and not _validEmpty(newtype):
		raise ValueError(f'A new {newtype.__name__} at {self}/{binding._name} needs a value')
	# validate value before creating stuff
	if val is not None:
		if issubclass(newtype, ComplexTypeBase):
			if issubclass(newtype, Group.Referrable):
				val=SimpleTypes.Identifier(val).__str__()
			elif not issubclass(newtype, ValArrayTypeBase):
				if binding._property:
					propval=newtype._valueType(val)
					val=propval.__str__() if not isinstance(propval,simplebase.Enum) else propval.value
				else:
					assert 'VARIATION-POINT/SHORT-LABEL' in binding._splitkey, 'creating container with value defined but container is neither property, Referrable or has variation point'
					val=SimpleTypes.Identifier(val).__str__()
		elif issubclass(newtype, ModelReference):
			xmlname = None
			if type(val) is Editor:
				val=val._instance
			if isinstance(val,ContainerBase):
				reftype=val.__class__
				val=str(val)
			else:
				val=str(val)
				value=val
				try:
					assert val[0]=='/','Currently only support for setting reference by string if reference is absolute and loaded'
					# Path lookup via the global `_byPath` dict, populated by Referrable setup. KeyError → caught below, reftype stays None (downstream code treats as unresolved).
					ref = complexbase._byPath[val]
					reftype=ref.__class__
				except:
					reftype=None
			if reftype is not None:
				for subtype in reftype.__mro__[1:]:
					xmlname=next((xmlname for xmlname,group in newtype._dests.items() if group is subtype), None)
					if xmlname:
						break
				assert xmlname is not None, f'{val} is not a valid destination for property'
		else:
			propval=newtype._valueType(val)
			val=propval.__str__() if not isinstance(propval,simplebase.Enum) else propval.value
	files=[xml.base for xml in xmls] if selectedFile is None else (selectedFile,)
	# CREATING a new non-splitable child on a parent split across several
	# files, without a pinned file, creates the SAME content in every
	# contributor file: the child is built in files[0] and complemented
	# (deep-copied) into the rest below, so all contributors stay equal and
	# merge back into one child on the next load. Pinning a file instead
	# puts the child in that file only.
	# A collection without a split key cannot be split across files: an ordered one because order only means something within one file, an unordered one because the loader requires every contributing file to hold the same members. Appending via a pinned file adds the new member to that file alone, so unless every member lives in exactly that file the copies end up with different lengths. Refuse; edit the file that owns the list.
	if not isinstance(binding, Element) and not binding._splitkey and selectedFile is not None and elementList._list 			and {x.base for x in self._nodes()} != {str(selectedFile)}:
		selected_str = str(selectedFile)
		assert all({x.base for x in e._nodes()} == {selected_str} for e in elementList._list), \
			f"Cannot append to collection {self}/{binding._name} via file {selectedFile}: a collection without a split key cannot be split across files. Edit the file that holds the list."
	# Mark every file we will materialize the new child into; without this, `Editor.save()` (in-place, no tofile) sees the file as clean and silently skips the write.
	for _f in files:
		fileH.modified(_f)
	if isinstance(binding, Elements) and not binding._splitkey and elementList._list:
		# The members of a collection without a split key go into a file together, so when the last one is in every file all are; checking each made every append scan the collection
		lastfiles = {x.base for x in elementList._list[-1]._nodes()}
		if not all(str(fileH.get(f)) in lastfiles for f in files):
			for e in elementList._list:
				for f in files:
					e._complement(f)
	file=files[0]
	if binding._inParent:
		# Resolve/create the variant aggregation on `self` whose first child holds the storage. Singular walk-ups keep a group flag in `_inParent`; `_walkup_variants` holds the real name (dict/plural keep it in `_inParent`).
		_variant = (getattr(type(self), '_walkup_variants', None) or {}).get(binding._name) or binding._inParent
		xmllist = getattr(self, _variant)
		if xmllist:
			xmlparent = xmllist[0]
			parentxml = xmlparent._complement(file)
		else:
			xmlparent = self._createchild(_variant, file)
			parentxml = xmlparent._node()
		# The storage (`_set_<name>`, slot, `_aggregation_<name>`) lives on the conditional, not on the *-Def parent — route writes there.
		storage_host = xmlparent
	else:
		# get xml
		parentxml=self._complement(file)
		storage_host = self
	if isinstance(binding, DictElements):
		# create a group if necessary — `_xmlname` is a bare local name.
		parentgroup = parentxml.find_local(binding._xmlname)
		if parentgroup is None:
			# no group item, fix it
			parentgroup = parentxml.make_subelement_local(binding._xmlname)
		# `_desttype` keys are Clark-notation child tags (they match parse-side Node.tag); make_subelement wants the bare local name.
		xname = next((x for x,atype in binding._desttype.items() if atype is newtype))
		newxml = parentgroup.make_subelement(xname.rsplit('}', 1)[-1])
	else:
		newxml = parentxml.make_subelement_local(binding._xmlname)
	if issubclass(newtype, ComplexTypeBase):
		# The only attributes the schema requires: the language of a text, new for all languages, and how its whitespace reads, verbatim text as written
		for attrib in newtype._attribs:
			if attrib._required and newxml.attr_get(attrib._xmlname) is None:
				default = 'FOR-ALL' if attrib._xmlname == 'L' else 'preserve' if newtype.__name__ == 'LVerbatim' else 'default'
				newxml.attr_set(attrib._xmlname, default)
	if issubclass(newtype, ComplexTypeBase):
		if val is not None:
			if issubclass(newtype, Group.Referrable):
				shortName = newxml.make_subelement('SHORT-NAME')
				shortName.set_text(val)
			elif not issubclass(newtype, ValArrayTypeBase):
				if binding._property:
					newxml.set_text(val)
				else:
					assert 'VARIATION-POINT/SHORT-LABEL' in binding._splitkey, 'creating container with value defined but container is neither property, Referrable or has variation point'
					vp = newxml.make_subelement('VARIATION-POINT')
					shortlabelxml = vp.make_subelement('SHORT-LABEL')
					shortlabelxml.set_text(val)
		elif issubclass(newtype, Group.Referrable):
			# Stop at nearest Referrable ancestor, or the AUTOSAR root (owns named children but isn't Referrable). Without the root guard a top-level `arPackage.append()` hangs (AUTOSAR.parent() is ModelNone, its own parent).
			parent = self
			while not isinstance(parent, Group.Referrable) and parent is not autosar:
				parent = parent.parent()
			# `_named_childs()` is O(1) for the `in` check; the old `parent.__dir__()` was O(N) and rebuilt the list each iteration -- O(K^2) per create, O(N^3) over N appends (profiled 617s of 660s in Rte_gen on wide arrays).
			existing = parent._named_childs() or {}
			type_name = newtype.__name__
			name_idx = 0
			while (val := f"{type_name}_{name_idx}") in existing:
				name_idx += 1
			shortName = newxml.make_subelement('SHORT-NAME')
			shortName.set_text(val)
		elif not isinstance(binding, Element) and binding._splitkey:
			# No value, not a plain Referrable. Mint a unique value on the first split-key field with leaf SHORT-NAME/SHORT-LABEL (creating the path down to it) when the key collides with a sibling's.
			key = binding._key_gen(newxml, newtype)
			siblings = elementList._list
			if any(e._splitkey_cache == key for e in siblings):
				keyfield = next((expr for expr in binding._splitkey
						if expr.rsplit('/', 1)[-1] in ('SHORT-NAME', 'SHORT-LABEL')), None)
				if keyfield is None and not binding._contentKey:
					# The new node is in the file already: left there, it would be saved though the model does not hold it
					newxml.remove_from_parent()
					raise AssertionError(
						f'cannot auto-create a unique split key for {self}/{binding._name}: '
						f'splitkey {binding._splitkey} has no SHORT-NAME/SHORT-LABEL field; set the key of the existing one first')
				# A key of the members' content with no name or label to mint: a member with the same content is kept, as the loader keeps it
				if keyfield is not None:
					# Build the path to the key leaf, creating missing nodes (the leaf and any intermediate, e.g. VARIATION-POINT).
					leafparent = newxml
					segs = keyfield.split('/')
					for seg in segs[:-1]:
						child_node = leafparent.find_local(seg)
						leafparent = child_node if child_node is not None else leafparent.make_subelement_local(seg)
					leaf = leafparent.find_local(segs[-1])
					if leaf is None:
						leaf = leafparent.make_subelement_local(segs[-1])
					# Count on from the last sibling's minted number, so a run of appends tries one name each instead of every name taken before it
					type_name = newtype.__name__
					minted = re.search(rf'(?:^|,){re.escape(type_name.lower())}_(\d+)(?:,|$)', siblings[-1]._splitkey_cache)
					name_idx = int(minted.group(1)) + 1 if minted else 0
					while True:
						leaf.set_text(f'{type_name}_{name_idx}')
						key = binding._key_gen(newxml, newtype)
						if not any(e._splitkey_cache == key for e in siblings):
							break
						name_idx += 1
	else:
		# Simple-value newtype: if `val` was given write it as XML text (plus DEST for ModelReference, from the resolved target); else leave the element empty -- `Editor.set` fills it via `_set_<name>` later.
		if val is not None:
			newxml.set_text(val)
			if issubclass(newtype, ModelReference) and xmlname is not None:
				newxml.attr_set('DEST', xmlname)
	childobj = newtype()
	# A single role of mixed content is placed among the other children in every file
	placed = False
	if isinstance(binding, Element):
		# Use the generated `_set_<name>(self, val)` to write the cython slot -- a direct __dict__ write is never read by the @property getter. For inParent bindings `storage_host` is the conditional; else it is `self`.
		getattr(storage_host, '_set_' + binding._name)(childobj)
		if self._atpMixed:
			# Mixed content lists it with the others: a single role, as the label of a value group, goes before the repeated ones, as in the schema
			pos = _mixedSingles(self)
			self._children.insert(pos, childobj)
			placed = True
			successor = _nextNodeInFile(self._children, pos, newxml.base)
			if successor is not None:
				successor.addprevious(newxml)
	elif binding._splitkey:
		# Split-keyed collection, never an ordered one: keep sorted by splitkey via bisect. Each `_splitkey_cache` is set at parse/create; shape matches `_key_gen(xml, type(child))`, tie-breaking multi-subtype lists by classname.
		key = binding._key_gen(newxml, newtype)
		if binding._contentKey:
			idx = bisect.bisect_right(elementList._list, key, key=lambda e: e._splitkey_cache)
		else:
			idx = bisect.bisect_left(elementList._list, key, key=lambda e: e._splitkey_cache)
		if not binding._contentKey and not (idx == len(elementList._list) or key != elementList._list[idx]._splitkey_cache):
			# newxml was already grafted into the tree above; bailing now would leave it as a
			# stray (in the file, absent from the model). Detach it before failing.
			newxml.remove_from_parent()
			raise AssertionError("trying to create a splitable container without a unique split key")
		elementList._list.insert(idx,childobj)
	elif self._atpMixed:
		# atpMixed containers keep children in `self._children` (the flat list the parser fills and MixedElementList reads), not a per-binding ElementList; mirror the parser or children()/_set won't see the new child.
		self._children.append(childobj)
	else:
		# Ordered collections (and plain unkeyed lists) append at the end — document order is the model order, and the new xml was already appended last by SubElement above.
		elementList._list.append(childobj)
	childobj._setxml(newxml,binding,self)
	if binding._splitkey:
		# Cache the split key (ordered collections too) so a later create can detect collisions via the set above. Compute from `newxml` (the fresh Node) -- `childobj._node()` isn't populated yet for every binding kind here.
		childobj._splitkey_cache = binding._key_gen(newxml, newtype)
	for file in files[1:]:
		childobj._complement(file)
		if placed:
			node = next(n for n in childobj._nodes() if n.base == str(file))
			successor = _nextNodeInFile(self._children, pos, node.base)
			if successor is not None:
				successor.addprevious(node)
	if issubclass(newtype, ValArrayTypeBase) and val is not None:
		childobj._set(file, val)
	if binding._splitkeyContributor:
		# Creating a split-key field (e.g. an OPERATION-REF set after append()) re-keys the element it belongs to, whose cache was taken at create
		ancestor = _keyed_ancestor(self)
		if ancestor is not None:
			_rekey(ancestor)
	return childobj
ContainerBase._createchild=_createchild_ContainerBase

def _nextNodeInFile(kids, idx, base):
	"""The node in file `base` of the first child after `kids[idx]` that file holds: mixed content merged by key need not hold every child in every file."""
	return next((n for later in kids[idx + 1:] for n in later._nodes() if n.base == base), None)

def _mixedSingles(mixed):
	"""How many children of mixed content are of a single role, as the label of a value group: they come first, in a place of their own."""
	return next((i for i, c in enumerate(mixed._children) if not isinstance(c._binding, Element)), len(mixed._children))

def _move_ContainerBase(self,to_parent,to_idx,file):
	if isinstance(to_parent, Editor):
		to_parent = to_parent.model()
	parent = self._parent
	# Only a reorder inside an atpMixed container is supported: elsewhere the order follows the schema or the split keys
	if parent is None or not parent._atpMixed or to_parent is not parent:
		raise AssertionError('Currently no support')
	nodes = self._nodes()
	# Every file holding a mixed container holds the same content, so a reorder applies to all of them
	assert file is None or all(n.base == str(file) for n in nodes), 'A child of mixed content held by several files can only be moved in all of them'
	kids = parent._children
	singles = _mixedSingles(parent)
	assert not isinstance(self._binding, Element), f'{self} keeps its place in {parent}: the schema puts it before the other children'
	position = len(kids) - 1 if to_idx is None else to_idx if to_idx >= 0 else len(kids) - 1 + to_idx
	assert position >= singles, f'Nothing goes before {kids[singles - 1] if singles else parent}: the schema puts it first in {parent}'
	del kids[next(i for i, c in enumerate(kids) if c is self)]
	kids.insert(len(kids) if to_idx is None else to_idx, self)
	idx = next(i for i, c in enumerate(kids) if c is self)
	for node in nodes:
		# In mixed text the text after an element belongs to it, so it moves along
		tail = node.tail
		if tail:
			node.set_tail(None)
		successor = _nextNodeInFile(kids, idx, node.base)
		if successor is None:
			node.getparent().append_child(node)
		else:
			successor.addprevious(node)
		if tail:
			node.set_tail(tail)
		fileH.modified(node.base)
ContainerBase._move=_move_ContainerBase

def _move_EcucIndexableValue(self,to_parent,to_idx,file):
	if not self.definition.ref().requiresIndex.val():
		return super(self,Group.EcucIndexableValue)._move(self,to_parent,to_idx,file)
	assert self.parent()==to_parent, 'No support yet to move containers between parents'
	assert file is None or self._xmlcount()==1 and self._node().base==file,'No support yet for file split move'
	newlist=list(self.ecucBinding())
	newlist.remove(self)
	newlist.insert(to_idx, self)
	if file:
		for idx,e in enumerate(newlist):
			if e.index.val()!=idx:
				assert e._xmlcount()==1 and self._node().base==file,f'Cannot update index of container {e} since it is not completely stored in file {file}'
	for idx,e in enumerate(newlist):
		if e.index.val()!=idx:
			e.editor(file).index=idx
Group.EcucIndexableValue._move=_move_EcucIndexableValue


def _set_ModelReference(self,selectedFile,value):
	old_val = self.val()
	if isinstance(value, str):
		assert value[0]=='/', 'currently only support for setting absolute paths, no relative ones'
		# Direct path -> object via the global `_byPath` dict (from Referrable setup). Replaces the prior `eval('autosar'+path.replace('/','.'))` -- O(N) per segment and an eval() risk. None on miss uses raw `value`.
		obj = complexbase._byPath.get(value)
		if obj:
			# use the object instead of the reference to make sure that the DEST attribute is updated
			value = obj
	if isinstance(value,autosar_r4p0.Group.Referrable):
		if type(value) is Editor:
			value=value._instance
		if self.val()==str(value) and self.DEST.value in [xmlname for xmlname,group in self._dests.items() if isinstance(value,group)]:
			# Value and DEST already match: if a file is pinned and the ref isn't in it, complement the xml into it (deepcopy carries DEST + text) so the ref spans both files. Mirrors the same-value path in `_set_ValueTypeBase`.
			if selectedFile is not None:
				sel = str(selectedFile)
				if sel not in {xml.base for xml in self._nodes()}:
					self._complement(sel)
			return
		xmlname=None
		for subtype in value.__class__.__mro__:
			if subtype in type(self)._dests.values():
				xmlname,group=next(((xmlname,group) for xmlname,group in type(self)._dests.items() if group is subtype))
				break
		assert xmlname is not None, f'{value} is not a valid destination for property'
		self._unsetup()
		try:
			value='/'+'/'.join(value.__repr__().split('.')[1:])
			_set_ValueTypeBase(self,selectedFile,value)
			for xml in self._nodes():
				xml.attr_set('DEST', xmlname)
		finally:
			# Always re-setup, even if `_set_ValueTypeBase` raised (e.g. cross-file split-value rejection in CrossFileRefSetSuite step 3); else the ref's named-child registration stays detached and `.ref()` returns ModelNone.
			self._setup()
	else:
		_set_ValueTypeBase(self,selectedFile,value)
	# Maintain `_refsByPath` if val() changed — moves the ref from the old target's reverse-lookup list to the new target's. Same-value early return above already skipped this.
	new_val = self.val()
	if old_val != new_val:
		if old_val:
			bucket = complexbase._refsByPath[old_val]
			if len(bucket) == 1:
				del complexbase._refsByPath[old_val]
			else:
				bucket.remove(self)
		if new_val:
			complexbase._refsByPath[new_val].append(self)
ModelReference._set=_set_ModelReference
	
def _set_ValueTypeBase(self,selectedFile,value):
	toval=self._valueType(value)
	current_files = {xml.base for xml in self._nodes()}
	selected = str(selectedFile) if selectedFile is not None else None
	if toval==self.val():
		# Value unchanged: if a file is pinned and the property isn't in it yet, complement the xml into that file (multi-file join).
		if selected is not None and selected not in current_files:
			self._complement(selected)
		return
	shortName = self._binding._name=='shortName'
	if shortName:
		namedParent=self._parent._parent
		while not isinstance(namedParent, (autosar_r4p0.Group.Referrable, autosar_r4p0.Group.AUTOSAR)):
			namedParent=namedParent._parent
		existing = getattr(namedParent, value, None)
		if existing not in (None, self._parent):
			# Target name exists: if the existing element and the renamed one live in DISJOINT files, changing the key to match merges them (inverse of the split); overlapping files would be a true duplicate -> refuse.
			existing_files = {x.base for x in existing._nodes()}
			renamed_files = {x.base for x in self._parent._nodes()}
			if existing_files & renamed_files:
				raise ValueError(f'Trying to set a name {value} already taken in the namespace {namedParent} which is not allowed')
			# Merge: rewrite the key on each contributor, append into existing (loader's split-merge join), then remove the emptied original from its list (plain removal, not _del which would recurse into existing's subtree).
			renamed = self._parent
			renamed._unsetup()
			for node in list(renamed._nodes()):
				fileH.modified(node.base)
				sn = node.find_local('SHORT-NAME')
				if sn is None:
					sn = node.make_subelement('SHORT-NAME')
				sn.set_text(str(value))
				existing._appendxml(node)
			getattr(renamed.parent(), renamed._binding._name)._list.remove(renamed)
			return
	splittedParent=None
	if self._binding._splitkeyContributor:
		splittedParent = self
		while not splittedParent._binding._splitkey:
			splittedParent = splittedParent.parent()
		if selectedFile is not None and {selected} != current_files:
			# Re-keying can only split off a contributor the pinned file
			# actually holds; a file outside the element cannot take a
			# different value (same-value assignment complements instead).
			assert selected in current_files, (
				f'Cannot assign a different value to splitted container '
				f'{splittedParent}: file {selected!r} does not contribute to it '
				f'(files: {sorted(current_files)}). Assign the same value to '
				f'complement it into the file, or use editor() without file= '
				f'to overwrite everywhere.')
			# A split-key contributor edited in ONE file of a multi-file merged element re-keys that file's contributor: split it off as a new element (the remaining files keep the original element/key).
			binding = splittedParent._binding
			gp = splittedParent.parent()
			lst = getattr(gp, binding._name)._list
			node_sel = next(n for n in splittedParent._nodes() if n.base == selected)
			self_sel = next(n for n in self._nodes() if n.base == selected)
			val = toval.__str__() if not isinstance(toval, simplebase.Enum) else toval.value
			referrable = isinstance(splittedParent, autosar_r4p0.Group.Referrable)
			# Unsetup the original (while it still reads its old key), write the new key into the selected file's node, prune the original to the kept files, then re-register it.
			if referrable:
				splittedParent._unsetup()
			fileH.modified(selected)
			self_sel.set_text(val)
			# Prune the original to the other files via the same recursion _delete uses (model-only; keeps the selected file's xml for the new element).
			splittedParent._prune_file(selected)
			if referrable:
				splittedParent._setup()
			splittedParent._splitkey_cache = binding._key_gen(next(iter(splittedParent._nodes())), type(splittedParent))
			# Build the split-off element from the selected file's contributor; its _setxml self-registers (Referrable), so do NOT also _setup (would double-register).
			newel = type(splittedParent)()
			newel._splitkey_cache = binding._key_gen(node_sel, type(newel))
			# Stored before it is set up, as _createchild stores a new child, so a hook on _setxml finds it in its place
			lst.insert(bisect.bisect_left(lst, newel._splitkey_cache, key=lambda e: e._splitkey_cache), newel)
			newel._setxml(node_sel, binding, gp)
			return
	elif selectedFile is not None:
		# Changing a (non split-key) value with one file pinned is only allowed when the property lives in exactly that file -- else the value would differ across files, which split-merge can't hold.
		assert current_files == {selected}, (
			f'Cannot set value in file {selected!r} alone: property '
			f'{self} already contributes from {sorted(current_files)}. '
			f'Use editor() without file= to overwrite in all files.'
		)
	if shortName:
		self._parent._unsetup()
	toval=toval.__str__() if not isinstance(toval,simplebase.Enum) else toval.value
	for xml in self._nodes():
		fileH.modified(xml.base)
		xml.set_text(toval)
	if splittedParent is not None:
		_rekey(splittedParent)
	if shortName:
		self._parent._setup()

ValueTypeBase._set=_set_ValueTypeBase

def _set_ComplexTypeBase(self,selectedFile,value):
	raise AssertionError('Currently no support for setting non properties')
ComplexTypeBase._set=_set_ComplexTypeBase

def _set_MixedBase(self, selectedFile, value):
	"""Set content of a MixedBase container from an XML string.
	Validates against schema before applying."""
	nodes = list(self._nodes())
	node = nodes[0]
	# Content merged from several files is the same in each: setting it in one file alone would make them differ, which the next load rejects
	if selectedFile is not None:
		assert {n.base for n in nodes} == {str(selectedFile)}, (
			f'Cannot set mixed content {self} in file {selectedFile} alone: it is in {sorted(n.base for n in nodes)}. '
			f'Use editor() without file= to set it in every file.')
	# Parse value as mixed content. The wrapper tag is throwaway; only its children and text are grafted onto the node, so we don't need the real tag.
	try:
		fragdoc = xmlbridge.parse_fragment(
			f'<_ xmlns="http://autosar.org/schema/r4.0">{value}</_>'.encode('utf-8'),
			base_url=node.base,
		)
	except ValueError as e:
		raise ValueError(f'Invalid XML: {e}')
	fragment = fragdoc.root()
	for child in self.children()[:]:
		child._delete(None)
	self._unsetup()
	# `replace_children_with` clears every existing child (elements + the PCDATA between them) and copies the fragment's full content, so no separate set_text is needed.
	for n in nodes:
		n.replace_children_with(fragment)
	self._setxml(node, self._binding, self._parent)
	# The other files join as on a load, each child taking its copy in that file
	for n in nodes[1:]:
		self._appendxml(n)
	for n in nodes:
		fileH.modified(n.base)
MixedBase._set=_set_MixedBase
MixedStringBase._set=_set_MixedBase

def _set_MixedValueBase(self, selectedFile, value):
	"""`_set` for leaf types that are BOTH a value type and mixed content
	(L-* documentation, formulae, *ValueVariationPoint). ValueTypeBase._set
	(inherited via MRO) set_text()s the value, escaping any embedded markup and
	destroying the mixed structure. When the value is a string of well-formed
	markup, graft it as mixed content; otherwise defer to the value setter,
	which keeps scalar/enum coercion and split-key / cross-file semantics
	(a plain string, a scalar, or a formula with a bare '<' all land here)."""
	if isinstance(value, str) and '<' in value:
		try:
			_set_MixedBase(self, selectedFile, value)
			return
		except ValueError:
			pass  # not well-formed markup -- treat as a plain value below
	if isinstance(value, str) and any(True for _ in self.children()):
		# The value setter writes the leading text only and would keep the markup after it: plain text replaces all of it
		_set_MixedBase(self, selectedFile, xml_escape(value))
		return
	_set_ValueTypeBase(self, selectedFile, value)

# A type inheriting both ValueTypeBase and MixedStringBase resolves `_set` via
# whichever comes first in its MRO. When ValueTypeBase wins (StringTypeBase
# precedes MixedStringBase), it inherits _set_ValueTypeBase, which set_text()s
# the value and escapes any embedded markup -- corrupting the mixed content.
# Rebind those to the mixed-aware setter.
for _t in vars(autosar_r4p0).values():
	if (isinstance(_t, type) and issubclass(_t, MixedStringBase)
			and issubclass(_t, ValueTypeBase) and _t._set is _set_ValueTypeBase):
		_t._set = _set_MixedValueBase

def _validate_ecuc_value(paramdef, value):
	"""Raise ValueError when `value` violates the parameter definition's
	constraints: MIN/MAX for integer/float defs, the literal set for
	enumeration defs, REGULAR-EXPRESSION for string-like defs. Called from
	both the overwrite path (_set_Ecuc*ParamValue) and the create path
	(_createchild_EcucContainerValue). An unresolved definition validates
	nothing (constraints unknown)."""
	if isinstance(paramdef, (Group.EcucIntegerParamDef, Group.EcucFloatParamDef)):
		try:
			if isinstance(paramdef, Group.EcucIntegerParamDef):
				num = int(value, 0) if isinstance(value, str) else int(value)
			else:
				num = float(value)
		except (ValueError, TypeError):
			raise ValueError(f'{value!r} is not a valid value for {paramdef.shortName.val()}')
		mn = paramdef.min
		if mn and num < mn.val():
			raise ValueError(f'{value!r} is below MIN {mn.val()} of {paramdef.shortName.val()}')
		mx = paramdef.max
		if mx and num > mx.val():
			raise ValueError(f'{value!r} is above MAX {mx.val()} of {paramdef.shortName.val()}')
	elif isinstance(paramdef, Group.EcucEnumerationParamDef):
		literals = [name.val() for name in paramdef.literal.shortName]
		if str(value) not in literals:
			raise ValueError(f'{value!r} is not a literal of {paramdef.shortName.val()}, expected one of {literals}')
	elif isinstance(paramdef, Group.EcucParameterDef):
		regex = getattr(paramdef, 'regularExpression', None)
		if regex:
			if not re.fullmatch(regex.val(), str(value)):
				raise ValueError(f'{value!r} does not fulfill the regular expression {regex.val()!r} of {paramdef.shortName.val()}')

def _set_EcucTextualParamValue(self,selectedFile,value):
	_def = self.definition.ref()
	if _def:
		_validate_ecuc_value(_def, value)
	self.value._set(selectedFile,value)
Group.EcucTextualParamValue._set=_set_EcucTextualParamValue
def _set_EcucNumericalParamValue(self,selectedFile,value):
	_def = self.definition.ref()
	if isinstance(value,str) and isinstance(_def,autosar_r4p0.EcucBooleanParamDef):
		if value=='true':
			value=1
		elif value=='false':
			value=0
		else:
			raise ValueError(f'{value} is not a valid value for {_def.shortName.val()}')
	if _def:
		_validate_ecuc_value(_def, value)
	self.value._set(selectedFile,value)
Group.EcucNumericalParamValue._set=_set_EcucNumericalParamValue
def _set_EcucAddInfoParamValue(self,selectedFile,value):
	#todo validate value
	self.value._set(selectedFile,value)
Group.EcucAddInfoParamValue._set=_set_EcucAddInfoParamValue
def _set_EcucReferenceValue(self,selectedFile,value):
	#todo validate value
	self.value._set(selectedFile,value)
Group.EcucReferenceValue._set=_set_EcucReferenceValue
def _set_EcucInstanceReferenceValue(self,selectedFile,value):
	value = eval(str(value))
	editor = Editor(self.value)
	editor.target = value.model()
	editor.contextElement.delete()
	editor.contextElement.append(value.context())
Group.EcucInstanceReferenceValue._set=_set_EcucInstanceReferenceValue

def _create_def_and_idx(cont, selectedFile, _def):
	if _def.requiresIndex.val():
		index = max((c.index.val() or 0 for c in cont.binding() if c is not cont and c.definition.ref() is _def), default=-1)
		super(Group.EcucIndexableValue,cont)._createchild('index', selectedFile, index + 1)
	super(Group.EcucIndexableValue,cont)._createchild('definition', selectedFile, _def)

def _createchild_EcucModuleConfigurationValues(self,name,selectedFile,val=None,newtype=None):
	# multiplicity is assumed to be checked before this call
	try:
		_def=self.definition.ref()
		newdef=getattr(_def,name)
		if not isinstance(newdef,Group.EcucDefinitionElement):
			raise
	except:
		return super(Group.EcucModuleConfigurationValues,self)._createchild(name,selectedFile,val,newtype)
	if val is None:
		if newdef.upperMultiplicity.val() == 1:
			val = name
		else:
			idx = 0
			while hasattr(self, f'{name}_{idx}'):
				idx += 1
			val = f'{name}_{idx}'
		existing = None
	else:
		existing = getattr(self, val, None)
	if existing:
		if not (isinstance(existing, autosar_r4p0.EcucContainerValue) and not existing.definition):
			# Name both sides: without them a swapped reference in the input (a dest pdu asked for as src pdu) reads like a tool bug instead of a data error.
			_existing_def = getattr(existing, 'definition', ModelNone)
			taken_by = str(_existing_def.ref()) if _existing_def else type(existing).__name__
			raise AssertionError(f'{self} already has a child named {val!r} with definition {taken_by}; cannot create a {newdef} child with the same name -- sibling shortNames must be unique')
		ret = existing
	else:
		ret = super(Group.EcucModuleConfigurationValues,self)._createchild('container',selectedFile,val)
	_create_def_and_idx(ret,selectedFile,newdef)
	return ret
Group.EcucModuleConfigurationValues._createchild=_createchild_EcucModuleConfigurationValues

def _createchild_EcucContainerValue(self,name,selectedFile,val=None,newtype=None):
	# multiplicity is assumed to be checked before this call
	_def=self.definition.ref()
	newdef=getattr(_def,name,None)
	if not isinstance(newdef,Group.EcucDefinitionElement):
		# `name` isn't an Ecuc element on the refined def. If the refinement only dropped it (still on the base def), no-op so walkers can write dropped names; else a typo/non-Ecuc binding -- let super raise.
		try:
			if getattr(self.ecucAggregations(),name) is ModelNone:
				return ModelNone
		except AttributeError:
			pass
		return super(Group.EcucContainerValue,self)._createchild(name,selectedFile,val,newtype)
	if isinstance(newdef,Group.EcucContainerDef):
		if val is None:
			if newdef.upperMultiplicity.val() == 1:
				val = name
			else:
				idx = 0
				while hasattr(self, f'{name}_{idx}'):
					idx += 1
				val = f'{name}_{idx}'
			existing = None
		else:
			existing = getattr(self, val, None)
		if existing:
			if not (isinstance(existing, autosar_r4p0.EcucContainerValue) and not existing.definition):
				# Name both sides: without them a swapped reference in the input (a dest pdu asked for as src pdu) reads like a tool bug instead of a data error.
				_existing_def = getattr(existing, 'definition', ModelNone)
				taken_by = str(_existing_def.ref()) if _existing_def else type(existing).__name__
				raise AssertionError(f'{self} already has a child named {val!r} with definition {taken_by}; cannot create a {newdef} child with the same name -- sibling shortNames must be unique')
			ret = existing
		else:
			ret = super(Group.EcucContainerValue,self)._createchild('subContainer',selectedFile,val)
		_create_def_and_idx(ret,selectedFile,newdef)
		return ret
	elif isinstance(newdef,Group.EcucParameterDef):
		if val is None:
			#ended up heare because trying to read a property not set, return ModelNone
			return ModelNone
		#assert val is not None,'Property must have value specified'
		if isinstance(newdef,Group.EcucIntegerParamDef):
			newtype = autosar_r4p0.EcucNumericalParamValue
		elif isinstance(newdef,Group.EcucEnumerationParamDef):
			newtype = autosar_r4p0.EcucTextualParamValue
		elif isinstance(newdef,Group.EcucFloatParamDef):
			newtype = autosar_r4p0.EcucNumericalParamValue
		elif isinstance(newdef,Group.EcucFunctionNameDef):
			newtype = autosar_r4p0.EcucTextualParamValue
		elif isinstance(newdef,Group.EcucLinkerSymbolDef):
			newtype = autosar_r4p0.EcucTextualParamValue
		elif isinstance(newdef,Group.EcucMultilineStringParamDef):
			newtype = autosar_r4p0.EcucTextualParamValue
		elif isinstance(newdef,Group.EcucStringParamDef):
			newtype = autosar_r4p0.EcucTextualParamValue
		elif isinstance(newdef,Group.EcucAddInfoParamDef):
			newtype = autosar_r4p0.EcucAddInfoParamValue
		elif isinstance(newdef,Group.EcucBooleanParamDef):
			if val==True or val=='true':
				val=1
			elif val==False or val=='false':
				val=0
			else:
				raise ValueError(f'Cannot set value {val} to boolean parameter')
			newtype = autosar_r4p0.EcucNumericalParamValue
		else:
			raise AssertionError('automat error')
		# Validate against the definition's constraints BEFORE creating
		# anything, so a rejected value leaves no half-built parameter behind.
		_validate_ecuc_value(newdef, val)
		# add one container
		ret = super(Group.EcucContainerValue,self)._createchild('parameterValue',selectedFile,None, newtype)
		if isinstance(newdef,Group.EcucAddInfoParamDef):
			# Its value is documentation: created empty, then given the markup, plain text as a paragraph for all languages
			doc = super(Group.EcucIndexableValue,ret)._createchild('value',selectedFile)
			if val:
				doc._set(selectedFile, val if val.lstrip().startswith('<') else f'<P><L-1 L="FOR-ALL">{xml_escape(val)}</L-1></P>')
		else:
			super(Group.EcucIndexableValue,ret)._createchild('value',selectedFile,val)
		_create_def_and_idx(ret,selectedFile,newdef)
		return ret
	elif isinstance(newdef,Group.EcucAbstractReferenceDef):
		if val is None:
			#ended up heare because trying to read a property not set, return ModelNone
			return ModelNone
		#assert val is not None,'Property must have value specified'
		if isinstance(newdef,Group.EcucInstanceReferenceDef):
			val = eval(str(val))
			assert isinstance(val, InstanceRef), "Trying to set an instance ref with something that is not an instance"
			ret=self.editor(file=selectedFile).referenceValue.EcucInstanceReferenceValue.append()
			ret.value.contextElement.append(val.context())
			ret.value.target = val.model()
			ret=ret._instance
		else:
			ret = super(Group.EcucContainerValue,self)._createchild('referenceValue',selectedFile,None, autosar_r4p0.EcucReferenceValue)
			super(Group.EcucIndexableValue,ret)._createchild('value',selectedFile,val)
		_create_def_and_idx(ret,selectedFile,newdef)
		return ret
	else:
		raise AssertionError('Automat error')
Group.EcucContainerValue._createchild=_createchild_EcucContainerValue
#todo: add value validator class
#autosar_r4p0.NumericalValueVariationPoint._valueType=

def _createchild_ElementList(self,selectedFile,val=None):
	# multiplicity is assumed to be checked before this call
	return self._instance._createchild(self._element._name,selectedFile,val,self._selected)
ElementList._createchild=_createchild_ElementList

def _createchild_Aggregation(self,selectedFile,val=None):
	# multiplicity is assumed to be checked before this call
	return self._instance._createchild(self._element._name,selectedFile,val)
Aggregation._createchild=_createchild_Aggregation

#def _createchild_EcucList(self,selectedFile,val=None):
#	# multiplicity is assumed to be checked before this call
#	return self._instance._createchild(self._definition.shortName.val(),selectedFile,val)
#EcucList._createchild=_createchild_EcucList

def _createchild_EcucAggregation(self,selectedFile,val=None):
	# multiplicity is assumed to be checked before this call
	return self._instance._createchild(self._definition.shortName.val(),selectedFile,val)
EcucAggregation._createchild=_createchild_EcucAggregation

def _del_ContainerBase(self):
	element=self._binding
	parent=self._parent
	if isinstance(element, Element):
		if parent._atpMixed:
			# Mixed content lists its single roles with the others
			parent._children.remove(self)
		# Single-child binding -- clear the cclass storage slot via `_set_<name>(None)`. Walk-up Element: storage and `_set_<name>` live on the variant while `_parent` is the props owner, so step down to the variant's storage.
		storage = parent
		if element._inParent:
			# Every singular walk-up is in the owner type's `_walkup_variants` map. Several variants can each hold their own copy of this child: clear the slot on the variant that actually holds `self`, never blindly variant[0].
			_variants = getattr(parent, type(parent)._walkup_variants[element._name])
			_getter = '_inParent_' + element._name
			storage = next(v for v in _variants if getattr(v, _getter)() is self)
		getattr(storage, '_set_' + element._name)(None)
	else:
		# Multi-child binding (Elements/DictElements) -- remove self from the backing ElementList. Storage is on `parent` (the owner) for both walk-up and non-walk-up plurals (rev 1223 moved plural storage onto the owner).
		if parent._atpMixed:
			# atpMixed parent (mixed string / value array) keeps its children in `_children`, not a per-binding ElementList (mirrors _createchild).
			parent._children.remove(self)
		else:
			getattr(parent, element._name)._list.remove(self)
	self._unload()
ContainerBase._del=_del_ContainerBase

def _del_AUTOSAR(self):
	# The AUTOSAR root has no parent to detach from — just unload.
	self._unload()
Group.AUTOSAR._del=_del_AUTOSAR

class Editor(object):
	__slots__=['_instance', '_file', ]
	def _complement(self):
		if self._instance.__class__ in (Aggregation,EcucAggregation):
			if self._instance:
				# if someone else has created it after the editor was created
				object.__setattr__(self, '_instance', self._instance[0])
			else:
				created = self._instance._instance._createchild(self._instance.name(),self._file)
				# If `_createchild` declines (returns ModelNone), keep the aggregation so the editor still represents the slot; writing it into `_instance` would make the editor a dead pointer (`ModelNone.editor(...)`).
				if created is not ModelNone:
					object.__setattr__(self, '_instance', created)
	@property
	def __class__(self):
		if self._instance.__class__ is Aggregation:
			return self._instance.desttype()
		elif self._instance.__class__ is EcucAggregation:
			return autosar_r4p0.EcucContainerValue
		return type(self._instance)
	def __repr__(self):
		self._complement()
		args=[]
		if self._file is not None:
			args.append("file="+self._file._file)
		return f'{self._instance.__repr__()}.editor({",".join(args)})'
	def __eq__(self, other):
		return self._instance==other
	def __ne__(self, other):
		return self._instance!=other
	def move(self,to_parent,to_idx=None):
		''' moves this container to new parent and new index. Container will be kept, or if file selected, only that file content will be moved'''
		self._complement()
		self._instance._move(to_parent, to_idx, self._file)
	def model(self):
		"Return the automat container model representing this object"
		self._complement()
		return self._instance
	def append(self, val=None):
		if not isinstance(self._instance, (ElementList,EcucList,MixedElementList)):
			raise AttributeError('Not a list')
		num_max = self._instance.upperMultiplicity()
		assert num_max == 4294967295 or len(self._instance) < num_max, f"Upper multiplicity for {self._instance} reached"
		return Editor(self._instance._createchild(self._file,val),self._file)
	def __init__(self, instance,file=None):
		# Editor has its own __setattr__ that dispatches via _complement(), which reads self._instance — bootstrap the slots directly.
		object.__setattr__(self, '_instance', instance)
		object.__setattr__(self, '_file', file)
	def __dir__(self):
		self._complement()
		ret=list((d for d in type.__dir__(Editor) if d[0]!='_'))
		if not isinstance(self._instance, (ElementList,EcucList,MixedElementList)):
			ret.remove('append')
		ret+=list((d for d in object.__dir__(self._instance) if d[0]!='_'))
		ret+=self._instance.__dir__()
		if isinstance(self._instance,(Group.EcucModuleConfigurationValues,Group.EcucContainerValue)) and self._instance.definition.ref()!=None:
			ret+=self._instance.definition.ref().children().shortName.val()
		return list(set(ret))
	def set(self,value):
		self._complement()
		assert not isinstance(self._instance,ModelList),'Cannot set value to array of elements'
		self._instance._set(self._file,value)
		return
	def __iter__(self):
		self._complement()
		def generator():
			for i in self._instance.__iter__():
				yield Editor(i,self._file)
		return generator()
	def __bool__(self):
		return bool(self._instance)
	def __getattr__(self,name):
		self._complement()
		name=_current_name(self._instance,name)
		ret=getattr(self._instance,name)
		if type(ret) is ElementList:
			if ret._element._numInstancesMax==1:
				if isinstance(ret._element._desttype,type) or ret._selected is not None:
					return Editor(ret,self._file)[0]
			return Editor(ret,self._file)
		elif isinstance(ret,ModelList) and not callable(ret):
			return Editor(ret,self._file)
		elif isinstance(ret,ContainerBase):	
			return Editor(ret,self._file)
		elif ret is ModelNone:
			if not isinstance(self._instance, ContainerBase):
				# `self._instance` is an empty aggregation for an uninstantiated container (via a chained read like `editor.container.child`): the child reads as ModelNone, like the model. Writes still auto-create via __setattr__.
				assert isinstance(self._instance, Aggregation),'Automat error'
				return ModelNone
			if isinstance(self._instance, (Group.EcucContainerValue, Group.EcucModuleConfigurationValues)):
				aggrs = self._instance.ecucAggregations()
				if hasattr(aggrs, name):
					aggr = getattr(aggrs, name)
					# A name dropped in the refinement (valid on the base def, absent on the refined one) resolves to ModelNone.
					if aggr is ModelNone:
						return ModelNone
					if aggr.isProperty():
						return ModelNone
					return Editor(aggr,self._file)
				# `name` is not an EcuC definition element (e.g. a plain model binding like `desc` / `adminData`): fall through to the generic aggregations() handling below.
			aggrs = self._instance.aggregations()
			aggr = getattr(aggrs, name)
			# A non-existent child whose dest type is not a ComplexTypeBase (a reference or leaf) reads as ModelNone; only complex children are wrapped in an Editor so a write auto-creates the sub-container.
			if not issubclass(aggr.desttype(),ComplexTypeBase):
				return ModelNone
			return Editor(aggr,self._file)
		elif callable(ret):
			def op(*args,**kwargs):
				res=ret(*args,**kwargs)
				if issubclass(type(res),ContainerBase): # use subclass instead of isinstance to handle edit call
					return Editor(res,self._file)
				return res
			return op
		else:
			return ret
	def __setattr__(self, name, value):
		self._complement()
		if value == None:
			# setting a model element to None: delete it
			delattr(self, name)
			return
		if not isinstance(self._instance,ContainerBase):
			assert self._instance.upperMultiplicity()==1,'Cannot set parameters on arrays'
			if len(self._instance)==0:
				setattr(self[0],name,value)
				return
			object.__setattr__(self, '_instance', self._instance.__iter__().__next__())
		name=_current_name(self._instance,name)
		binding=getattr(type(self._instance),name,None)
		if isinstance(binding,Attribute):
			valuetypevalue=binding._valueType(value)
			value=valuetypevalue.__str__() if not isinstance(valuetypevalue,simplebase.Enum) else valuetypevalue.value
			assert self._file is None or self._instance._xmlcount()==1 and self._file==self._instance._node().base,'Cannot update attribute when file specified on splitted model'
			for xml in self._instance._nodes():
				xml.attr_set(binding._xmlname, value)
				fileH.modified(xml.base)
			return
		res=getattr(self._instance,name)
		assert not isinstance(res,ModelList),'Cannot set parameters on arrays'
		if not res or isinstance(res,DefaultValueType):
			self._instance._createchild(name,self._file, value)
		else:
			res._set(self._file,value)
	def __getitem__(self,key):
		#if not isinstance(self._instance,ModelList):
		#	raise AttributeError('Object is not a list')
		self._complement()
		if isinstance(key,int):
			if isinstance(self._instance, ModelList):
				length=len(self._instance)
				if key >=0:
					if key>=length:
						for i in range(length,key):
							self.append()
						return self.append()
				else:
					# Standard Python negative indexing: -1 → last existing.
					key = length + key
					if key < 0:
						raise IndexError("currently no support for insert before")
				return Editor(self._instance[key],self._file)
			# A single container is not a ModelList. len()/[] have no slot on the compiled cclass (defined on a pure-Python base), so replicate `__getitem__`: 0/-1 are the element itself, so `editor.<child>.SubType[0]` works.
			assert key in (0, -1), f'{self._instance!r} is not an array'
			return Editor(self._instance,self._file)
		elif isinstance(key,str):
			try:
				ret=self._instance[key]
				if ret:
					return Editor(ret,self._file)
			except (KeyError, IndexError) as e:
				# no such key/index, create it
				pass
			assert isinstance(self._instance,(ElementList,EcucList)),'Cannot create named container on this list.'
			#assert issubclass(self._instance._element._desttype.values().__iter__().__next__(),Group.Referrable), 'This element does not contain named containers'
			return self.append(key)
		else:
			raise AssertionError('Index key type not supported')
	def __setitem__(self,key,value):
		self._complement()
		if not isinstance(self._instance,ModelList):
			raise AttributeError('Object is not a list')
		if isinstance(key,int):
			length=len(self._instance)
			if key>=0:
				if key>=length:
					for i in range(length,key):
						self.append()
					return self.append(value)
			else:
				key=length+key
				if key<0:
					assert 0,'insert before currently not supported'
			res=self._instance[key]
			return Editor(res,self._file).set(value)
		else:
			raise AttributeError('Cannot index arrays with names when setting properties')
	def delete(self):
		if isinstance(self._instance, ModelList):
			# Snapshot: _delete removes each child from the backing list, so iterating
			# the live list would skip every second element and leave half behind.
			for i in list(self._instance):
				i._delete(self._file)
		elif self._instance.__class__ in (Aggregation, EcucAggregation):
			# nothing exists, just return
			return
		else:
			self._instance._delete(self._file)

	def __delattr__(self, name):
		self._complement()
		name=_current_name(self._instance,name)
		binding=getattr(type(self._instance),name,None)
		if isinstance(binding,Attribute):
			assert not binding._required,f'{binding._xmlname} is a required attribute of {type(self._instance).__name__}'
			assert self._file is None or self._instance._xmlcount()==1 and self._file==self._instance._node().base,'Cannot update attribute when file specified on splitted model'
			for xml in self._instance._nodes():
				if xml.attr_get(binding._xmlname) is not None:
					xml.attr_del(binding._xmlname)
					fileH.modified(xml.base)
			return
		e=getattr(self._instance,name)
		if e:
			if isinstance(e, ModelList):
				# Snapshot -- see delete(): _delete mutates the list being iterated.
				for i in list(e):
					i._delete(self._file)
			else:
				e._delete(self._file)
	def save(self, tofile=None):
		self._complement()
		def writedoc(filename, doc):
			content = doc.serialize()
			if b'xml:base="' in content:
				# remove xml:base="...."
				firstsplit = content.split(b'xml:base="', 1)
				secondsplit = firstsplit[1].split(b'"', 1)
				content = firstsplit[0] + secondsplit[1]
			# Match the historic save format: the old text-mode write used the platform line ending (CRLF on Windows), no trailing newline. Serialiser uses LF + trailing newline; strip it and write text-mode to stay byte-stable.
			text = content.decode('utf-8').rstrip('\n')
			with open(filename, 'w', encoding='utf-8') as f:
				f.write(text)
		if tofile:
			xsi = "http://www.w3.org/2001/XMLSchema-instance"
			# Flatten the whole model into a fresh single-file document.
			doc = xmlbridge.make_doc_with_root(
				"{http://autosar.org/schema/r4.0}AUTOSAR",
				{"{" + xsi + "}schemaLocation": _currentSchemaLocation()},
				{'xsi': xsi, None: 'http://autosar.org/schema/r4.0'},
				base_url=tofile,
			)
			def copy_to(parentnode, obj):
				for xmlname, (element,_) in obj._xmlchildren.items():
					# Storage always on `obj` (the leaf) — no walk-up.
					child = getattr(obj, element._name)
					if child:
						parent = parentnode
						# Plural bindings (Elements / DictElements) return an ElementList (a ModelList — not a python list), so isinstance(child, list) misses them. Discriminate by the binding type instead.
						if isinstance(element, Elements):
							if isinstance(element, DictElements):
								# `_xmlname` is a bare local name; ns assumed.
								parent = parentnode.make_subelement_local(element._xmlname)
							for c in child:
								cn = c._node()
								if cn is None:
									continue
								childnode = parent.make_subelement(cn.local_name, cn.attrib_dict())
								childnode.set_text(cn.text)
								childnode.set_tail(cn.tail)
								if not element._property:
									copy_to(childnode, c)
						else:
							cn = child._node()
							if cn is not None:
								childnode = parent.make_subelement(cn.local_name, cn.attrib_dict())
								childnode.set_text(cn.text)
								childnode.set_tail(cn.tail)
								if not element._property:
									copy_to(childnode, child)
			copy_to(doc.root(), autosar)
			writedoc(tofile, doc)
			return
		def savefile(file):
			if not file._readonly and file.modified() and str(file) != '':
				autosar_r4p0.AUTOSAR._sortxml(file._root.root())
				writedoc(str(file), file._root)
				# Clear the dirty flag only after the write succeeds -- if writedoc raises
				# (file locked, disk full, ...) the flag must survive so a retry re-attempts
				# the write instead of silently skipping the file and losing the changes.
				fileH.clearmodified(file)
		if self._file:
			savefile(self._file)
		else:
			filenames=set((xml.base for cont in self._instance for xml in cont._nodes()))
			for filename in filenames:
				file=fileH.get(filename)
				savefile(file)
			if self._instance is autosar:
				fileH.deleteondisk()
		
	def readonly(self):
		self._complement()
		filenames=set((xml.base for cont in self._instance for xml in cont._nodes()))
		for filename in filenames:
			filename=filename.removeprefix('file:/')
			if fileH.get(filename).readonly():
				return True
		return False
		
