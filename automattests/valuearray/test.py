"""Editing value-array (`ValArrayTypeBase`) containers.

Regression test for a crash when assigning a list to a value array whose
member is a *mixed* element (so the binding resolves to a
`MixedElementList`, not a plain `ElementList`): `ValArrayTypeBase._set`
appends each value via the editor (`model.v.append(...)`), and
`Editor.append` used to reject `MixedElementList` with "Not a list".

`COMPU-NUMERATOR` / `COMPU-DENOMINATOR` hold `NumericalValueVariationPoint`
`<V>` children, which is exactly such a mixed list.
"""
import os
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

DATA = os.path.join(os.path.dirname(__file__), 'data.xml')


class ValueArraySetSuite(unittest.TestCase):
    """Feature (regression): assigning a list to a value-array (`ValArrayTypeBase`) whose members are mixed elements (binding is a `MixedElementList`) -- assignment, reassignment (replace) and member delete; `Editor.append` must accept a MixedElementList."""

    def setUp(self):
        LoadFile(DATA)

    def tearDown(self):
        unloadallfiles()

    def _coeffs(self):
        pkg = autosar.editor().arPackage['VA']
        compu = pkg.element.CompuMethod['CM']
        compu.category = 'LINEAR'
        return compu.compuInternalToPhys.compuScale.append().compuRationalCoeffs

    def test_numeric_value_array_assignment(self):
        coeffs = self._coeffs()
        coeffs.compuNumerator = [1.0, 2.0, 3.0]
        coeffs.compuDenominator = [1.0]

        num = coeffs.model().compuNumerator
        self.assertEqual(list(num.val()), [1.0, 2.0, 3.0])
        self.assertEqual(num._node().tostring(),
                b'<COMPU-NUMERATOR><V>1.0</V><V>2.0</V><V>3.0</V></COMPU-NUMERATOR>')

        self.assertEqual(list(coeffs.model().compuDenominator.val()), [1.0])

    def test_reassignment_replaces_values(self):
        """Assigning a new list to an already-populated value array replaces
        its contents — it must not append to the existing values."""
        coeffs = self._coeffs()
        coeffs.compuNumerator = [1.0, 2.0, 3.0]
        coeffs.compuNumerator = [7.0]
        self.assertEqual(list(coeffs.model().compuNumerator.val()), [7.0])
        self.assertEqual(coeffs.model().compuNumerator._node().tostring(),
                b'<COMPU-NUMERATOR><V>7.0</V></COMPU-NUMERATOR>')

    def test_delete_array_member(self):
        """Deleting an individual value-array member removes it from both the
        model (children()) and the XML, and leaves the model consistent (so
        a later unload does not double-free it)."""
        coeffs = self._coeffs()
        coeffs.compuNumerator = [1.0, 2.0, 3.0]
        num = coeffs.model().compuNumerator
        members = list(num.children())
        self.assertEqual(len(members), 3)

        members[1].editor().delete()        # delete the middle value (2.0)

        self.assertEqual(len(list(num.children())), 2, 'member removed from the model')
        self.assertEqual(list(num.val()), [1.0, 3.0])
        self.assertEqual(num._node().tostring(),
                b'<COMPU-NUMERATOR><V>1.0</V><V>3.0</V></COMPU-NUMERATOR>')


if __name__ == '__main__':
    unittest.main()
