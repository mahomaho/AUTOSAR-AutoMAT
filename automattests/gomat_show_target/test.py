"""GoMAT shows a target, as after a click on it in the validation list, with its row selected the way a click selects it.

The row of the target was selected in every column, but the focus stayed in the view clicked before, so the row was
drawn as an unfocused view's selection. The view showing the target's row now takes the focus: the tree for a row it
shows, the property view for a property row.

GoMAT's main window runs offscreen in a separate process (check_show.py), since importing GoMAT installs its model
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

_CHECK = os.path.join(os.path.dirname(__file__), 'check_show.py')


@unittest.skipUnless(importlib.util.find_spec('PySide6'), 'PySide6 is not installed')
class ShowTargetSuite(unittest.TestCase):
	"""Feature: the row of a shown target is selected in every column of a view that has the focus."""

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

	def setUp(self):
		self.assertIsNotNone(self.out, self.proc.stderr[-3000:])

	def test_tree_row_is_selected_in_the_focused_tree(self):
		"""With the focus in the property view, showing a data element selects its whole tree row and focuses the tree."""
		self.assertEqual(self.out['focus_before_tree_target'], 'properties')
		self.assertEqual(self.out['tree_target']['focus'], 'tree')
		self.assertEqual(self.out['tree_target']['selected_columns'], list(range(self.out['tree_target']['columns'])))

	def test_property_row_is_selected_in_the_focused_property_view(self):
		"""With the focus in the tree, showing a property selects its whole row in the property view and focuses that view."""
		self.assertEqual(self.out['property_target']['focus'], 'properties')
		self.assertEqual(self.out['property_target']['selected_columns'], list(range(self.out['property_target']['columns'])))


if __name__ == '__main__':
	unittest.main()
