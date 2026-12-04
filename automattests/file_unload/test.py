"""File.unload() robustness.

unload() must work for BOTH kinds of handles:
  * a loaded file: its model contribution is deleted, the file stays on
    disk, and the handle leaves the registry;
  * a handle that never contributed xml (the file's parse failed, or it
    vanished from disk before it was ever loaded -- GoMAT's file watcher
    unloads such handles when the file is removed). This used to raise
    KeyError from the unguarded `del _deleted[...]`.
"""
import os
import shutil
import tempfile
import unittest

from AutoMAT import autosar, autosar_r4p0, LoadFile
from AutoMAT import files
from AutoMAT.files import unloadallfiles

_ARXML = ('<?xml version="1.0" encoding="utf-8"?>\n'
	'<AUTOSAR xmlns="http://autosar.org/schema/r4.0">'
	'<AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME>'
	'</AR-PACKAGE></AR-PACKAGES></AUTOSAR>\n')


class FileUnloadSuite(unittest.TestCase):

	def setUp(self):
		self.dir = tempfile.mkdtemp()

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.dir, ignore_errors=True)

	def test_unload_handle_that_never_loaded(self):
		# files.get() registers a handle even when the file is never
		# parsed into the model (parse failure / vanished from disk).
		path = os.path.join(self.dir, 'ghost.arxml')
		h = files.get(path)
		self.assertFalse(h.loaded())
		h.unload()
		self.assertIsNot(files.get(path), h,
			'the dead handle must leave the registry so a reappearing '
			'file loads fresh')

	def test_unload_last_file_restores_root_invariants(self):
		# The generated AUTOSAR._unload leaves _parent/_path as None where
		# the load invariants are ModelNone/'' -- str() of the root (and of
		# every container until the next load) must keep working.
		path = os.path.join(self.dir, 'a.arxml')
		with open(path, 'w', encoding='utf-8') as f:
			f.write(_ARXML)
		LoadFile(path)
		files.get(path).unload()
		self.assertEqual(str(autosar), '/')
		LoadFile(path)
		self.assertEqual(str(autosar.P), '/P',
			'children must register in _byPath again after a reload')

	def test_unload_loaded_file(self):
		path = os.path.join(self.dir, 'a.arxml')
		with open(path, 'w', encoding='utf-8') as f:
			f.write(_ARXML)
		LoadFile(path)
		self.assertTrue(bool(autosar.P))
		files.get(path).unload()
		# The model is completely empty again (attribute access on a
		# root without xml raises, so check via instances()).
		self.assertEqual(len(autosar_r4p0.ARPackage.instances()), 0,
			'model contribution removed')
		self.assertTrue(os.path.exists(path), 'the file itself stays on disk')


if __name__ == '__main__':
	unittest.main()
