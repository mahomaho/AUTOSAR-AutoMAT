"""GoMAT creates a container whose setup creates children of its own without crashing.

Creating a data element in a SenderReceiverInterface from the tree's context menu crashed GoMAT: the new data
element's setup sets up its SHORT-NAME too, and every nested setup told the views about rows below a container
they had not been told about yet, so the tree's filter proxy dereferenced an unknown parent row. And a new
container was announced only once it was in its parent, so a proxy that first looked at the parent then counted
the new rows twice.

GoMAT's main window runs offscreen in a separate process (check_create.py), since such a crash ends the process.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

_CHECK = os.path.join(os.path.dirname(__file__), 'check_create.py')


@unittest.skipUnless(importlib.util.find_spec('PySide6'), 'PySide6 is not installed')
class CreateChildSuite(unittest.TestCase):
	"""Feature: creating containers from GoMAT's tree, through its filter proxy as the context menu does, keeps GoMAT running."""

	@classmethod
	def setUpClass(cls):
		cls.tmp = tempfile.mkdtemp()
		env = dict(os.environ, QT_QPA_PLATFORM='offscreen')
		cls.proc = subprocess.run([sys.executable, _CHECK, cls.tmp], capture_output=True, text=True, env=env, timeout=120)
		line = next((l for l in reversed(cls.proc.stdout.splitlines()) if l.startswith('{')), None)
		cls.out = json.loads(line) if line else None

	@classmethod
	def tearDownClass(cls):
		shutil.rmtree(cls.tmp, ignore_errors=True)

	def test_gomat_survives_the_creations(self):
		"""The process ends normally and reports every creation."""
		self.assertEqual(self.proc.returncode, 0, self.proc.stderr[-3000:])
		self.assertIsNotNone(self.out, self.proc.stderr[-3000:])

	def test_add_on_the_data_element_row(self):
		"""'add' on the dataElement row of an interface without data elements creates the first one."""
		self.assertIsNotNone(self.out, self.proc.stderr[-3000:])
		self.assertEqual(self.out['add_on_dataElement_row'], ['VariableDataPrototype_0'])

	def test_add_on_the_interface_row(self):
		"""'add > dataElement' on the interface row creates the next one."""
		self.assertIsNotNone(self.out, self.proc.stderr[-3000:])
		self.assertEqual(self.out['add_on_interface_row'], ['VariableDataPrototype_0', 'VariableDataPrototype_1'])

	def test_new_element_goes_to_all_files_of_its_parent_when_no_file_is_selected(self):
		"""Pkg is split over two files: with no target file selected, a new interface is created in both, without asking."""
		self.assertIsNotNone(self.out, self.proc.stderr[-3000:])
		self.assertEqual(self.out['new_interface_files'], ['data.xml', 'data2.xml'])

	def test_new_element_goes_to_the_selected_file_only(self):
		"""With data2.xml selected as target file, a new interface in the split Pkg is created in data2.xml only."""
		self.assertIsNotNone(self.out, self.proc.stderr[-3000:])
		self.assertEqual(self.out['pinned_interface_files'], ['data2.xml'])

	def test_add_on_a_newly_created_interface(self):
		"""An interface created from the package's elements row takes a data element from its dataElement row."""
		self.assertIsNotNone(self.out, self.proc.stderr[-3000:])
		self.assertEqual(self.out['new_interface'], 'SenderReceiverInterface_0')
		self.assertEqual(self.out['add_on_new_interface'], ['VariableDataPrototype_0'])

	def test_rows_of_a_new_single_child_are_mapped_once(self):
		"""Admin data created on a shown package: the filter proxy maps each of its rows to a row the model has, once."""
		self.assertIsNotNone(self.out, self.proc.stderr[-3000:])
		mapped, rows = self.out['admin_data_rows']
		self.assertTrue(mapped)
		self.assertEqual(len(mapped), len(set(mapped)))
		self.assertLess(max(mapped), rows)

	def test_first_member_of_a_list_is_one_row(self):
		"""A sub package created in the package's list of packages, which the tree never expanded, is one row of that list."""
		self.assertIsNotNone(self.out, self.proc.stderr[-3000:])
		self.assertEqual(self.out['sub_package_rows'], [[0], 1])


if __name__ == '__main__':
	unittest.main()
