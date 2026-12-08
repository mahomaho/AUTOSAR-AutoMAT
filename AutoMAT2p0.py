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

import xml.etree.ElementTree as ET
import re
import itertools
import sys
import keyword
#import math
import io
import os

CYTHON_KEYWORDS = set()

_release = os.environ.get('AUTOSAR_RELEASE', 'AUTOSAR_00055')
# Skip .pyi stub emission entirely when invoked with --no-pyi (used by
# `AutoMAT.__main__._ensure_schema_generated` for non-default schemas
# so their generator runs don't clobber the default's type stubs).
_skip_pyi = '--no-pyi' in sys.argv
schemafile = f'AutoMAT/{_release}.xsd'

# Comments stay in the tree: the comment before a complex type or group names its class
tree = ET.parse(schemafile, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
# ElementTree keeps no links to the parent or the previous sibling
_parent = {child: parent for parent in tree.iter() for child in parent}
_previous = {child: prev for parent in tree.iter() for prev, child in zip(parent, parent[1:])}

# Extract the schema's "Covered Standards: X.Y.Z" version from the leading
# XML comment block (the AUTOSAR header). Used to decide whether a
# `Status="removed"` element's StatusRevisionBegin has already passed —
# elements whose StatusRevisionBegin is <= this version are dropped. The
# comment precedes the root element, outside the parsed tree, so re-read raw.
def _local_name(xmlname):
	"""Strip the Clark-notation `{ns}` prefix from `xmlname`, leaving
	the bare local name. Splitkeys store local names; the AUTOSAR
	namespace is assumed by _xmlbridge's `*_local` search at runtime."""
	return xmlname.rsplit('}', 1)[-1]

def _extract_schema_version(path):
	import re
	with open(path, 'r', encoding='utf-8') as f:
		head = f.read(4096)
	m = re.search(r'Covered Standards:\s*([0-9]+(?:\.[0-9]+)+)', head)
	if not m:
		return ()
	return tuple(int(p) for p in m.group(1).split('.'))

_schema_version = _extract_schema_version(schemafile)

# From R26-11 on the schema has no atpSplitable stereotype: a property with a split key is splittable (TPS_GST_00050)
_keysMarkSplitable = not any('atpSplitable' in (appinfo.text or '') for appinfo in tree.iter('{http://www.w3.org/2001/XMLSchema}appinfo') if appinfo.get('source') == 'stereotypes')

class iostream:
	def __init__(self,file=sys.stdout):
		self._file=file
	def __lshift__(self,other):
		print(other,end='',file=self._file)
		if self._file is not sys.stdout:
			print(other,end='')
		return self

BATCH_SIZE = 400
# `types` batches compile to significantly larger .c output than Group /
# SimpleTypes batches because every type class is `@cython.cclass` with
# per-binding triplets (slot + property + setter + aggregation method),
# `_named_childs`, `__getattr__`, and `_unload`. Measured ~12× more
# Cython-generated C per class than Groups, so keep this much lower than
# BATCH_SIZE to keep the C compilation units manageable for MSVC.
TYPES_BATCH_SIZE = 50

class FileManager:
	def __init__(self, base_dir):
		self.base_dir = base_dir
		import shutil
		# Clean base_dir before generating -- emptied in place, never rmtree'd itself: on Windows a running process may hold a handle on the directory (loaded .pyd, cwd), which fails the final os.rmdir even when all contents went.
		if os.path.exists(base_dir):
			for entry in os.listdir(base_dir):
				p = os.path.join(base_dir, entry)
				if os.path.isdir(p):
					shutil.rmtree(p)
				else:
					os.unlink(p)
		else:
			os.makedirs(base_dir)
		for subdir in ('SimpleTypes', 'Group'):
			os.makedirs(os.path.join(base_dir, subdir), exist_ok=True)
		self.simple_names = []
		self.group_names = []
		self.group_simple_deps_per = {}  # per-group: {gname: set of simple deps}
		self.complex_names = []
		self.complex_group_deps_per = {}  # per-type: {cname: set of group deps}
		self.complex_simple_deps_per = {}  # per-type: {cname: set of simple deps}
		# Track Groups emitted as @cython.cclass (primary Groups whose
		# `_cclass_group_base()` returned non-None). The type-batch
		# writer reads this set to emit `from cython.cimports...Group
		# import <name>` for each primary cclass Group used as a first
		# base, and to rewrite the first base from `Group.X` to bare X
		# (Cython only sees bare names as cdef bases). Maps gname to the
		# unqualified complexbase base alias (e.g. 'ComplexTypeBase').
		self.primary_cclass_groups = {}
		# Batching: collect class bodies per category
		self._class_bodies = {'SimpleTypes': [], 'Group': [], 'types': []}

	def add_class(self, category, class_name, body):
		"""Collect a class body for batched writing later."""
		# Strip header (license text) — added once per batch
		if body.startswith(header):
			body = body[len(header):]
		self._class_bodies[category].append((class_name, body))

	def write_batches(self, category):
		"""Write collected classes into batch files. Returns list of (batch_name, class_names)."""
		import re
		classes = self._class_bodies[category]
		if category == 'types':
			base = self.base_dir
		else:
			base = os.path.join(self.base_dir, category)
		batches = []
		batch_size = TYPES_BATCH_SIZE if category == 'types' else BATCH_SIZE
		for i in range(0, len(classes), batch_size):
			batch = classes[i:i+batch_size]
			batch_name = f'_{category}_batch_{i // batch_size}'
			class_names = [cn for cn, _ in batch]
			# Collect unique imports, class bodies, and _setup_desttypes bodies
			imports = set()
			bodies = []
			desttype_imports = set()
			desttype_bodies = []
			for class_name, body in batch:
				# Type batches: rewrite `class T(Group.X, …)` ->
				# `class T(XmlBase, Group.X, …)` (or `MixedXmlBase` for
				# mixed-content types — detected by the body referencing
				# `complexbase.MixedStringBase` / `complexbase.MixedBase`).
				# Cython requires the first base of a cclass to be an
				# extension type; XmlBase / MixedXmlBase are the cclass
				# anchors imported once per batch.
				if category == 'types':
					if ('complexbase.MixedStringBase' in body or
							'complexbase.MixedBase' in body):
						first_base = 'MixedXmlBase'
					else:
						first_base = 'XmlBase'
					body = re.sub(
						r'class (\w+)\(Group\.',
						rf'class \1({first_base},Group.',
						body,
					)
				# Split into: top imports, class body, _setup_desttypes
				lines = body.split('\n')
				body_lines = []
				in_body = False
				in_desttypes = False
				for line in lines:
					if not in_body and not in_desttypes and (line.startswith('from ') or line.startswith('import ')):
						imports.add(line)
					elif line.startswith('def _setup_desttypes():'):
						in_desttypes = True
					elif in_desttypes:
						if line.startswith('\t'):
							# Inside _setup_desttypes body
							if line.startswith('\tfrom '):
								desttype_imports.add(line)
							else:
								desttype_bodies.append(line)
						else:
							in_desttypes = False
							body_lines.append(line)
					else:
						if line.startswith('class ') or line.startswith('def '):
							in_body = True
						body_lines.append(line)
				bodies.append('\n'.join(body_lines))
			# For type batches, emit a single cimport of `XmlBase` and
			# `MixedXmlBase` from `_xmlbridge` — both are cclass anchors
			# used as the first base of type classes in this batch. Two
			# names per batch is well below Cython 3.2.4's silent-drop
			# threshold. The `if cython.compiled` guard is required
			# because Cython 3.2.4's raw-interpret shim raises
			# `AttributeError: __spec__` on package-nested
			# `cython.cimports.<pkg>.<sub>` imports; the `else` branch
			# falls back to a regular import.
			xmlbase_cimport_block = ''
			if category == 'types':
				xmlbase_cimport_block = (
					'if cython.compiled:\n'
					'\tfrom cython.cimports.AutoMAT._xmlbridge import XmlBase, MixedXmlBase\n'
					'else:\n'
					'\tfrom .._xmlbridge import XmlBase, MixedXmlBase\n'
				)
			content = header + f'__all__ = {class_names!r}\n\n'
			content += '\n'.join(sorted(imports)) + '\n'
			if xmlbase_cimport_block:
				content += xmlbase_cimport_block
			for body_text in bodies:
				content += body_text + '\n'
			# Merge _setup_desttypes from all classes in this batch
			if desttype_bodies:
				content += '\ndef _setup_desttypes():\n'
				content += '\tfrom importlib import import_module\n'
				content += '\ttypes = import_module("..", __package__)\n'
				if any('_reftypes' in line for line in desttype_bodies):
					content += '\tfrom .. import _reftypes\n'
				for line in desttype_bodies:
					content += line + '\n'
			path = os.path.join(base, batch_name + '.py')
			with open(path, mode='wt', encoding='utf-8') as f:
				f.write(content)
			batches.append((batch_name, class_names))
		return batches


header='''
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

'''
base_dir = f'AutoMAT/{_release}'
filemgr = FileManager(base_dir)

class Annotation:
	dummyAnnotation=False
	def __init__(self,element):
		annotation=element.find('{http://www.w3.org/2001/XMLSchema}annotation')
		doc=annotation.find('{http://www.w3.org/2001/XMLSchema}documentation')
		# Escape '\' first (so '\sep' / '\A' / etc. don't trigger Python's
		# invalid-escape SyntaxWarning), then escape '"' to close-safe.
		self.doc='"""'+doc.text.replace('\\', '\\\\').replace('"', r'\"')+'"""' if doc is not None and doc.text else '""'
		self.stereotypes=[]
		self.maxOccurs=1
		self.minOccurs=0
		self.sequenceOffset=0
		self.Splitkey=[]
		self.isOrdered = False
		# atp.Status from the schema. "removed" means the element was deleted
		# from this AUTOSAR revision. We skip such elements at parse time so
		# they don't end up in any Group/ComplexType or in generated code,
		# but only when StatusRevisionBegin is set AND has already passed —
		# untagged ancient removals are kept (best guess: they may still
		# appear in old ARXML files we want to load).
		self.status = ''
		# atp.StatusRevisionBegin: the AUTOSAR revision at which the status
		# became its current value. Stored as a version tuple; () if absent.
		self.statusRevisionBegin = ()
		#self.doc
		for appinfo in annotation.iterfind('{http://www.w3.org/2001/XMLSchema}appinfo'):
			if appinfo.attrib['source']=="tags":
				for param,val in zip((' '+appinfo.text).split('"')[0::2],appinfo.text.split('"')[1::2]):
					#for tag in appinfo.text.split(';'):
					#param,val=tag.strip().split('=')
					param=param[1:-1]
					if param=='mmt.qualifiedName':
						self.name=val.strip()
						if '.' in self.name:
							containername,elementname=self.name.split('.')
							containername=containername.replace('/','_')
							if containername in keyword.kwlist:
								containername+='_'
							self.containername=containername
						else:
							elementname=self.name
						elementname=elementname.replace('/','_')
						if elementname in keyword.kwlist:
							elementname+='_'
						self.elementname=elementname
					elif param=='atp.Splitkey':
						self.Splitkey=val.split(', ')
					elif param=='pureMM.isOrdered':
						self.isOrdered=val.strip('" ').lower()=='true'
					elif param=='pureMM.maxOccurs':
						try:
							self.maxOccurs=int(val.strip('" '))
							if self.maxOccurs < 0:
								self.maxOccurs=4294967295
						except:
							pass
					elif param=='pureMM.minOccurs':
						try:
							self.minOccurs=int(val.strip('" '))
						except:
							pass
					elif param=='xml.sequenceOffset':
						try:
							self.sequenceOffset=int(val.strip('" '))
						except:
							self.sequenceOffset=1000000
					elif param=='atp.Status':
						self.status=val.strip('" ').lower()
					elif param=='atp.StatusRevisionBegin':
						v = val.strip('" ')
						try:
							self.statusRevisionBegin = tuple(int(p) for p in v.split('.'))
						except ValueError:
							self.statusRevisionBegin = ()
			elif appinfo.attrib['source']=="stereotypes":
				self.stereotypes=appinfo.text.split(',')
		for idx,key in enumerate(self.Splitkey):
			if key.startswith(self.elementname+'.'):
				key=key[len(self.elementname)+1:]
			self.Splitkey[idx]=key
		self.Splitkey=tuple(self.Splitkey)
		role = self.name.split('.')[-1] if hasattr(self, 'name') else None
		if self.isOrdered:
			# An ordered collection cannot be split over files, its members are identified by their position (constr_2547)
			self.Splitkey = ()
			if 'atpSplitable' in self.stereotypes:
				self.stereotypes.remove('atpSplitable')
		elif self.Splitkey:
			if _keysMarkSplitable and 'atpSplitable' not in self.stereotypes:
				self.stereotypes.append('atpSplitable')
			if self.Splitkey == (role,) and self.maxOccurs == 1:
				# A single property is identified by its role alone, which is how every single property merges
				self.Splitkey = ()
			elif len(self.Splitkey) > 1 and self.Splitkey[0] == role and any(key != 'variationPoint.shortLabel' for key in self.Splitkey[1:]):
				# The role name heads every identity (TPS_GST_00047) and is the same for all members, so the parts after it identify a member
				self.Splitkey = self.Splitkey[1:]

unnamedcounter=0


class _ElementRemoved(Exception):
	"""Raised by Element.__init__ when the schema marks the element with
	atp.Status="removed", so call sites can skip the append cleanly."""
	pass


class Element:
	elements=[]
	def __init__(self,element,parent):
		self.parent=parent
		try:
			self.annotation=Annotation(element)
		except:
			name=element.attrib['name'].lower().split('-')
			name[1:]=(n[0].upper()+n[1:] for n in name[1:])
			name=''.join(name)
			class dummyannotation:
				maxOccurs=1
				minOccurs=0
				stereotypes=[]
				Splitkey=()
				isOrdered=False
				doc='"""Undocumented element"""'
				sequenceOffset=0
				status=''
				statusRevisionBegin=()
			self.annotation=dummyannotation()
			self.annotation.name=name
			self.xml=element
		# Drop schema-removed elements only when we can prove the removal has
		# already passed: status="removed" AND StatusRevisionBegin is present
		# AND that revision <= the schema's covered version. Untagged ancient
		# removals are kept so old ARXML files using them still load.
		if (getattr(self.annotation, 'status', '') == 'removed'
				and self.annotation.statusRevisionBegin
				and _schema_version
				and self.annotation.statusRevisionBegin <= _schema_version):
			raise _ElementRemoved
		Element.elements.append(self)
			#element.
		# Pre-prefix the AUTOSAR namespace in Clark notation so all downstream
		# emissions (decorator args, _xmlchildren keys, _desttype keys, splitkey
		# paths) contain the full qualified tag. Eliminates AR_NS+name concat
		# and no_ns() calls at runtime.
		self.xmlname='{http://autosar.org/schema/r4.0}'+element.attrib['name']
		if 'type' in element.attrib:
			self.xmltypename=element.attrib['type']
		else:
			complexType=element.find('{http://www.w3.org/2001/XMLSchema}complexType')
			if complexType is not None:
				self.type=ComplexType(complexType)
				if self.annotation.__class__.__name__=='dummyannotation' and len(self.type.elements)==1 and hasattr(self.type.elements[0],'annotation'):
					self.annotation=self.type.elements[0].annotation
			else:
				sdjfhksjdh
				simpleType=element.find('{http://www.w3.org/2001/XMLSchema}simpleType')
				if complexType is not None:
					self.type=ComplexType(complexType)
				else:
					dsjdh
	def gettype(self):
		if hasattr(self,'xmltypename'):
			if self.xmltypename in ComplexType.types:
				return ComplexType.types[self.xmltypename]
			else:
				class dummycomplex:
					typeUsed=True
					simple=True
					mixed=False
					elements=[]
					attrib=[]
					attribGroups=[]
					baseclasses=[]
					simpletype=self.xmltypename
					generate=ComplexType.generate
					getelements=ComplexType.getelements
					getattribs=ComplexType.getattribs
					getattriblist=ComplexType.getattriblist
					_cclass_group_base=ComplexType._cclass_group_base
					_is_cclass=ComplexType._is_cclass
					def getaggregationlist(self):
						return []
					def getbaseclasses(self):
						return self.baseclasses
					#def getattribs(self):
					#	return []
				self.type=dummycomplex()
				del self.xmltypename
				return self.gettype()
		elif hasattr(self,'type') and self.type.simple:
			global unnamedcounter
			self.type.xmlname='UNNAMED-ELEMENT-TYPE-NR'+str(unnamedcounter)
			class dummy:
				doc='""'
				name='_unnamedElementTypeNr'+str(unnamedcounter)
				dummyAnnotation=True
				stereotypes=[]
			self.type.annotation=dummy()
			unnamedcounter+=1
			self.xmltypename='AR:'+self.type.xmlname
			if self.type.simpletype not in SimpleType.types:
				basetype=ComplexType.types[self.type.simpletype]
				self.type.annotation.doc=basetype.annotation.doc
				self.type.annotation.stereotypes=basetype.annotation.stereotypes
				self.type.annotation.Splitkey=basetype.annotation.Splitkey
				self.type.simpletype=basetype.simpletype
				self.type.attrib.extend(basetype.attrib)
				self.type.attribGroups.extend(basetype.attribGroups)
				self.type.baseclasses.extend(basetype.baseclasses)
			ComplexType.types[self.xmltypename]=self.type
			return self.type
		else:
			return self.type
	def get_parent_name(self):
		try:
			typen,name=self.annotation.name.split('.')
		except:
			# fix for some elements without specified base
			typen=self.parent.annotation.name
			name=self.annotation.name
		if name in keyword.kwlist or name in CYTHON_KEYWORDS:
			name+='_'
		if typen!=self.parent.annotation.name and len(list(g for g in Group.types.values() if g.annotation.name==typen))!=1:
			typen=self.parent.annotation.name
		return typen,name
	def generate_groupinit(self):
		etype=self.gettype()
		try:
			typen,name=self.get_parent_name()
		except:
			return
		initpriter=Group.classtogroup[typen].initstr
		group=Group.classtogroup[typen]
		# No __slots__ on generated type classes anymore — every attribute
		# lives in instance __dict__. The Element/Elements descriptor on
		# the Group class is a non-data descriptor: getattr falls through
		# to the descriptor's __get__ when a name isn't yet in __dict__,
		# returning ModelNone (singular) or a lazy-created ElementList
		# (plural). Internal mutators write via instance.__dict__[name]=val
		# to bypass ContainerBase.__setattr__ (which raises).
		if self.annotation.maxOccurs==1:
			if etype.simple:
				group.single_elements.append(name)
			elif not hasattr(self,'type'):
				group.single_elements.append(name)
			else:
				group.plural_elements.append(name)
		elif etype.simple or hasattr(self,'type') and etype.getelements()[0].gettype().simple:
			group.plural_elements.append(name)
		else:
			group.plural_elements.append(name)
		
	def prepare(self,parent):
		try:
			typen,name=self.annotation.name.split('.')
		except:
			# fix for some elements without specified base
			typen=parent.annotation.name
			name=self.annotation.name
		if name in keyword.kwlist or name in CYTHON_KEYWORDS:
			name+='_'
		#if typen!=parent.annotation.name and len(list(g for g in Group.types.values() if g.annotation.name==typen))!=1:
		#	typen=parent.annotation.name
		if 'atpSplitable' not in self.annotation.stereotypes:
			return
		if not hasattr(self.annotation, 'SplitKeyFixed'):
			self.annotation.SplitKeyFixed = True
			newkey = []
			if hasattr(self.gettype(), 'annotation'):
				elements = [self]
			else:
				elements = self.gettype().getelements()
			if len(elements) == 1 and elements[0].gettype().simple:
				#newkey = list(self.annotation.Splitkey)
				if elements[0].annotation.maxOccurs > 1:
					pass
				# '.' marks "use the element's own text" (xml.text). Used
				# for reference-list bindings where the splitkey IS the
				# ref string itself, not a sub-element value.
				newkey.append('.')
			#elif len(elements) == 1 and hasattr(elements[0].gettype(), 'annotation')  and 'instanceRef' in elements[0].gettype().annotation.stereotypes:
			#	#newkey = list(self.annotation.Splitkey)
			#	newkey.append(())
			else:
				for key in self.annotation.Splitkey:
					if key == name and self.annotation.maxOccurs > 1:
						def getsimple(elements, allrefs=False):
							ret = list()
							for element in elements:
								if element.annotation.maxOccurs > 1:
									if allrefs and element.gettype().simple:
										# All the context references of an instance reference make its key, joined ('*' reads every occurrence)
										ret.append(_local_name(element.xmlname) + '*')
										_splitkey_elements_to_mark.append(element)
									continue
								try:
									subtypen,subname=element.annotation.name.split('.')
								except:
									subname=element.annotation.name
								try:
									if element.gettype().simple or element.gettype().mixed:
										#if subname in ('index','value','shortLabel') or 'DEST' in (attrib.xmlname for attrib in element.gettype().getattribs()):
										# Splitkeys store bare local names (no `{ns}`);
										# the AUTOSAR namespace is assumed at search time.
										ret.append(_local_name(element.xmlname))
										_splitkey_elements_to_mark.append(element)
										continue
									if hasattr(element.gettype(), 'annotation') and 'instanceRef' in element.gettype().annotation.stereotypes:
										sub_keys = getsimple(element.gettype().getelements(), True)
										ret.extend((_local_name(element.xmlname) + '/' + sub_key if sub_key else _local_name(element.xmlname) for sub_key in sub_keys))
								except:
									pass
							#if not ret:
							#	ret.append(())
							return ret
						# Identity discriminators of the member types -- shortName, shortLabel, variationPoint.shortLabel -- key the members and let the editor mint a unique value on create.
						_id_sn = _id_sl = _id_vp = None
						for _member in elements:
							try:
								_subs = _member.gettype().getelements()
							except Exception:
								continue
							for _sub in _subs:
								try:
									_nm = _sub.annotation.name.split('.')[-1]
								except Exception:
									_nm = _sub.annotation.name
								_low = _nm.lower()
								if _low == 'shortname' and _id_sn is None:
									_id_sn = _sub
								elif _low == 'shortlabel' and _id_sl is None:
									_id_sl = _sub
								elif _low == 'variationpoint' and _id_vp is None:
									try:
										for _vsub in _sub.gettype().getelements():
											try:
												_vn = _vsub.annotation.name.split('.')[-1]
											except Exception:
												_vn = _vsub.annotation.name
											if _vn.lower() == 'shortlabel':
												_id_vp = (_sub, _vsub)
												break
									except Exception:
										pass
						# Variation wrappers (atpSplitable without the atpVariation stereotype, pureMM minOccurs 1) key by identity alone: a conditional's content is payload of ONE variant, not its identity.
						# Plural aggregations (atpVariation stereotype like pncMapping, or minOccurs 0 like environmentVariable) and members without any identity field keep the content-union key.
						# Members with a short name or label are identified by it and the variation point alone (TPS_GST_00416), not by their content
						def _isInstanceRef(element):
							return hasattr(element.gettype(), 'annotation') and 'instanceRef' in element.gettype().annotation.stereotypes
						if _id_sn is None and _id_sl is None and ('atpVariation' in self.annotation.stereotypes or self.annotation.minOccurs != 1 or _id_vp is None):
							self.annotation.contentKey = True
							a = getsimple(elements[0].gettype().getelements(), _isInstanceRef(elements[0]))
							for element in elements[1:]:
								b= getsimple(element.gettype().getelements(), _isInstanceRef(element))
								pos=len(newkey)
								for B in b:
									if B in a:
										pos = a.index(B)+1
									else:
										a.insert(pos, B)
										pos+=1
							newkey.extend(a)
						for _idel in (_id_sn, _id_sl):
							if _idel is None:
								continue
							_idp = _local_name(_idel.xmlname)
							if _idp not in newkey:
								newkey.append(_idp)
							if _idel not in _splitkey_elements_to_mark:
								_splitkey_elements_to_mark.append(_idel)
						if _id_vp is not None:
							_vpel, _vpsl = _id_vp
							_idp = _local_name(_vpel.xmlname) + '/' + _local_name(_vpsl.xmlname)
							if _idp not in newkey:
								newkey.append(_idp)
							for _m in (_vpel, _vpsl):
								if _m not in _splitkey_elements_to_mark:
									_splitkey_elements_to_mark.append(_m)
						continue
					
					try:
						if key == '':
							# '.' marks "use the element's own text"
							# (xml.text); see _key_gen in complexbase.
							newkey.append('.')
							continue
						xmlpath = []
						current_elements = elements
						# Multi-level splitkeys (e.g. `variationPoint.shortLabel`)
						# mark EVERY segment encountered, not just the leaf —
						# both `variationPoint` and `VariationPoint.shortLabel`
						# need _splitkeyContributor=True so consumers can
						# trace the full path.
						contributors_along_path = []
						for subkey in key.split('.'):
							for element in current_elements:
								for subelement in element.gettype().getelements():
									try:
										subtypen,subname=subelement.annotation.name.split('.')
									except:
										subname=subelement.annotation.name
									if subname.lower() == subkey.lower():
										contributors_along_path.append(subelement)
										if subelement.annotation.maxOccurs > 1:
											if subelement.gettype().simple and subkey == key.split('.')[-1]:
												# Every occurrence of a repeated reference is part of the key, as the context references of an instance reference ('*' reads them all)
												xmlpath.append(_local_name(subelement.xmlname) + '*')
												current_elements = [subelement]
												break
										else:
											xmlpath.append(_local_name(subelement.xmlname))
											current_elements = [subelement]
											break
								else:
									continue
								break
							else:
								assert False, 'cannot find splitkey'
						# Emit a pre-joined findtext expression so complexbase._key_gen
						# can pass it straight to lxml without per-call '/'.join.
						_pp = '/'.join(xmlpath)
						if _pp not in newkey:
							newkey.append(_pp)
						_splitkey_elements_to_mark.extend(contributors_along_path)
					except AssertionError as e:
						print(f'Warning: splitkey {key}')
			self.annotation.Splitkey = tuple(newkey)
		
	def generate(self,parent):
		try:
			typen,name=self.annotation.name.split('.')
		except:
			# fix for some elements without specified base
			typen=parent.annotation.name
			name=self.annotation.name
		if name in keyword.kwlist or name in CYTHON_KEYWORDS:
			name+='_'
		# `_inParent`: either None (storage lives on the host type
		# directly) or a string naming the variant-aggregation element
		# on the logical owner type whose first child holds the physical
		# storage (e.g. "swDataDefPropsVariant"). Editor uses the string
		# to create the variant container if it doesn't exist yet.
		inParent = None
		if typen!=parent.annotation.name and len(list(g for g in Group.types.values() if g.annotation.name==typen))!=1:
			typen=parent.annotation.name
		elif typen != parent.annotation.name:
			# Find the variant aggregation name on the logical owner
			# Group whose target type walks down to `parent` (physical
			# group). Walk includes the variant target's own elements
			# (DictElements union case) AND the target's inheritance
			# chain — the physical group may be a base of the variant
			# type (e.g. SwDataDefPropsConditional inherits
			# SwDataDefPropsContent, so swDataDefPropsVariant whose
			# target is the conditional resolves to leaves declared
			# in Content).
			logical_owner_group = Group.classtogroup.get(typen)
			physical_name = parent.annotation.name
			def _target_reaches(etype, physical_name=physical_name):
				if not hasattr(etype, 'annotation'):
					return False
				if etype.annotation.name == physical_name:
					return True
				bases = getattr(etype, 'baseclasses', None) or ()
				for base in bases:
					base_group = Group.types.get(base)
					if base_group is not None and base_group.annotation.name == physical_name:
						return True
				return False
			variant_name = None
			if logical_owner_group is not None:
				for el in logical_owner_group._elements:
					etype = el.gettype()
					if _target_reaches(etype):
						try:
							_, variant_name = el.annotation.name.split('.')
						except ValueError:
							variant_name = el.annotation.name
						break
					if hasattr(etype, 'getelements'):
						for sub_el in etype.getelements():
							if _target_reaches(sub_el.gettype()):
								try:
									_, variant_name = el.annotation.name.split('.')
								except ValueError:
									variant_name = el.annotation.name
								break
						if variant_name is not None:
							break
			inParent = variant_name
			# SINGULAR Element walk-ups: the variant aggregation differs per concrete
			# owner subclass (an abstract owner such as EcucAbstractStringParamDef has
			# none of its own), so do not pin one variant name on the single shared
			# descriptor. Record the physical *Content group as a truthy flag; the
			# per-type emit resolves each concrete type own variant -- one code path
			# for swDataDefProps.baseType and the string param-def defaultValue family.
			if self.annotation.maxOccurs == 1 and (not hasattr(self, "type") or self.gettype().simple):
				inParent = parent.annotation.name
				self._inParent_is_flag = True
			elif variant_name is None and hasattr(self, "type") and not self.gettype().simple \
					and 'atpVariation' in (parent.annotation.doc or ''):
				# PLURAL / choice-wrapper walk-ups declared in a shared content
				# group whose logical owner is abstract (e.g.
				# CommunicationClusterContent's physicalChannel -- a max-1
				# PHYSICAL-CHANNELS wrapper holding an unbounded channel choice --
				# owned by the abstract CommunicationCluster): the owner has no
				# variant aggregation of its own; each concrete subtype
				# (CanCluster, EthernetCluster, ...) wraps the group in its own
				# *-CLUSTER-CONDITIONAL. Record the physical group as a flag so
				# these follow the meta-model, like the singular rescue above; the
				# per-type emit resolves each concrete owner's variant. Guarded on
				# the schema's own marker: atpVariation-generated content groups
				# state it in their documentation and are referenced only from
				# variant conditionals, so the shared descriptor's parse-parenting
				# flag cannot hit a non-variant usage site.
				inParent = parent.annotation.name
				self._inParent_is_flag = True
		# Record inParent state on this generator-side Element so the
		# type-class emit can find bindings physically declared on this
		# leaf type even though the binding instance lives on the
		# logical-owner Group.
		if os.environ.get('AUTOMAT_AUDIT') and typen != parent.annotation.name:
			import sys as _a_sys
			_kind = ('flag' if getattr(self, '_inParent_is_flag', False)
					else 'variant' if inParent else 'NONE')
			print(f"AUDIT {_kind}: {self.annotation.name} physical={parent.annotation.name} "
				f"max={self.annotation.maxOccurs} hastype={hasattr(self,'type')} "
				f"simple={self.gettype().simple if hasattr(self,'type') else '-'} "
				f"atpVar={'atpVariation' in (parent.annotation.doc or '')}", file=_a_sys.stderr)
		self._inParent_variant = inParent
		if inParent is not None:
			ComplexType.leaf_bindings_by_physical_group.setdefault(parent.annotation.name, []).append(self)
		etype=self.gettype()
		etype.typeUsed=True
		self.ingroup=typen
		for element in etype.getelements():
			element.gettype().typeUsed=True
		if self.annotation.name.endswith('.definition') and self.annotation.name.startswith('Ecuc'):
			# force min to 1 to make sure that definition is set
			self.annotation.minOccurs=1
			if 'atpSplitable' not in self.annotation.stereotypes:
				# make sure that definition is splitable to allow it in multiple files
				self.annotation.stereotypes.append('atpSplitable')
		group=Group.classtogroup[typen]
		if hasattr(self.gettype(),'annotation'):
			group.setup_deps.add(self.gettype().annotation.name)
		# Element/Elements/DictElements are now metaclasses; each descriptor is
		# emitted as a `class <name>(metaclass=...)` whose body is a single
		# string literal — the descriptor docstring (already pre-wrapped in
		# triple quotes; falls back to the empty literal "" when absent,
		# which is still a valid class body).
		# Element/Elements/DictElements are regular classes; one instance per
		# binding. Doc passes as the trailing positional arg (already wrapped
		# in triple quotes by Annotation).
		_doc = self.annotation.doc
		# `_skc` (splitkey contributor): True if this binding appears in
		# some parent's Splitkey path — directly OR as an intermediate
		# segment of a multi-level path (e.g. `variationPoint.shortLabel`
		# marks both `variationPoint` AND `VariationPoint.shortLabel`).
		# Set by the splitkey-walk side-effect at lines ~514, 571 and
		# the post-pass at line ~2074.
		_skc = getattr(self.annotation, 'splitkeyContributor', False)
		_minO = self.annotation.minOccurs
		_maxO = self.annotation.maxOccurs
		_skey = self.annotation.Splitkey
		_iso = self.annotation.isOrdered
		# A key made of the members' content: members with equal content may be created, as the loader keeps them
		_ck = ',True' if getattr(self.annotation, 'contentKey', False) else ''
		# Descriptor `_xmlname` is stored as a bare local name (no `{ns}`);
		# the AUTOSAR namespace is assumed when searching (`find_local`) and
		# re-applied when creating elements (`make_subelement_local`). The
		# `_xmlchildren` / `_desttype` keys (via `self.xmlname` / childref)
		# stay Clark since they are matched against `Node.tag`.
		_xml = _local_name(self.xmlname)
		# `inParent` is None | str — emit as Python literal so the string
		# form gets quoted in the generated Element(...) constructor call.
		_inParent_lit = repr(inParent)
		# AutoMAT does not implement variation points. The splittable /
		# splitkey machinery on a plural binding exists *only* to merge
		# multi-file contributions of the same variation-point-keyed child
		# back into a single ElementList. Inside an atpMixed host
		# (DocumentationBlock, HwPinGroupContent, SdgContents, val-array
		# types, …) those children are loaded through MixedStringBase /
		# val-array paths instead of Elements._setxmls — so any splittable
		# / splitkey metadata on these bindings is dead at runtime, and
		# leaving it set just confuses callers (e.g. _createchild,
		# _shared_complement) into taking splittable code paths that
		# nothing else supports for mixed parents. Clear both fields.
		host_ct = next(
			(ct for ct in ComplexType.types.values()
				if hasattr(ct, 'annotation') and ct.annotation.name == typen),
			None,
		)
		if host_ct is not None and (
			'atpMixed' in host_ct.annotation.stereotypes
			or 'atpMixedString' in host_ct.annotation.stereotypes
			or getattr(host_ct, 'valArrayType', False)
		):
			if _skey:
				# Mixed content split over files merges its children by this key, kept apart from the binding's split key
				group.class_descriptors << f'''
	_mixedkey_{name}={tuple(_skey)!r}'''
			_skc = False
			_skey = ()
		if self.annotation.maxOccurs==1:
			if etype.simple:
				group.class_descriptors << f'''
	{name}=complexbase.Element(True,{_minO},{_skc},"{_xml}",{_doc},{_inParent_lit})'''
				group.desttypes << f'''
{typen}.{name}._desttype={self.gettype().annotation.name}'''
			elif not hasattr(self,'type'):
				group.class_descriptors << f'''
	{name}=complexbase.Element({etype.mixed_for_property},{_minO},{_skc},"{_xml}",{_doc},{_inParent_lit})'''
				group.desttypes << f'''
{typen}.{name}._desttype={self.gettype().annotation.name}'''
			else:
				for element in self.gettype().getelements():
					group.setup_deps.add(element.gettype().annotation.name)
				group.class_descriptors << f'''
	{name}=complexbase.DictElements({etype.mixed_for_property},{_minO},{_skc},{_skey},False,{_maxO},"{_xml}",{_doc},{_inParent_lit}{_ck})'''
				group.desttypes << f'''
{typen}.{name}._desttype={{{','.join('"'+element.xmlname+'":'+element.gettype().annotation.name for element in self.gettype().getelements())}}}'''
		elif etype.simple or hasattr(self,'type') and not [e for e in etype.getelements() if not e.gettype().simple]:
			if etype.simple:
				group.class_descriptors << f'''
	{name}=complexbase.Elements(True,{_minO},{_skc},{_skey},{_iso},{_maxO},"{_xml}",{_doc},{_inParent_lit}{_ck})'''
				group.desttypes << f'''
{typen}.{name}._desttype={self.gettype().annotation.name}'''
			elif hasattr(self,'type'):
				for element in etype.getelements():
					group.setup_deps.add(element.gettype().annotation.name)
				group.class_descriptors << f'''
	{name}=complexbase.DictElements(True,{_minO},{_skc},{_skey},{_iso},{_maxO},"{_xml}",{_doc},{_inParent_lit}{_ck})'''
				group.desttypes << f'''
{typen}.{name}._desttype={{{','.join('"'+element.xmlname+'":'+element.gettype().annotation.name for element in etype.getelements())}}}'''
			else:
				group.class_descriptors << f'''
	{name}=complexbase.Elements(True,{_minO},{_skc},{_skey},{_iso},{_maxO},"{_xml}",{_doc},{_inParent_lit}{_ck})'''
				group.desttypes << f'''
{typen}.{name}._desttype={self.gettype().annotation.name}'''
		else:
			if hasattr(self,'type'):
				for element in etype.getelements():
					group.setup_deps.add(element.gettype().annotation.name)
				group.class_descriptors << f'''
	{name}=complexbase.DictElements({etype.mixed_for_property},{_minO},{_skc},{_skey},{_iso},{_maxO},"{_xml}",{_doc},{_inParent_lit}{_ck})'''
				group.desttypes << f'''
{typen}.{name}._desttype={{{','.join('"'+element.xmlname+'":'+element.gettype().annotation.name for element in etype.getelements())}}}'''
			else:
				group.setup_deps.add(etype.annotation.name)
				group.class_descriptors << f'''
	{name}=complexbase.Elements({etype.mixed_for_property},{_minO},{_skc},{_skey},{_iso},{_maxO},"{_xml}",{_doc},{_inParent_lit}{_ck})'''
				group.desttypes << f'''
{typen}.{name}._desttype={etype.annotation.name}'''
		self.childref=f'"{self.xmlname}":{typen}.{name}'
		group.aggregationslist.append((name,self))
		

class Attrib:
	def __init__(self,attrib):
		try:
			self.annotation=Annotation(attrib)
		except:
			class dummyAttribAnnotation:
				name="dummyAttrib."+attrib.attrib['name'].replace('-','_')
				elementname=attrib.attrib['name'].replace('-','_')
				doc='""'
				dummyAnnotation=True
			self.annotation=dummyAttribAnnotation()
		try:
			self.xmlname=attrib.attrib['name']
			self.xmltype=attrib.attrib['type']
		except:
			if attrib.attrib['ref']=='xml:space':
				self.xmlname='xml:space'
				# The AUTOSAR schema names its two values in XmlSpaceEnum
				self.xmltype='AR:XML-SPACE-ENUM--SIMPLE'
			else:
				raise
		self.required=attrib.attrib.get('use','')=='required'

class AttributeGroup:
	types={}
	ingroup=None
	def __init__(self,attribg):
		try:
			self.annotation=Annotation(attribg)
		except:pass
		self.xmlname=attribg.attrib['name']
		self.types['AR:'+self.xmlname]=self
		self.attribute=[]
		for attr in attribg.iterfind('{http://www.w3.org/2001/XMLSchema}attribute'):
			self.attribute.append(Attrib(attr))
		
		
class SimpleType:
	types={}
	def __init__(self,simple):
		try:
			self.annotation=Annotation(simple)
		except:
			class dummyAnnotation:
				dummyAnnotation=True
				doc='""'
				name=simple.attrib['name'].replace('-','_')
			self.annotation=dummyAnnotation()
		self.xmlname=simple.attrib['name']
		self.types['AR:'+self.xmlname]=self
		restriction=simple.find('{http://www.w3.org/2001/XMLSchema}restriction')
		self._base=restriction.attrib['base']
		pattern=restriction.find('{http://www.w3.org/2001/XMLSchema}pattern')
		if pattern is not None:
			self.pattern=pattern.attrib['value']
		self.enumeration=[]
		for enumeration in restriction.iterfind('{http://www.w3.org/2001/XMLSchema}enumeration'):
			value=enumeration.attrib['value']
			try:
				annotation=Annotation(enumeration)
			except:
				class dummyEnumAnnotation:
					doc='""'
					dummyAnnotation=True
				annotation=dummyEnumAnnotation()
			if not hasattr(annotation,'name'):
				annotation.name="dummyAttrib."+enumeration.attrib['value'].replace('-','_')
				annotation.dummyAnnotation=True
			if not hasattr(annotation,'elementname'):
				annotation.elementname=enumeration.attrib['value'].replace('-','_')
				annotation.dummyAnnotation=True
			self.enumeration.append((value,annotation))
	def generate(self):
		name=self.annotation.name
		pyx=io.StringIO()
		if len(self.enumeration)>0 and self.enumeration[0][1] is not None:
			pyx.write(f'''class {name}(simplebase.Enum):
	{self.annotation.doc}
	__module__=__package__
	__slots__=()''')
			for val,an in self.enumeration:
				ename=an.name.split('.')[1]
				ename=ename.replace('/','_')
				ename=ename.replace('-','_')
				if '0' <= ename[0] <= '9':
					ename='_'+ename
				if ename in keyword.kwlist:
					ename+='_'
				pyx.write(f'''
	{ename} = {"'"+val+"'"}, {an.doc}''')

		elif len(self.enumeration)>0:
			pyx.write(f'''class {name}(simplebase.SimpleStringSelectionElement):
	{self.annotation.doc}
	__module__=__package__
	__slots__=()
	_validStrings=("{'","'.join(value for value,annotation in self.enumeration)}",)''')
		elif hasattr(self, 'pattern'):
			if name in ('Integer','NormalizedInstruction','PositiveInteger','PositiveUnlimitedInteger','UnlimitedInteger'):
				base='SimpleIntegerElement'
			elif name in ('Limit','Numerical'):
				base='SimpleNumericalElement'
			elif name in ('Boolean',):
				base='SimpleBoolElement'
			else:
				base='SimpleStringElement'
			self._base=base
			pyx.write(f'''class {name}(simplebase.{base}):
	{self.annotation.doc}
	__module__=__package__
	__slots__=()
	_regex=r"{self.pattern}"''')
			if base == 'SimpleIntegerElement':
				# The XSD carries no numeric min/max facets; the only
				# machine-readable range is the documentation's "The value is
				# between X and Y" (e.g. PositiveInteger: 0 and 4294967295).
				# Emit it so the runtime validates the value, not just the
				# string pattern.
				range_match = re.search(r'value is between\s+([+-]?\d+)\s+and\s+([+-]?\d+)', self.annotation.doc)
				if range_match:
					pyx.write(f'''
	_min={range_match.group(1)}
	_max={range_match.group(2)}''')
		elif self._base=="xsd:double":
			pyx.write(f'''class {name}(simplebase.SimpleUnlimitedFloatElement):
	{self.annotation.doc}
	__module__=__package__
	__slots__=()''')
		elif self._base=="xsd:unsignedInt":
			# Validated as the schema does, an unsigned 32 bit integer, not as any text
			self._base='SimpleIntegerElement'
			pyx.write(f'''class {name}(simplebase.SimpleIntegerElement):
	{self.annotation.doc}
	__module__=__package__
	__slots__=()
	_regex=r"\+?[0-9]+"
	_min=0
	_max=4294967295''')
		elif self._base in ("xsd:NMTOKEN", "xsd:NMTOKENS"):
			# Validated as the schema does: name characters, for NMTOKENS separated by single spaces
			token = r'[\w.:\-]+'
			regex = token if self._base == "xsd:NMTOKEN" else f'{token}( {token})*'
			self._base='SimpleStringElement'
			pyx.write(f'''class {name}(simplebase.SimpleStringElement):
	{self.annotation.doc}
	__module__=__package__
	__slots__=()
	_regex=r"{regex}"''')
		else:
			pyx.write(f'''class {name}(simplebase.SimpleUnlimitedStringElement):
	{self.annotation.doc}
	__module__=__package__
	__slots__=()''')
		# Collect class for batched writing
		filemgr.add_class('SimpleTypes', name, 'from ... import simplebase\n\n' + pyx.getvalue() + '\n')
		filemgr.simple_names.append(name)
	

class ComplexType:
	typeUsed=False
	types={}
	simple=False
	valArrayType = False
	# Map of physical_group_name -> list of generator Element instances
	# logically owned by another type (inParent leaves). Populated by
	# Element.generate() during XSD walk; consumed by ComplexType.generate()
	# when emitting type classes — the leaf type that XML actually loads
	# into needs storage + property + setter for these.
	leaf_bindings_by_physical_group = {}
	def __init__(self,complex):
		try:
			self.annotation=Annotation(complex)
			if 'complex type for class' in _previous[complex].text:
				# workaround for some classes with strange name
				self.annotation.name=re.split('::', _previous[complex].text)[-1].strip()
		except:
			pass
		if 'name' in complex.attrib:
			self.xmlname=complex.attrib['name']
			self.types['AR:'+self.xmlname]=self
		self.mixed=complex.attrib.get('mixed','false')=='true'
		try:
			if self.annotation.name in ('RuleArguments','SwValues','ValueList','CompuNominatorDenominator'):
				# val array type
				self.valArrayType = True
				# treat val array types as mixed. They are atpMixed according to autosar but not mixed string, and therefore not category mixed according to the xsd
				self.mixed = True
				if self.annotation.name == 'RuleArguments':
					self.simpletype = 'ValTextArray'
				elif self.annotation.name == 'SwValues':
					self.simpletype = 'ValTextMultiDimArray'
				elif self.annotation.name == 'ValueList':
					self.simpletype = 'ValArray'
				elif self.annotation.name == 'CompuNominatorDenominator':
					self.simpletype = 'ValArray'
				else:
					assert False
		except:
			pass
		if getattr(self, 'annotation', None) is not None and self.annotation.name == 'ValueGroup':
			# The values of a group are ordered as those of the SW-VALUES it groups: its label and values are one ordered mixed content
			self.annotation.stereotypes = [*self.annotation.stereotypes, 'atpMixed']
		# Flag used to set the descriptor's _property bit. We treat every
		# atpMixed-stereotyped type as property-shaped — so its binding's
		# isProperty() is True and column 1 renders the value through the
		# property branch — even when the XSD doesn't declare mixed="true"
		# (DocumentationBlock, ChapterContent, etc.). We deliberately do not
		# flip self.mixed itself: base-class selection (lines 894+ / 974+)
		# also reads self.mixed and changing it would re-route DocumentationBlock
		# from MixedBase to MixedStringBase + StringTypeBase.
		# Multi-language wrappers that are commonly attached to non-mixed
		# parents (Identifiable.desc, MultilanguageReferrable.longName,
		# MlFormula.genericMath, …) get the same flag so their bindings
		# render compactly in column 1; GoMAT detects them and uses
		# _container_to_plaintext instead of val(). The other two multi-
		# language types (MULTI-LANGUAGE-PARAGRAPH, MULTI-LANGUAGE-VERBATIM)
		# only appear inside mixed parents, which already collapse them.
		_xmlname = getattr(self, 'xmlname', '')
		_multilang_property_names = (
			'MULTI-LANGUAGE-OVERVIEW-PARAGRAPH',
			'MULTI-LANGUAGE-PLAIN-TEXT',
			'MULTILANGUAGE-LONG-NAME',
		)
		self.mixed_for_property = self.mixed or (
			hasattr(self, 'annotation')
			and 'atpMixed' in getattr(self.annotation, 'stereotypes', ())
		) or _xmlname in _multilang_property_names
		self.baseclasses=[]
		self.elements=[]
		self.attribGroups=[]
		self.attrib=[]
		for element in complex.iterfind('{http://www.w3.org/2001/XMLSchema}choice/{http://www.w3.org/2001/XMLSchema}element'):
			try:
				self.elements.append(Element(element,self))
			except _ElementRemoved:
				continue
			if _parent[element].attrib.get('maxOccurs') == 'unbounded':
				self.elements[-1].annotation.orderGroup = f'{complex.attrib.get("name", id(complex))}#own'
		simple=complex.find('{http://www.w3.org/2001/XMLSchema}simpleContent')
		if simple is not None:
			self.simple=True
			ext=simple.find('{http://www.w3.org/2001/XMLSchema}extension')
			self.simpletype=ext.attrib['base']
			for attrib in ext.iterfind('{http://www.w3.org/2001/XMLSchema}attribute'):
				self.attrib.append(Attrib(attrib))
			for attribGroup in ext.iterfind('{http://www.w3.org/2001/XMLSchema}attributeGroup'):
				self.attribGroups.append(attribGroup.attrib['ref'])
		for element in itertools.chain(complex.iterfind('{http://www.w3.org/2001/XMLSchema}sequence/{http://www.w3.org/2001/XMLSchema}group'),complex.iterfind('{http://www.w3.org/2001/XMLSchema}choice/{http://www.w3.org/2001/XMLSchema}group')):
			self.baseclasses.append(element.attrib['ref'])
		for attribGroup in complex.iterfind('{http://www.w3.org/2001/XMLSchema}attributeGroup'):
			self.attribGroups.append(attribGroup.attrib['ref'])

	def getbaseclasses(self):
		ret=[]
		for base in self.baseclasses:
			ret.append(base)
			group=Group.types.get(base,None)
			if group is not None:
				ret.extend(group.getbaseclasses())
		return ret
	def getelements(self):
		# Order matches the XSD <xsd:sequence> declaration on this complex
		# type: own elements first, then each base group's elements in the
		# order this complex type's <xsd:sequence> referenced them. Don't
		# sort: the same descriptor genuinely sits at different positions
		# in different complex types because the XSD composes group refs
		# differently per type (e.g. variationPoint before blueprintPolicy
		# in ApplicationInterface, after blueprintPolicy in ApplicationArrayDataType).
		# Sorting by xml.sequenceOffset is wrong because the XSD <xsd:sequence>
		# is the authoritative order; sequenceOffset is only metadata about
		# how the XSD was originally generated from the meta-model.
		ret = list(self.elements)
		for base in self.getbaseclasses():
			ret.extend(Group.types[base].get_elements())
		return ret
	def getattribs(self):
		attribs={}
		for group in (AttributeGroup.types[name] for name in self.attribGroups):
			if group.ingroup is None:
				for attrib in group.attribute:
					attribs[attrib.xmlname]=attrib
		for attrib in self.attrib:
			attribs[attrib.xmlname]=attrib
		return list(attribs.values())
	def getattriblist(self):
		attribnames=[]
		for group in (AttributeGroup.types[name] for name in self.attribGroups):
			if group.ingroup is not None:
				for attrib in group.attribute:
					attribnames.append(f'Group.{group.ingroup.annotation.name}.{attrib.annotation.elementname}')
			else:
				for attrib in group.attribute:
					attribnames.append(f'{attrib.annotation.elementname}')
		for attrib in self.attrib:
			attribnames.append(f'{attrib.annotation.elementname}')
		return '('+','.join(attribnames)+')'
	def getaggregationlist(self):
		# Bindings declared directly on the XSD base groups.
		aggregations=[]
		seen=set()
		for base in self.getbaseclasses():
			for aggname, agg in Group.types[base].aggregationslist:
				if aggname in seen:
					continue
				seen.add(aggname)
				aggregations.append((aggname, agg))
		# Augment with bindings imported via XSD `<group ref>` from a
		# Group that isn't in getbaseclasses() — same rationale as the
		# augmenting walk in ComplexType.generate's own_bindings build.
		# Skip bindings whose `_inParent_variant` is set: those are
		# atpVariation walk-ups that logically belong to the *-Def parent
		# (where they're already listed via the direct-base loop above).
		# Listing them here too — on the *-Content side — caused the
		# `Aggregations` iteration to dispatch `getattr(content, name)`
		# against a class that only carries `_inParent_<name>` accessors,
		# raising AttributeError on validator walks.
		for el in self.getelements():
			try:
				owner_group, binding_name = el.annotation.name.rsplit('.', 1)
			except ValueError:
				continue
			if binding_name in seen:
				continue
			owner_g = Group.classtogroup.get(owner_group)
			if owner_g is None:
				continue
			original = next(
				(agg for n, agg in owner_g.aggregationslist if n == binding_name),
				None,
			)
			if original is None:
				continue
			if getattr(original, '_inParent_variant', None):
				continue
			seen.add(binding_name)
			aggregations.append((binding_name, original))
		aggregations.sort(key=lambda e:(e[1].annotation.sequenceOffset,e[0]))
		aggregationnames=[]
		for aggname,agg in aggregations:
			aggregationnames.append(f'Group.{agg.ingroup}.__dict__["{aggname}"]')
		return '('+','.join(aggregationnames)+(')' if len(aggregationnames)!=1 else ',)')
	def complementsimple(self):
		if self.simple and hasattr(self,'annotation') and ('atpObject' not in self.annotation.stereotypes or 'primitive' in self.annotation.stereotypes and not self.annotation.dummyAnnotation):
			simpletype=SimpleType.types[self.simpletype]
			simpletype.annotation=self.annotation
	def _is_cclass(self):
		"""Whether this ComplexType's same-named primary Group should be
		emitted as `@cython.cclass`. The Group inherits no explicit cdef
		base — `cdef class X:` with object as its implicit parent — so
		that Cython only needs the Group cclass for "first base must be
		extension type" satisfaction on the type. The actual runtime
		methods (`_setxml`, `_setup`, etc.) come from
		`complexbase.ComplexTypeBase` (plain Python) which the type
		class still lists as its last base; that base lives via the
		regular MRO path AFTER the plain-Python mixin Groups
		(Group.Referrable etc.), so the modelMethods.py monkey-patches
		on Group.Referrable._setxml etc. still take effect.

		Returns False for paths where the type extends with two
		independent layouts (simple / mixed / Ecuc value variants), and
		for the three Groups currently monkey-patched on more methods
		than the cclass form can support without inlining (`AUTOSAR`,
		`EcucModuleConfigurationValues`, `EcucContainerValue`).
		"""
		if not self.typeUsed and self.annotation.name!='AUTOSAR':
			return False
		if self.simple or self.mixed or 'atpMixed' in self.annotation.stereotypes:
			return False
		cname=self.annotation.name
		if cname in ('EcucTextualParamValue','EcucNumericalParamValue','EcucAddInfoParamValue','EcucInstanceReferenceValue','EcucReferenceValue'):
			return False
		if cname in ('EcucModuleConfigurationValues','EcucContainerValue'):
			return False
		return True
	# Back-compat shim — old name used by Group.write_files; returns the
	# same boolean meaning as `_is_cclass()` but as a string/None to keep
	# downstream sites unchanged.
	def _cclass_group_base(self):
		return '' if self._is_cclass() else None
	def generate(self):
		from itertools import chain
		if not self.typeUsed and self.annotation.name!='AUTOSAR':
			return
		cname=self.annotation.name
		group_deps=set()
		simple_deps=set()
		dests_group_deps=set()
		baseclasses_raw=list(self.getbaseclasses().__reversed__())
		baseclasses=['Group.'+Group.types[name].annotation.name for name in baseclasses_raw]
		for bn in baseclasses:
			group_deps.add(bn)
		element=None
		reftype=None
		if self.simple:
			baseclasses.append("Group.ARObject")
			simpletype=SimpleType.types[self.simpletype]
			try:
				reftype=SimpleType.types[next(attrib for attrib in self.attrib if attrib.xmlname=='DEST').xmltype]
			except:
				pass
			if len(simpletype.enumeration)>0 and simpletype.enumeration[0][1] is not None:
				baseclasses.extend(('complexbase.EnumTypeBase','complexbase.ContainerBase'))
			elif reftype is not None:
				baseclasses.extend(('complexbase.ModelReference','complexbase.ContainerBase'))
			elif hasattr(simpletype,'_base'):
				if simpletype._base in ('SimpleFloatElement','SimpleUnlimitedFloatElement','xsd:double'):
					baseclasses.extend(('complexbase.FloatTypeBase','complexbase.ContainerBase'))
				elif simpletype._base in ('SimpleNumericalElement',):
					baseclasses.extend(('complexbase.NumericalTypeBase','complexbase.ContainerBase'))
				elif simpletype._base in ('SimpleIntegerElement',):
					baseclasses.extend(('complexbase.IntegerTypeBase','complexbase.ContainerBase'))
				elif simpletype._base in ('SimpleBoolElement',):
					baseclasses.extend(('complexbase.BooleanTypeBase','complexbase.ContainerBase'))
				else:
					baseclasses.extend(('complexbase.StringTypeBase','complexbase.ContainerBase'))
			else:
				baseclasses.extend(('complexbase.StringTypeBase','complexbase.ContainerBase'))
		elif self.mixed:
			if cname in ('IntegerValueVariationPoint','PositiveIntegerValueVariationPoint','UnlimitedIntegerValueVariationPoint',):
				baseclasses.extend(('complexbase.IntegerTypeBase','complexbase.MixedStringBase'))
			elif cname in ('BooleanValueVariationPoint',):
				baseclasses.extend(('complexbase.BooleanTypeBase','complexbase.MixedStringBase'))
			elif cname in ('FloatValueVariationPoint','LimitValueVariationPoint'):
				baseclasses.extend(('complexbase.FloatTypeBase','complexbase.MixedStringBase'))
			elif cname in ('NumericalValueVariationPoint',):
				baseclasses.extend(('complexbase.NumericalTypeBase','complexbase.MixedStringBase'))
			elif self.valArrayType:
				baseclasses.extend(('complexbase.ValArrayTypeBase','complexbase.MixedBase'))
			else:
				baseclasses.extend(('complexbase.StringTypeBase','complexbase.MixedStringBase'))
		elif 'atpMixed' in self.annotation.stereotypes:
				baseclasses.append('complexbase.MixedBase')
		elif cname in ('EcucTextualParamValue',):
			baseclasses.extend(('complexbase.EcucValueTypeBase','complexbase.StringTypeBase'))
		elif cname in ('EcucNumericalParamValue',):
			baseclasses.extend(('complexbase.EcucValueTypeBase','complexbase.NumericalTypeBase'))
		elif cname in ('EcucAddInfoParamValue',):
			baseclasses.extend(('complexbase.EcucValueTypeBase','complexbase.StringTypeBase'))
		elif cname in ('EcucInstanceReferenceValue',):
			baseclasses.extend(('complexbase.EcucValueTypeBase','complexbase.ModelReference'))
		elif cname in ('EcucReferenceValue',):
			baseclasses.extend(('complexbase.EcucValueTypeBase','complexbase.ModelReference'))
		elif 'instanceRef' in self.annotation.stereotypes:
			baseclasses.append('complexbase.InstanceRefBase')
		else:
			element=next((element for element in (element for baseclass in self.getbaseclasses() for element in Group.types[baseclass].get_elements()) if 'isOfType' in element.annotation.stereotypes),None)
			if element is not None:
				baseclasses.append('complexbase.PrototypeBase')
			else:
				baseclasses.append('complexbase.ComplexTypeBase')
		# `cclass_group_base` is the flag used downstream to decide
		# whether to emit `@cython.cclass` on this type. The type's
		# bases list keeps `complexbase.ComplexTypeBase` /
		# `PrototypeBase` / `InstanceRefBase` (now plain Python) — only
		# ONE of the bases (`Group.<cname>`, the primary cclass) is a
		# cdef extension type, so Cython's "only one ext type base"
		# rule is satisfied.
		cclass_group_base = self._cclass_group_base()
		# Build class body. @cython.cclass type — cdef storage members,
		# property+setter+aggregation_fn all inside this class so Python
		# name mangling for `self.__<name>` stays consistent. Type
		# classes are NOT monkey-patchable (Cython sets
		# Py_TPFLAGS_IMMUTABLETYPE on cdef classes); modelMethods.py /
		# edit.py patches target Group classes / complexbase classes
		# instead, which remain plain Python.
		pyx=io.StringIO()
		# Type class is @cython.cclass only when its first base is a
		# cclass — that's the case iff the same-named primary Group has
		# been emitted as @cython.cclass (`_cclass_group_base()` returned
		# non-None). For the three Groups that stay plain Python because
		# modelMethods.py needs to monkey-patch them (AUTOSAR,
		# EcucModuleConfigurationValues, EcucContainerValue), the type
		# stays plain Python too. Same for simple/mixed/Ecuc value
		# variants, which have two independent cclass bases (e.g.
		# StringTypeBase + ContainerBase) that would create a runtime
		# instance-layout conflict on a cclass.
		# Cython 3.2.4 rejects `@cython.final` as a class-level
		# decorator on a cdef class ("The final compiler directive is
		# not allowed in class scope"). Type classes get @cython.cclass
		# only; non-subclassability comes from the fact that no other
		# generated class inherits from a leaf type.
		cclass_decorator = '@cython.cclass\n' if cclass_group_base is not None else ''
		# Plain-Python type classes (no @cython.cclass — simple / mixed
		# / Ecuc value variants / AUTOSAR / Ecuc*-Values) don't have a
		# same-named primary Group carrying `_instances=set()`, and
		# Cython allows `set()` as a class-body initialiser on plain
		# Python classes — so emit `_instances=set()` directly on the
		# type. cclass type classes inherit `_instances` from their
		# primary Group via MRO.
		instances_line = '' if cclass_group_base is not None else '\n	_instances=set()'
		pyx.write(f'''
{cclass_decorator}class {cname}({','.join(b for b in baseclasses)}):
	{self.annotation.doc}
	__module__=__package__{instances_line}''')
		is_mixed = (not self.simple and ('atpMixed' in self.annotation.stereotypes or 'atpMixedString' in self.annotation.stereotypes)) or getattr(self,'valArrayType',False)
		if is_mixed:
			pyx.write(f'''
	_atpMixed=True''')
		# Named-child store + path cache on Referrable subtypes and the
		# AUTOSAR root. `__named_childs` is double-underscore (Python-
		# mangled to `_<cname>__named_childs`) — `_named_childs()` and
		# `__getattr__` must live in this same class body for the
		# mangling to resolve to the same slot. `_path` is single-
		# underscore (no mangling) so modelMethods.py can read/write
		# `self._path` directly across class boundaries.
		# `__dir__` lives as a monkey-patch on Group.Referrable in
		# modelMethods.py (`super().__dir__() + _named_childs().keys()`),
		# reached via MRO — no inline __dir__ here.
		if cname == 'AUTOSAR' or 'AR:REFERRABLE' in self.getbaseclasses():
			# Per-Referrable inline slot block: `__named_childs` for the
			# `parent.childName` name dispatch and `_path` for the cached
			# absolute path. The reverse-lookup of ModelReferences pointing
			# at this Referrable lives in `complexbase._refsByPath` — no
			# per-instance state needed.
			pyx.write(f'''
	__named_childs = cython.declare(dict, visibility='private')
	_path = cython.declare(object, visibility='public')
	@cython.final
	def _named_childs(self):
		"""Return the lazy-allocated named-children dict (shortName -> child)."""
		d = self.__named_childs
		if d is None:
			d = self.__named_childs = {{}}
		return d
	@cython.final
	def __getattr__(self, name):
		d = self.__named_childs
		if d is not None:
			try:
				return d[name]
			except KeyError:
				pass
		# `modelMethods.py` monkey-patches `__getattr__` on a few Group
		# classes (EcucModuleConfigurationValues / EcucContainerValue);
		# the super().__getattr__ call lets the MRO reach those. When
		# none of the parents define __getattr__, super() raises a
		# confusing "'super' object has no attribute '__getattr__'" —
		# convert that to a normal `AttributeError(name)`.
		try:
			return super().__getattr__(name)
		except AttributeError:
			raise AttributeError(name)''')
		# `_ref` storage lives on complexbase.ModelReference (cclass).
		if cname=='AUTOSAR':
			pyx.write(f'''
	@cython.final
	def __repr__(self):
		return "autosar"''')
		# Validator-decorator state on Ecuc definition types
		# (support.py:validator / aggregation_validator stash a set of
		# user-supplied check functions on the Ecuc def instance). Public
		# cdef slots so `definition._validationConds = {func}` works
		# without an instance __dict__. Initialised to None by default;
		# the decorator path treats AttributeError on `.add()` as "no
		# set yet" and creates one.
		if 'AR:ECUC-DEFINITION-ELEMENT' in self.getbaseclasses():
			pyx.write('''
	_validationConds = cython.declare(set, visibility='public')
	_validationCondGrouped = cython.declare(set, visibility='public')''')
		for attrib in self.getattribs():
			atypename,aname=attrib.annotation.name.split('.')
			aname=aname.replace('/','_')
			if aname in keyword.kwlist:
				aname+='_'
			st_name=SimpleType.types[attrib.xmltype].annotation.name
			simple_deps.add(st_name)
			# Attribute is a plain class attribute now (not a decorator);
			# docstring passes as the last positional arg.
			pyx.write(f'''
	{aname}=complexbase.Attribute(_SimpleTypes.{st_name},'{attrib.xmlname}',{attrib.required},{attrib.annotation.doc})''')
		# Track groups referenced in _attribs
		for ag in (AttributeGroup.types[name] for name in self.attribGroups):
			if ag.ingroup is not None:
				group_deps.add(ag.ingroup.annotation.name)
		pyx.write(f'''
	_attribs={self.getattriblist()}''')
		if self.simple and reftype is not None:
			for e in reftype.enumeration:
				if 'AR:'+e[0] in Group.types:
					dests_group_deps.add(Group.types['AR:'+e[0]].annotation.name)
			pyx.write(f'''
	_dests={{{','.join(('"'+e[0]+'":Group.'+Group.types['AR:'+e[0]].annotation.name for e in reftype.enumeration if 'AR:'+e[0] in Group.types))}}}''')
		elif self.simple:
			st_name=SimpleType.types[self.simpletype].annotation.name
			simple_deps.add(st_name)
			pyx.write(f'''
	_valueType=_SimpleTypes.{st_name}''')
		elif self.mixed:
			if cname in ('BooleanValueVariationPoint',):
				simple_deps.add('Boolean')
				pyx.write(f'''
	_valueType=_SimpleTypes.Boolean''')
			elif cname in ('FloatValueVariationPoint',):
				simple_deps.add('Float')
				pyx.write(f'''
	_valueType=_SimpleTypes.Float''')
			elif cname in ('LimitValueVariationPoint',):
				simple_deps.add('Limit')
				pyx.write(f'''
	_valueType=_SimpleTypes.Limit''')
			elif cname in ('NumericalValueVariationPoint',):
				simple_deps.add('AnyNumerical')
				pyx.write(f'''
	_valueType=_SimpleTypes.AnyNumerical''')
			elif cname in ('IntegerValueVariationPoint','PositiveIntegerValueVariationPoint','UnlimitedIntegerValueVariationPoint',):
				simple_deps.add('Integer')
				pyx.write(f'''
	_valueType=_SimpleTypes.Integer''')
			elif self.valArrayType:
				simple_deps.add(self.simpletype)
				pyx.write(f'''
	_valueType=_SimpleTypes.{self.simpletype}''')
			else:
				simple_deps.add('String')
				pyx.write(f'''
	_valueType=_SimpleTypes.String''')
		elif element is not None:
			# `_isOfType` names the descriptor whose model child carries the
			# 'isOfType' role. With slot-based storage gone, the descriptor
			# is read directly via `getattr(obj, name)`, so emit the bare
			# descriptor name (no `_<name>_child` slot prefix).
			pyx.write(f'''
	_isOfType="{element.annotation.name.rsplit('.',1)[-1]}"''')
		# Add _xmlchildren and _aggregations as class attributes.
		# 2-tuple `(descriptor, key)` per entry — `_inParent` lives on the
		# descriptor itself (per-Group from the XSD), not per consumer.
		# Initialise here so the post-emit `_unload` block at the outer
		# level can reference it whether or not the inner branch ran
		# (simple / unused types skip the binding emit entirely).
		storage_binding_names = []
		walkup_variants = {}  # binding_name -> resolved variant-aggregation name (singular walk-ups; consumed by edit.py + parse)
		if not self.simple and (self.typeUsed or cname=='AUTOSAR'):
			elist=[]
			# The sort key of an element in an order group is the group's first: _sortxml keeps the group's members in file order
			order_keys = {}
			for idx,el in enumerate(self.getelements()):
				group_of = getattr(el.annotation, 'orderGroup', None)
				key = idx if group_of is None else order_keys.setdefault(group_of, idx)
				a,b = el.childref.rsplit('.',1)
				# The xmlname is now Clark-encoded ({http://...}TAG) and contains ':'
				# inside the URI, so split on the *last* ':' separating xmlname:typen.
				x,y = a.rsplit(':',1)
				group_deps.add(y)
				elist.append(x + ':(Group.' + y + '.__dict__["' + b + '"],' + str(key) + ')')
			pyx.write(f'''
	_xmlchildren={{{','.join(elist)}}}''')
			# Track groups referenced in _aggregations
			for base in self.getbaseclasses():
				for aggname,agg in Group.types[base].aggregationslist:
					group_deps.add(agg.ingroup)
			pyx.write(f'''
	_aggregation_descriptors={self.getaggregationlist()}''')
			# Per-Element slots + properties + setters + aggregation
			# getters. The type class is plain Python (no @cython.cclass)
			# so storage slots are class-level defaults
			# (`__<name>: object = None` — Python name-mangled to
			# `_<cname>__<name>`). Property/setter/aggregation getter
			# bodies access via `self.__<name>` which mangles to the
			# same name within this class body.
			#
			# Three emit paths per binding:
			#  - leaf (own_bindings without inParent): full storage +
			#    property + setter + aggregation here.
			#  - walk-up (own_bindings with inParent string): property
			#    calls `_inParent_<name>()` which walks
			#    `self.<variant>[0].<name>`; aggregation function +
			#    cache stay here too.
			#  - leaf-physically-here (XSD elements declared on this
			#    type but logically owned elsewhere): full storage +
			#    property + setter + aggregation here.
			# Primary source: bindings declared on the XSD base groups
			# (the SAME-NAMED Group classes for the complex type). These
			# are OWNED by the complex type itself — emit public property.
			seen_binding_names = set()
			own_bindings = []  # list of (binding, is_owner)
			for base in self.getbaseclasses():
				for aggname, agg in Group.types[base].aggregationslist:
					if aggname in seen_binding_names:
						continue
					seen_binding_names.add(aggname)
					own_bindings.append((agg, True))
			# Augment with bindings imported via XSD `<group ref>` from a
			# Group that ISN'T in `getbaseclasses()` — e.g.
			# `CommunicationClusterContent` does
			# `<group ref="CommunicationCluster"/>`, so the elements
			# imported into PropsConditional via grouref carry
			# `annotation.name = "CommunicationCluster.physicalChannel"`
			# but `Group.CommunicationCluster` is not a base. These are
			# the VARIANT side of a walk-up binding: leaf storage +
			# _inParent_<name>, no public property.
			for el in self.getelements():
				try:
					owner_group, binding_name = el.annotation.name.rsplit('.', 1)
				except ValueError:
					continue
				if binding_name in seen_binding_names:
					continue
				owner_g = Group.classtogroup.get(owner_group)
				if owner_g is None:
					continue
				original = next(
					(agg for n, agg in owner_g.aggregationslist if n == binding_name),
					None,
				)
				if original is None:
					continue
				seen_binding_names.add(binding_name)
				own_bindings.append((original, False))
			# Bindings physically declared on this type (or any of its
			# XSD base groups) but logically owned by another type.
			# Such leaves were rebound during Element.generate() to the
			# logical-owner Group with `_inParent` pointing at the
			# variant aggregation name on that owner. XML load routes
			# them through this type (the leaf), so we need storage +
			# property + setter + aggregation here.
			leaf_physically_here = []
			physical_group_names = {self.annotation.name}
			for base in self.getbaseclasses():
				base_group = Group.types.get(base)
				if base_group is not None:
					physical_group_names.add(base_group.annotation.name)
			for pgname in physical_group_names:
				for el in ComplexType.leaf_bindings_by_physical_group.get(pgname, []):
					try:
						_, binding_name = el.annotation.name.split('.')
					except ValueError:
						binding_name = el.annotation.name
					if binding_name in seen_binding_names:
						continue
					seen_binding_names.add(binding_name)
					leaf_physically_here.append(el)
			# Per-Element emit on the cython.cclass type. Three paths:
			#  - leaf (own_bindings without inParent OR leaf_physically_here):
			#    full cdef storage `__<name>: object = None`,
			#    `__aggr_<name>: object = None`, property reading the
			#    cdef, `_set_<name>` writing it, `_aggregation_<name>`
			#    building+caching the Aggregation wrapper.
			#  - walk-up (own_bindings with inParent string): property
			#    delegates to `_inParent_<name>()` which walks
			#    `self.<variant>[0].<name>`; aggregation_fn + `__aggr_<name>`
			#    cache stay here too (parent-side aggregation wraps self).
			#    No storage / setter on this type — those live on the
			#    leaf type's cclass.
			# Collect binding names that own storage on THIS type. Used
			# after the binding loop to emit a per-type `_unload(self)`
			# that releases each binding's slot before chaining up.
			# `storage_binding_names` was initialised at the outer level
			# so the post-emit `_unload` block can reference it
			# regardless of whether this inner branch ran.
			def _resolve_walkup_variant(physical_group_name):
				# THIS concrete type's variant aggregation -- the element whose
				# target (or its conditional sub-element) transitively inherits
				# the physical group. Shared by the singular Element walk-up and
				# the plural flag walk-up (e.g. physicalChannel); None when this
				# type has no variant reaching the group (abstract owner).
				_cg = Group.classtogroup.get(cname)
				if _cg is None:
					return None
				for _vel in _cg._elements:
					_vt = _vel.gettype()
					_cands = [_vt]
					if hasattr(_vt, "getelements"):
						_cands += [_se.gettype() for _se in _vt.getelements()]
					_reach = False
					for _ct in _cands:
						if not hasattr(_ct, "getbaseclasses"):
							continue
						for _vb in _ct.getbaseclasses():
							_vbg = Group.types.get(_vb)
							if _vbg is not None and getattr(_vbg, "annotation", None) and _vbg.annotation.name == physical_group_name:
								_reach = True
								break
						if _reach:
							break
					if _reach:
						try:
							return _vel.annotation.name.split(".")[1]
						except IndexError:
							return _vel.annotation.name
				return None
			for el, is_owner in own_bindings:
				binding_typen, binding_name = el.childref.rsplit('.', 1)
				binding_typen = binding_typen.rsplit(':', 1)[-1]
				doc = el.annotation.doc
				binding_ref = f'Group.{binding_typen}.{binding_name}'
				inParent_variant = getattr(el, '_inParent_variant', None)
				if el.annotation.maxOccurs == 1:
					is_dict_max1 = hasattr(el, 'type') and not el.gettype().simple
					if inParent_variant and is_owner and is_dict_max1:
						# Owner side of an is_dict_max1 walk-up binding
						# (max=1 + choice of subtypes -> DictElements
						# descriptor). Storage on owner, lazy-create the
						# ElementList; variant only delegates.
						# `_set_<name>` is not emitted: the parser
						# populates the list via the aggregation path.
						if getattr(el, '_inParent_is_flag', False):
							# Flag walk-up (shared content group, abstract logical
							# owner -- e.g. physicalChannel): resolve THIS concrete
							# type's variant aggregation so edit.py can locate /
							# create the conditional on write. Unresolvable on the
							# abstract owner type itself -- then no entry; storage
							# still lives here.
							_variant = _resolve_walkup_variant(inParent_variant)
							if _variant is not None:
								walkup_variants[binding_name] = _variant
						storage_binding_names.append(binding_name)
						list_cls = 'MixedElementList' if is_mixed else 'ElementList'
						pyx.write(f'''
	__{binding_name} = cython.declare(object, visibility='private')
	@property
	@cython.final
	def {binding_name}(self):
		{doc}
		v = self.__{binding_name}
		if v is None:
			v = self.__{binding_name} = complexbase.{list_cls}(self, {binding_ref})
		return v
	@cython.final
	def _aggregation_{binding_name}(self):
		return self.{binding_name}''')
					elif inParent_variant and is_owner:
						# Singular Element walk-up, owner side. `inParent_variant` is the
						# physical *Content group flag from generate(); resolve THIS concrete
						# type own variant aggregation -- the element whose target (or its
						# conditional sub-element) transitively inherits that group. One code
						# path for swDataDefProps.baseType and the abstract-owner string
						# param-def defaultValue family. The @property forwards via the variant
						# private _inParent_<name>(); the resolved variant name is recorded in
						# _walkup_variants so edit.py can locate the variant container on write.
						_variant = _resolve_walkup_variant(inParent_variant)
						assert _variant is not None, f"{cname}.{binding_name}: cannot resolve walk-up variant aggregation for physical group {inParent_variant}"
						walkup_variants[binding_name] = _variant
						pyx.write(f'''
	@property
	@cython.final
	def {binding_name}(self):
		{doc}
		v = self.__{_variant}
		if v is None or not v._list:
			return ModelNone
		return v[0]._inParent_{binding_name}()
	__aggr_{binding_name} = cython.declare(object, visibility="private")
	@cython.final
	def _aggregation_{binding_name}(self):
		a = self.__aggr_{binding_name}
		if a is None:
			a = self.__aggr_{binding_name} = complexbase.Aggregation(self, {binding_ref})
		return a''')
					elif inParent_variant and is_dict_max1:
						# Variant side of an is_dict_max1 walk-up: pure
						# delegate. No storage and no `_set_<name>`.
						if getattr(el, '_inParent_is_flag', False):
							# Flag walk-up: the owner's variant-aggregation name
							# differs per concrete conditional (canClusterVariant,
							# ethernetClusterVariant, ...) -- resolve at runtime
							# from this conditional's own binding.
							pyx.write(f'''
	@cython.final
	def _aggregation_{binding_name}(self):
		assert getattr(self._parent, self._binding._name)[0] is self, f"No support for variationPonts. {{self}}.{binding_name} cannot be set on subclasses with index != 0"
		return self._parent.{binding_name}''')
						else:
							pyx.write(f'''
	@cython.final
	def _aggregation_{binding_name}(self):
		assert self._parent.{inParent_variant}[0] is self, f"No support for variationPonts. {{self}}.{binding_name} cannot be set on subclasses with index != 0"
		return self._parent.{binding_name}''')
					elif inParent_variant:
						# Variant side of a singular Element walk-up.
						# Storage + setter + `_inParent_<name>` accessor
						# (the owner's @property and the parser both
						# read via this). No `_aggregation_<name>` here
						# — for `aggregations()` consumers the owner's
						# `_aggregation_<name>` is the entry point.
						storage_binding_names.append(binding_name)
						pyx.write(f'''
	__{binding_name} = cython.declare(object, visibility='private')
	@cython.final
	def _set_{binding_name}(self, val):
		prev = self.__{binding_name}
		self.__{binding_name} = val
		return prev
	@cython.final
	def _inParent_{binding_name}(self):
		v = self.__{binding_name}
		return ModelNone if v is None else v''')
					else:
						storage_binding_names.append(binding_name)
						# The binding-decl emit at line ~706 picks
						# `DictElements(...)` when the XSD wraps the element
						# in a choice of subtypes (e.g. INIT-VALUE → choice
						# of value-spec types) — even when maxOccurs=1.
						# `DictElements._setxmldata` / `_appendxmldata`
						# parse by appending into the storage's `_list`, so
						# the storage must be an `ElementList` from the
						# moment XML parsing hits this binding, not `None`.
						# Emit a plural-style @property (lazy-create the
						# ElementList) for the DictElements case; singular
						# Element keeps the cheaper shape.
						#
						# TODO: a new descriptor kind specifically for
						# "DictElements with maxOccurs=1" would let this
						# branch return the single child directly (singular
						# API) while still letting the parser see the
						# underlying ElementList. The current fix exposes
						# the ElementList to callers, so user code reads
						# the value as `obj.<name>[0]` instead of
						# `obj.<name>`. Worth investigating whether the
						# Element/Elements/DictElements taxonomy should
						# grow a fourth case.
						is_dict_max1 = hasattr(el, 'type') and not el.gettype().simple
						if is_dict_max1:
							list_cls = 'MixedElementList' if is_mixed else 'ElementList'
							pyx.write(f'''
	__{binding_name} = cython.declare(object, visibility='private')
	@property
	@cython.final
	def {binding_name}(self):
		{doc}
		v = self.__{binding_name}
		if v is None:
			v = self.__{binding_name} = complexbase.{list_cls}(self, {binding_ref})
		return v
	@cython.final
	def _set_{binding_name}(self, val):
		prev = self.__{binding_name}
		self.__{binding_name} = val
		return prev
	@cython.final
	def _aggregation_{binding_name}(self):
		return self.{binding_name}''')
						else:
							pyx.write(f'''
	__{binding_name} = cython.declare(object, visibility='private')
	__aggr_{binding_name} = cython.declare(object, visibility='private')
	@property
	@cython.final
	def {binding_name}(self):
		{doc}
		v = self.__{binding_name}
		return ModelNone if v is None else v
	@cython.final
	def _set_{binding_name}(self, val):
		prev = self.__{binding_name}
		self.__{binding_name} = val
		return prev
	@cython.final
	def _aggregation_{binding_name}(self):
		a = self.__aggr_{binding_name}
		if a is None:
			a = self.__aggr_{binding_name} = complexbase.Aggregation(self, {binding_ref})
		return a''')
				else:
					list_cls = 'MixedElementList' if is_mixed else 'ElementList'
					if inParent_variant and is_owner:
						# Owner side of an Elements walk-up binding.
						# Storage and public API live here; variant
						# only delegates.
						if getattr(el, '_inParent_is_flag', False):
							# Flag walk-up (shared content group, abstract logical
							# owner -- e.g. physicalChannel): resolve THIS concrete
							# type's variant aggregation so edit.py can locate /
							# create the conditional on write. Unresolvable on the
							# abstract owner type itself -- then no entry; storage
							# still lives here.
							_variant = _resolve_walkup_variant(inParent_variant)
							if _variant is not None:
								walkup_variants[binding_name] = _variant
						storage_binding_names.append(binding_name)
						pyx.write(f'''
	__{binding_name} = cython.declare(object, visibility='private')
	@property
	@cython.final
	def {binding_name}(self):
		{doc}
		v = self.__{binding_name}
		if v is None:
			v = self.__{binding_name} = complexbase.{list_cls}(self, {binding_ref})
		return v
	@cython.final
	def _set_{binding_name}(self, val):
		prev = self.__{binding_name}
		self.__{binding_name} = val
		return prev
	@cython.final
	def _aggregation_{binding_name}(self):
		return self.{binding_name}''')
					elif inParent_variant:
						# Variant side of an Elements walk-up binding:
						# pure delegate. No storage, no `_inParent_<name>`.
						if getattr(el, '_inParent_is_flag', False):
							# Flag walk-up: the owner's variant-aggregation name
							# differs per concrete conditional (canClusterVariant,
							# ethernetClusterVariant, ...), so resolve it at runtime
							# from this conditional's own binding.
							pyx.write(f'''
	@cython.final
	def _set_{binding_name}(self, val):
		return self._parent._set_{binding_name}(val)
	@cython.final
	def _aggregation_{binding_name}(self):
		assert getattr(self._parent, self._binding._name)[0] is self, f"No support for variationPonts. {{self}}.{binding_name} cannot be set on subclasses with index != 0"
		return self._parent.{binding_name}''')
						else:
							pyx.write(f'''
	@cython.final
	def _set_{binding_name}(self, val):
		return self._parent._set_{binding_name}(val)
	@cython.final
	def _aggregation_{binding_name}(self):
		assert self._parent.{inParent_variant}[0] is self, f"No support for variationPonts. {{self}}.{binding_name} cannot be set on subclasses with index != 0"
		return self._parent.{binding_name}''')
					else:
						storage_binding_names.append(binding_name)
						pyx.write(f'''
	__{binding_name} = cython.declare(object, visibility='private')
	@property
	@cython.final
	def {binding_name}(self):
		{doc}
		v = self.__{binding_name}
		if v is None:
			v = self.__{binding_name} = complexbase.{list_cls}(self, {binding_ref})
		return v
	@cython.final
	def _set_{binding_name}(self, val):
		prev = self.__{binding_name}
		self.__{binding_name} = val
		return prev
	@cython.final
	def _aggregation_{binding_name}(self):
		return self.{binding_name}''')
			for el in leaf_physically_here:
				try:
					owner_name, binding_name = el.annotation.name.split('.')
				except ValueError:
					continue
				doc = el.annotation.doc
				binding_ref = f'Group.{owner_name}.{binding_name}'
				if el.annotation.maxOccurs == 1:
					# Leaf storage + property + setter + aggregation +
					# `_inParent_<name>()` accessor for the parent type's
					# walk-up to call (parent does `variants[0]._inParent_<name>()`).
					# The accessor lives here so Python class-name-based
					# mangling resolves `self.__<name>` to this class's
					# cdef slot consistently.
					storage_binding_names.append(binding_name)
					pyx.write(f'''
	__{binding_name} = cython.declare(object, visibility='private')
	__aggr_{binding_name} = cython.declare(object, visibility='private')
	@property
	@cython.final
	def {binding_name}(self):
		{doc}
		v = self.__{binding_name}
		return ModelNone if v is None else v
	@cython.final
	def _set_{binding_name}(self, val):
		prev = self.__{binding_name}
		self.__{binding_name} = val
		return prev
	@cython.final
	def _inParent_{binding_name}(self):
		v = self.__{binding_name}
		return ModelNone if v is None else v
	@cython.final
	def _aggregation_{binding_name}(self):
		a = self.__aggr_{binding_name}
		if a is None:
			a = self.__aggr_{binding_name} = complexbase.Aggregation(self, {binding_ref})
		return a''')
				else:
					list_cls = 'MixedElementList' if is_mixed else 'ElementList'
					storage_binding_names.append(binding_name)
					pyx.write(f'''
	__{binding_name} = cython.declare(object, visibility='private')
	@property
	@cython.final
	def {binding_name}(self):
		{doc}
		v = self.__{binding_name}
		if v is None:
			v = self.__{binding_name} = complexbase.{list_cls}(self, {binding_ref})
		return v
	@cython.final
	def _set_{binding_name}(self, val):
		prev = self.__{binding_name}
		self.__{binding_name} = val
		return prev
	@cython.final
	def _inParent_{binding_name}(self):
		v = self.__{binding_name}
		if v is None:
			v = self.__{binding_name} = complexbase.{list_cls}(self, {binding_ref})
		return v''')
		# Per-type `_unload`: for every binding that owns storage on this
		# type, recurse into the stored child / ElementList and clear the
		# cdef slot. Direct `self.__<name>` access bypasses the @property
		# getter (which auto-creates an empty ElementList for Elements
		# bindings) so we only touch slots that actually hold a value.
		# `ElementList._unload` iterates `_list` and unloads each child,
		# then drops its own back-pointers. `super()._unload()` runs last
		# so base teardown (Referrable refs / shortName + base slot dels)
		# sees the slot values still intact, then clears them itself.
		if walkup_variants:
			pyx.write(chr(10) + chr(9) + "_walkup_variants = " + repr(walkup_variants))
		if storage_binding_names:
			pyx.write('''
	@cython.final
	def _unload(self):''')
			for bn in storage_binding_names:
				pyx.write(f'''
		v = self.__{bn}
		if v is not None:
			v._unload()
			self.__{bn} = None''')
			# Referrable subtypes: drop the named-children dict and the
			# cached absolute path so the cclass slots release.
			if cname == 'AUTOSAR' or 'AR:REFERRABLE' in self.getbaseclasses():
				pyx.write('''
		self.__named_childs = None
		self._path = None''')
			pyx.write('''
		super()._unload()''')
		# Build per-type imports header.
		# `from cython.cimports.AutoMAT._xmlbridge import …` exposes
		# the cclass bases as extension types at Cython compile time
		# so this type-class can inherit from a `Group.<X>` whose
		# ultimate base is `complexbase.ComplexTypeBase` etc. Without
		# the cimport line, Cython rejects the inheritance ("First base
		# must be extension type") even though the runtime would accept
		# it.
		all_group_deps = group_deps | dests_group_deps
		# The `cython.cimports.AutoMAT._xmlbridge` guard block is added
		# ONCE per batch by FileManager.write_batches (not per class),
		# so this per-class imports header carries only the runtime
		# imports.
		imports = header + 'import cython\nfrom ..support import ModelNone\nfrom .. import complexbase\nfrom . import Group\nfrom . import SimpleTypes as _SimpleTypes\n'
		# Skip file generation for unnamed types — handled by factory in _reftypes.py
		if cname.startswith('_unnamedElementTypeNr'):
			# Store factory call info for desttype generation
			if reftype is not None:
				dests_items = [(e[0], Group.types['AR:'+e[0]].annotation.name) for e in reftype.enumeration if 'AR:'+e[0] in Group.types]
				dest_enum = SimpleType.types[next(a for a in self.attrib if a.xmlname=='DEST').xmltype].annotation.name
				# Reference destinations resolve to abstract Group classes, not
				# the ComplexType subclasses. Emit fully-qualified `types.Group.X`
				# directly so the per-line `qualify` pass below leaves them alone
				# (it already skips identifiers preceded by `.`).
				self._factory_call = f'_reftypes._RefType({dest_enum},{{{",".join(chr(34)+k+chr(34)+":types.Group."+v for k,v in dests_items)}}})'
			else:
				st_name = SimpleType.types[self.simpletype].annotation.name
				self._factory_call = f'_reftypes._EnumRefType({st_name})'
			return
		# Write .py file with imports. For plain-Python type classes
		# (AUTOSAR / EcucModuleConfigurationValues / EcucContainerValue —
		# anything without `@cython.cclass`), Cython COMPILES AWAY any
		# `__name = cython.declare(...)` class-body assignment, leaving
		# no class attribute initialiser at all. The property getter then
		# reads a non-existent attribute → falls into `__getattr__` →
		# infinite recursion. Replace `cython.declare(...)` with a plain
		# `None` so the class attribute exists in compiled mode too. In
		# raw-Python mode `cython.declare(...)` already returns None, so
		# the substitution preserves identical semantics.
		body = pyx.getvalue()
		if not cclass_decorator:
			body = re.sub(
				r"cython\.declare\(\w+,\s*visibility='(?:private|public)'\)",
				'None',
				body,
			)
		filemgr.add_class('types', cname, imports + body + '\n')
		# Track per-type deps
		filemgr.complex_group_deps_per[cname] = all_group_deps
		filemgr.complex_simple_deps_per[cname] = set(simple_deps)
		filemgr.complex_names.append(cname)
		
	
def _choiceAlternative(xml):
	"""What one alternative of an xsd:choice holds: ('element', xml) for an element, ('group', ref) for a group reference."""
	if xml.tag=='{http://www.w3.org/2001/XMLSchema}element':
		yield 'element', xml
	elif xml.tag=='{http://www.w3.org/2001/XMLSchema}group':
		yield 'group', xml.attrib['ref']
	elif xml.tag in ('{http://www.w3.org/2001/XMLSchema}choice','{http://www.w3.org/2001/XMLSchema}sequence'):
		for child in xml:
			yield from _choiceAlternative(child)

def _binding_name(element):
	"""The name of the binding Element.generate makes for `element`."""
	name = element.annotation.name.split('.')[-1]
	return name + '_' if name in keyword.kwlist or name in CYTHON_KEYWORDS else name

class Group:
	types={}
	classtogroup={}
	def __init__(self,group):
		self.annotation=Annotation(group)
		if 'element group for class' in _previous[group].text:
			# workaround for some classes with strange name
			self.annotation.name=re.split('::', _previous[group].text)[-1].strip()
		if group.attrib.get("name")=="RULE-BASED-VALUE-SPECIFICATION":
			pass
		self.xmlname=group.attrib['name']
		self.types['AR:'+self.xmlname]=self
		self.classtogroup[self.annotation.name]=self
		self._elements=[]
		self.attribGroups=[]
		self.aggregationslist=[]
		self.grouprefs=[]
		# The xsd:choice that allow one alternative only: per choice its alternatives, each a list of ('element', xml) and ('group', ref)
		self.choices=[]
		self.attrib=[]
		self.slots=[]
		self.plural_elements=[]  # names for Elements/DictElements bindings (backing _{n}_children)
		self.single_elements=[]  # names for Element (singular) bindings (backing _{n}_child = ModelNone)
		self.initstr=iostream(io.StringIO())
		self.class_descriptors=iostream(io.StringIO())
		self.desttypes=iostream(io.StringIO())
		self.setup_deps=set()
		self.setup_str=iostream(io.StringIO())
		# Each unbounded choice or sequence, the outermost of nested ones, is an order group: its members come in any order or in repeated runs, and keep the file's order when saved
		order_groups = itertools.count()
		def addelement(self,xml,unbounded=False,minOccurs=False,order=None):
			for child in xml:
				unbounded_ = unbounded
				order_ = order
				if child.tag=='{http://www.w3.org/2001/XMLSchema}group':
					self.grouprefs.append((child.attrib['ref'],len(self._elements),unbounded_, minOccurs, self.annotation.name, order_))
				elif child.tag in ('{http://www.w3.org/2001/XMLSchema}choice','{http://www.w3.org/2001/XMLSchema}sequence'):
					if 'maxOccurs' in child.attrib and child.attrib['maxOccurs']=='unbounded':
						unbounded_=True
						if order_ is None:
							order_ = f'{self.xmlname}#{next(order_groups)}'
					elif child.tag=='{http://www.w3.org/2001/XMLSchema}choice' and not unbounded_:
						self.choices.append([list(_choiceAlternative(alternative)) for alternative in child])
					addelement(self,child,unbounded_, minOccurs or ('minOccurs' in child.attrib and child.attrib['minOccurs']=='0'), order_)
				elif child.tag=='{http://www.w3.org/2001/XMLSchema}element':
					try:
						self._elements.append(Element(child,self))
					except _ElementRemoved:
						continue
					if unbounded_:
						self._elements[-1].annotation.maxOccurs=0xffffffff
					if minOccurs:
						self._elements[-1].annotation.minOccurs=0
					if order_ is not None:
						self._elements[-1].annotation.orderGroup = order_
			
		addelement(self,group)
	def choice_names(self):
		"""The choices of this group as the binding names of each alternative, leaving out the choices with less than two alternatives that have bindings."""
		def names(alternative):
			for kind, x in alternative:
				if kind == 'element':
					element = next((e for e in self._elements if getattr(e, 'xml', None) is x), None)
					if element is not None:
						yield _binding_name(element)
				elif x in Group.types:
					yield from (_binding_name(e) for e in Group.types[x].get_elements())
		ret = []
		for choice in self.choices:
			alternatives = tuple(alternative for alternative in (tuple(names(a)) for a in choice) if alternative)
			if len(alternatives) > 1:
				ret.append(alternatives)
		return tuple(ret)
	def get_elements(self):
		import copy
		if self.grouprefs:
			for groupname,idx,unbounded, minOccurs, groupAsrName, order in reversed(self.grouprefs):
				group = Group.types[groupname]
				elements = group.get_elements()
				for e in reversed(elements):
					class ElementCopy:
						parent = self
						annotation = copy.deepcopy(e.annotation)
						generate=type(e).generate
						prepare=type(e).prepare
						get_parent_name = type(e).get_parent_name
						gettype=e.gettype
						xmlname=e.xmlname
					new_e = ElementCopy()
					new_e.annotation.name = groupAsrName + '.' + new_e.annotation.name.split('.')[-1]
					if hasattr(e,'xmltypename'):
						new_e.xmltypename = e.xmltypename
					if hasattr(e,'type'):
						new_e.type = e.type
					if unbounded:
						new_e.annotation.maxOccurs=0xffffffff
					if minOccurs:
						new_e.annotation.minOccurs=0
					if order is not None:
						new_e.annotation.orderGroup = order
					self._elements.insert(idx,new_e)
					Element.generate_groupinit(new_e)
		self.grouprefs = None
		return self._elements
	def getbaseclasses(self):
		return []

	def prepare(self):
		for element in self.get_elements():
			element.prepare(self)
	
	def generate(self):
		gname=self.annotation.name
		simple_deps=set()
		# All Group classes are plain Python `(complexbase.GroupBase)`
		# with `__slots__=()`. For PRIMARY Groups (those whose name
		# matches a same-named ComplexType), the Group also owns the
		# `_instances = set()` class attribute used by `_setup` /
		# `_unload` / `instances()`. The type class inherits this set
		# via MRO — cleaner than putting `_instances=set()` on the type
		# itself (Cython rejects `set()` as a cclass class-body
		# initialiser, and the type has XmlBase as a cclass first base).
		# Detect "primary" by checking if a ComplexType with this Group's
		# name exists. `typeUsed` may not be propagated yet at this
		# point (Element.generate runs during the Group generate loop),
		# but the ComplexType's existence is enough — the same-named
		# ComplexType always exists when relevant. Mixin Groups
		# (Identifiable, MultilanguageReferrable, Referrable, ARObject,
		# etc. — no matching ComplexType) don't get `_instances`.
		is_primary = any(t.annotation.name == gname for t in ComplexType.types.values())
		instances_line = '\n	_instances=set()' if is_primary else ''
		pyx=iostream(io.StringIO())
		pyx << f'''
class {gname}(complexbase.GroupBase):
	{self.annotation.doc}
	__slots__=()
	__module__=__package__{instances_line}'''
		# `_named_childs_d` / `_path` storage lives as cdef on the
		# Referrable / AUTOSAR cython.cclass type, NOT on Group.
		for attrib in (attrib for attribGroup in self.attribGroups for attrib in attribGroup.attribute):
			atypename,aname=attrib.annotation.name.split('.')
			aname=aname.replace('/','_')
			if aname in keyword.kwlist:
				aname+='_'
			st_name=SimpleType.types[attrib.xmltype].annotation.name
			simple_deps.add(st_name)
			pyx << f'''
	{aname}=complexbase.Attribute(_SimpleTypes.{st_name},'{attrib.xmlname}',{attrib.required},{attrib.annotation.doc})'''
		self.get_elements() # make sure that the initstr is updated before used
		if self.initstr._file.getvalue()!='':
			pyx << '''
	def __init__(self):
		super().__init__()'''
			pyx << self.initstr._file.getvalue()
		# Generate element descriptors (writes to target group's class_descriptors/desttypes)
		for element in self.get_elements():
			element.generate(self)
		choices = self.choice_names()
		if choices:
			# The alternatives of each choice: a tool offers no other alternative once one is there
			pyx << f'''
	_choices={choices!r}'''
		# Store pyx for later writing (after all groups have been generated)
		self._pyx = pyx
		self._simple_deps = simple_deps

	def write_files(self):
		gname = self.annotation.name
		# Append descriptors to class body
		self._pyx << self.class_descriptors._file.getvalue()
		# For primary Groups (matching a ComplexType by name), emit
		# __slots__ (storage names) + setters + aggregation functions
		# for ALL bindings visible to the matching type — its own
		# elements + bindings inherited via XSD base groups + leaf
		# bindings physically declared on this type but logically owned
		# elsewhere. Python class-name-based mangling makes
		# `self.__<name>` inside this Group body and inside the same-
		# named type class's property body resolve to the SAME mangled
		# slot name on the shared instance.
		# Storage / setters / aggregation_fn are emitted on the type
		# class (@cython.cclass) by ComplexType.generate, not here.
		# Group only holds Element binding metadata + class-attribute
		# defaults — kept plain Python so modelMethods.py can patch.
		# The `cython.cimports.AutoMAT._xmlbridge` guard block is added
		# ONCE per batch by FileManager.write_batches (not per class),
		# so this per-group imports header carries only the runtime
		# imports.
		imports = header + 'import cython\nfrom ...support import ModelNone\nfrom ... import complexbase\nfrom .. import SimpleTypes as _SimpleTypes\n'
		# All Group classes are plain Python `(complexbase.GroupBase)`
		# with `__slots__=()` — uniform shape. Type classes get their
		# cdef anchor via `_xmlbridge.XmlBase` (cclass) as their first
		# base instead of relying on a same-named cclass Group.
		pyx_text = self._pyx._file.getvalue()
		# Store desttype content and class body for deferred file writing
		self._desttype_content = self.desttypes._file.getvalue()
		self._file_content = imports + pyx_text + '\n'
		# Track per-group deps
		filemgr.group_simple_deps_per[gname] = set(self._simple_deps)
		filemgr.group_names.append(gname)

	
for element in tree.getroot():#.iter('{*}group'):
	if element.tag=='{http://www.w3.org/2001/XMLSchema}group':
		Group(element)
	elif element.tag=='{http://www.w3.org/2001/XMLSchema}complexType':
		ComplexType(element)
	elif element.tag=='{http://www.w3.org/2001/XMLSchema}attributeGroup':
		AttributeGroup(element)
	elif element.tag=='{http://www.w3.org/2001/XMLSchema}simpleType':
		SimpleType(element)
	elif element.tag=='{http://www.w3.org/2001/XMLSchema}complexType':
		ComplexType(element)
	else:
		continue

# R26-11 names a property of the content of a variant after its content group where R25-11 used the variant's owner, the name by which the generator reads the property through the variant
for _group in list(Group.types.values()):
	_content = _group.annotation.name
	_owner = _content[:-len('Content')]
	if _content.endswith('Content') and 'atpVariation' in (_group.annotation.doc or '') and _owner in Group.classtogroup:
		for _element in _group._elements:
			if _element.annotation.name.startswith(_content + '.'):
				_element.annotation.name = _owner + _element.annotation.name[len(_content):]

# Generate hardcoded SimpleType .pyx files
hardcoded_simple_types = {
	'ValTextArray': '''class ValTextArray(simplebase.SimpleArrayElement):
	__module__=__package__
	__slots__=()
	_multidim = False
	"""Array type with text or numerical content"""
''',
	'ValTextMultiDimArray': '''class ValTextMultiDimArray(simplebase.SimpleArrayElement):
	"""Multi dimensional array type with text or numerical content"""
	__module__=__package__
	__slots__=()
''',
	'ValArray': '''class ValArray(simplebase.SimpleArrayElement):
	__module__=__package__
	__slots__=()
	_multidim = False
	_text = False
	"""Array type with numerical content"""
''',
	'AnyNumerical': '''class AnyNumerical(simplebase.SimpleNumericalElement):
	"""This primitive specifies a numerical value. It can be denoted in different formats such as Binary, Decimal, Octal, Hexadecimal, Float.
	__module__=__package__
	__slots__=()

The value can be expressed in octal, hexadecimal, binary representation. Negative numbers can only be expressed in decimal or float notation."""
	_regex=r"(true|TRUE|false|FALSE|0x[0-9a-f]+)|(0[0-7]+)|(0b[0-1]+)|(([+\\-]?[1-9][0-9]+(\\.[0-9]+)?|[+\\-]?[0-9](\\.[0-9]+)?)([eE]([+\\-]?)[0-9]+)?)|\.0|INF|-INF|NaN"
''',
}

for hname, pxi_content in hardcoded_simple_types.items():
	filemgr.add_class('SimpleTypes', hname, 'from ... import simplebase\n\n' + pxi_content)
	filemgr.simple_names.append(hname)

for e in Element.elements:
	e.generate_groupinit()

for t in ComplexType.types.values():
	if hasattr(t,'complementsimple'):
		t.complementsimple()

for t in SimpleType.types.values():
	try:
		t.generate()
	except:
		raise

for xag,ag in AttributeGroup.types.items():
	if xag in Group.types:
		ag.ingroup=Group.types[xag]
		Group.types[xag].attribGroups.append(ag)

_splitkey_elements_to_mark = []
for g in Group.types.values():
	g.prepare()
# Mark every splitkey-contributing element (including intermediates of
# multi-level paths like `variationPoint.shortLabel`) with a dedicated
# `splitkeyContributor` annotation. The binding emit reads it via
# `getattr(self.annotation, 'splitkeyContributor', False)` so unmarked
# bindings cleanly default to False without needing init elsewhere.
for elem in _splitkey_elements_to_mark:
	elem.annotation.splitkeyContributor = True

for g in Group.types.values():
	g.generate()

for g in Group.types.values():
	g.write_files()

for t in ComplexType.types.values():
	t.generate()

# Write SimpleTypes batch files and __init__.py
simple_batches = filemgr.write_batches('SimpleTypes')
content = ''
for batch_name, _ in simple_batches:
	content += f'from .{batch_name} import *\n'
with open(os.path.join(filemgr.base_dir, 'SimpleTypes', '__init__.py'), 'w') as f:
	f.write(content)

# Group batches written after desttype loop below

named_types = [cn for cn in filemgr.complex_names if not cn.startswith('_unnamedElementTypeNr')]

# Build factory map for unnamed types
import re
factory_map = {}
for ctype in ComplexType.types.values():
	if hasattr(ctype, '_factory_call'):
		factory_map[ctype.annotation.name] = ctype
factory_pattern = re.compile('|'.join(re.escape(k) for k in sorted(factory_map, key=len, reverse=True))) if factory_map else None

# Write Group files with desttype assignments
for g in Group.types.values():
	gname = g.annotation.name
	desttype_content = g._desttype_content
	desttype_suffix = ''
	if desttype_content:
		if factory_pattern is not None:
			desttype_content = factory_pattern.sub(lambda m: factory_map[m.group(0)]._factory_call, desttype_content)
		_complex_name_set = set(filemgr.complex_names)
		_simple_name_set = set(filemgr.simple_names)
		_group_name_set = set(filemgr.group_names)
		desttype_suffix = '\ndef _setup_desttypes():\n'
		# Qualify all names on the right side with types.
		for line in desttype_content.strip().split('\n'):
			line = line.strip()
			if '=' in line:
				lhs, rhs = line.split('=', 1)
				# Qualify known names on rhs with types. (skip quoted strings)
				def qualify(m):
					if m.group(1) is None:
						return m.group(0)  # quoted string
					name = m.group(1)
					if name in _complex_name_set:
						return 'types.' + name
					if name in _group_name_set:
						return 'types.Group.' + name
					if name in _simple_name_set:
						return 'types.SimpleTypes.' + name
					return name
				# Negative lookbehind on `.` so already-qualified paths
				# (e.g. `types.Group.System` from the unnamed-reftype factory
				# call) don't get their tail components re-rewritten.
				rhs = re.sub(r'"[^"]*"|(?<!\.)\b(\w+)\b', qualify, rhs)
				line = lhs + '=' + rhs
			desttype_suffix += '\t' + line + '\n'
	filemgr.add_class('Group', gname, g._file_content + desttype_suffix)

# Write Group batch files and __init__.py
group_batches = filemgr.write_batches('Group')
content = ''
for batch_name, _ in group_batches:
	content += f'from .{batch_name} import *\n'
batches_with_desttypes = []
groups_with_desttypes = set(g.annotation.name for g in Group.types.values() if g._desttype_content)
for batch_name, class_names in group_batches:
	if any(cn in groups_with_desttypes for cn in class_names):
		batches_with_desttypes.append(batch_name)
if batches_with_desttypes:
	content += f'''\ndef _setup_desttypes():
	from . import {', '.join(batches_with_desttypes)}
	{'; '.join(f'{bn}._setup_desttypes()' for bn in batches_with_desttypes)}
'''
with open(os.path.join(filemgr.base_dir, 'Group', '__init__.py'), 'w') as f:
	f.write(content)

# `Group/__init__.pxd` is no longer generated — type classes get their
# cdef anchor from `_xmlbridge.XmlBase` (cclass), cimported once per
# type batch as a single name. No per-Group cdef declarations needed.
# Stale .pxd is deleted to keep the regenerated tree consistent.
_stale_pxd = os.path.join(filemgr.base_dir, 'Group', '__init__.pxd')
if os.path.exists(_stale_pxd):
	os.remove(_stale_pxd)

# Generate _reftypes.py — factory for unnamed reference/enum types
# Extract docstrings from the first unnamed ModelReference type
ref_doc = ''
ref_base_doc = ''
ref_bv_doc = ''
ref_index_doc = ''
for ctype in ComplexType.types.values():
	if hasattr(ctype, '_factory_call') and 'RefType' in ctype._factory_call:
		ref_doc = ctype.annotation.doc
		for a in ctype.getattribs():
			if a.xmlname == 'BASE':
				ref_base_doc = a.annotation.doc if hasattr(a, 'annotation') else '""'
			elif a.xmlname == 'BLUEPRINT-VALUE':
				ref_bv_doc = a.annotation.doc if hasattr(a, 'annotation') else '""'
			elif a.xmlname == 'INDEX':
				ref_index_doc = a.annotation.doc if hasattr(a, 'annotation') else '""'
		break

reftypes_content = header + f'''import cython
if cython.compiled:
	from cython.cimports.AutoMAT._xmlbridge import XmlBase
else:
	from .._xmlbridge import XmlBase
from ..support import ModelNone
from .. import complexbase
from .SimpleTypes import Identifier
from .SimpleTypes import PositiveInteger
from .SimpleTypes import String
from .Group import ARObject

class _RefBase(XmlBase, ARObject, complexbase.ModelReference, complexbase.ContainerBase):
	{ref_doc}
	__slots__ = ()
	_instances = set()
	base = complexbase.Attribute(Identifier, 'BASE', False, {ref_base_doc})
	blueprintValue = complexbase.Attribute(String, 'BLUEPRINT-VALUE', False, {ref_bv_doc})
	index = complexbase.Attribute(PositiveInteger, 'INDEX', False, {ref_index_doc})

def _RefType(dest_enum, dests):
	dest_attr = complexbase.Attribute(dest_enum, 'DEST', True)
	return type('RefType', (_RefBase,), {{
		'__slots__': (),
		'_instances': set(),
		'DEST': dest_attr,
		'_attribs': (ARObject.checksum, ARObject.timestamp, _RefBase.base, _RefBase.blueprintValue, _RefBase.index, dest_attr),
		'_dests': dests,
	}})

class _EnumRefBase(XmlBase, ARObject, complexbase.EnumTypeBase, complexbase.ContainerBase):
	""
	__slots__ = ()
	_instances = set()
	_attribs = ()

def _EnumRefType(value_type):
	return type('EnumRefType', (_EnumRefBase,), {{
		'__slots__': (),
		'_instances': set(),
		'_attribs': (),
		'_valueType': value_type,
	}})
'''
with open(os.path.join(filemgr.base_dir, '_reftypes.py'), 'w') as f:
	f.write(reftypes_content)

# Write type batch files
type_batches = filemgr.write_batches('types')

# Generate top-level __init__.py.
#
# `from . import _combined` triggers the linker-merged release .pyd
# which populates sys.modules with every batch's dotted name. After
# this, the subsequent `from . import Group` etc. and the
# `from ._types_batch_X import *` lines below resolve via the
# sys.modules cache without ever touching the corresponding .py /
# .pyd file on disk. When the project is run raw (no .pyd built),
# the import fails silently — guarded by try/except so we fall back
# to the normal per-file import path.
init_content = (
	'try:\n'
	'\tfrom . import _combined  # noqa: F401 — populates sys.modules\n'
	'except ImportError as _e:\n'
	# Absent submodule == raw/dev mode: fall back silently. But when a
	# _combined extension named for THIS interpreter exists yet failed to
	# load (corrupt/truncated file, missing dependency DLL, wrong
	# architecture), a silent fallback surfaces later as a misleading error
	# (the source batches need the cython module) -- name the real reason.
	# (`from . import` inside the package raises plain ImportError even for
	# an absent submodule, so the exception type cannot discriminate.)
	'\timport importlib.machinery as _im, os as _os, sys as _sys\n'
	"\tif any(_os.path.exists(_os.path.join(_os.path.dirname(__file__), '_combined' + _s)) for _s in _im.EXTENSION_SUFFIXES):\n"
	"\t\tprint(f'Warning: the compiled release module _combined exists but failed to load ({_e}). Falling back to the Python source batches.', file=_sys.stderr)\n"
	# Re-expose AutoMAT.complexbase as `autosar_r4p0.complexbase` so
	# downstream scripts that wrote `autosar_r4p0.complexbase.Aggregation`
	# (pre-refactor convention) keep working without changes.
	'from .. import complexbase\n'
	'from . import Group\n'
	'from . import SimpleTypes\n'
)
for batch_name, _ in type_batches:
	init_content += f'from .{batch_name} import *\n'
init_content += f'''
AR_NS='http://autosar.org/schema/r4.0'
schemaLocation='http://autosar.org/schema/r4.0 {schemafile.split('/')[-1]}'
schemafile="{schemafile}"
'''
with open(os.path.join(filemgr.base_dir, '__init__.py'), mode='wt', encoding='utf-8') as f:
	f.write(init_content)

# ------------------------------------------------------------------
# Emit C shim for the "one .pyd per XSD" build: links all per-release
# Cython batches into a single AutoMAT.<release>.autosar_r4p0._combined
# extension. Each batch's `PyInit_<batch>` is called and the returned
# module object is registered in `sys.modules` under its dotted name,
# so the existing `from ._batch_X import *` lines in __init__.py find
# the modules via cache without ever touching disk. Requires building
# the per-release Extension with `CYTHON_PEP489_MULTI_PHASE_INIT=0` —
# multi-phase init would return a `PyModuleDef`, not a module object,
# breaking the registration step.
#
# Init order matters because batches cross-reference: SimpleTypes →
# Group → _reftypes → types. Each phase's modules must be in
# sys.modules before the next phase's `from . import X` runs.
_pkg_prefix = 'AutoMAT.autosar_r4p0'
_batch_init_specs = []  # list of (dotted_name, PyInit_<short>)
for _b, _ in simple_batches:
	_batch_init_specs.append((f'{_pkg_prefix}.SimpleTypes.{_b}', f'PyInit_{_b}'))
for _b, _ in group_batches:
	_batch_init_specs.append((f'{_pkg_prefix}.Group.{_b}', f'PyInit_{_b}'))
_batch_init_specs.append((f'{_pkg_prefix}._reftypes', 'PyInit__reftypes'))
for _b, _ in type_batches:
	_batch_init_specs.append((f'{_pkg_prefix}.{_b}', f'PyInit_{_b}'))

_shim_lines = ['#define PY_SSIZE_T_CLEAN', '#include <Python.h>', '']
for _dotted, _fn in _batch_init_specs:
	_shim_lines.append(f'extern PyObject *{_fn}(void);')
_shim_lines.append('')
_shim_lines.append('static struct PyModuleDef _combined_def = {')
_shim_lines.append('    PyModuleDef_HEAD_INIT,')
_shim_lines.append(f'    "{_pkg_prefix}._combined",')
_shim_lines.append('    "Linker-merged bundle of all release batches.",')
_shim_lines.append('    -1, NULL, NULL, NULL, NULL, NULL')
_shim_lines.append('};')
_shim_lines.append('')
# Multi-phase init driver: each batch is built with Cython 3.x's default
# multi-phase init, so its PyInit_<batch> returns a PyModuleDef pointer
# (cast to PyObject*) rather than a ready module. We must:
#   1. Create a ModuleSpec carrying the dotted name (so __name__ /
#      __package__ / __spec__ get populated by Cython's spec-copy code).
#   2. Build the module via PyModule_FromDefAndSpec — this is where
#      __package__ lands in the module dict, BEFORE the body runs.
#   3. Execute the multi-phase init slots via PyModule_ExecDef — this
#      runs the batch's top-level code (including its relative imports,
#      which can now resolve because __package__ is set).
#   4. Register the module in sys.modules under the alias-prefixed name.
# Going through the regular Python loader machinery would also work, but
# this lets us keep the linker-merged shim shape (single PyInit__combined
# entry point) instead of exposing N separate PyInit_<batch> symbols
# that Python would look up via file-extension finders.
_shim_lines.append('static int')
_shim_lines.append('_combined_add(const char *dotted, PyObject *(*initfn)(void))')
_shim_lines.append('{')
_shim_lines.append('    PyObject *def_obj = initfn();')
_shim_lines.append('    if (!def_obj) return -1;')
_shim_lines.append('    PyModuleDef *def = (PyModuleDef *)def_obj;')
_shim_lines.append('    PyObject *machinery = PyImport_ImportModule("importlib.machinery");')
_shim_lines.append('    if (!machinery) return -1;')
_shim_lines.append('    PyObject *ModuleSpec = PyObject_GetAttrString(machinery, "ModuleSpec");')
_shim_lines.append('    Py_DECREF(machinery);')
_shim_lines.append('    if (!ModuleSpec) return -1;')
_shim_lines.append('    PyObject *spec = PyObject_CallFunction(ModuleSpec, "sO", dotted, Py_None);')
_shim_lines.append('    Py_DECREF(ModuleSpec);')
_shim_lines.append('    if (!spec) return -1;')
_shim_lines.append('    PyObject *m = PyModule_FromDefAndSpec(def, spec);')
_shim_lines.append('    Py_DECREF(spec);')
_shim_lines.append('    if (!m) return -1;')
_shim_lines.append('    if (PyModule_ExecDef(m, def) < 0) { Py_DECREF(m); return -1; }')
_shim_lines.append('    PyObject *sys_modules = PyImport_GetModuleDict();')
_shim_lines.append('    if (PyDict_SetItemString(sys_modules, dotted, m) < 0) { Py_DECREF(m); return -1; }')
_shim_lines.append('    Py_DECREF(m);')
_shim_lines.append('    return 0;')
_shim_lines.append('}')
_shim_lines.append('')
_shim_lines.append('PyMODINIT_FUNC')
_shim_lines.append('PyInit__combined(void)')
_shim_lines.append('{')
_shim_lines.append('    PyObject *m = PyModule_Create(&_combined_def);')
_shim_lines.append('    if (!m) return NULL;')
for _dotted, _fn in _batch_init_specs:
	_shim_lines.append(f'    if (_combined_add("{_dotted}", {_fn}) < 0) {{ Py_DECREF(m); return NULL; }}')
_shim_lines.append('    return m;')
_shim_lines.append('}')

with open(os.path.join(filemgr.base_dir, '_combined_init.c'), 'w', encoding='utf-8') as f:
	f.write('\n'.join(_shim_lines) + '\n')

print(f'Generated {len(filemgr.simple_names)} SimpleType, {len(filemgr.group_names)} Group, {len(filemgr.complex_names)} ComplexType .py files')

if _skip_pyi:
	# Non-default schema regen — leave existing .pyi stubs (owned by the
	# default schema) untouched.
	print('Skipping .pyi stubs (--no-pyi).')
	sys.exit(0)

# Generate .pyi stub files under AutoMAT/autosar_r4p0/
pyi_base = 'AutoMAT/autosar_r4p0'
os.makedirs(os.path.join(pyi_base, 'SimpleTypes'), exist_ok=True)
os.makedirs(os.path.join(pyi_base, 'Group'), exist_ok=True)

# --- SimpleTypes/__init__.pyi ---
pyi = 'from .. import simplebase\n\n'
for sn in filemgr.simple_names:
	st = next((t for t in SimpleType.types.values() if t.annotation.name == sn), None)
	if st and len(st.enumeration) > 0 and st.enumeration[0][1] is not None:
		pyi += f'class {sn}(simplebase.Enum):\n'
		for val, an in st.enumeration:
			ename = an.name.split('.')[1].replace('/', '_').replace('-', '_')
			if '0' <= ename[0] <= '9':
				ename = '_' + ename
			if ename in keyword.kwlist:
				ename += '_'
			pyi += f'\t{ename}: {sn}\n'
	else:
		pyi += f'class {sn}(simplebase.SimpleElement):\n'
	pyi += '\tdef val(self) -> str: ...\n\n'
with open(os.path.join(pyi_base, 'SimpleTypes', '__init__.pyi'), 'w') as f:
	f.write(pyi)

# --- Group/__init__.pyi ---
# Build set of group class names for qualifying desttype references
_group_names = set(filemgr.group_names)
_complex_names = set(filemgr.complex_names)

def _qualify_desttype(name):
	if name.startswith('_unnamedElementTypeNr'):
		return 'complexbase.ContainerBase'
	if name in _group_names:
		return name  # same module
	if name in _complex_names:
		return name
	return name

def _element_dest_types(element):
	"""Get list of qualified desttype names for an element."""
	etype = element.gettype()
	if etype.simple or not hasattr(element, 'type'):
		if hasattr(etype, 'annotation'):
			return [_qualify_desttype(etype.annotation.name)]
		return ['complexbase.ContainerBase']
	return [_qualify_desttype(e.gettype().annotation.name) for e in etype.getelements()]

pyi = 'from __future__ import annotations\n'
pyi += 'from .. import complexbase\n'
pyi += 'from . import SimpleTypes\n\n'
for g in Group.types.values():
	gname = g.annotation.name
	pyi += f'class {gname}(complexbase.GroupBase):\n'
	has_members = False
	# Attributes
	for attrib in (attrib for attribGroup in g.attribGroups for attrib in attribGroup.attribute):
		atypename, aname = attrib.annotation.name.split('.')
		aname = aname.replace('/', '_')
		if aname in keyword.kwlist:
			aname += '_'
		st_name = SimpleType.types[attrib.xmltype].annotation.name
		pyi += f'\t@property\n\tdef {aname}(self) -> SimpleTypes.{st_name}: ...\n'
		has_members = True
	# Elements from get_elements
	for element in g.get_elements():
		try:
			typen, name = element.get_parent_name()
		except:
			continue
		if typen != gname:
			continue
		has_members = True
		dest_names = _element_dest_types(element)
		dest_union = ' | '.join(dest_names)
		if element.annotation.maxOccurs == 1:
			pyi += f'\t@property\n\tdef {name}(self) -> {dest_union}: ...\n'
		else:
			pyi += f'\t@property\n\tdef {name}(self) -> list[{dest_union}]: ...\n'
	if not has_members:
		pyi += '\t...\n'
	pyi += '\n'
with open(os.path.join(pyi_base, 'Group', '__init__.pyi'), 'w') as f:
	f.write(pyi)

# --- autosar_r4p0/__init__.pyi ---
pyi = 'from __future__ import annotations\n'
pyi += 'from .. import complexbase\n'
pyi += 'from . import Group\n\n'
for ctype in ComplexType.types.values():
	if not ctype.typeUsed and ctype.annotation.name != 'AUTOSAR':
		continue
	cname = ctype.annotation.name
	if cname.startswith('_unnamedElementTypeNr'):
		continue
	baseclasses_raw = list(ctype.getbaseclasses().__reversed__())
	baseclasses = [Group.types[name].annotation.name for name in baseclasses_raw]
	pyi += f'class {cname}({",".join("Group." + b for b in baseclasses) if baseclasses else "complexbase.ComplexTypeBase"}):\n'
	pyi += '\t...\n\n'
with open(os.path.join(pyi_base, '__init__.pyi'), 'w') as f:
	f.write(pyi)
