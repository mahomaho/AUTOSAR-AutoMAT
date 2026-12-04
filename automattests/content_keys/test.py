"""Members of a list are identified the way the AUTOSAR split key rules give, and by their content where they have no identity.

A list whose split key names only its role (TPS_GST_00416) holds members without an identity of their own. AutoMAT
identifies them by their content: members equal in two files merge, others are kept. Members that do have an identity
are identified by it instead of their content: a short label (with the variation point), and an instance reference by
all its references, the repeated context references too, which an earlier key left out.

data1.arxml and data2.arxml both hold the build action input X, the assignment of Swc with context Outer and the
emulation support E1. data2.arxml also holds the input Y, the assignment of Swc with the contexts Outer and Inner, and
the emulation support E2.
"""
import os
import shutil
import tempfile
import unittest

from AutoMAT import autosar, LoadFile, complexbase
from AutoMAT.files import unloadallfiles

_DIR = os.path.dirname(__file__)


def _files(member):
	return sorted(os.path.basename(str(f)) for f in member.file())


class ContentKeySuite(unittest.TestCase):
	"""Feature: list members merge across files by their identity, or by their content where they have none."""

	def setUp(self):
		self.tmp = tempfile.mkdtemp()
		self.paths = []
		for name in ('data1.arxml', 'data2.arxml'):
			path = os.path.join(self.tmp, name)
			shutil.copy(os.path.join(_DIR, name), path)
			self.paths.append(path)
		complexbase.clearLoadIssues()
		for path in self.paths:
			LoadFile(path)

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.tmp, ignore_errors=True)

	def test_no_load_issues(self):
		self.assertEqual([(i.kind, i.path) for i in complexbase.getLoadIssues()], [])

	def test_members_without_identity_merge_by_content(self):
		"""The input X, equal in both files, is one member; Y is a member of its own."""
		inputs = autosar.P.M.buildAction['A'].inputData
		self.assertTrue(inputs._element._contentKey)
		self.assertEqual(sorted((m.category.val(), _files(m)) for m in inputs), [('X', ['data1.arxml', 'data2.arxml']), ('Y', ['data2.arxml'])])

	def test_equal_new_members_are_created(self):
		"""Two new inputs are equal, empty, and both are kept, also after a reload: a content key is no identity to refuse them by."""
		action = autosar.editor().P.M.buildAction['A']
		action.inputData.BuildActionIoElement.append()
		action.inputData.BuildActionIoElement.append()
		self.assertEqual(len(autosar.P.M.buildAction['A'].inputData), 4)
		autosar.editor().save()
		unloadallfiles()
		for path in self.paths:
			LoadFile(path)
		self.assertEqual(len(autosar.P.M.buildAction['A'].inputData), 4)

	def test_instance_refs_keyed_by_all_their_references(self):
		"""The assignments with the context Outer merge; the one also through Inner is another member."""
		assignments = autosar.P.Cl.swComponentAssignment
		self.assertIn('SW-COMPONENT-IREF/CONTEXT-COMPONENT-REF*', assignments._element._splitkey)
		contexts = sorted(([r.text for r in m.swComponent._node().iterchildren() if r.local_name == 'CONTEXT-COMPONENT-REF'], _files(m)) for m in assignments)
		self.assertEqual(contexts, [(['/P/Comp/Outer'], ['data1.arxml', 'data2.arxml']), (['/P/Comp/Outer', '/P/Comp/Inner'], ['data2.arxml'])])

	def test_members_with_a_label_keyed_by_it(self):
		"""Emulation supports are identified by their short label and variation point, not their content."""
		supports = autosar.P.Impl.mcSupport.emulationSupport
		self.assertEqual(supports._element._splitkey, ('SHORT-LABEL', 'VARIATION-POINT/SHORT-LABEL'))
		self.assertFalse(supports._element._contentKey)
		self.assertEqual(sorted((m.shortLabel.val(), _files(m)) for m in supports), [('E1', ['data1.arxml', 'data2.arxml']), ('E2', ['data2.arxml'])])


if __name__ == '__main__':
	unittest.main()
