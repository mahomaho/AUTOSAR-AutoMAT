"""XML comments survive a load -> modify -> save cycle.

ARXML files carry human-written comments (documentation, review notes,
generator markers). Loading a file, editing a value and saving must keep
every comment. Comments anchor to the element that follows them: the
save-time schema-order sort moves a comment together with its next element
sibling, and trailing comments (no following element) stay last in their
parent. Comments never enter the model -- they live only in the XML tree.
"""
import os
import shutil
import tempfile
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

CONTENT = '''<?xml version="1.0" encoding="utf-8"?>
<!-- doc level comment -->
<AUTOSAR xmlns="http://autosar.org/schema/r4.0">
  <AR-PACKAGES>
    <!-- before package Q -->
    <AR-PACKAGE>
      <SHORT-NAME>Q</SHORT-NAME>
    </AR-PACKAGE>
    <!-- before package P -->
    <AR-PACKAGE>
      <SHORT-NAME>P</SHORT-NAME>
      <!-- before elements -->
      <ELEMENTS>
        <ECUC-MODULE-CONFIGURATION-VALUES>
          <SHORT-NAME>Cfg</SHORT-NAME>
        </ECUC-MODULE-CONFIGURATION-VALUES>
      </ELEMENTS>
      <!-- trailing inside package P -->
    </AR-PACKAGE>
  </AR-PACKAGES>
</AUTOSAR>
'''

ALL_COMMENTS = (
	'<!-- doc level comment -->',
	'<!-- before package Q -->',
	'<!-- before package P -->',
	'<!-- before elements -->',
	'<!-- trailing inside package P -->',
)


class XmlCommentsKeptSuite(unittest.TestCase):

	def setUp(self):
		self.dir = tempfile.mkdtemp()
		self.path = os.path.join(self.dir, 'commented.arxml')
		with open(self.path, 'w', encoding='utf-8') as f:
			f.write(CONTENT)

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.dir, ignore_errors=True)

	def test_comments_kept_after_modify_and_save(self):
		LoadFile(self.path)
		# Modify the file so save() rewrites it. The new CATEGORY lands
		# between SHORT-NAME and ELEMENTS in schema order, so the sort that
		# runs on save actually reorders P's children.
		autosar.editor(self.path).arPackage['P'].category = 'X'
		autosar.editor().save()

		with open(self.path, encoding='utf-8') as f:
			saved = f.read()
		for comment in ALL_COMMENTS:
			self.assertIn(comment, saved, f'{comment} was lost on save')
		self.assertIn('<CATEGORY>X</CATEGORY>', saved)

		# Anchoring: a comment stays with the element that follows it.
		self.assertLess(saved.index('<!-- doc level comment -->'),
				saved.index('<AUTOSAR'))
		# The packages group is unordered-splitkey-sorted (P before Q), so
		# both package comments must have travelled with their packages.
		self.assertLess(saved.index('<!-- before package P -->'),
				saved.index('<SHORT-NAME>P</SHORT-NAME>'))
		self.assertLess(saved.index('<SHORT-NAME>P</SHORT-NAME>'),
				saved.index('<!-- before package Q -->'))
		self.assertLess(saved.index('<!-- before package Q -->'),
				saved.index('<SHORT-NAME>Q</SHORT-NAME>'))
		# 'before elements' anchors to ELEMENTS, so the inserted CATEGORY
		# comes before it.
		self.assertLess(saved.index('<CATEGORY>X</CATEGORY>'),
				saved.index('<!-- before elements -->'))
		self.assertLess(saved.index('<!-- before elements -->'),
				saved.index('<ELEMENTS>'))

		# The saved file still loads, with the edit and model intact.
		unloadallfiles()
		LoadFile(self.path)
		pkg = autosar.arPackage['P']
		self.assertEqual(pkg.category.val(), 'X')
		self.assertEqual(pkg.element['Cfg'].shortName.val(), 'Cfg')

	def test_comments_survive_repeated_save(self):
		# A second modify+save round-trip must not duplicate or drop comments.
		LoadFile(self.path)
		autosar.editor(self.path).arPackage['P'].category = 'X'
		autosar.editor().save()
		unloadallfiles()

		LoadFile(self.path)
		autosar.editor(self.path).arPackage['P'].category = 'Y'
		autosar.editor().save()
		with open(self.path, encoding='utf-8') as f:
			saved = f.read()
		for comment in ALL_COMMENTS:
			self.assertEqual(saved.count(comment), 1,
					f'{comment} count changed across save cycles')


if __name__ == '__main__':
	unittest.main()
