"""Regression tests for latent bugs found in the AutoMAT runtime review.

Each test asserts the *correct* behaviour, so it fails against the buggy code and
passes once the bug is fixed. One class per bug, named after the defect.
"""
import math
import os
import shutil
import tempfile
import unittest

from AutoMAT import autosar, autosar_r4p0, LoadFile, complexbase, default
from AutoMAT.files import unloadallfiles


def _write(text):
    fd, path = tempfile.mkstemp(suffix='.arxml')
    os.close(fd)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)
    return path


_HDR = ('<?xml version="1.0" encoding="utf-8"?>\n'
        '<AUTOSAR xmlns="http://autosar.org/schema/r4.0">\n')


class LoadTruncationSuite(unittest.TestCase):
    """An unexpected/invalid element in a container must not silence the siblings that
    follow it: the load loop iterates a live pugixml child list and removes the offender
    in place, so a naive generator walk stops at the removed node and drops every later
    sibling from the model (they stay in the file). All valid siblings must still mount."""

    def tearDown(self):
        unloadallfiles()
        os.unlink(self.path)

    def test_siblings_after_unknown_element_are_loaded(self):
        self.path = _write(_HDR +
            '  <AR-PACKAGES><AR-PACKAGE>\n'
            '    <SHORT-NAME>TruncPkg</SHORT-NAME>\n'
            '    <BOGUS-UNKNOWN-ELEMENT>x</BOGUS-UNKNOWN-ELEMENT>\n'
            '    <ELEMENTS>\n'
            '      <APPLICATION-SW-COMPONENT-TYPE><SHORT-NAME>AfterBogus</SHORT-NAME></APPLICATION-SW-COMPONENT-TYPE>\n'
            '    </ELEMENTS>\n'
            '  </AR-PACKAGE></AR-PACKAGES>\n</AUTOSAR>\n')
        LoadFile(self.path)
        pkg = next(p for p in autosar.arPackage if p.shortName.val() == 'TruncPkg')
        names = [e.shortName.val() for e in pkg.element]
        self.assertEqual(names, ['AfterBogus'],
            'ELEMENTS after the unknown sibling were silently dropped from the model')

    def test_siblings_after_unknown_package_are_loaded(self):
        # An unknown element between two AR-PACKAGE siblings (top-level list).
        self.path = _write(_HDR +
            '  <AR-PACKAGES>\n'
            '    <AR-PACKAGE><SHORT-NAME>First</SHORT-NAME></AR-PACKAGE>\n'
            '    <BOGUS-UNKNOWN-ELEMENT>x</BOGUS-UNKNOWN-ELEMENT>\n'
            '    <AR-PACKAGE><SHORT-NAME>Second</SHORT-NAME></AR-PACKAGE>\n'
            '  </AR-PACKAGES>\n</AUTOSAR>\n')
        LoadFile(self.path)
        names = sorted(p.shortName.val() for p in autosar.arPackage)
        self.assertEqual(names, ['First', 'Second'],
            'AR-PACKAGE after the unknown sibling was silently dropped')


class EditorDeleteAllSuite(unittest.TestCase):
    """Editor.delete() (and `editor.x = None` via __delattr__) on a multi-valued binding
    must remove every element. The loop iterated the live backing list while _del removed
    from it, so the iterator skipped every second element and half survived."""

    def setUp(self):
        self.path = _write(_HDR +
            '  <AR-PACKAGES>\n'
            '    <AR-PACKAGE><SHORT-NAME>P1</SHORT-NAME></AR-PACKAGE>\n'
            '    <AR-PACKAGE><SHORT-NAME>P2</SHORT-NAME></AR-PACKAGE>\n'
            '    <AR-PACKAGE><SHORT-NAME>P3</SHORT-NAME></AR-PACKAGE>\n'
            '    <AR-PACKAGE><SHORT-NAME>P4</SHORT-NAME></AR-PACKAGE>\n'
            '  </AR-PACKAGES>\n</AUTOSAR>\n')
        LoadFile(self.path)

    def tearDown(self):
        unloadallfiles()
        os.unlink(self.path)

    def test_delete_removes_all(self):
        self.assertEqual(len(list(autosar.arPackage)), 4)
        autosar.editor().arPackage.delete()
        self.assertEqual([p.shortName.val() for p in autosar.arPackage], [],
            'delete() left half the elements behind (iterated list while mutating it)')

    def test_setattr_none_removes_all(self):
        autosar.editor().arPackage = None
        self.assertEqual([p.shortName.val() for p in autosar.arPackage], [],
            '`editor.x = None` left half the elements behind')


class DefaultPowerSuite(unittest.TestCase):
    """A value read through default() computes a power like the value itself. __pow__ made the
    exponent a float, which rounds 2**64 - 1 and rejects a modulus; __rpow__ raised the base
    to itself."""

    def test_power_stays_exact(self):
        self.assertEqual(default(0, 2) ** 64 - 1, 2**64 - 1)

    def test_power_with_modulus(self):
        self.assertEqual(pow(default(0, 3), 2, 5), 4)

    def test_reflected_power(self):
        self.assertEqual(2 ** default(0, 8), 256)
        self.assertEqual(2 ** default(0, 64) - 1, 2**64 - 1)


class NumericalCoercionSuite(unittest.TestCase):
    """Leaf value coercion must accept every string the type's own regex admits. The
    NUMERICAL regex admits INF/-INF/NaN and octal (0[0-7]+); SimpleNumericalElement used
    eval() (NameError on INF, SyntaxError on octal). The INTEGER regex admits octal;
    SimpleIntegerElement used int(val, 0) (ValueError on 0-prefixed octal). And the boolean
    _validate rejected 0/1 which the regex and __new__ both accept -- so a bool leaf of 0/1
    was dropped on load."""

    _ST = autosar_r4p0.SimpleTypes

    def test_numerical_infinity(self):
        self.assertEqual(self._ST.AnyNumerical('INF'), math.inf)
        self.assertEqual(self._ST.AnyNumerical('-INF'), -math.inf)
        self.assertTrue(math.isnan(self._ST.AnyNumerical('NaN')))

    def test_numerical_octal(self):
        self.assertEqual(int(self._ST.AnyNumerical('017')), 0o17)

    def test_numerical_integer_beyond_double(self):
        # 2**64 - 1 is no double: held as a float it read as 2**64
        self.assertEqual(self._ST.AnyNumerical('18446744073709551615'), 2**64 - 1)
        self.assertEqual(self._ST.AnyNumerical('0xffffffffffffffff'), 2**64 - 1)

    def test_integer_octal(self):
        self.assertEqual(int(self._ST.Integer('017')), 0o17)

    def test_integer_hex_and_decimal_still_work(self):
        self.assertEqual(int(self._ST.Integer('0x1f')), 31)
        self.assertEqual(int(self._ST.Integer('42')), 42)

    def test_boolean_validate_accepts_0_and_1(self):
        # _validate is the gate ContainerBase._setxml uses before mounting a leaf value.
        self._ST.Boolean._validate('0')
        self._ST.Boolean._validate('1')
        self._ST.Boolean._validate('true')


class NegativeIndexSuite(unittest.TestCase):
    """Negative indices must index from the end on a subtype-filtered ElementList too. The
    filtered view used itertools.islice, which rejects negative start indices with a
    ValueError, so `list.SubType[-1]` raised instead of returning the last element."""

    def setUp(self):
        self.path = _write(_HDR +
            '  <AR-PACKAGES>\n'
            '    <AR-PACKAGE><SHORT-NAME>A</SHORT-NAME></AR-PACKAGE>\n'
            '    <AR-PACKAGE><SHORT-NAME>B</SHORT-NAME></AR-PACKAGE>\n'
            '    <AR-PACKAGE><SHORT-NAME>C</SHORT-NAME></AR-PACKAGE>\n'
            '  </AR-PACKAGES>\n</AUTOSAR>\n')
        LoadFile(self.path)

    def tearDown(self):
        unloadallfiles()
        os.unlink(self.path)

    def test_filtered_negative_index(self):
        filtered = autosar.arPackage.ARPackage          # subtype-filtered view
        self.assertEqual(filtered[-1].shortName.val(), 'C')
        self.assertEqual(filtered[-2].shortName.val(), 'B')

    def test_filtered_slice(self):
        names = [p.shortName.val() for p in autosar.arPackage.ARPackage[:2]]
        self.assertEqual(names, ['A', 'B'])


class SaveDirtyFlagSuite(unittest.TestCase):
    """save() must clear a file's modified flag only after the write succeeds. It cleared
    the flag before writing, so a failed write (file locked / read-only / disk full) left
    the file clean-but-unwritten and every later save() silently skipped it, losing the
    edit. After a failed write the flag must still be set so a retry writes."""

    def setUp(self):
        import stat
        self.stat = stat
        self.path = _write(_HDR +
            '  <AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME></AR-PACKAGE></AR-PACKAGES>\n</AUTOSAR>\n')
        LoadFile(self.path)

    def tearDown(self):
        os.chmod(self.path, self.stat.S_IREAD | self.stat.S_IWRITE)
        unloadallfiles()
        os.unlink(self.path)

    def test_flag_survives_failed_write_and_retry_writes(self):
        from AutoMAT import files as fileH
        pkg = next(p for p in autosar.arPackage if p.shortName.val() == 'P')
        pkg.editor().category = 'MODIFIED'
        fh = fileH.get(self.path)
        self.assertTrue(fh.modified())
        # Make the target unwritable so writedoc() fails.
        os.chmod(self.path, self.stat.S_IREAD)
        with self.assertRaises(Exception):
            autosar.editor().save()
        self.assertTrue(fh.modified(),
            'modified flag was cleared before the (failed) write -- the edit would be lost')
        # Now the write can succeed and must persist + clear the flag.
        os.chmod(self.path, self.stat.S_IREAD | self.stat.S_IWRITE)
        autosar.editor().save()
        self.assertFalse(fh.modified())
        with open(self.path, encoding='utf-8') as f:
            self.assertIn('MODIFIED', f.read())


class ModelListEqualitySuite(unittest.TestCase):
    """ModelList.__eq__ must compare element-wise, not by hash. The old
    `hash(other)==hash(self)` gave false negatives for the empty case (empty list == ()
    was False while == [] was True) and false positives on hash collisions."""

    @staticmethod
    def _ml(seq):
        from AutoMAT.support import ModelList
        return ModelList(lambda: iter(list(seq)))

    def test_empty_equals_empty_sequences(self):
        self.assertEqual(self._ml([]), ())
        self.assertEqual(self._ml([]), [])
        self.assertNotEqual(self._ml([]), (1,))

    def test_elementwise(self):
        self.assertEqual(self._ml([1, 2]), (1, 2))
        self.assertEqual(self._ml([1, 2]), [1, 2])
        self.assertNotEqual(self._ml([1, 2]), (1, 3))
        self.assertNotEqual(self._ml([1, 2]), (1,))
        self.assertNotEqual(self._ml([1, 2]), (1, 2, 3))

    def test_not_equal_to_non_iterable(self):
        self.assertNotEqual(self._ml([1]), 1)


class EcucAggregationsNoDefSuite(unittest.TestCase):
    """Accessing an unknown attribute on an EcucAggregations whose module definition was not
    loaded must raise AttributeError, not hang. __getattr__ walked cont = cont.parent()
    looking for the module def, but on an unresolved (ModelNone) definition parent() is
    ModelNone forever -> infinite loop (pre-fix this spins the CPU indefinitely)."""

    def setUp(self):
        # ECUC config whose DEFINITION-REF points at a module def that is never loaded.
        self.path = _write(_HDR +
            '  <AR-PACKAGES><AR-PACKAGE>\n'
            '    <SHORT-NAME>Cfg</SHORT-NAME>\n'
            '    <ELEMENTS>\n'
            '      <ECUC-MODULE-CONFIGURATION-VALUES>\n'
            '        <SHORT-NAME>ModCfg</SHORT-NAME>\n'
            '        <DEFINITION-REF DEST="ECUC-MODULE-DEF">/NotLoaded/SomeDef</DEFINITION-REF>\n'
            '      </ECUC-MODULE-CONFIGURATION-VALUES>\n'
            '    </ELEMENTS>\n'
            '  </AR-PACKAGE></AR-PACKAGES>\n</AUTOSAR>\n')
        LoadFile(self.path)

    def tearDown(self):
        unloadallfiles()
        os.unlink(self.path)

    def test_missing_attr_raises_not_hangs(self):
        mod = next(p for p in autosar.arPackage if p.shortName.val() == 'Cfg').element['ModCfg']
        aggs = mod.ecucAggregations()
        with self.assertRaises(AttributeError):
            getattr(aggs, 'definitelyNotAnAggregation')


class OpenIntervalLimitSuite(unittest.TestCase):
    """An OPEN interval limit's val() must be strictly inside the bound. Adding a fixed
    sys.float_info.epsilon (the ULP at 1.0) is a no-op for |value| >= 2, so an open limit of
    e.g. 1000 compared equal to a closed 1000. math.nextafter gives the adjacent float."""

    def setUp(self):
        self.path = _write(_HDR +
            '  <AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME><ELEMENTS>\n'
            '    <DATA-CONSTR><SHORT-NAME>DC</SHORT-NAME><DATA-CONSTR-RULES><DATA-CONSTR-RULE>\n'
            '      <INTERNAL-CONSTRS>\n'
            '        <LOWER-LIMIT INTERVAL-TYPE="OPEN">1000</LOWER-LIMIT>\n'
            '        <UPPER-LIMIT INTERVAL-TYPE="OPEN">2000</UPPER-LIMIT>\n'
            '      </INTERNAL-CONSTRS>\n'
            '    </DATA-CONSTR-RULE></DATA-CONSTR-RULES></DATA-CONSTR>\n'
            '  </ELEMENTS></AR-PACKAGE></AR-PACKAGES>\n</AUTOSAR>\n')
        LoadFile(self.path)

    def tearDown(self):
        unloadallfiles()
        os.unlink(self.path)

    def test_open_limits_are_strict(self):
        ic = next(p for p in autosar.arPackage if p.shortName.val() == 'P') \
            .element['DC'].dataConstrRule[0].internalConstrs
        self.assertEqual(ic.lowerLimit.val(), math.nextafter(1000.0, math.inf))
        self.assertGreater(ic.lowerLimit.val(), 1000.0)
        self.assertEqual(ic.upperLimit.val(), math.nextafter(2000.0, -math.inf))
        self.assertLess(ic.upperLimit.val(), 2000.0)


class ModelNoneComparisonSuite(unittest.TestCase):
    """ModelNone is the None-with-extensions singleton that makes guardless chained reads
    safe, but its own __eq__ raised TypeError on unhashable operands (hash(val)==hash(None)),
    isinstance(x, ModelNone) raised for non-class x (issubclass on an instance), and __add__'s
    error path read a misspelled __cls__ (AttributeError instead of the intended message)."""

    def _mn(self):
        from AutoMAT.support import ModelNone
        return ModelNone

    def test_eq_with_unhashable_is_false_not_error(self):
        mn = self._mn()
        self.assertFalse(mn == [1, 2])      # would raise TypeError: unhashable
        self.assertFalse(mn == {1: 2})
        self.assertFalse(mn == {1, 2})
        self.assertTrue(mn != [1, 2])

    def test_eq_none_and_self(self):
        mn = self._mn()
        self.assertTrue(mn == None)         # noqa: E711
        self.assertTrue(mn == mn)
        self.assertFalse(mn == 'x')
        self.assertFalse(mn == 0)

    def test_chained_read_compared_to_unhashable(self):
        # The exact pattern the singleton exists for: a missing attribute compared to a dict.
        mn = self._mn()
        self.assertFalse(mn.some.missing.chain == {'a': 1})

    def test_isinstance_of_modelnone(self):
        mn = self._mn()
        self.assertFalse(isinstance(5, mn))     # would raise TypeError pre-fix
        self.assertTrue(isinstance(None, mn))
        self.assertTrue(isinstance(mn, mn))

    def test_add_non_iterable_raises_assertion(self):
        mn = self._mn()
        with self.assertRaises(AssertionError):
            mn + 5                              # pre-fix: AttributeError on __cls__ typo


class SetItemNegativeIndexSuite(unittest.TestCase):
    """Editor.__setitem__ with a negative index must write the element counted from the end.
    It computed `key = -1 - key`, mapping -1 to index 0 (the FIRST element) instead of the
    last -- so `editor.values[-1] = x` silently overwrote the wrong element. The end-relative
    index is `length + key`."""

    def setUp(self):
        self.path = _write(_HDR +
            '  <AR-PACKAGES><AR-PACKAGE><SHORT-NAME>VA</SHORT-NAME></AR-PACKAGE></AR-PACKAGES>\n</AUTOSAR>\n')
        LoadFile(self.path)

    def tearDown(self):
        unloadallfiles()
        os.unlink(self.path)

    def _coeffs(self):
        pkg = autosar.editor().arPackage['VA']
        compu = pkg.element.CompuMethod['CM']
        compu.category = 'LINEAR'
        coeffs = compu.compuInternalToPhys.compuScale.append().compuRationalCoeffs
        coeffs.compuNumerator = [10.0, 20.0, 30.0]
        return coeffs

    @staticmethod
    def _vals(coeffs):
        return [v.val() for v in coeffs.model().compuNumerator.v]

    def test_negative_index_writes_last_element(self):
        coeffs = self._coeffs()
        coeffs.compuNumerator.v[-1] = 99.0     # a <V> value list (MixedElementList)
        self.assertEqual(self._vals(coeffs), [10.0, 20.0, 99.0],
            'editor[-1] = x wrote the first element instead of the last')

    def test_most_negative_index_writes_first_element(self):
        coeffs = self._coeffs()
        coeffs.compuNumerator.v[-3] = 99.0     # -length -> first element
        self.assertEqual(self._vals(coeffs), [99.0, 20.0, 30.0],
            'editor[-length] must write the first element')

    def test_positive_index_still_writes_that_element(self):
        coeffs = self._coeffs()
        coeffs.compuNumerator.v[0] = 99.0
        self.assertEqual(self._vals(coeffs), [99.0, 20.0, 30.0])


class DuplicateSplitKeyAppendSuite(unittest.TestCase):
    """Appending a split-keyed container with a name that already exists must fail cleanly.
    _createchild grafts the new element into the XML tree *before* the split-key uniqueness
    assert fires, so a rejected duplicate left a stray element in the document (present in
    the file, absent from the model) -- a later save() would persist a duplicate the model
    never knew about. The stray must be detached before raising."""

    def setUp(self):
        self.path = _write(_HDR +
            '  <AR-PACKAGES><AR-PACKAGE><SHORT-NAME>DUP</SHORT-NAME></AR-PACKAGE></AR-PACKAGES>\n</AUTOSAR>\n')
        LoadFile(self.path)

    def tearDown(self):
        unloadallfiles()
        os.unlink(self.path)

    def test_duplicate_append_leaves_no_stray_xml(self):
        with self.assertRaises(AssertionError):
            autosar.editor().arPackage.append('DUP')
        self.assertEqual(len(list(autosar.arPackage)), 1, 'model gained a duplicate')
        xml = autosar._node().tostring().decode('utf-8')
        self.assertEqual(xml.count('<SHORT-NAME>DUP</SHORT-NAME>'), 1,
            'a stray duplicate element was left in the XML tree after the failed append')


class NonAsciiPathSuite(unittest.TestCase):
    """A file whose path contains characters outside the active code page must still load.
    parse_file opened the path via MSVC fopen on a utf-8-encoded byte string; fopen treats
    a byte path as ANSI, so it could not find a file with e.g. Cyrillic in its name even
    though the file exists on disk. Reading through Python's open() (Unicode-aware) fixes it."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.path = os.path.join(self.dir, 'тест_файл.arxml')  # Cyrillic
        with open(self.path, 'w', encoding='utf-8') as f:
            f.write(_HDR +
                '  <AR-PACKAGES><AR-PACKAGE><SHORT-NAME>NONASCII</SHORT-NAME></AR-PACKAGE></AR-PACKAGES>\n</AUTOSAR>\n')

    def tearDown(self):
        unloadallfiles()
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_load_file_with_non_ascii_path(self):
        self.assertTrue(os.path.exists(self.path))
        LoadFile(self.path)
        self.assertEqual([p.shortName.val() for p in autosar.arPackage], ['NONASCII'],
            'file with a non-ASCII path did not load (fopen treated the path as ANSI)')


class MixedStringSetSuite(unittest.TestCase):
    """.set() on a leaf type that is BOTH a value type and mixed content (L-* documentation,
    formulae, *ValueVariationPoint) must preserve embedded markup. By MRO these inherit
    ValueTypeBase._set, which set_text()s the value -- escaping any markup into text and
    destroying the mixed structure. They must dispatch to the mixed-aware setter (which still
    coerces a scalar/enum to its canonical string first, so scalar sets don't regress)."""

    def setUp(self):
        self.path = _write(_HDR +
            '  <AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME></AR-PACKAGE></AR-PACKAGES>\n</AUTOSAR>\n')
        LoadFile(self.path)

    def tearDown(self):
        unloadallfiles()
        os.unlink(self.path)

    def test_markup_is_preserved_not_escaped(self):
        l2 = autosar.editor().arPackage['P'].desc.l2.append()
        l2.set('has a <TT>term</TT> inside')
        xml = autosar.arPackage['P'].desc.l2[0]._node().tostring()
        self.assertIn(b'<TT>term</TT>', xml, 'mixed markup was escaped into text')
        self.assertNotIn(b'&lt;TT&gt;', xml)

    def test_plain_text_roundtrips(self):
        # A new text gets the language where the schema requires one (R25-11), for all languages
        l2 = autosar.editor().arPackage['P'].desc.l2.append()
        l2.set('just plain text')
        text = autosar.arPackage['P'].desc.l2[0]
        language = ' L="FOR-ALL"' if any(a._xmlname == 'L' and a._required for a in type(text)._attribs) else ''
        self.assertEqual(text._node().tostring(), f'<L-2{language}>just plain text</L-2>'.encode())

    def test_scalar_coercion_not_regressed(self):
        # A *ValueVariationPoint is also a dual type: setting a scalar must still coerce and
        # store the value (a <V> is a NumericalValueVariationPoint).
        pkg = autosar.editor().arPackage['P']
        compu = pkg.element.CompuMethod['CM']
        compu.category = 'LINEAR'
        coeffs = compu.compuInternalToPhys.compuScale.append().compuRationalCoeffs
        coeffs.compuNumerator = [1.0, 2.0]
        coeffs.compuNumerator.v[0] = 42.0
        self.assertEqual([v.val() for v in coeffs.model().compuNumerator.v], [42.0, 2.0])


class CrossFileMergeZipSuite(unittest.TestCase):
    """Merging a split container's non-split-keyed multi-valued collection zips the incoming
    xml against the live children list. A leaf / mixed-string child whose content differs
    between the files deletes itself from that list mid-zip (rejecting the conflict), which
    shifts the list iterator and makes the zip skip the *next* child -- so a later member is
    silently never merged (its file() misses the second file). Snapshot the children first."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()

        def body(mid):
            return (_HDR +
                '<AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME>\n'
                '  <LONG-NAME>\n'
                '    <L-4 L="EN">first</L-4>\n'
                f'    <L-4 L="DE">{mid}</L-4>\n'    # middle member -- differs between files
                '    <L-4 L="FR">last</L-4>\n'
                '  </LONG-NAME>\n'
                '</AR-PACKAGE></AR-PACKAGES>\n</AUTOSAR>\n')

        self.fa = os.path.join(self.dir, 'a.arxml')
        self.fb = os.path.join(self.dir, 'b.arxml')
        with open(self.fa, 'w', encoding='utf-8') as f:
            f.write(body('middle'))
        with open(self.fb, 'w', encoding='utf-8') as f:
            f.write(body('DIFFERENT'))
        LoadFile(self.fa)
        LoadFile(self.fb)

    def tearDown(self):
        unloadallfiles()
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_member_after_conflict_is_still_merged(self):
        pkg = next(p for p in autosar.arPackage if p.shortName.val() == 'P')
        l4 = list(pkg.longName.l4)
        # The conflicting middle member self-deletes; EN and FR survive.
        self.assertEqual([x.val() for x in l4], ['first', 'last'])
        files = {x.val(): sorted(os.path.basename(str(f)) for f in x.file()) for x in l4}
        self.assertEqual(files['first'], ['a.arxml', 'b.arxml'])
        self.assertEqual(files['last'], ['a.arxml', 'b.arxml'],
            "the member after the conflicting one was skipped by the zip and never merged")


class LoadFileErrorAndDocGuardSuite(unittest.TestCase):
    """LoadFile edge cases. (A) A path that fails to parse must not be marked loaded: it
    grafted an empty stub into the model and set _root, so the file looked loaded (empty)
    and a later LoadFile after fixing it was silently skipped. (B) The Doc branch had no
    double-load guard, so loading the same Doc twice appended the root again, adding the
    file as a phantom second contributor to every merged container."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        unloadallfiles()
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_parse_error_is_retryable(self):
        from AutoMAT import files as fileH
        path = os.path.join(self.dir, 'f.arxml')
        with open(path, 'w', encoding='utf-8') as f:
            f.write('<AUTOSAR><UNCLOSED>\n')          # malformed
        LoadFile(path)
        self.assertIsNone(fileH.get(path)._root,
            'a failed parse marked the file loaded (empty stub) -- blocks retry')
        self.assertEqual(list(autosar.arPackage), [])
        # Fix the file and reload -- must now populate the model.
        with open(path, 'w', encoding='utf-8') as f:
            f.write(_HDR + '<AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME></AR-PACKAGE>'
                    '</AR-PACKAGES>\n</AUTOSAR>\n')
        LoadFile(path)
        self.assertEqual([p.shortName.val() for p in autosar.arPackage], ['P'])

    def test_same_doc_loaded_twice_does_not_duplicate(self):
        from AutoMAT import _xmlbridge as xmlbridge
        path = os.path.join(self.dir, 'g.arxml')
        with open(path, 'w', encoding='utf-8') as f:
            f.write(_HDR + '<AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME></AR-PACKAGE>'
                    '</AR-PACKAGES>\n</AUTOSAR>\n')
        doc = xmlbridge.parse_file(path)
        LoadFile(doc)
        LoadFile(doc)
        pkg = autosar.arPackage['P']
        self.assertEqual(len(list(pkg._nodes())), 1,
            'the same Doc loaded twice added the file as a phantom second contributor')
        self.assertEqual([os.path.basename(str(f)) for f in pkg.file()], ['g.arxml'])


class DuplicateSplitkeyKeptSuite(unittest.TestCase):
    """Children that collapse to the same splitkey (e.g. array value-spec members whose key
    has no distinguishing field, or same-named packages) must be KEPT with a warning, not
    dropped. The splitkey grouping used a dict keyed by splitkey, so every duplicate after
    the first was silently ignored -- losing data (an array [1,1,1] became [1]). Covers both
    loading and merging, ordered and non-ordered collections."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        unloadallfiles()
        shutil.rmtree(self.dir, ignore_errors=True)

    def _write(self, name, text):
        path = os.path.join(self.dir, name)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)
        return path

    @staticmethod
    def _array(*values):
        # A CONSTANT-SPECIFICATION C whose ARRAY-VALUE-SPECIFICATION.element list (ordered,
        # split-keyed) holds one NUMERICAL-VALUE-SPECIFICATION per value. Equal values ->
        # identical splitkeys.
        elems = ''.join(
            f'<NUMERICAL-VALUE-SPECIFICATION><VALUE>{v}</VALUE></NUMERICAL-VALUE-SPECIFICATION>'
            for v in values)
        return (_HDR + '<AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME><ELEMENTS>'
                '<CONSTANT-SPECIFICATION><SHORT-NAME>C</SHORT-NAME><VALUE-SPEC>'
                f'<ARRAY-VALUE-SPECIFICATION><ELEMENTS>{elems}</ELEMENTS></ARRAY-VALUE-SPECIFICATION>'
                '</VALUE-SPEC></CONSTANT-SPECIFICATION>'
                '</ELEMENTS></AR-PACKAGE></AR-PACKAGES>\n</AUTOSAR>\n')

    def _array_elements(self):
        return list(autosar.arPackage['P'].element['C'].valueSpec.element)

    @staticmethod
    def _admin(*sd_values):
        # A package P whose adminData.sdg is a non-ordered split-keyed, NON-Referrable
        # collection (SDG's splitkey is degenerate -- ',sdg' -- so every SDG collapses to
        # the same key). One SDG per value.
        sdgs = ''.join(f'<SDG GID="G"><SD GID="k">{v}</SD></SDG>' for v in sd_values)
        return (_HDR + '<AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME>'
                f'<ADMIN-DATA><SDGS>{sdgs}</SDGS></ADMIN-DATA>'
                '</AR-PACKAGE></AR-PACKAGES>\n</AUTOSAR>\n')

    def _sdgs(self):
        return list(autosar.arPackage['P'].adminData.sdg)

    # ---- loading -------------------------------------------------------
    def test_load_non_ordered_keeps_duplicates(self):
        # adminData.sdg is a non-ordered split-keyed collection with a degenerate key.
        LoadFile(self._write('a.arxml', self._admin('a', 'b', 'c')))
        self.assertEqual(len(self._sdgs()), 3,
            'duplicate same-splitkey children were dropped on load instead of kept')

    def test_load_ordered_keeps_duplicates(self):
        # ARRAY-VALUE-SPECIFICATION.element is an ordered split-keyed collection.
        LoadFile(self._write('b.arxml', self._array(1, 1, 1)))
        self.assertEqual([e.value.val() for e in self._array_elements()], [1, 1, 1],
            'duplicate array members collapsed to one on load (data loss)')

    # ---- merging -------------------------------------------------------
    def test_merge_non_ordered_keeps_duplicates(self):
        # Package P split across two files; each file's adminData carries degenerate-key
        # SDGs. The merge (append) path must keep every SDG (can't match by degenerate key
        # -> stack, never drop or force-merge).
        LoadFile(self._write('a.arxml', self._admin('a')))
        LoadFile(self._write('b.arxml', self._admin('b', 'c')))
        self.assertEqual(len(self._sdgs()), 3,
            'duplicate same-splitkey children were dropped on merge instead of kept')

    def test_merge_ordered_keeps_duplicates(self):
        # The same CONSTANT-SPECIFICATION C, split across two files, each carrying an ordered
        # array [1, 1]. The two files merge positionally; both members must survive.
        LoadFile(self._write('a.arxml', self._array(1, 1)))
        LoadFile(self._write('b.arxml', self._array(1, 1)))
        self.assertEqual([e.value.val() for e in self._array_elements()], [1, 1],
            'duplicate ordered array members collapsed on merge (data loss)')
