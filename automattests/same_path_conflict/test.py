"""Same-path conflict suite: two files give the ports of one SWC a P-PORT and an R-PORT with the same shortName.

AutoMAT keeps the port loaded first and ignores the later one with a `same_path_conflict` issue, since it has no
variation points. The conflict arises while the second file merges into an already loaded SWC, so the rejected port
must be taken out of the port list it was just inserted in without disturbing the ports around it.
"""
import os
import unittest

from AutoMAT import autosar, autosar_r4p0, LoadFile, complexbase
from AutoMAT.files import unloadallfiles

DATA1 = os.path.join(os.path.dirname(__file__), 'data1.xml')
DATA2 = os.path.join(os.path.dirname(__file__), 'data2.xml')


class SamePathConflictSuite(unittest.TestCase):
	"""Feature: a container whose path is already taken by a container loaded earlier is ignored with a warning, and the merge of the rest of its file goes on."""

	@classmethod
	def setUpClass(cls):
		del complexbase._load_issues[:]
		LoadFile(DATA1)
		LoadFile(DATA2)
		cls.swc = autosar.ConflictPkg.Tester

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	def test_first_loaded_port_is_kept(self):
		"""The P-PORT Acc from data1 stays the port at /ConflictPkg/Tester/Acc."""
		acc = self.swc.Acc
		self.assertIsInstance(acc, autosar_r4p0.Group.PPortPrototype)
		self.assertIs(complexbase._byPath['/ConflictPkg/Tester/Acc'], acc)

	def test_conflicting_port_is_ignored(self):
		"""The R-PORT Acc from data2 is not in the port list, while the other ports of both files are."""
		names = [(type(p).__name__, p.shortName.val()) for p in self.swc.port]
		self.assertEqual(names, [('PPortPrototype', 'Acc'), ('RPortPrototype', 'In'), ('PPortPrototype', 'Out')])

	def test_conflict_is_reported(self):
		"""The ignored port is reported as a same_path_conflict issue naming its file and line."""
		issues = [i for i in complexbase._load_issues if i.kind == 'same_path_conflict']
		self.assertEqual([(i.path, os.path.basename(i.file), i.line) for i in issues], [('/ConflictPkg/Tester/Acc', 'data2.xml', 10)])
