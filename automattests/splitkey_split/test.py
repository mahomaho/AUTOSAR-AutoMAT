"""Editing a split-key contributor in ONE file of a merged element splits it.

`Mike` is contributed from both files, so on load it is a single merged
sub-package (two contributors). Editing its shortName through a file-pinned
editor -- `autosar.editor(fileA)` -- changes only file A's contributor. Its
split key no longer matches file B's, so the merge splits: file A's contributor
becomes a new element `Zzz`, while file B keeps `Mike`. Both are inserted in
split-key order, and the split survives a save/reload round-trip (file A holds
Zzz, file B holds Mike).

Previously the editor refused this (asserted "Use editor() without file="); it
now performs the split.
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


class SplitKeySplitSuite(unittest.TestCase):
    """Feature: editing a split-key contributor in ONE file of a merged element (file-pinned editor) splits the merge -- that file's contributor becomes a new element with the new key while the other files keep the original. Verified through a save/reload round-trip."""

    def setUp(self):
        # Copies so save()/edits never touch the shared fixtures.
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

    def test_premise_merged(self):
        self.assertEqual(self._names(), ['Alpha', 'Mike', 'Zulu'])
        self.assertEqual(self._files(self._pkg('Mike')), ['a.arxml', 'b.arxml'])

    def test_single_file_edit_splits_merge(self):
        autosar.editor(self.a).Root.arPackage['Mike'].shortName = 'Zzz'
        # Split-key order is maintained; the split-off element is inserted.
        self.assertEqual(self._names(), ['Alpha', 'Mike', 'Zulu', 'Zzz'])
        # 'Mike' now lives only in file B; 'Zzz' only in file A.
        self.assertEqual(self._files(self._pkg('Mike')), ['b.arxml'])
        self.assertEqual(self._files(self._pkg('Zzz')), ['a.arxml'])
        # Both are independently addressable by their (new) names.
        self.assertEqual(autosar.Root.Mike.shortName.val(), 'Mike')
        self.assertEqual(autosar.Root.Zzz.shortName.val(), 'Zzz')

    def test_split_persists_after_roundtrip(self):
        autosar.editor(self.a).Root.arPackage['Mike'].shortName = 'Zzz'
        autosar.editor().save()
        unloadallfiles()
        LoadFile(self.a)
        LoadFile(self.b)
        self.assertEqual(self._names(), ['Alpha', 'Mike', 'Zulu', 'Zzz'])
        self.assertEqual(self._files(self._pkg('Zzz')), ['a.arxml'])
        self.assertEqual(self._files(self._pkg('Mike')), ['b.arxml'])
        names_a = re.findall(r'<SHORT-NAME>(\w+)</SHORT-NAME>', open(self.a).read())
        names_b = re.findall(r'<SHORT-NAME>(\w+)</SHORT-NAME>', open(self.b).read())
        self.assertIn('Zzz', names_a)
        self.assertNotIn('Mike', names_a)
        self.assertIn('Mike', names_b)
        self.assertNotIn('Zzz', names_b)


if __name__ == '__main__':
    unittest.main()
