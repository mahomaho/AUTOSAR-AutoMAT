"""Contract of `AutoMAT._edit.Editor.__getattr__`.

Pins the behaviour of the `ret is ModelNone` branch (reading a *non-existent*
child through the editor) and the callable handling, against the plain model.
These tests exist because `__getattr__` had drifted from the original
implementation; each test documents one behaviour:

  A  -- a callable result (e.g. the CallableList from `list.shortName.val`
        over several members) is returned as-is, never wrapped in an Editor,
        so `editor.<list>.shortName.val()` yields the same values as the model.
  B1 -- reading an attribute on an *empty list* editor yields ModelNone
        (like the plain model), not an "Automat error" assertion.
  B2 -- on an EcuC container: an unset parameter/reference reads as ModelNone,
        an unset sub-container reads as an Editor (so a write auto-creates it),
        and a plain (non-EcuC) model binding such as `desc` falls through to
        the generic handling and must NOT raise AttributeError.
  B3 -- a non-existent child whose destination type is NOT a ComplexTypeBase
        (a reference or a leaf value) reads as ModelNone -- only *complex*
        children are wrapped in an Editor (so a write auto-creates the
        sub-container). This is the behaviour the original code had via
        `if not issubclass(aggr.desttype(), ComplexTypeBase): return ModelNone`.

Existing fixtures are reused: `swdatadefprops/data.xml` (a non-EcuC type with
reference / leaf / complex children and a value-array list) and
`editsplit_ecuc/data{1,2}.xml` (an EcuC module config).
"""
import os
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles
from AutoMAT.support import ModelNone
from AutoMAT._edit import Editor

_HERE = os.path.dirname(__file__)
SWDP = os.path.join(_HERE, '..', 'swdatadefprops', 'data.xml')
ECUC1 = os.path.join(_HERE, '..', 'editsplit_ecuc', 'data1.xml')
ECUC2 = os.path.join(_HERE, '..', 'editsplit_ecuc', 'data2.xml')


class EditorGetattrContractSuite(unittest.TestCase):
    """Feature: the contract of `edit.Editor.__getattr__` -- a callable result (CallableList) is returned as-is (never wrapped), and reading a non-existent child (empty list, unset ecuc param, unset reference/complex child) yields ModelNone / an empty Editor rather than raising."""

    def setUp(self):
        LoadFile(SWDP)
        LoadFile(ECUC1)
        LoadFile(ECUC2)

    def tearDown(self):
        unloadallfiles()

    # -- B3: non-complex unset child -> ModelNone -------------------------

    def test_b3_unset_reference_child_reads_as_modelnone(self):
        # compuMethod's destination type is RefType (a reference), not a
        # ComplexTypeBase -> ModelNone, not an Editor.
        sdp = autosar.editor().SwdpSuite.fullySetSignal.swDataDefProps
        self.assertIs(sdp.compuMethod, ModelNone)

    # -- B3: complex unset child -> Editor (so a write auto-creates) ------

    def test_b3_unset_complex_child_is_editor(self):
        # `desc` (MultiLanguageOverviewParagraph) is a ComplexTypeBase -> the
        # editor wraps the placeholder so `... .desc.l2[0] = '...'` works.
        self.assertFalse(autosar.SwdpSuite.fullySetSignal.desc)
        d = autosar.editor().SwdpSuite.fullySetSignal.desc
        self.assertIsInstance(d, Editor)

    # -- A: a callable list is returned as a callable, not an Editor ------

    def test_a_callable_over_list_returns_values_not_editor(self):
        plain = list(autosar.SwdpSuite.fullySetSignal.swDataDefProps
                     .swValueBlockSizeMult.val())
        via_editor = (autosar.editor().SwdpSuite.fullySetSignal.swDataDefProps
                      .swValueBlockSizeMult.val())
        self.assertNotIsInstance(via_editor, Editor)
        self.assertEqual(list(via_editor), plain)

    # -- B1: attribute on an empty list editor -> ModelNone ---------------

    def test_b1_attr_on_empty_list_reads_as_modelnone(self):
        # MyCont has no sub-containers; reading `.shortName` on the empty
        # subContainer list must be ModelNone (matching the model), not crash.
        self.assertEqual(len(list(autosar.EcucPkg.EcucCfg.MyCont.subContainer)), 0)
        self.assertIs(autosar.editor().EcucPkg.EcucCfg.MyCont.subContainer.shortName,
                      ModelNone)

    # -- B2: unset EcuC parameter -> ModelNone ----------------------------

    def test_b2_unset_ecuc_param_reads_as_modelnone(self):
        self.assertIs(autosar.editor().EcucPkg.EcucCfg.MyCont.Count, ModelNone)

    # -- B2: a non-EcuC binding on an EcuC container falls through --------

    def test_b2_non_ecuc_binding_falls_through_without_raising(self):
        # `desc` is an Identifiable binding, not an EcuC definition element.
        # The hasattr-guarded fall-through must keep this from raising
        # AttributeError; desc is complex -> Editor.
        try:
            d = autosar.editor().EcucPkg.EcucCfg.MyCont.desc
        except AttributeError as e:
            self.fail(f'non-EcuC binding on an EcuC container raised: {e}')
        self.assertIsInstance(d, Editor)


if __name__ == '__main__':
    unittest.main()
