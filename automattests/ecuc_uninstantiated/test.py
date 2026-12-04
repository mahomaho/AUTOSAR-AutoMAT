"""Setting an EcuC parameter inside an *uninstantiated* 0..1 sub-container
through the editor.

Navigating `editor().<module>.<outer>.<sub>` to a single-multiplicity
(0..1) sub-container that has not been instantiated yet returned a bare
`EcucAggregation` model object, so the subsequent parameter assignment hit
the aggregation's `__slots__`:

    AttributeError: 'EcucAggregation' object has no attribute '<param>'

This is the production crash seen as
`pidData.DcmDspPidService01.DcmDspPidDataUsePort = '...'`
(real shape `DcmDspPidData -> DcmDspPidService01 (0..1) ->
DcmDspPidDataUsePort`).

Expected behaviour: the uninstantiated sub-container reads through the
editor as a *falsy* `Editor` (so `if outer.Service01:` correctly reports
"not present") that is nonetheless write-capable, so assigning a parameter
on it auto-creates the sub-container -- the same way the editor creates
non-EcuC children on first write.

The bug was in `Editor.__getattr__`'s EcuC branch: it used
`if not aggr: return aggr`, but a valid-but-uninstantiated
`EcucAggregation` is *also* falsy, so the bare aggregation was returned
instead of falling through to the `Editor(aggr)` wrapping below. The fix
makes that guard an identity test (`aggr is ModelNone`).
"""
import os
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

DATA = os.path.join(os.path.dirname(__file__), 'data.xml')


class EcucUninstantiatedSubContainerSuite(unittest.TestCase):
    """Feature: setting an EcuC parameter inside an uninstantiated 0..1 sub-container through the editor auto-creates the sub-container (previously the bare EcucAggregation had no such attribute and raised); reading a list through it stays clean."""

    def setUp(self):
        LoadFile(DATA)

    def tearDown(self):
        unloadallfiles()

    def test_set_param_on_uninstantiated_subcontainer_autocreates(self):
        ed = autosar.editor()
        # Service01 (0..1) is not instantiated: it reads as falsy, so an
        # existence check still works...
        self.assertFalse(ed.EcucPkg.EcucCfg.Outer.Service01,
                'uninstantiated 0..1 sub-container reads as falsy')

        # ...but it is write-capable: setting a parameter on it auto-creates
        # the sub-container instead of crashing with
        # "'EcucAggregation' object has no attribute 'UsePort'".
        ed.EcucPkg.EcucCfg.Outer.Service01.UsePort = 'USE_DATA_SYNCH_CLIENT_SERVER'

        svc = autosar.EcucPkg.EcucCfg.Outer.Service01
        self.assertTrue(svc, 'Service01 sub-container was auto-created')
        self.assertEqual(svc.UsePort.val(), 'USE_DATA_SYNCH_CLIENT_SERVER')

    def test_read_list_through_uninstantiated_subcontainer_is_clean(self):
        # Reading a child *list* through the uninstantiated Service01 via the
        # editor must evaluate to a clean empty result, not raise
        # "AssertionError: Automat error". This is the exact shape of the
        # production chain
        # `LinConfig.LinGlobalConfig.LinChannel.shortName.val()` when the
        # intermediate container is not instantiated: `.Channel` resolves to
        # an empty list and `.shortName` on it reads as ModelNone. Before the
        # fix, that read landed on the editor's
        # `assert isinstance(self._instance, ContainerBase)`.
        ed = autosar.editor()
        names = ed.EcucPkg.EcucCfg.Outer.Service01.Channel.shortName.val()
        self.assertFalse('Ch_X' in names, 'empty channel list -> no match')


if __name__ == '__main__':
    unittest.main()
