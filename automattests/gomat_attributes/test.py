"""Attributes are set and removed through GoMAT's attributes menu and AutoMAT's editor.

The menu's fields took any text: a timestamp the schema does not allow raised inside the menu and was lost without a
word. Removing an attribute raised, since AutoMAT's editor removed elements only.

GoMAT's main window runs offscreen in a separate process (check_attributes.py), since importing GoMAT installs its
model hooks for the whole process.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

HERE = os.path.dirname(__file__)
_CHECK = os.path.join(HERE, 'check_attributes.py')


@unittest.skipUnless(importlib.util.find_spec('PySide6'), 'PySide6 is not installed')
class AttributeMenuSuite(unittest.TestCase):
	"""Feature: the attributes menu takes only values the schema allows, reports one AutoMAT refuses, and removes an attribute left empty."""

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

	def test_timestamp_field_takes_schema_values_only(self):
		"""The timestamp field shows the schema's pattern; Enter on an unfinished date-time is not taken, on a complete one it is."""
		self.assertIn('[0-9]{4}', self.out['timestamp_tooltip'])
		self.assertIsNone(self.out['timestamp_after_invalid'])
		self.assertEqual(self.out['timestamp_after_valid'], '2024-01-01T10:00:00Z')

	def test_refused_value_is_reported(self):
		"""A value AutoMAT refuses leaves the attribute as it was and is reported as a failed edit, not raised."""
		self.assertEqual(self.out['timestamp_after_refused'], '2024-01-01T10:00:00Z')
		self.assertEqual(len(self.out['messages']), 1)
		self.assertTrue(self.out['messages'][0].startswith('Edit failed: "yesterday"'), self.out['messages'])
		self.assertEqual(self.out['errors'], [])

	def test_enumeration_attribute_of_a_property_value(self):
		"""The binding time of a property's value is chosen from its literals, saved, and removed by choosing the empty entry."""
		self.assertEqual(self.out['binding_times'][0], '')
		self.assertIn('codeGenerationTime', self.out['binding_times'])
		self.assertEqual(self.out['binding_time'], 'codeGenerationTime')
		self.assertEqual(self.out['saved_is_service'], '<IS-SERVICE BINDING-TIME="CODE-GENERATION-TIME">true</IS-SERVICE>')
		self.assertIsNone(self.out['binding_time_cleared'])


class AttributeRemoveSuite(unittest.TestCase):
	"""Feature: AutoMAT's editor removes an optional attribute, set to None or deleted, and refuses to remove a required one."""

	def setUp(self):
		unloadallfiles()
		self.tmp = tempfile.mkdtemp()
		self.data = os.path.join(self.tmp, 'data.xml')
		shutil.copy(os.path.join(HERE, 'data.xml'), self.data)
		LoadFile(self.data)

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.tmp, ignore_errors=True)

	def saved(self):
		autosar.editor().save()
		with open(self.data, encoding='utf-8') as f:
			return f.read()

	def test_optional_attribute_removed(self):
		"""A binding time set and then set to None is gone from the saved file."""
		interface = autosar.Pkg.If
		interface.isService.editor().bindingTime = 'codeGenerationTime'
		self.assertIn('<IS-SERVICE BINDING-TIME="CODE-GENERATION-TIME">', self.saved())
		interface.isService.editor().bindingTime = None
		self.assertFalse(interface.isService.bindingTime)
		self.assertIn('<IS-SERVICE>true</IS-SERVICE>', self.saved())

	def test_attribute_deleted(self):
		"""del on the editor removes an attribute too, and removing one that is not there changes nothing."""
		package = autosar.Pkg
		package.editor().timestamp = '2024-01-01'
		del package.editor().timestamp
		self.assertFalse(package.timestamp)
		del package.editor().timestamp
		self.assertNotIn(' T="', self.saved())

	def test_required_attribute_kept(self):
		"""The language of a long name is required (R25-11): removing it is refused and it stays."""
		from AutoMAT.autosar_r4p0 import LLongName
		if not any(a._xmlname == 'L' and a._required for a in LLongName._attribs):
			self.skipTest('the schema requires no language (from R26-11 on)')
		package = autosar.Pkg
		package.editor().longName.l4.append('Name').l = 'en'
		long_name = package.longName.l4[0]
		with self.assertRaises(AssertionError):
			long_name.editor().l = None
		self.assertEqual(long_name.l.name, 'en')


if __name__ == '__main__':
	unittest.main()
