"""Appending to an ordered collection stays linear and keeps the labels a user sets.

An ordered collection (`ArrayValueSpecification.element`) has no split key: its
members are identified by their position. An append through a pinned file put
every existing member into the file again, so a generator labelling each
appended element took quadratic time.

The editor mints no label for a member of an ordered collection (see
array_splitkey), and labels a user sets by hand, even the same one twice, never
cost an element on reload.
"""
import os
import shutil
import tempfile
import time
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

DATA = os.path.join(os.path.dirname(__file__), 'data.xml')


class AppendScalingSuite(unittest.TestCase):
    """Feature: appends to an ordered collection stay linear and hand-set labels survive a reload."""

    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix='.arxml')
        os.close(fd)
        shutil.copyfile(DATA, self.path)
        LoadFile(self.path)

    def tearDown(self):
        unloadallfiles()
        os.unlink(self.path)

    def _array(self, file=None):
        return autosar.editor(file=file).Pkg.C.valueSpec[0]

    def _append(self, n, file=None, label=None):
        """Append n application values; label names each one after its index, as a generator would."""
        arr = self._array(file)
        for i in range(n):
            e = arr.element.ApplicationValueSpecification.append()
            if label:
                e.shortLabel = f'{label}_{i}'
            e.category = 'VALUE'
            e.swValueCont.swValuesPhys.v.append(i)

    def test_appended_elements_carry_no_label(self):
        self._append(2)
        first, second = self._array().element
        self.assertFalse(first.shortLabel)
        self.assertFalse(second.shortLabel)

    def test_hand_set_duplicate_labels_survive_reload(self):
        self._append(2)
        for e in self._array().element:
            e.shortLabel = 'Same'
        autosar.editor().save(self.path)
        unloadallfiles()
        LoadFile(self.path)
        self.assertEqual([e.shortLabel.val() for e in autosar.Pkg.C.valueSpec[0].element], ['Same', 'Same'])

    def test_append_time_grows_linearly(self):
        """Four times the elements, labelled after append through a pinned file, take well under the sixteen-fold time of a quadratic append."""
        small, large = 500, 2000
        start = time.perf_counter()
        self._append(small, file=self.path, label='A')
        t_small = time.perf_counter() - start
        self.tearDown()
        self.setUp()
        start = time.perf_counter()
        self._append(large, file=self.path, label='A')
        t_large = time.perf_counter() - start
        self.assertEqual(len(autosar.Pkg.C.valueSpec[0].element), large)
        self.assertLess(t_large, 6 * t_small, f'{small} elements {t_small:.2f} s, {large} elements {t_large:.2f} s')


if __name__ == '__main__':
    unittest.main()
