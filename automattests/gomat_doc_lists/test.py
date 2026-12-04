"""The list of a chapter is worked on in GoMAT's tree.

A list placed in a chapter, or in an item of such a list, showed as a value in the chapter's property view that could
neither be opened nor edited: its items could not be added or changed. The rich-text editor writes a list through the
documentation block holding it, and these have none.

GoMAT's main window runs offscreen in a separate process (check_doc_lists.py), since importing GoMAT installs its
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

_CHECK = os.path.join(os.path.dirname(__file__), 'check_doc_lists.py')


@unittest.skipUnless(importlib.util.find_spec('PySide6'), 'PySide6 is not installed')
class ChapterListSuite(unittest.TestCase):
	"""Feature: a chapter's list and its items are tree nodes; an item is added there and its paragraph written as rich text."""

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

	def test_list_and_item_in_tree(self):
		"""The chapter's property view has its paragraphs but not its list; the list and its item are rows of the tree."""
		self.assertIn('ps{2}', self.out['chapter_properties'])
		self.assertFalse([name for name in self.out['chapter_properties'] if name.startswith('lists')])
		self.assertTrue(self.out['list_in_tree'])
		self.assertTrue(self.out['item_in_tree'])

	def test_item_selected(self):
		"""Selecting the item shows its properties, without error."""
		self.assertEqual(self.out['item_shown'], '/P/S/C/list[0]/item[0]')
		self.assertEqual(self.out['errors'], [])

	def test_item_added_and_written(self):
		"""An item added through the list's add menu gets a paragraph written in the rich-text editor, saved in the list in its place in the chapter."""
		self.assertEqual(self.out['list_offers'], ['item', 'variationPoint'])
		self.assertTrue(self.out['written'])
		self.assertEqual(self.out['saved'], ['<L-1 L="EN">First</L-1>', '<LIST>', '<L-1 L="EN">One</L-1>', '<L-1 L="EN">Two</L-1>', '</LIST>', '<L-1 L="EN">Second</L-1>'])


if __name__ == '__main__':
	unittest.main()
