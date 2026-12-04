"""Editing a split-key contributor of a MERGED (multi-file) element, through
an editor without a specified file, recomputes the key and re-sorts -- and the
edit lands in every contributing file.

`Mike` is contributed from both data_a.xml and data_b.xml, so on load it is a
single logical sub-package with two XML contributors. `autosar.editor()` (no
file=) edits all contributors at once. Renaming it must update the SHORT-NAME
in both files, recompute the cached split key, and reposition the package so
the merged, split-keyed list stays sorted.
"""
import os
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

DATA_A = os.path.join(os.path.dirname(__file__), 'data_a.xml')
DATA_B = os.path.join(os.path.dirname(__file__), 'data_b.xml')


class SplitKeyResortMergedSuite(unittest.TestCase):
    """Feature: editing a split-key contributor of a MERGED (multi-file) element through a no-`file=` editor recomputes the split key, re-sorts the merged list, and writes the change into every contributing file."""

    def setUp(self):
        LoadFile(DATA_A)
        LoadFile(DATA_B)

    def tearDown(self):
        unloadallfiles()

    def _names(self):
        return [p.shortName.val() for p in autosar.Root.arPackage]

    def _caches(self):
        return [p._splitkey_cache for p in autosar.Root.arPackage]

    def _pkg(self, name):
        return next(p for p in autosar.Root.arPackage if p.shortName.val() == name)

    def _files(self, pkg):
        return sorted(os.path.basename(f) for f in pkg.file())

    def test_merged_element_lists_both_files(self):
        self.assertEqual(self._names(), ['Alpha', 'Mike', 'Zulu'])
        self.assertEqual(self._files(self._pkg('Mike')), ['data_a.xml', 'data_b.xml'])

    def test_edit_merged_contributor_recomputes_cache(self):
        autosar.editor().Root.arPackage['Mike'].shortName = 'Zzz'
        pkg = self._pkg('Zzz')
        self.assertIn('zzz', pkg._splitkey_cache)
        self.assertNotIn('mike', pkg._splitkey_cache)

    def test_edit_merged_contributor_resorts(self):
        # 'Mike' -> 'Zzz' moves the merged package from the middle to the end.
        autosar.editor().Root.arPackage['Mike'].shortName = 'Zzz'
        self.assertEqual(self._names(), ['Alpha', 'Zulu', 'Zzz'])
        self.assertEqual(self._caches(), sorted(self._caches()))

    def test_edit_merged_contributor_updates_all_files(self):
        autosar.editor().Root.arPackage['Mike'].shortName = 'Zzz'
        pkg = self._pkg('Zzz')
        # Still one merged element spanning both files, both renamed.
        self.assertEqual(self._files(pkg), ['data_a.xml', 'data_b.xml'])
        self.assertEqual([n.findtext_local('SHORT-NAME') for n in pkg._nodes()],
                         ['Zzz', 'Zzz'])


if __name__ == '__main__':
    unittest.main()
