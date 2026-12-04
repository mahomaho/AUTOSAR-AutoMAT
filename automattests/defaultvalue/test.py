"""Default-value resolution for absent ECUC parameters.

When a parameter is omitted from an EcucContainerValue, reading it must
resolve to the parameter definition's `<DEFAULT-VALUE>` (AUTOSAR: an
absent optional parameter takes its default). `modelMethods` resolves
this via `pdef.defaultValue` -> `DefaultValueType`.

For the string-family param defs (String, FunctionName, LinkerSymbol,
MultilineString) the `<DEFAULT-VALUE>` lives inside a `*-CONDITIONAL`
variant, so `pdef.defaultValue` must walk into the conditional. For
numeric / enum / boolean it is a direct child.

Regression: a production build hit `int(ModelNone)` while packing a Com
signal whose `ComSignalInitValue` (an ECUC-STRING-PARAM-DEF, default 0)
was absent -- the conditional default failed to resolve so the absent
parameter read as `ModelNone` instead of "0". The string-family cases
below reproduce that; the direct cases guard against a regression in the
already-working path.
"""
import os
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

DATA = os.path.join(os.path.dirname(__file__), 'data.xml')


class DefaultValueSuite(unittest.TestCase):
    """`CV` sets no parameter values, so every read must return the
    definition's default. Navigation is by container-*def* shortName
    (`Cfg.C`), mirroring the rest of the EcuC test fixtures."""

    def setUp(self):
        LoadFile(DATA)

    def tearDown(self):
        unloadallfiles()

    def _cont(self):
        return autosar.P.Cfg.C

    # ---- direct <DEFAULT-VALUE> (numeric / enum / boolean) -------------

    def test_integer_default(self):
        self.assertEqual(self._cont().IntP.val(), 42)

    def test_float_default(self):
        self.assertEqual(self._cont().FloatP.val(), 3.5)

    def test_boolean_default(self):
        self.assertEqual(self._cont().BoolP.val(), True)

    def test_enumeration_default(self):
        self.assertEqual(self._cont().EnumP.val(), 'OPT_A')

    # ---- <DEFAULT-VALUE> inside a *-CONDITIONAL variant (walk-up) ------

    def test_string_default(self):
        self.assertEqual(self._cont().StrP.val(), 'hello')

    def test_function_name_default(self):
        self.assertEqual(self._cont().FuncP.val(), 'MyCallout')

    def test_linker_symbol_default(self):
        self.assertEqual(self._cont().LinkP.val(), 'mySymbol')

    def test_multiline_string_default(self):
        self.assertEqual(self._cont().MlP.val(), 'line1')

    def test_default_value_published_only_on_def_not_conditional(self):
        # `defaultValue` (a singular walk-up owned by the abstract
        # EcucAbstractStringParamDef) must be published on the concrete *-Def
        # owner, NOT also on the *Conditional. The conditional carries the
        # storage only through the private `_inParent_defaultValue()` accessor
        # -- the same shape as the concrete-owner SwDataDefProps.baseType. The
        # owner forwards via that accessor (it holds no storage of its own).
        contdef = autosar.P.M.container['C']
        for pname, expected in [('StrP', 'hello'), ('FuncP', 'MyCallout'),
                                ('LinkP', 'mySymbol'), ('MlP', 'line1')]:
            pdef = contdef.parameter[pname]
            self.assertEqual(pdef.defaultValue.val(), expected)
            self.assertIn('defaultValue', type(pdef).__dict__)
            self.assertNotIn('_inParent_defaultValue', type(pdef).__dict__)
            cond = next(c for c in pdef.children()
                        if 'Conditional' in type(c).__name__)
            self.assertNotIn('defaultValue', type(cond).__dict__,
                f'{type(cond).__name__} must not publish a public defaultValue')
            self.assertIn('_inParent_defaultValue', type(cond).__dict__)


if __name__ == '__main__':
    unittest.main()
