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

import os as _os
import sys as _sys
import importlib.util as _importlib_util
# The _xmlbridge extension statically compiles the vendored pugixml
# (AutoMAT/_pugixml/) into itself — no runtime DLL to make discoverable.
# Before any compiled module: those import _xmlbridge's types while they load, which would bypass this message
try:
	from . import _xmlbridge
except ImportError as _e:
	# _xmlbridge is AutoMAT's xml engine -- a compiled C++ extension (vendored
	# pugixml) with NO pure-Python fallback, so unlike the other runtime
	# modules it cannot run from source. Without the guard this surfaces as a
	# baffling "cannot import name '_xmlbridge' from partially initialized
	# module 'AutoMAT' (most likely due to a circular import)".
	raise ImportError(
		"AutoMAT's compiled xml engine (AutoMAT._xmlbridge) is not built for "
		"this interpreter. Build the extensions with "
		"'python setup.py build_ext --inplace' (requires Cython and a C++ "
		"compiler), or deploy prebuilt binaries. Original error: " + str(_e)) from None
from .support import *
# this list is the list of all objects to be imported when importing * of AutoMAT
__all__ = ['autosar','autosar_r4p0','LoadFile','loadFile','CreateFile','createFile','unload','clearAll','find','default','ModelNone','validator','aggregation_validator','Error','Warning','Info']
# set import path to import correct version schema version. If
# AUTOSAR_RELEASE isn't set, pick the highest-numbered AUTOSAR_<N>.xsd
# shipped alongside this package — that way new schema drops become
# default automatically. Versioned-by-dotted schemas (AUTOSAR_4-2-2.xsd)
# are excluded from the auto-default; set AUTOSAR_RELEASE explicitly to
# select one of those.
if not 'AUTOSAR_RELEASE' in _os.environ:
	import glob as _glob, re as _re
	_re_numeric = _re.compile(r'^AUTOSAR_(\d+)\.xsd$')
	_candidates = []
	for _p in _glob.glob(_os.path.join(_os.path.dirname(__file__), 'AUTOSAR_*.xsd')):
		_m = _re_numeric.match(_os.path.basename(_p))
		if _m:
			_candidates.append((int(_m.group(1)), _os.path.basename(_p)[:-4]))
	_autosar_release = max(_candidates)[1] if _candidates else 'AUTOSAR_00055'
else:
	_autosar_release=_os.environ['AUTOSAR_RELEASE']
# Load AutoMAT/<release>/__init__.py under the name `AutoMAT.autosar_r4p0`
# (not its physical name `AutoMAT.<release>`). Every class defined inside
# then gets `__module__ = 'AutoMAT.autosar_r4p0.*'` at definition time —
# no post-hoc rewrite needed. Sub-imports (`from . import Group`) also
# resolve under the alias name because `submodule_search_locations` is
# set to the physical directory.
_release_dir = _os.path.join(_os.path.dirname(__file__), _autosar_release)
_spec = _importlib_util.spec_from_file_location(
	f'{__package__}.autosar_r4p0',
	_os.path.join(_release_dir, '__init__.py'),
	submodule_search_locations=[_release_dir],
)
assert _spec is not None and _spec.loader is not None, f'cannot find {_release_dir}/__init__.py'
autosar_r4p0 = _importlib_util.module_from_spec(_spec)
_sys.modules[f'{__package__}.autosar_r4p0'] = autosar_r4p0
_spec.loader.exec_module(autosar_r4p0)
from . import complexbase as _complexbase
_complexbase.ModelReference._valueType = autosar_r4p0.SimpleTypes.Ref
autosar_r4p0.Group._setup_desttypes()
# create the root autosar object
#autosar_r4p0.AUTOSAR._parent=ModelNone
autosar=autosar_r4p0.AUTOSAR()
# Initialise the AUTOSAR root's state. `_xml` lives on the cclass
# `XmlBase` (private cdef slot) — use the public `_set_xml(None)` method.
# `_parent` is a __slots__ entry on ContainerBase (plain Python); writes
# work directly with no __setattr__ guard.
object.__setattr__(autosar, '_parent', ModelNone)
autosar._set_xml(None)
# Cached absolute path used by Referrable descendants — see
# modelMethods._setxml_Referrable / _setup_Referrable. Empty string so
# child paths render as '/<shortName>'.
autosar._path = ''


def _vprint(*args, **kwargs):
	'''Debug print function redirected to stdout if loader started with verbose flag -v'''
	pass

# Late-bind Group and the autosar_r4p0 package into complexbase so that
# __repr__ / __getitem__ / Ecuc helpers / etc. don't pay an inner import
# on every call. complexbase can't import autosar_r4p0 at module load time
# because autosar_r4p0 imports complexbase.
_complexbase.Group = autosar_r4p0.Group
_complexbase.autosar_r4p0 = autosar_r4p0
_complexbase.autosar = autosar
def LoadFile(file):
	"""Load a file or list/tuple of files into the AUTOSAR model.

	file: a file path (str/path) to parse, a list/tuple of paths, or a pre-parsed
	      `_xmlbridge.Doc` (e.g. from a parallel-parse loader) to build
	      directly into the model."""
	if isinstance(file, (list, tuple)):
		warnings = []
		total = len(file)
		for idx, f in enumerate(file, 1):
			fname = _os.path.basename(str(f))
			_mm.reportProgress(idx, total, f"Loading {fname} ({idx}/{total})...")
			w = LoadFile(f)
			if w:
				warnings.extend(w)
		_mm.reportProgress(total, total, "Done loading files.")
		for f in file:
			try:
				files.clearmodified(f)
			except Exception:
				pass
		return warnings
	from . import files
	from . import _xmlbridge
	if isinstance(file, _xmlbridge.Doc):
		doc = file
		fileH = files.get(doc.root().base)
		# Same double-load guard as the path branch below: without it, loading
		# the same Doc twice appends the root again, adding the file as a
		# phantom second contributor to every merged container.
		if fileH._root is not None:
			return []
		fileH._root = doc
		root_h = doc.root()
		if not autosar._xml_is_set():
			autosar._setxml(root_h, None, ModelNone)
		else:
			autosar._appendxml(root_h)
		return []
	fileH = files.get(file)
	if fileH._root is not None:
		return []
	try:
		doc = _xmlbridge.parse_file(str(fileH))
	except ValueError as e:
		# Report and leave the file unloaded (`_root` stays None) so a later
		# LoadFile can retry after the file is fixed. Do NOT graft an empty
		# stub: that would mark the file loaded (blocking retry) and silently
		# present a corrupt file as empty -- risking overwriting it on save.
		# (The batch loader in loader.py builds its own stub Doc when it wants
		# to continue past a bad file, and feeds it through the Doc branch.)
		from . import complexbase
		complexbase._issue('parse_error', f"Error in file {fileH}: {e}", file=str(fileH))
		return [f"Error in file {fileH}: {e}"]
	fileH._root = doc
	norm_p = modelMethods._normPath(str(fileH))
	modelMethods._file_registry[norm_p] = str(fileH)
	root_h = doc.root()
	if not autosar._xml_is_set():
		autosar._setxml(root_h, None, ModelNone)
	else:
		autosar._appendxml(root_h)
	files.clearmodified(fileH)
	return []

import operator as _operator

def unload(file_paths):
	from . import files, modelMethods
	if isinstance(file_paths, (str, _os.PathLike)):
		file_paths = [file_paths]
	for p in file_paths:
		p_str = str(p)
		try:
			f = files.get(p_str)
			if f is not None:
				f.unload()
		except Exception:
			pass
		norm_p = modelMethods._normPath(p_str)
		modelMethods._file_registry.pop(norm_p, None)
		modelMethods.notifyUnloadListeners(p_str)
		modelMethods.purgeCollisionsForFile(p_str)
	# Unloading the last file that carried the root tears the singleton down
	# half-way: the generated _unload leaves `_parent = None` and
	# `_path = None`, where the invariants established in this module (and
	# restored by files.unloadallfiles) are `_parent = ModelNone` and
	# `_path = ''`.  A None `_parent` sends ContainerBase._name_parts past
	# the root into a None `_binding` (str() of any container then raises),
	# and a None `_path` keeps every child of the next LoadFile out of
	# `_byPath`, so no reference would resolve.  Restore the invariants the
	# same way unloadallfiles does.
	if not autosar._xml_is_set():
		autosar._set_xml(None)
		object.__setattr__(autosar, '_parent', ModelNone)
		autosar._path = ''

def clearAll():
	from . import files, modelMethods
	files.unloadallfiles()
	modelMethods.clearCollisions()
	modelMethods.notifyClearListeners()

def CreateFile(filepath):
	from pathlib import Path
	from . import files
	Path(filepath).touch()
	f = files.get(str(filepath))
	if f is not None and hasattr(f, 'touch'):
		f.touch()
	return f

createFile = CreateFile

def get_object_by_path(path):
	if not path:
		return None
	path_clean = path.lstrip("/").replace("/", ".")
	try:
		from . import autosar
		obj = autosar
		for p in path_clean.split("."):
			obj = getattr(obj, p)
		return obj
	except Exception:
		return None

def loadFile(file_or_files):
	from . import modelMethods
	if isinstance(file_or_files, (list, tuple)):
		total = len(file_or_files)
		for idx, f in enumerate(file_or_files, 1):
			fname = _os.path.basename(str(f))
			modelMethods.reportProgress(idx, total, f"Loading {fname} ({idx}/{total})...")
			LoadFile(f)
		modelMethods.reportProgress(total, total, "Done loading files.")
	else:
		fname = _os.path.basename(str(file_or_files))
		modelMethods.reportProgress(1, 1, f"Loading {fname}...")
		LoadFile(file_or_files)
		modelMethods.reportProgress(1, 1, "Done loading file.")
	return []

def find(path):
	if not path:
		return autosar
	clean_path = str(path).strip("/")
	if not clean_path:
		return autosar
	try:
		res = _operator.attrgetter(clean_path.replace("/", "."))(autosar)
		return None if res is ModelNone else res
	except AttributeError:
		return None

autosar_r4p0.Group.AUTOSAR.find = staticmethod(find)

def _groupbase_getattr(self, name):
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
			return _complexbase.ModelList(lambda: iter([]))
	# AutoMAT before 1.0 named the reference of a ...RefConditional after its target type (BswModuleEntry), as scripts still read it
	if name[:1].isupper() and type(self).__name__.endswith('RefConditional'):
		lower = name[0].lower() + name[1:]
		if getattr(type(self), lower, None) is not None:
			return getattr(self, lower)
	raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")

_complexbase.GroupBase.__getattr__ = _groupbase_getattr

# Late-bind edit and files submodules into complexbase so editor() / _delete()
# don't pay an inner import on every call. Must happen after LoadFile is defined
# because _edit.py does `from . import *` which reads __all__ (which lists
# LoadFile). Fine to do *after* modelMethods too, but keeping close to the
# other late-binds for clarity.
from . import _edit
from . import files as _files
_complexbase.edit = _edit
_complexbase.files = _files
# make sure that the file gets loaded
from . import modelMethods as __modelMethods

# Patch modelMethods with progress callbacks, listener registries, and collision tracking
from . import modelMethods as _mm

if not hasattr(_mm, "_progress_callback"):
	_mm._progress_callback = None

def _registerProgressCallback(callback):
	_mm._progress_callback = callback

def _reportProgress(current, total, message=""):
	if getattr(_mm, "_progress_callback", None) is not None:
		try:
			_mm._progress_callback(current, total, message)
		except Exception:
			pass

_mm.registerProgressCallback = _registerProgressCallback
_mm.reportProgress = _reportProgress

if not hasattr(_mm, "batch_mode_active"):
	_mm.batch_mode_active = False

_mm._clear_listeners = getattr(_mm, "_clear_listeners", [])
_mm._unload_listeners = getattr(_mm, "_unload_listeners", [])
_mm._batch_listeners = getattr(_mm, "_batch_listeners", [])

def _registerClearListener(cb):
	if cb not in _mm._clear_listeners:
		_mm._clear_listeners.append(cb)

def _unregisterClearListener(cb):
	if cb in _mm._clear_listeners:
		_mm._clear_listeners.remove(cb)

def _notifyClearListeners():
	for cb in list(_mm._clear_listeners):
		try:
			cb()
		except Exception:
			pass

def _registerUnloadListener(cb):
	if cb not in _mm._unload_listeners:
		_mm._unload_listeners.append(cb)

def _unregisterUnloadListener(cb):
	if cb in _mm._unload_listeners:
		_mm._unload_listeners.remove(cb)

def _notifyUnloadListeners(filename):
	for cb in list(_mm._unload_listeners):
		try:
			cb(filename)
		except Exception:
			pass

def _registerBatchListener(cb):
	if cb not in _mm._batch_listeners:
		_mm._batch_listeners.append(cb)

def _unregisterBatchListener(cb):
	if cb in _mm._batch_listeners:
		_mm._batch_listeners.remove(cb)

def _notifyBatchListeners(active):
	_mm.batch_mode_active = active
	for cb in list(_mm._batch_listeners):
		try:
			cb(active)
		except Exception:
			pass

_mm.registerClearListener = _registerClearListener
_mm.unregisterClearListener = _unregisterClearListener
_mm.notifyClearListeners = _notifyClearListeners
_mm.registerUnloadListener = _registerUnloadListener
_mm.unregisterUnloadListener = _unregisterUnloadListener
_mm.notifyUnloadListeners = _notifyUnloadListeners
_mm.registerBatchListener = _registerBatchListener
_mm.unregisterBatchListener = _unregisterBatchListener
_mm.notifyBatchListeners = _notifyBatchListeners

_mm._collisions = getattr(_mm, "_collisions", [])

def _getCollisions():
	return list(_mm._collisions)

def _clearCollisions():
	_mm._collisions.clear()

_mm.getCollisions = _getCollisions
_mm.clearCollisions = _clearCollisions

def _normPath(p):
	if not p:
		return ""
	return str(p).replace("\\", "/").lower()

_mm._normPath = getattr(_mm, "_normPath", _normPath)
if not hasattr(_mm, "_file_registry"):
	_mm._file_registry = {}

class CollisionPair:
	"""Encapsulates a captured collision pair between existing model object and incoming duplicate object."""

	def __init__(self, orig_obj, new_obj, orig_file: str, new_file: str, orig_xml: str, new_xml: str, path: str):
		self.orig_obj = orig_obj
		self.new_obj = new_obj
		o_clean = str(orig_file or "").replace("file:/", "").replace("file:", "").strip()
		n_clean = str(new_file or "").replace("file:/", "").replace("file:", "").strip()
		self._orig_file = _os.path.normpath(_os.path.abspath(o_clean)) if o_clean else ""
		self._new_file = _os.path.normpath(_os.path.abspath(n_clean)) if n_clean else ""
		self._orig_xml = orig_xml or ""
		self._new_xml = new_xml or ""
		self._path = path

	def __getitem__(self, idx):
		if idx == 0:
			return self.orig_obj
		if idx == 1:
			return self.new_obj
		raise IndexError("CollisionPair index out of range")

	def __len__(self):
		return 2

	def __iter__(self):
		return iter((self.orig_obj, self.new_obj))


def _record_same_path_conflict(self, newval, xml, binding, _parent, parent, name):
	p_curr = parent
	ancestors = []
	visited = set()
	depth = 0
	while p_curr is not None and depth < 50:
		p_id = id(p_curr)
		if p_id in visited:
			break
		visited.add(p_id)
		depth += 1
		if hasattr(p_curr, "shortName") and p_curr.shortName:
			sn = p_curr.shortName
			sn_val = sn.val() if hasattr(sn, "val") else str(sn)
			if sn_val and sn_val != "None":
				ancestors.append(sn_val)
		p_curr = getattr(p_curr, "_parent", None)
	ancestors.reverse()
	if ancestors:
		conflict_path = "/" + "/".join(ancestors) + "/" + name
	else:
		conflict_path = (getattr(parent, "_path", None) or '') + '/' + name
	try:
		self._xmlappend(xml)
	except Exception:
		pass

	incoming_file = str(getattr(xml, "base", "") or "").replace("file:/", "")
	incoming_xml = ""
	try:
		if hasattr(xml, "tostring"):
			s = xml.tostring()
			incoming_xml = s.decode("utf-8") if isinstance(s, bytes) else str(s)
	except Exception:
		pass

	orig_file = ""
	if hasattr(newval, "file"):
		try:
			f_list = newval.file()
			if f_list:
				orig_file = str(f_list[0]).replace("file:/", "")
		except Exception:
			pass
	if not orig_file:
		nodes = getattr(newval, "_xml", ()) or ()
		if not nodes and hasattr(newval, "_nodes"):
			try:
				nodes = newval._nodes()
			except Exception:
				pass
		for n in nodes or ():
			if n is None:
				continue
			base = getattr(n, "base", None)
			if not base and hasattr(n, "getroottree"):
				try:
					doc = n.getroottree()
					if hasattr(doc, "docinfo") and getattr(doc.docinfo, "URL", None):
						base = doc.docinfo.URL
				except Exception:
					pass
			if base:
				orig_file = str(base).replace("file:/", "")
				break

	orig_xml = ""
	try:
		nodes = getattr(newval, "_xml", ()) or ()
		if not nodes and hasattr(newval, "_nodes"):
			try:
				nodes = newval._nodes()
			except Exception:
				pass
		for x in nodes or ():
			if x is None:
				continue
			if hasattr(x, "tostring"):
				s = x.tostring()
				orig_xml += s.decode("utf-8") if isinstance(s, bytes) else str(s)
			elif hasattr(x, "tag"):
				import xml.etree.ElementTree as _ET
				orig_xml += _ET.tostring(x, encoding="unicode")
			else:
				orig_xml += str(x)
	except Exception:
		pass

	pair = CollisionPair(newval, self, orig_file, incoming_file, orig_xml, incoming_xml, conflict_path)
	_mm._collisions.append(pair)
	_complexbase._issue('same_path_conflict',
		f"Warning: two containers with same path {conflict_path} is not supported by automat since variation points not supported. {xml.base}:{xml.sourceline} will be ignored",
		file=xml.base, line=xml.sourceline, path=conflict_path)
	# Take the rejected container out of the aggregation it was just inserted in, IN PLACE: the binding keeps
	# inserting the file's other children into that same list and the aggregation iterates it, so a copy
	# would leave the rejected container in the list the model actually uses.
	list_or_self = getattr(_parent, binding._name)
	if isinstance(list_or_self, _complexbase.ElementList):
		if self in list_or_self._list:
			list_or_self._list.remove(self)
	else:
		getattr(_parent, '_set_' + binding._name)(ModelNone)

# Collisions are recorded for the E3 tool here; the load path itself stays in the compiled modelMethods
_mm._same_path_conflict = _record_same_path_conflict





