"""Content the schema lets come in any order keeps the order of its file when saved.

Before a container is saved its children are put in schema order. Children of one unbounded choice, as the
paragraphs, lists and verbatims of a chapter or a list item, or the values and groups of a record layout group,
were sorted by element as well: editing a chapter moved its lists after all its paragraphs, and editing a record
layout group moved its values before its groups, which changes the layout of the data.
"""
import os
import re
import shutil
import tempfile
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles
from lxml import etree

HERE = os.path.dirname(__file__)
AR = '{http://autosar.org/schema/r4.0}'


class ContentOrderSuite(unittest.TestCase):
	"""Feature: an edit keeps the file order of content whose order the schema leaves free."""

	def setUp(self):
		unloadallfiles()
		self.tmp = tempfile.mkdtemp()
		self.data = os.path.join(self.tmp, 'chapter.xml')
		shutil.copy(os.path.join(HERE, 'chapter.xml'), self.data)
		LoadFile(self.data)

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.tmp, ignore_errors=True)

	def saved(self, tag):
		"""The saved file's first element `tag`, with the local names and texts of its element children."""
		autosar.editor().save()
		node = next(etree.parse(self.data).iter(AR + tag))
		return [(child.tag[len(AR):], ''.join(text.strip() for text in child.itertext())) for child in node]

	def test_chapter_edited(self):
		"""A chapter given a category keeps First, the list, Second, then its sub-chapter."""
		autosar.P.S.systemDocumentation[0].editor().category = 'X'
		self.assertEqual([tag for tag, _ in self.saved('CHAPTER')], ['SHORT-NAME', 'CATEGORY', 'P', 'LIST', 'P', 'CHAPTER'])

	def test_paragraph_appended(self):
		"""A paragraph appended to the chapter goes after its content, before its sub-chapter."""
		autosar.P.S.systemDocumentation[0].editor().p.append().l1.append('Third')
		self.assertEqual(self.saved('CHAPTER'), [('SHORT-NAME', 'C'), ('P', 'First'), ('LIST', 'ItemCodeAfter'), ('P', 'Second'), ('P', 'Third'), ('CHAPTER', 'Sub')])

	def test_list_item_edited(self):
		"""A list item edited keeps its paragraph, verbatim and paragraph in order."""
		autosar.P.S.systemDocumentation[0].list[0].item[0].p[1].editor().l1[0].set('Later')
		self.assertEqual(self.saved('ITEM'), [('P', 'Item'), ('VERBATIM', 'Code'), ('P', 'Later')])

	def test_record_layout_group_edited(self):
		"""A record layout group given a category keeps its group before its values."""
		autosar.P.RL.swRecordLayoutGroup.editor().category = 'X'
		self.assertEqual([text for tag, text in self.saved('SW-RECORD-LAYOUT-GROUP')[2:]], ['Axis', 'Values'])


if __name__ == '__main__':
	unittest.main()
