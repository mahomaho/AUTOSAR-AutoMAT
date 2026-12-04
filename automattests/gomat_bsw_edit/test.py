"""GoMAT's BSW view edits ECUC configuration values through its property view.

The value of an add-info parameter is a documentation block. The property view offered a one-line editor for it,
and the typed text was written as if it were a simple value, which raised. With hex display on, a boolean showed as
0x0, since Python counts a boolean as an integer. And a container renamed in the property view left the property
view empty, since the BSW tree was not told to select the renamed container again.

GoMAT's main window runs offscreen in a separate process (check_bsw_edit.py), since importing GoMAT installs its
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

_CHECK = os.path.join(os.path.dirname(__file__), 'check_bsw_edit.py')


@unittest.skipUnless(importlib.util.find_spec('PySide6'), 'PySide6 is not installed')
class BswEditSuite(unittest.TestCase):
	"""Feature: ECUC configuration values are edited from GoMAT's BSW view and its property view."""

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

	def test_gomat_survives(self):
		"""The edits end with GoMAT still running and exiting normally."""
		self.assertEqual(self.proc.returncode, 0, self.proc.stderr[-3000:])

	def test_no_inline_editor(self):
		"""The add-info row has no one-line editor: its value is documentation."""
		self.assertEqual(self.out['inline_editor'], 'NoneType')

	def test_cancel_leaves_no_parameter(self):
		"""A double-click on the missing parameter cancelled in the dialog leaves the container as it was."""
		self.assertEqual(self.out['after_cancel'], ['EcucNumericalParamValue'])

	def test_ok_creates_the_parameter_with_its_text(self):
		"""Text typed in the dialog and OK creates the parameter, with the text as its value, in the model and in the saved file, which the schema accepts."""
		self.assertEqual(self.out['after_ok'], ['EcucNumericalParamValue', 'EcucAddInfoParamValue'])
		self.assertEqual(self.out['info_text'], 'Some info')
		self.assertEqual(self.out['saved_text'], ['Some info'])
		self.assertEqual(self.out['schema_errors'], [])

	def test_boolean_shows_as_boolean_in_hex_mode(self):
		"""With hex display on, a boolean parameter shows false, not 0x0."""
		self.assertEqual(self.out['flag_shown'], 'false')

	def test_renamed_container_stays_in_the_property_view(self):
		"""Target_0 renamed to Renamed in the property view is still shown there, with its parameters."""
		self.assertEqual(self.out['before_rename'], ['/Cfg/MCfg/Target_0', ['shortName', 'Id']])
		self.assertEqual(self.out['after_rename'], ['/Cfg/MCfg/Renamed', ['shortName', 'Id']])


if __name__ == '__main__':
	unittest.main()
