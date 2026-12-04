"""GoMAT shows values its views cannot read as numbers, and AutoMAT writes index entries as text.

An index entry was typed as an integer: one could not be written with text, and GoMAT, showing integers in hex as it
does by default, raised in its model when a script added one while the window was open, which crashed it. An array
size given as a formula of system constants raised the same way when the element was selected.

GoMAT's main window runs offscreen in a separate process (check_script_edit.py), since importing GoMAT installs its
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
_CHECK = os.path.join(HERE, 'check_script_edit.py')


@unittest.skipUnless(importlib.util.find_spec('PySide6'), 'PySide6 is not installed')
class ScriptEditSuite(unittest.TestCase):
	"""Feature: GoMAT stays up and shows the value when a script adds an index entry or an element's value is a formula."""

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

	def test_index_entry_added_by_a_script(self):
		"""With hex on, a paragraph holding emphasis and an index entry is added; the entry shows its text."""
		self.assertTrue(self.out['hex'])
		self.assertEqual(self.out['entries'], ['Timer', 'Alarm'])
		self.assertEqual(self.out['shown'], 'Alarm')

	def test_formula_shown_as_text(self):
		"""An array size of 2 times a system constant shows and opens in its editor as the formula's text."""
		self.assertEqual(self.out['array_size_shown'], '2*/Pkg/N')
		self.assertEqual(self.out['array_size_edited'], '2*/Pkg/N')


class IndexEntrySuite(unittest.TestCase):
	"""Feature: an index entry is text, read and written as such."""

	def setUp(self):
		unloadallfiles()
		self.tmp = tempfile.mkdtemp()
		self.data = os.path.join(self.tmp, 'data.xml')
		shutil.copy(os.path.join(HERE, 'data.xml'), self.data)
		LoadFile(self.data)

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.tmp, ignore_errors=True)

	def test_text_entry_added_and_saved(self):
		"""An entry with text is added after the one the file holds, and saved in the paragraph."""
		text = autosar.Pkg.desc.l2[0]
		text.editor().ie.append('Alarm')
		self.assertEqual([e.val() for e in text.ie], ['Timer', 'Alarm'])
		autosar.editor().save()
		with open(self.data, encoding='utf-8') as f:
			self.assertIn('<IE>Timer</IE> expiry<IE>Alarm</IE>', f.read())


if __name__ == '__main__':
	unittest.main()
