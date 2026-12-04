"""GoMAT keeps its tree in step with the model when a rename moves an element among its siblings.

Elements of a package are kept sorted by name, so renaming one can move it, and parameter values by their split key,
so giving one its definition can move it. GoMAT's views were not told of such a move: the tree kept the old order,
its rows then showed other elements than the model had in their place, and the property view showed the sibling
that took the moved container's place.

GoMAT's main window runs offscreen in a separate process (check_rename.py), since importing GoMAT installs its model
hooks for the whole process.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

_CHECK = os.path.join(os.path.dirname(__file__), 'check_rename.py')
_CHECK_DEFINITIONS = os.path.join(os.path.dirname(__file__), 'check_definitions.py')


@unittest.skipUnless(importlib.util.find_spec('PySide6'), 'PySide6 is not installed')
class RenameMoveSuite(unittest.TestCase):
	"""Feature: an element renamed in GoMAT's property view moves to its new place in the tree and stays selected."""

	@classmethod
	def setUpClass(cls):
		cls.tmp = tempfile.mkdtemp()
		env = dict(os.environ, QT_QPA_PLATFORM='offscreen')
		cls.proc = subprocess.run([sys.executable, _CHECK, cls.tmp], capture_output=True, text=True, env=env, timeout=300)
		line = next((l for l in reversed(cls.proc.stdout.splitlines()) if l.startswith('{')), None)
		cls.out = json.loads(line) if line else None

	@classmethod
	def tearDownClass(cls):
		shutil.rmtree(cls.tmp, ignore_errors=True)

	def setUp(self):
		self.assertIsNotNone(self.out, self.proc.stderr[-3000:])

	def test_tree_rows_follow_the_new_order(self):
		"""A renamed to D moves last in the model, and the tree's rows show the elements in that order."""
		self.assertEqual(self.out['before'], ['/Pkg/A', '/Pkg/B', '/Pkg/C'])
		self.assertEqual(self.out['model'], ['/Pkg/B', '/Pkg/C', '/Pkg/D'])
		self.assertEqual(self.out['after'], self.out['model'])

	def test_rows_below_each_element_are_its_own(self):
		"""The renamed element keeps its expansion, and the rows below each element are the ones a fresh view of the model has."""
		self.assertEqual(self.out['expanded'], ['/Pkg/D'])
		for element, (shown, fresh) in self.out['child_rows'].items():
			self.assertEqual(shown, fresh, element)

	def test_renamed_element_stays_selected_and_shown(self):
		"""The tree's current row and the property view are the renamed element."""
		self.assertEqual(self.out['current'], '/Pkg/D')
		self.assertEqual(self.out['property_root'], '/Pkg/D')

	def test_parameter_given_its_definition_moves_and_stays_shown(self):
		"""A parameter value given the definition it lacked moves after its sibling; the property view still shows it and the tree's rows follow."""
		self.assertEqual(self.out['parameters_before'], [1, 2])
		self.assertEqual(self.out['parameters_after'], [2, 1])
		self.assertTrue(self.out['parameter_shown'])
		self.assertTrue(self.out['parameter_rows'])



@unittest.skipUnless(importlib.util.find_spec('PySide6'), 'PySide6 is not installed')
class DefinitionRenameSuite(unittest.TestCase):
	"""Feature: a definition renamed in GoMAT's property view is renamed in what refers to it, also outside ECUC.

	A definition reference outside ECUC, as of an adaptive functional cluster value, was taken for an ECUC one: the
	rename raised and the reference kept the old name."""

	@classmethod
	def setUpClass(cls):
		cls.tmp = tempfile.mkdtemp()
		env = dict(os.environ, QT_QPA_PLATFORM='offscreen')
		cls.proc = subprocess.run([sys.executable, _CHECK_DEFINITIONS, cls.tmp], capture_output=True, text=True, env=env, timeout=300)
		line = next((l for l in reversed(cls.proc.stdout.splitlines()) if l.startswith('{')), None)
		cls.out = json.loads(line) if line else None

	@classmethod
	def tearDownClass(cls):
		shutil.rmtree(cls.tmp, ignore_errors=True)

	def setUp(self):
		self.assertIsNotNone(self.out, self.proc.stderr[-3000:])

	def test_functional_cluster_definition_renamed(self):
		"""The cluster definition renamed to Cluster: the value's definition reference follows, without error."""
		self.assertEqual(self.out['cluster_definition'], '/Pkg/Cluster')
		self.assertEqual(self.out['errors'], [])

	def test_enumeration_literal_renamed(self):
		"""A literal of an enumeration parameter a configuration value uses is renamed, without error."""
		self.assertEqual(self.out['literals'], ['B', 'C'])
		self.assertEqual(self.out['errors'], [])


if __name__ == '__main__':
	unittest.main()
