"""`LimitValueVariationPoint.val()` reads the limit's numeric text.

`val_LimitValueVariationPoint` evaluates the limit's XML text
(`float(eval(...))`). After the pugixml refactor it called `self.text()`,
which does not exist on the model object:

    AttributeError: 'LimitValueVariationPoint' object has no attribute 'text'

(production: `validator.py` -> `_validate_EcucFloatParamDef` ->
`self.min.val()`). The accessor must be `self._text()` -- the same one
every other value-type `val()` uses, and the pugixml equivalent of the
original `self._xml[0].text`.

The fixture defines an ECUC float parameter with numeric MIN/MAX limits
(each a LimitValueVariationPoint) and a config value within range.
"""
import os
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

DATA = os.path.join(os.path.dirname(__file__), 'data.xml')


class LimitValueVariationPointSuite(unittest.TestCase):
    """Feature: `LimitValueVariationPoint.val()` reads the limit's numeric text via `self._text()` (the pugixml accessor), so EcucFloatParamDef min/max limit validation works."""

    def setUp(self):
        LoadFile(DATA)

    def tearDown(self):
        unloadallfiles()

    def test_limit_value_variation_point_val(self):
        # MIN/MAX of the Freq float-param def are LimitValueVariationPoints;
        # `.val()` must read their numeric text, not raise.
        freq = autosar.P.M.container['C'].parameter['Freq']
        self.assertEqual(freq.min.val(), 0.0)
        self.assertEqual(freq.max.val(), 100.0)

    def test_limit_text_read(self):
        # The text read that previously failed
        # ("'LimitValueVariationPoint' object has no attribute 'text'"):
        # XmlBase._text() returns the element's text content directly.
        freq = autosar.P.M.container['C'].parameter['Freq']
        self.assertEqual(freq.min._text(), '0')
        self.assertEqual(freq.max._text(), '100')

    def test_float_param_validation_uses_limits(self):
        # The production path: validating the configured value compares it
        # against min.val()/max.val(). Must not raise and must pass (0<=50<=100).
        freq_value = autosar.P.Cfg.C.Freq
        self.assertEqual(freq_value.val(), 50.0)
        self.assertIsNone(freq_value.validate())


if __name__ == '__main__':
    unittest.main()
