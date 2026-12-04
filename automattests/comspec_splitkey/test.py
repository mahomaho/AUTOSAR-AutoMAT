"""Appending split-keyed children whose key is set *after* creation.

A com-spec in PROVIDED-COM-SPECS has no SHORT-NAME; it is identified by its
`*-REF` split key (e.g. OPERATION-REF for a ServerComSpec). Generator
scripts create it and set that ref afterwards:

    spec = port.providedComSpec.ServerComSpec.append()
    spec.operation = op            # OPERATION-REF (the split key) written here

`_splitkey_cache` is populated at parse/create time. At `append()` the ref
isn't set yet, so the cache is the empty key (',,,,,,,servercomspec').
Refreshing it only happened on *delete* of a split-key contributor -- never
when one is *created*. So the first com-spec kept a stale empty cache, and
appending a second collided on the empty key:

    AssertionError: cannot auto-create a unique split key for
    /Pkg/Swc/Pp/providedComSpec: splitkey (...) has no SHORT-NAME/SHORT-LABEL

(production: artext.py `port.complete()` -> `ServerComSpec.append()` for a
SWC with multiple server operations.)
"""
import os
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

DATA = os.path.join(os.path.dirname(__file__), 'data.xml')


class ComSpecSplitKeySuite(unittest.TestCase):
    """Feature: appending a split-keyed child whose key is set *after* creation (a ServerComSpec keyed by OPERATION-REF). The container's `_splitkey_cache` is refreshed when the ref is written, so appending a second sibling no longer collides on the stale empty key."""

    def setUp(self):
        LoadFile(DATA)

    def tearDown(self):
        unloadallfiles()

    def test_append_two_server_comspecs_keyed_after_create(self):
        # Two ServerComSpecs, each keyed (OPERATION-REF) only after append.
        ed = autosar.editor()
        pp = ed.Pkg.Swc.Pp
        ops = autosar.Pkg.Intf.operation
        s1 = pp.providedComSpec.ServerComSpec.append()
        s1.operation = ops['Op1']
        # Without the cache refresh on create, this second append raised
        # AssertionError (collided with s1's stale empty split key).
        s2 = pp.providedComSpec.ServerComSpec.append()
        s2.operation = ops['Op2']

        specs = autosar.Pkg.Swc.Pp.providedComSpec
        self.assertEqual(len(specs), 2)
        self.assertEqual(
            sorted(s.operation.ref().shortName.val() for s in specs),
            ['Op1', 'Op2'])

    def test_setting_key_field_refreshes_splitkey_cache(self):
        # Setting the OPERATION-REF must update the container's cached split
        # key (it was left as the empty-key placeholder before the fix).
        ed = autosar.editor()
        pp = ed.Pkg.Swc.Pp
        s1 = pp.providedComSpec.ServerComSpec.append()
        s1.operation = autosar.Pkg.Intf.operation['Op1']
        cache = s1.model()._splitkey_cache
        self.assertIn('op1', cache)
        self.assertNotEqual(cache, ',,,,,,,servercomspec')

    def test_refused_append_leaves_no_node_in_file(self):
        # A second com-spec while the first has no key yet is refused; the
        # refused one stayed in the file without being in the model.
        ed = autosar.editor()
        pp = ed.Pkg.Swc.Pp
        pp.providedComSpec.ServerComSpec.append()
        with self.assertRaises(AssertionError):
            pp.providedComSpec.ServerComSpec.append()
        self.assertEqual(len(autosar.Pkg.Swc.Pp.providedComSpec), 1)
        xml = autosar.Pkg.Swc.Pp._node().tostring()
        self.assertEqual(xml.count(b'<SERVER-COM-SPEC'), 1)


if __name__ == '__main__':
    unittest.main()
