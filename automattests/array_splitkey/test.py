"""Ordered arrays: members are identified by position, never by a key or a minted label.

`ArrayValueSpecification.element` is an ordered (positional) aggregation over
complex value-spec types. An ordered collection cannot be split over files
(constr_2547), so it has no split key, even where the schema gives one (Part 1).

The loader keeps every member in document order, so the editor mints no
identity label for a created member of an ordered collection (Part 2 is for
unordered collections only, see autosplitkey).

Regression, twice over. First, an array of value specs with repeated values
(e.g. [0, 3, 0, 3]) was truncated on reload, so the editor started minting a
unique SHORT-LABEL per created member. Then the minting itself became the
problem: the label went into every ordered collection the editor filled (a
CompuMethod's 25,000 COMPU-SCALEs from a DBC value table each got a
"CompuScale_N"), and finding a free label scanned the siblings and counted up
from zero on every append, so filling such a collection was quadratic (that
import took eight minutes). Now repeated members survive the round-trip
because the loader keeps them, with nothing minted and nothing reported.
"""
import os
import shutil
import tempfile
import unittest

from AutoMAT import autosar, complexbase, LoadFile
from AutoMAT.autosar_r4p0 import Group
from AutoMAT.files import unloadallfiles

DATA = os.path.join(os.path.dirname(__file__), 'data.xml')


class ArraySplitKeySuite(unittest.TestCase):
    """Feature: ordered arrays (`ArrayValueSpecification.element`) have no split key; the editor leaves the identity fields of a created member empty, and repeated/anonymous entries survive a save/reload by position."""

    def setUp(self):
        # Work on a copy so appends never mutate the shared fixture.
        fd, self.path = tempfile.mkstemp(suffix='.arxml')
        os.close(fd)
        shutil.copyfile(DATA, self.path)
        LoadFile(self.path)

    def tearDown(self):
        unloadallfiles()
        os.unlink(self.path)

    def _array(self):
        return autosar.editor().Pkg.C.valueSpec[0]

    def _append(self, values):
        arr = self._array()
        for v in values:
            e = arr.element.NumericalValueSpecification.append()
            e.value = v

    # ---- Part 1: an ordered collection has no split key -------------------

    def test_ordered_collection_has_no_splitkey(self):
        self.assertTrue(Group.ArrayValueSpecification.element._isOrdered)
        self.assertEqual(Group.ArrayValueSpecification.element._splitkey, ())

    # ---- Part 2: creation mints nothing; nothing is merged ----------------

    def test_repeated_values_all_survive(self):
        self._append([0, 3, 0, 3])
        specs = autosar.Pkg.C.valueSpec[0].element
        self.assertEqual(len(specs), 4)
        self.assertEqual([s.value.val() for s in specs], [0, 3, 0, 3])

    def test_created_elements_carry_no_label(self):
        self._append([0, 3, 0, 3])
        specs = list(autosar.Pkg.C.valueSpec[0].element)
        self.assertEqual(len(specs), 4)
        for s in specs:
            self.assertFalse(s.shortLabel, f'{s} got a minted SHORT-LABEL')
            self.assertFalse(s.variationPoint, f'{s} got a minted VARIATION-POINT')
        self.assertNotIn(b'SHORT-LABEL', autosar.Pkg.C.valueSpec[0]._node().tostring())

    def test_append_cost_does_not_grow_with_the_array(self):
        # Every append is one creation, not a scan of the siblings: neither the
        # key set of a 2000-member array nor, with a pinned file, the file of
        # every member is looked at, so the last appends cost what the first
        # ones did (a 25x margin absorbs machine noise). Both editors: the
        # pinned one is how an importer writes its output file.
        import time
        for editor in (autosar.editor(), autosar.editor(self.path)):
            arr = editor.Pkg.C.valueSpec[0]
            def cost(n):
                t = time.perf_counter()
                for v in range(n):
                    arr.element.NumericalValueSpecification.append().value = v
                return (time.perf_counter() - t) / n
            first = cost(200)
            cost(1800)
            last = cost(200)
            self.assertLess(last, first * 25, f'append slowed from {first*1e6:.0f} us to {last*1e6:.0f} us')

    def test_roundtrip_preserves_ordered_array(self):
        self._append([0, 3, 0, 3])
        autosar.editor().save(self.path)
        unloadallfiles()
        complexbase.clearLoadIssues()
        LoadFile(self.path)
        specs = autosar.Pkg.C.valueSpec[0].element
        self.assertEqual(len(specs), 4)
        self.assertEqual([s.value.val() for s in specs], [0, 3, 0, 3])
        # Two members with the same value in an ordered collection are two members, not a reported duplicate.
        self.assertEqual([i.kind for i in complexbase.getLoadIssues()], [])


if __name__ == '__main__':
    unittest.main()
