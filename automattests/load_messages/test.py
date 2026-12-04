"""Load errors of content split over files name each file with its own value.

When files hold the same element differently, the error listed only the set of files, so the one that differs could
not be told from those that agree. Each file is now given with the line and the value, or for a collection the number
of members, it holds there. a.arxml and b.arxml agree; c.arxml, loaded last, differs in a value, an array size, the
number of the options of an address method, and in the arguments of an entry and the context components of an
instance reference, which are ordered collections: these are given with their members per file.
"""
import os
import re
import unittest

from AutoMAT import autosar, LoadFile, complexbase
from AutoMAT.files import unloadallfiles

_DIR = os.path.dirname(__file__)
_FILES = ('a.arxml', 'b.arxml', 'c.arxml')


def _line(name, text):
	with open(os.path.join(_DIR, name), encoding='utf-8') as f:
		return next(i for i, line in enumerate(f, 1) if text in line)


class SplitMessageSuite(unittest.TestCase):
	"""Feature: a load error of split content lists every file holding it, with line and value or number of members."""

	@classmethod
	def setUpClass(cls):
		complexbase.clearLoadIssues()
		for name in _FILES:
			LoadFile(os.path.join(_DIR, name))
		cls.issues = complexbase.getLoadIssues()

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()
		complexbase.clearLoadIssues()

	def message(self, kind, path):
		found = [i.message for i in self.issues if i.kind == kind and i.path == path]
		self.assertEqual(len(found), 1, [(i.kind, i.path) for i in self.issues])
		return found[0]

	def assertFiles(self, message, entries):
		"""`message` lists `entries` (file, line, value) in order, each as file:line: value."""
		listed = '; [^;]*'.join(re.escape(f'{name}:{line}: {value}') for name, line, value in entries)
		self.assertRegex(message, r'(files|members|order): [^;]*' + listed + r'\. ')

	def test_value_per_file(self):
		"""A value the files differ in is given per file and line."""
		line = _line('a.arxml', 'FUNCTION-PROTOTYPE-EMITTER')
		message = self.message('split_different_content', '/P/Entry/functionPrototypeEmitter')
		self.assertFiles(message, [('a.arxml', line, "'Can.h'"), ('b.arxml', line, "'Can.h'"), ('c.arxml', line, "'Can_151_Linux.h'")])

	def test_mixed_content_per_file(self):
		"""Mixed content the files differ in, as an array size that may be a formula, is given per file as its xml."""
		message = self.message('split_different_content', '/P/Arr/El/arraySize')
		self.assertFiles(message, [(name, _line(name, 'ARRAY-SIZE'), f'<ARRAY-SIZE>{size}</ARRAY-SIZE>') for name, size in (('a.arxml', 1), ('b.arxml', 1), ('c.arxml', 2))])

	def test_members_per_file(self):
		"""A collection the files hold with different numbers of members gives the number per file, and the file whose members are left out."""
		message = self.message('collection_member_mismatch', '/P/Addr')
		self.assertFiles(message, [(name, _line(name, '<OPTIONS>'), count) for name, count in (('a.arxml', '2'), ('b.arxml', '2'), ('c.arxml', '1'))])
		self.assertRegex(message, r'The members in \S*c\.arxml will be ignored\.$')

	def test_ordered_members_per_file(self):
		"""An ordered collection, as the arguments of an entry, gives its members per file by name, and the number of them."""
		message = self.message('ordered_collection_member_mismatch', '/P/Entry')
		self.assertFiles(message, [(name, _line(name, '<ARGUMENTS>'), members) for name, members in (('a.arxml', 'Arg1, Arg2 (2)'), ('b.arxml', 'Arg1, Arg2 (2)'), ('c.arxml', 'Arg1 (1)'))])
		self.assertRegex(message, r'The members in \S*c\.arxml will be ignored\.$')

	def test_members_without_group_per_file(self):
		"""An ordered collection whose members stand directly in their container, as the context components of an instance reference, gives the line of its first member and the members, by their reference, per file.

		Where the schema splits the instance references of the mapping (R26-11), all their references key them, so the reference in c.arxml, with another context, is a mapping of its own instead."""
		component = autosar.P.Sys.Map.SwcMap.component
		if 'CONTEXT-COMPONENT-REF*' in component._element._splitkey:
			self.assertFalse([i for i in self.issues if i.path and i.path.startswith('/P/Sys/Map/SwcMap')])
			self.assertEqual(sorted([r.text for r in c._node().iterchildren() if r.local_name == 'CONTEXT-COMPONENT-REF'] for c in component), [['/P/Comp/Outer'], ['/P/Comp/Outer', '/P/Comp/Inner']])
			return
		message = self.message('ordered_collection_member_mismatch', '/P/Sys/Map/SwcMap/component[0]')
		outer_inner = '/P/Comp/Outer, /P/Comp/Inner (2)'
		self.assertFiles(message, [('a.arxml', _line('a.arxml', 'CONTEXT-COMPONENT-REF'), outer_inner), ('b.arxml', _line('b.arxml', 'CONTEXT-COMPONENT-REF'), outer_inner), ('c.arxml', _line('c.arxml', 'CONTEXT-COMPONENT-REF'), '/P/Comp/Outer (1)')])
		self.assertRegex(message, r'The members in \S*c\.arxml will be ignored\.$')


if __name__ == '__main__':
	unittest.main()
