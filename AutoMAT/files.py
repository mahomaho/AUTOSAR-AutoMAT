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

_loaded={}
_deleted={}

class File:
	_synonym=None
	def __init__(self,file,abspath):
		self._file=file
		self._abspath=abspath
		self._modified=False
		# Parsed tree, assigned by LoadFile after a successful parse.
		# None until then; reset to None on delete(). Used as the
		# "is this file loaded" predicate everywhere.
		self._root=None
		if _os.access(self._abspath, _os.W_OK):
			self._readonly = False
		elif _os.access(self._abspath, _os.F_OK):
			# file exists but is not writeable
			self._readonly = True
		elif _os.access(_os.path.dirname(self._abspath), _os.W_OK):
			# file does not exists but dir is writeable
			self._readonly = False
		else:
			# file does not exists and dir is not writeable
			self._readonly = True
	def __repr__(self):
		return self._file

	def __str__(self):
		return self._abspath
	def __eq__(self,other):
		return self._abspath == str(other)
	def __ne__(self,other):
		return self._abspath != str(other)
	def delete(self):
		self._modified=True
		self._root=None
		_deleted[self._abspath]=self
		for s in self._synonym:
			_loaded.pop(s)
	def readonly(self):
		return self._readonly
	def rename(self, new_file, new_abspath):
		old_abs = self._abspath
		old_file = self._file
		for s in list(self._synonym):
			_loaded.pop(s, None)
		_loaded.pop(old_abs, None)
		_loaded.pop(old_file, None)
		self._file = str(new_file)
		self._abspath = str(new_abspath).replace('\\', '/')
		self._synonym = {self._abspath, self._file}
		_loaded[self._abspath] = self
		_loaded[self._file] = self
	def touch(self):
		from pathlib import Path
		Path(self._abspath).touch()
	def _removefromdisk(self):
		_os.remove(self._abspath)
	def loaded(self):
		return self._root is not None or self._modified
	def modified(self):
		return self._modified
	def unload(self):
		if str(self) in _loaded:
			from . import autosar
			autosar.editor(file=self).delete()
		# A file that never contributed xml (e.g. its parse failed and only
		# the handle exists) is not unhooked by the editor delete above:
		# drop its registry entries directly. pop, not del -- neither
		# marker is guaranteed to be set on this path.
		for s in (self._synonym or ()):
			_loaded.pop(s, None)
		_deleted.pop(self._abspath, None)
		

def clearmodified(file):
	f=get(file)
	ret=f._modified
	f._modified=False
	return ret
def modified(file):
	get(file)._modified=True

def get(file):
	file=str(file)
	try:
		return _loaded[file]
	except:pass
	if file != '':
		abspath = _os.path.abspath(_os.path.realpath(file)).replace('\\', '/')
	else:
		abspath = ''
	try:
		# check if file is a synonym for a loaded file
		ret= _loaded[abspath]
		_loaded[file]=ret
		ret._synonym.add(file)
		return ret
	except: pass
	try:
		# check if file is a name on a file marked to be deleted
		ret=_deleted[abspath]
		del _deleted[abspath]
	except:
		ret=File(file,abspath)
	_loaded[abspath]=ret
	_loaded[ret._file]=ret
	ret._synonym={abspath,ret._file}
	return ret

def deleteallfiles():
	"""Tear down the autosar model BEFORE dropping any loaded file's
	`_root`.

	Order matters: every model container holds a raw node pointer (a
	compact slot on `XmlBase`). Once a `File._root` is set to None its
	`_xmlbridge.Doc` becomes unreferenced and its `__dealloc__`
	frees the parsed document — leaving the container's node pointer dangling. Calling
	`autosar._unload()` first walks the model tree and clears every
	container's `_c_node` BEFORE the docs are dropped.

	Equivalent ordering invariant in `unloadallfiles()` — they share
	the same teardown shape; the only difference is that
	`unloadallfiles` also resets the root's `_parent` / `_path`
	defaults for re-use by a subsequent LoadFile."""
	from . import autosar
	if autosar._xml_is_set():
		autosar._unload()
		autosar._set_xml(None)
	while _loaded:
		next(iter(_loaded.values())).delete()

def deleteondisk():
	for d in _deleted.values():
		d._removefromdisk()
	_deleted.clear()

def unloadallfiles():
	"""Reset the autosar model and forget every loaded/deleted file.

	Calls `_unsetup()` on the root to drop every container from its class's
	`_instances` list, drops the children/aggregation caches off the root,
	restores the slot invariants set in `AutoMAT/__init__.py` (`_xml=None`,
	`_parent=ModelNone`), and finally clears both the `_loaded` and
	`_deleted` file caches. Used by unit-test teardown to give each suite a
	fresh model without re-importing AutoMAT.
	"""
	from . import autosar
	from .support import ModelNone
	if autosar._xml_is_set():
		autosar._unload()
	# Restore the slot defaults that AutoMAT/__init__.py established.
	# `_xml` slot is now on XmlBase (private cdef) — use the public
	# `_set_xml(None)` method instead of object.__setattr__.
	autosar._set_xml(None)
	object.__setattr__(autosar, '_parent', ModelNone)
	# Restore the root `_path = ''` invariant (set originally in
	# AutoMAT/__init__.py); the generated AUTOSAR._unload clears it,
	# which would break child-path construction on the next LoadFile —
	# `parent._path + '/' + name` falls into the `is not None` guard
	# and the child would never register in `_byPath`.
	autosar._path = ''
	_loaded.clear()
	_deleted.clear()
