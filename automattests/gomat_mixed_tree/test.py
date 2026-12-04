"""GoMAT's tree shows mixed content as its children in file order and reorders them in place.

A HW-PIN-GROUP-CONTENT row expands to its HW-PIN and HW-PIN-GROUP children in file order, each labelled with
its position and role. Inserting, moving and dropping a child reorders the model and every file holding the
content, and the tree is told about each change. A value array is a container whose entries stay editable, and
in the main window mixed content is a tree row whose entries are added from its context menu.

The tree model runs in a separate process (check_tree.py), since importing GoMAT installs its model hooks for
the whole process.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

_CHECK = os.path.join(os.path.dirname(__file__), 'check_tree.py')


@unittest.skipUnless(importlib.util.find_spec('PySide6'), 'PySide6 is not installed')
class MixedTreeSuite(unittest.TestCase):
	"""Feature: GoMAT shows, inserts, moves and drops the children of mixed content in file order."""

	@classmethod
	def setUpClass(cls):
		cls.tmp = tempfile.mkdtemp()
		cls.out = _runCheck(_CHECK, cls.tmp)

	@classmethod
	def tearDownClass(cls):
		shutil.rmtree(cls.tmp, ignore_errors=True)

	def test_content_row_expands_to_children_in_file_order(self):
		"""The content row is expandable and its rows are its children in file order, with position and role."""
		self.assertTrue(self.out['content_expandable'])
		self.assertEqual(self.out['labels'], ['hwPin[0]: P1', 'hwPinGroup[1]: Sub', 'hwPin[2]: P2'])

	def test_content_row_is_a_container_row(self):
		"""The content row has no value, like any container row, so the tree shows it, and it is not editable as a value."""
		self.assertIsNone(self.out['content_value'])
		self.assertFalse(self.out['content_editable'])

	def test_rows_lead_back_to_their_parent(self):
		"""Every row below the content leads back to its parent row and to a model object, before and after edits."""
		self.assertEqual(self.out['roundtrip_failures'], 0)
		self.assertEqual(self.out['roundtrip_failures_after_edits'], 0)
		self.assertTrue(self.out['p2_row_is_p2'])

	def test_every_role_can_be_added_and_inserted(self):
		"""The content offers each of its roles to add, and a child offers each role to insert next to it."""
		self.assertEqual(self.out['content_add_list'], {'hwPin': None, 'hwPinGroup': None})
		self.assertEqual(self.out['insert_roles'], ['hwPin', 'hwPinGroup'])

	def test_move_up_reorders_and_moves_the_row(self):
		"""Moving P2 up swaps it with Sub, and the tree gets a row move from row 2 to before row 1."""
		self.assertEqual(self.out['after_move_up'], ['P1', 'P2', 'Sub'])
		self.assertEqual(self.out['move_signal'], [2, 2, 1])

	def test_insert_before_adds_a_row_at_that_place(self):
		"""Inserting a pin group before P1 puts the new group first, and the tree gets the inserted row."""
		self.assertEqual(self.out['after_insert_before_p1'], ['HwPinGroup_0', 'P1', 'P2', 'Sub'])
		self.assertIsNotNone(self.out['insert_signal'])

	def test_drop_reorders_within_the_content_only(self):
		"""A child dropped at row 0 moves first, one dropped onto the content moves last; a drop elsewhere is refused."""
		self.assertTrue(self.out['can_drop_in_content'])
		self.assertFalse(self.out['can_drop_elsewhere'])
		self.assertEqual(self.out['after_drop_first'], ['Sub', 'HwPinGroup_0', 'P1', 'P2'])
		self.assertEqual(self.out['after_drop_on_content'], ['HwPinGroup_0', 'P1', 'P2', 'Sub'])
		self.assertEqual(self.out['labels_after_edits'], ['hwPinGroup[0]: HwPinGroup_0', 'hwPin[1]: P1', 'hwPin[2]: P2', 'hwPinGroup[3]: Sub'])

	def test_add_from_the_menu_lands_last_in_every_file(self):
		"""'add > hwPin' on the content row appends a pin as the last row and to both files, although a target file is selected."""
		self.assertEqual(self.out['rows_before_and_after_add'], [4, 5])
		self.assertEqual(self.out['after_add_role'], ['HwPinGroup', 'HwPin', 'HwPin', 'HwPinGroup', 'HwPin'])
		self.assertEqual(self.out['add_signal'], [4, 4])
		tags = ['HW-PIN-GROUP', 'HW-PIN', 'HW-PIN', 'HW-PIN-GROUP', 'HW-PIN']
		self.assertEqual(self.out['xml_after_add'], {'data1.xml': tags, 'data2.xml': tags})

	def test_value_edit_of_a_child_reaches_every_file(self):
		"""A pin number edited in the tree with a target file selected is written into both files."""
		self.assertEqual(self.out['p2_pin_numbers'], {'data1.xml': '5', 'data2.xml': '5'})

	def test_delete_from_the_tree_removes_the_row_and_both_copies(self):
		"""Deleting P1's row removes that row and P1 from both files; the other rows keep their order."""
		self.assertEqual(self.out['p1_row_before_delete'], 1)
		self.assertEqual(self.out['delete_signal'], [1, 1])
		self.assertEqual(self.out['after_delete'], ['HwPinGroup_0', 'P2', 'Sub', 'HwPin_0'])
		names = ['HwPinGroup_0', 'P2', 'Sub', 'HwPin_0']
		self.assertEqual(self.out['xml_after_delete'], {'data1.xml': names, 'data2.xml': names})
		self.assertEqual(self.out['roundtrip_failures_after_add_delete'], 0)

	def test_edits_keep_both_files_merging(self):
		"""After all the edits and a save, both files still hold the same content: they reload without issue in the new order."""
		self.assertEqual(self.out['reload_issues'], [])
		self.assertEqual(self.out['reload_order'], ['HwPinGroup_0', 'P2', 'Sub', 'HwPin_0'])

	def test_value_array_is_edited_through_its_entries(self):
		"""A value array is mixed content like any other: a container row, not edited as a whole value, whose entries
		are rows by role, each edited in place."""
		self.assertIsNone(self.out['array_value'])
		self.assertFalse(self.out['array_row_editable'])
		self.assertEqual(self.out['array_rows'], [['v[0]', '3'], ['vf[1]', '1'], ['v[2]', '2']])
		self.assertTrue(self.out['array_entry_editable'])
		self.assertEqual(self.out['array_after_edit'], [7, 1, 2])


def _runCheck(script, tmp):
	"""Runs `script` in its own process and returns the JSON it printed last."""
	env = dict(os.environ, QT_QPA_PLATFORM='offscreen')
	proc = subprocess.run([sys.executable, script, tmp], capture_output=True, text=True, env=env, timeout=300)
	line = next((l for l in reversed(proc.stdout.splitlines()) if l.startswith('{')), None)
	if line is None:
		raise AssertionError(f'{os.path.basename(script)} failed:\n{proc.stdout}\n{proc.stderr}')
	return json.loads(line)


@unittest.skipUnless(importlib.util.find_spec('PySide6'), 'PySide6 is not installed')
class MixedWindowSuite(unittest.TestCase):
	"""Feature: in GoMAT's main window, mixed content is a tree container whose children are added from its context menu."""

	@classmethod
	def setUpClass(cls):
		cls.tmp = tempfile.mkdtemp()
		cls.out = _runCheck(os.path.join(os.path.dirname(__file__), 'check_window.py'), cls.tmp)

	@classmethod
	def tearDownClass(cls):
		shutil.rmtree(cls.tmp, ignore_errors=True)

	def test_structural_content_is_a_tree_row_with_its_children(self):
		"""The pin group content shows in the tree, with its children in file order and insert and move on a child's menu."""
		self.assertTrue(self.out['content_in_tree'])
		self.assertEqual(self.out['content_tree_children'], ['hwPin[0]: P1', 'hwPinGroup[1]: Sub', 'hwPin[2]: P2'])
		menu = self.out['pin_menu']
		self.assertEqual(menu['insert before'], ['hwPin', 'hwPinGroup'])
		self.assertEqual(menu['insert after'], ['hwPin', 'hwPinGroup'])
		self.assertIn('move up', menu)
		self.assertIn('move down', menu)

	def test_value_array_is_one_list_in_the_tree(self):
		"""SW-VALUES-PHYS shows in the tree with all its entries below it in file order; selecting an entry shows its value alone in the property view."""
		self.assertTrue(self.out['array_in_tree'])
		self.assertEqual(self.out['array_tree_children'], ['v[0]', 'vf[1]', 'v[2]'])
		self.assertEqual(self.out['value_property_rows'], [['v', '3']])

	def test_edit_in_the_content_keeps_its_values_listed(self):
		"""A value edited among the values of its array: the property view keeps listing them all, with the new value."""
		self.assertEqual(self.out['array_rows_after_edit'], [['v[0]', '3'], ['vf[1]', '4'], ['v[2]', '2']])
		self.assertEqual(self.out['array_property_rows'], [['v[0]', '3'], ['vf[1]', '1'], ['v[2]', '2']])

	def test_value_group_is_part_of_the_one_list(self):
		"""V, VG, V show as v[0], vg[1], v[2]; the group lists its own children the same way, with no list of its own per role."""
		self.assertEqual(self.out['grouped_tree_children'], ['v[0]', 'vg[1]', 'v[2]'])
		self.assertEqual(self.out['group_tree_children'], ['vtf[0]'])
		self.assertEqual(self.out['grouped_value_property_rows'], [['v', '123']])
		self.assertEqual(self.out['vtf_property_rows'], [['vf', '1'], ['vt', '-']])

	def test_missing_value_array_is_offered_as_a_container(self):
		"""A value container without SW-VALUES-PHYS shows the missing array in the tree, not among its properties, and offers to add it."""
		self.assertTrue(self.out['missing_in_tree'])
		self.assertEqual(self.out['container_property_rows'], ['unit', 'unitDisplayName'])
		self.assertIn('swValuesPhys', self.out['container_menu']['add'])

	def test_created_value_array_offers_every_entry_role(self):
		"""A created SW-VALUES-PHYS is a tree row whose menu adds each kind of entry."""
		self.assertTrue(self.out['created_in_tree'])
		self.assertEqual(self.out['created_menu']['add'], ['v', 'vf', 'vg', 'vt', 'vtf'])

	def test_added_entries_are_valid_and_survive_a_reload(self):
		"""Numerical entries are created valid, so they are kept, show as rows of the array with their value in the property view, and reload unchanged."""
		self.assertEqual(self.out['created_entries'], [['Numerical', '5'], ['NumericalValueVariationPoint', '0']])
		self.assertEqual(self.out['created_tree_children'], ['v[0]', 'vf[1]'])
		self.assertEqual(self.out['created_property_rows'], [['v', '5']])
		self.assertEqual(self.out['reload_issues'], [])
		self.assertEqual(self.out['reloaded_values'], [5, 0])


if __name__ == '__main__':
	unittest.main()
