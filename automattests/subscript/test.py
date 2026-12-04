"""A single (non-list) model container indexes as a 1-element array.

`complexbase.ContainerBase` defines `obj[0]`/`obj[-1]` -> `obj`, `len(obj)`
== 1 and single-element iteration so that callers can treat any aggregation
-- singular or plural -- uniformly as an array (e.g. an HMA validator rule
doing `accessPoint.modeGroup[0]` regardless of whether `modeGroup` is a
choice-wrapped `DictElements` or a directly-typed singular `Element`).

Regression: the Cython migration emits the generated complex types as
`@cython.cclass`. A `@cython.cclass` does NOT inherit a pure-Python base's
`__getitem__`/`__len__`/`__iter__` C-slots through the MRO, so subscripting a
singular complex element (e.g. `ModeSwitchPoint.modeGroup`, a directly-typed
`P-MODE-GROUP-IN-ATOMIC-SWC-INSTANCE-REF`) raised
`TypeError: ... is not subscriptable` on a compiled build -- even though
`ContainerBase.__getitem__` was right there in the MRO. The slot is now
materialised on the cdef anchor `_xmlbridge.XmlBase` (delegating to
`ContainerBase._subscript`), so every compiled complex type gets it.

`ADMIN-DATA` is used as a minimal stand-in: it is a singular complex Element
whose runtime type is a compiled `@cython.cclass`, exactly like the iref that
triggered the original crash.
"""
import os
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

DATA = os.path.join(os.path.dirname(__file__), 'data.xml')


class SingleContainerSubscriptSuite(unittest.TestCase):
    """Feature: a single (non-list) compiled complex container is subscriptable as a 1-element array -- `obj[0]`/`obj[-1]` return `obj`, `len(obj) == 1`, single-element iteration, truthy, and an out-of-range int raises. Guards the Cython-cclass subscript slot restored on `XmlBase`."""
    def setUp(self):
        LoadFile(DATA)

    def tearDown(self):
        unloadallfiles()

    def _single(self):
        # adminData is a singular complex Element -> a compiled cclass instance.
        ad = autosar.SubscriptPkg.adminData
        # Guard the premise: the slot must be inherited from the cdef anchor,
        # not defined on the type itself (else this wouldn't test the fix).
        self.assertNotIn('__getitem__', type(ad).__dict__)
        return ad

    def test_index_zero_returns_self(self):
        ad = self._single()
        self.assertIs(ad[0], ad)

    def test_index_minus_one_returns_self(self):
        ad = self._single()
        self.assertIs(ad[-1], ad)

    def test_len_is_one(self):
        self.assertEqual(len(self._single()), 1)

    def test_iterates_as_single_element(self):
        ad = self._single()
        self.assertEqual(list(ad), [ad])

    def test_truthy(self):
        self.assertTrue(bool(self._single()))

    def test_out_of_range_int_raises(self):
        ad = self._single()
        with self.assertRaises(AssertionError):
            ad[2]


if __name__ == '__main__':
    unittest.main()
