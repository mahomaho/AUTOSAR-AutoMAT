"""Editing a split-key contributor recomputes the key and re-sorts the list.

An unordered split-keyed collection (here AUTOSAR sub-packages, keyed by
SHORT-NAME) keeps its model list sorted by split key, with each element's
`_splitkey_cache` populated at parse time. When a contributor field (the
shortName) of an *existing* element is edited through the editor, the editor
must (1) recompute that element's cached split key and (2) reposition it so
the list stays sorted -- otherwise a later append/split-merge would bisect
against a stale key and mis-place or collide.
"""
import os
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

DATA = os.path.join(os.path.dirname(__file__), 'data.xml')


class SplitKeyResortSuite(unittest.TestCase):
    """Feature: editing a split-key contributor (a sub-package shortName) of an existing element recomputes its cached split key and repositions it so the unordered collection stays sorted (moves to back and to front)."""

    def setUp(self):
        LoadFile(DATA)

    def tearDown(self):
        unloadallfiles()

    def _names(self):
        return [p.shortName.val() for p in autosar.Root.arPackage]

    def _caches(self):
        return [p._splitkey_cache for p in autosar.Root.arPackage]

    def test_initial_order_sorted_by_key(self):
        self.assertEqual(self._names(), ['Alpha', 'Mike', 'Zulu'])
        self.assertEqual(self._caches(), sorted(self._caches()))

    def test_edit_contributor_recomputes_splitkey_cache(self):
        autosar.editor().Root.arPackage['Alpha'].shortName = 'Zzz'
        pkg = next(p for p in autosar.Root.arPackage if p.shortName.val() == 'Zzz')
        # Cache reflects the NEW key, not the stale 'alpha'.
        self.assertIn('zzz', pkg._splitkey_cache)
        self.assertNotIn('alpha', pkg._splitkey_cache)

    def test_edit_contributor_resorts_to_back(self):
        # 'Alpha' -> 'Zzz' must move it from the front to the end.
        autosar.editor().Root.arPackage['Alpha'].shortName = 'Zzz'
        self.assertEqual(self._names(), ['Mike', 'Zulu', 'Zzz'])
        # List order stays consistent with the (recomputed) cached keys.
        self.assertEqual(self._caches(), sorted(self._caches()))

    def test_edit_contributor_resorts_to_front(self):
        # 'Zulu' -> 'Aaa' must move it from the end to the front.
        autosar.editor().Root.arPackage['Zulu'].shortName = 'Aaa'
        self.assertEqual(self._names(), ['Aaa', 'Alpha', 'Mike'])
        self.assertEqual(self._caches(), sorted(self._caches()))


if __name__ == '__main__':
    unittest.main()
