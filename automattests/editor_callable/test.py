"""Calling a method on a multi-element list reached through the editor.

`list.shortName` (over several members) resolves to a `CallableList` -- a
`ModelList` whose members are the bound `.val` methods, meant to be
*called*. `Editor.__getattr__` wraps every `ModelList` in an `Editor`, and
since `CallableList` is a `ModelList` it got wrapped too, so the trailing
call raised:

    TypeError: 'Editor' object is not callable

(production: `LinConfig.LinGlobalConfig.LinChannel.shortName.val()`).

A callable result must be returned as-is, not wrapped in an Editor -- so
the editor chain yields the same `ModelList` of values as the plain model.
`Editor.__getattr__` now excludes callables from the `ModelList` wrapping
(`isinstance(ret, ModelList) and not callable(ret)`) so a `CallableList`
falls through to the callable branch.
"""
import os
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

DATA = os.path.join(os.path.dirname(__file__), 'data.xml')


class EditorCallableChainSuite(unittest.TestCase):
    """Feature: calling a method on a multi-element list through the editor -- `editor.<list>.shortName.val()` returns the values, because the CallableList is not wrapped in a (non-callable) Editor."""

    def setUp(self):
        LoadFile(DATA)

    def tearDown(self):
        unloadallfiles()

    def test_shortname_val_over_list_through_editor(self):
        ed = autosar.editor()
        names = ed.LinPkg.LinCfg.LinGlobalConfig.LinChannel.shortName.val()
        # Same result as the plain model: a list of the channel short-names.
        self.assertEqual(sorted(names), ['Ch_A', 'Ch_B'])
        self.assertIn('Ch_A', names)
        # Matches the plain-model chain exactly.
        self.assertEqual(
                sorted(names),
                sorted(autosar.LinPkg.LinCfg.LinGlobalConfig.LinChannel.shortName.val()))


if __name__ == '__main__':
    unittest.main()
