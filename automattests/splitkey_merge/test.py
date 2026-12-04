"""Changing a key so it matches a sibling in another file MERGES them.

Inverse of the single-file split. File A holds sub-package `A`, file B holds
sub-package `B` -- distinct keys, so on load they are two separate elements
(each in one file). Renaming `B` to `A` through the editor makes B's key match
A's; since the two live in DISJOINT files, they merge into a single `A` that
now spans both files (B's contributor is absorbed). The merge survives a
save/reload round-trip.

Renaming to a name already taken WITHIN the same file is still a real duplicate
and is refused.
"""
import os
import re
import shutil
import tempfile
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

DATA_A = os.path.join(os.path.dirname(__file__), 'data_a.xml')
DATA_B = os.path.join(os.path.dirname(__file__), 'data_b.xml')


class SplitKeyMergeSuite(unittest.TestCase):
    """Feature: changing an element's key so it matches a sibling in a DISJOINT file MERGES the two into one element spanning both files (inverse of the single-file split); a same-file duplicate is still refused. Verified through a save/reload round-trip."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.a = os.path.join(self.dir, 'a.arxml')
        self.b = os.path.join(self.dir, 'b.arxml')
        shutil.copyfile(DATA_A, self.a)
        shutil.copyfile(DATA_B, self.b)
        LoadFile(self.a)
        LoadFile(self.b)

    def tearDown(self):
        unloadallfiles()
        shutil.rmtree(self.dir, ignore_errors=True)

    def _names(self):
        return [p.shortName.val() for p in autosar.Root.arPackage]

    def _pkg(self, name):
        return next(p for p in autosar.Root.arPackage if p.shortName.val() == name)

    def _files(self, pkg):
        return sorted(os.path.basename(f) for f in pkg.file())

    def test_premise_two_separate_elements(self):
        self.assertEqual(self._names(), ['A', 'B'])
        self.assertEqual(self._files(self._pkg('A')), ['a.arxml'])
        self.assertEqual(self._files(self._pkg('B')), ['b.arxml'])

    def test_rename_to_disjoint_key_merges(self):
        autosar.editor().Root.arPackage['B'].shortName = 'A'
        # B is gone; a single 'A' now spans both files.
        self.assertEqual(self._names(), ['A'])
        self.assertEqual(self._files(self._pkg('A')), ['a.arxml', 'b.arxml'])
        self.assertEqual(autosar.Root.A.shortName.val(), 'A')

    def test_merge_persists_after_roundtrip(self):
        autosar.editor().Root.arPackage['B'].shortName = 'A'
        autosar.editor().save()
        unloadallfiles()
        LoadFile(self.a)
        LoadFile(self.b)
        self.assertEqual(self._names(), ['A'])
        self.assertEqual(self._files(self._pkg('A')), ['a.arxml', 'b.arxml'])
        # Both files now carry the A package under Root.
        names_a = re.findall(r'<SHORT-NAME>(\w+)</SHORT-NAME>', open(self.a).read())
        names_b = re.findall(r'<SHORT-NAME>(\w+)</SHORT-NAME>', open(self.b).read())
        self.assertIn('A', names_a)
        self.assertIn('A', names_b)
        self.assertNotIn('B', names_a + names_b)

    def test_rename_within_same_file_still_refused(self):
        # Create a second package 'C' in file A, then try to rename it to 'A'
        # (same file as the existing A) -- a genuine duplicate, must refuse.
        autosar.editor(self.a).Root.arPackage['C']
        with self.assertRaises(Exception):
            autosar.editor(self.a).Root.arPackage['C'].shortName = 'A'


if __name__ == '__main__':
    unittest.main()
