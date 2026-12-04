"""GoMAT offers one alternative of a schema choice only.

A choice of the schema allows one of its alternatives: a compu scale has a constant or rational coefficients, a
constant one of V, VF and VT. GoMAT offered every alternative to add or edit, so files it saved broke the schema. And
a reference cannot be added empty, it is set by choosing its target: it is not offered to add.

GoMAT's main window runs offscreen in a separate process (check_choice.py), since importing GoMAT installs its model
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

_CHECK = os.path.join(os.path.dirname(__file__), 'check_choice.py')


@unittest.skipUnless(importlib.util.find_spec('PySide6'), 'PySide6 is not installed')
class SchemaChoiceSuite(unittest.TestCase):
	"""Feature: once a container holds one alternative of a schema choice, GoMAT offers none of the others."""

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

	def test_other_alternative_is_not_offered_to_add(self):
		"""A scale with a constant offers no rational coefficients, from its menu nor on their own row."""
		self.assertNotIn('compuRationalCoeffs', self.out['scale_with_const_adds'])
		self.assertIsNone(self.out['coeffs_row_adds'])

	def test_every_alternative_is_offered_before_one_is_there(self):
		"""A scale with neither offers both."""
		self.assertIn('compuConst', self.out['empty_scale_adds'])
		self.assertIn('compuRationalCoeffs', self.out['empty_scale_adds'])

	def test_other_values_are_not_edited_beside_the_one(self):
		"""A constant holding V keeps V editable, and VF and VT read only."""
		self.assertEqual(self.out['const_editable'], {'v': True, 'vf': False, 'vt': False})

	def test_references_are_not_offered_to_add(self):
		"""Dependency arguments offer the variable and parameter references to add, which are containers, not the references to an MC data instance, which need a target."""
		self.assertEqual(self.out['args_adds'], ['arParameter', 'autosarVariable'])


if __name__ == '__main__':
	unittest.main()
