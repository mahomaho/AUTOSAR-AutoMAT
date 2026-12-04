"""Writing an invalid value to a property must raise and leave the model
(and XML) unchanged.

Two flavours:
  - AUTOSAR model property: the leaf's simple type validates on coercion
    (e.g. an Identifier whose regex the string does not fulfill).
  - BSW (ECUC) parameter value: the constraints live on the parameter
    DEFINITION -- MIN/MAX of an EcucIntegerParamDef, REGULAR-EXPRESSION of
    an EcucStringParamDef, the literal set of an EcucEnumerationParamDef.
    Both the overwrite path (param value exists) and the create path
    (first write) must reject.
"""
import os
import shutil
import tempfile
import unittest

from AutoMAT import autosar, LoadFile, ModelNone
from AutoMAT.files import unloadallfiles

_HDR = ('<?xml version="1.0" encoding="utf-8"?>\n'
        '<AUTOSAR xmlns="http://autosar.org/schema/r4.0">\n')

_INVALID = (AssertionError, ValueError)


def _write(text):
	fd, path = tempfile.mkstemp(suffix='.arxml')
	os.close(fd)
	with open(path, 'w', encoding='utf-8') as f:
		f.write(text)
	return path


class AutosarInvalidWriteSuite(unittest.TestCase):
	"""A model property write with a value its simple type rejects."""

	def setUp(self):
		self.path = _write(_HDR +
			'<AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME><ELEMENTS>'
			'<SW-BASE-TYPE><SHORT-NAME>B</SHORT-NAME></SW-BASE-TYPE>'
			'</ELEMENTS></AR-PACKAGE></AR-PACKAGES>\n</AUTOSAR>\n')
		LoadFile(self.path)

	def tearDown(self):
		unloadallfiles()
		os.unlink(self.path)

	def test_string_regex_violation_rejected(self):
		pkg = autosar.arPackage['P']
		with self.assertRaises(_INVALID):
			pkg.editor().shortName = '1 bad name!'	# Identifier regex violation
		# The write must not have gone through -- model and XML unchanged.
		self.assertEqual(pkg.shortName.val(), 'P')
		self.assertNotIn(b'1 bad name!', autosar._node().tostring())
		# An acceptable value is written.
		pkg.editor().shortName = 'Renamed_1'
		self.assertEqual(pkg.shortName.val(), 'Renamed_1')

	def test_positive_integer_zero_ok_negative_rejected(self):
		# baseTypeSize is a PositiveInteger: its regex admits no sign (min is
		# 0), so 0 must be accepted and a negative rejected -- for BOTH int
		# and string input (int input is validated via its canonical decimal
		# form against the same regex).
		b = autosar.P.B
		b.editor().baseTypeSize = 0
		self.assertEqual(int(b.baseTypeSize.val()), 0)
		with self.assertRaises(_INVALID):
			b.editor().baseTypeSize = -1		# Python int
		self.assertEqual(int(b.baseTypeSize.val()), 0)
		with self.assertRaises(_INVALID):
			b.editor().baseTypeSize = '-1'		# string
		self.assertEqual(int(b.baseTypeSize.val()), 0)
		self.assertNotIn(b'-1', b._node().tostring())
		# An acceptable value is written.
		b.editor().baseTypeSize = 8
		self.assertEqual(int(b.baseTypeSize.val()), 8)

	def test_positive_integer_max_enforced_on_value(self):
		# The documented range 0..4294967295 is emitted as _min/_max by the
		# generator (the regex cannot express an upper bound).
		b = autosar.P.B
		b.editor().baseTypeSize = 0xFFFFFFFF	# documented maximum: ok
		self.assertEqual(int(b.baseTypeSize.val()), 0xFFFFFFFF)
		with self.assertRaises(_INVALID):
			b.editor().baseTypeSize = 0x100000000	# above max, int input
		self.assertEqual(int(b.baseTypeSize.val()), 0xFFFFFFFF)
		with self.assertRaises(_INVALID):
			# '4294967296' fulfills the regex (any digit string does) but
			# exceeds the documented range 0..0xFFFFFFFF.
			b.editor().baseTypeSize = '4294967296'
		self.assertEqual(int(b.baseTypeSize.val()), 0xFFFFFFFF)

	def test_positive_unlimited_integer_no_upper_bound(self):
		# CompuScale.mask is a PositiveUnlimitedInteger: same regex family as
		# PositiveInteger (no sign admitted -> negatives rejected for int and
		# string input alike) but with NO documented maximum.
		pkg = autosar.editor().arPackage['P']
		scale = pkg.element.CompuMethod['CM'].compuInternalToPhys.compuScale.append()
		scale.mask = 5								# acceptable value
		sm = scale.model()
		self.assertEqual(int(sm.mask.val()), 5)
		scale.mask = 0xFFFFFFFFFF					# > 32 bit: fine, unlimited
		self.assertEqual(int(sm.mask.val()), 0xFFFFFFFFFF)
		with self.assertRaises(_INVALID):
			scale.mask = -1							# Python int
		self.assertEqual(int(sm.mask.val()), 0xFFFFFFFFFF)
		with self.assertRaises(_INVALID):
			scale.mask = '-1'						# string
		self.assertEqual(int(sm.mask.val()), 0xFFFFFFFFFF)

	def test_primitive_identifier_attribute_regex(self):
		# SHORT-LABEL on a value variation point is a PRIMITIVE-IDENTIFIER
		# xml attribute ([a-zA-Z]([a-zA-Z0-9]|_[a-zA-Z0-9])*_?): attribute
		# writes coerce through the simple type, so the regex gates them.
		pkg = autosar.editor().arPackage['P']
		compu = pkg.element.CompuMethod['CM2']
		compu.category = 'LINEAR'
		coeffs = compu.compuInternalToPhys.compuScale.append().compuRationalCoeffs
		coeffs.compuNumerator = [1.0]
		v = compu.model().compuInternalToPhys.compuScale[0].compuRationalCoeffs.compuNumerator.v[0]
		v.editor().shortLabel = 'Ok_1'				# acceptable value
		self.assertEqual(str(v.shortLabel), 'Ok_1')
		with self.assertRaises(_INVALID):
			v.editor().shortLabel = '1bad'			# must start with a letter
		self.assertEqual(str(v.shortLabel), 'Ok_1')
		self.assertNotIn(b'1bad', v._node().tostring())


class NonSplitableSplitWriteSuite(unittest.TestCase):
	"""A write that would split a non-splitable property across files must
	raise and leave the model and every file untouched. CATEGORY is a plain
	Element property (no splitkey) on a package split across two files."""

	def setUp(self):
		self.dir = tempfile.mkdtemp()

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.dir, ignore_errors=True)

	def _load_split(self, a_extra='', b_extra=''):
		def body(extra, elem):
			return (_HDR + '<AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME>'
					+ extra + '<ELEMENTS><SW-BASE-TYPE><SHORT-NAME>' + elem
					+ '</SHORT-NAME></SW-BASE-TYPE></ELEMENTS>'
					'</AR-PACKAGE></AR-PACKAGES>\n</AUTOSAR>\n')
		self.fa = os.path.join(self.dir, 'a.arxml')
		self.fb = os.path.join(self.dir, 'b.arxml')
		with open(self.fa, 'w', encoding='utf-8') as f:
			f.write(body(a_extra, 'B1'))
		with open(self.fb, 'w', encoding='utf-8') as f:
			f.write(body(b_extra, 'B2'))
		LoadFile(self.fa)
		LoadFile(self.fb)
		return autosar.arPackage['P']

	def test_create_on_single_file_parent_without_file_ok(self):
		# A parent residing in a single file is unambiguous: creating a new
		# non-splitable property without pinning a file is fine and lands in
		# that file.
		self.fa = os.path.join(self.dir, 'a.arxml')
		with open(self.fa, 'w', encoding='utf-8') as f:
			f.write(_HDR + '<AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME>'
					'</AR-PACKAGE></AR-PACKAGES>\n</AUTOSAR>\n')
		LoadFile(self.fa)
		pkg = autosar.arPackage['P']
		pkg.editor().category = 'X'
		self.assertEqual(pkg.category.val(), 'X')
		self.assertEqual([os.path.basename(str(f)) for f in pkg.category.file()],
				['a.arxml'])

	def test_create_on_split_parent_without_file_creates_in_all(self):
		# The not-set property has no owning file yet; without a pinned file
		# the SAME value is created in every contributor file -- the
		# contributions stay equal, so they merge back into one property on
		# the next load (upper multiplicity 1 holds in every file).
		pkg = self._load_split()
		pkg.editor().category = 'X'
		self.assertEqual(pkg.category.val(), 'X')
		self.assertEqual(sorted(os.path.basename(str(f)) for f in pkg.category.file()),
				['a.arxml', 'b.arxml'])
		for node in pkg._nodes():
			self.assertIn(b'CATEGORY', node.tostring(),
					'the value must be written to ' + node.base)
		# Survives a save/reload round trip as ONE merged property.
		autosar.editor().save()
		unloadallfiles()
		LoadFile(self.fa)
		LoadFile(self.fb)
		pkg = autosar.arPackage['P']
		self.assertEqual(pkg.category.val(), 'X')
		self.assertEqual(sorted(os.path.basename(str(f)) for f in pkg.category.file()),
				['a.arxml', 'b.arxml'])

	def test_create_on_split_parent_with_pinned_file_stays_single(self):
		# Pinning a file puts the new property in that file only.
		pkg = self._load_split()
		pkg.editor(self.fa).category = 'X'
		self.assertEqual(pkg.category.val(), 'X')
		self.assertEqual([os.path.basename(str(f)) for f in pkg.category.file()],
				['a.arxml'])

	def test_existing_in_one_file_other_file_pinned_rejected(self):
		# The property lives in file A; an editor pinned to file B may not
		# write a different value there -- that would split the non-splitable
		# property's content across the two files.
		pkg = self._load_split(a_extra='<CATEGORY>X</CATEGORY>')
		self.assertEqual([os.path.basename(str(f)) for f in pkg.category.file()],
				['a.arxml'])
		with self.assertRaises(_INVALID):
			autosar.editor(self.fb).arPackage['P'].category = 'Y'
		self.assertEqual(pkg.category.val(), 'X', 'the rejected write changed the value')
		b_node = next(n for n in pkg._nodes() if str(n.base).endswith('b.arxml'))
		self.assertNotIn(b'CATEGORY', b_node.tostring(),
				'the rejected write left xml behind in the pinned file')
		# An acceptable write: without a pinned file the value is overwritten
		# where it lives.
		pkg.editor().category = 'Z'
		self.assertEqual(pkg.category.val(), 'Z')
		self.assertEqual([os.path.basename(str(f)) for f in pkg.category.file()],
				['a.arxml'])


class EcucInvalidWriteSuite(unittest.TestCase):
	"""An ECUC parameter value write violating its definition's constraints."""

	def setUp(self):
		self.path = _write(_HDR +
			'<AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME><ELEMENTS>'
			'<ECUC-MODULE-DEF><SHORT-NAME>Def</SHORT-NAME>'
			'<SUPPORTED-CONFIG-VARIANTS><SUPPORTED-CONFIG-VARIANT>VARIANT-PRE-COMPILE</SUPPORTED-CONFIG-VARIANT></SUPPORTED-CONFIG-VARIANTS>'
			'<CONTAINERS><ECUC-PARAM-CONF-CONTAINER-DEF><SHORT-NAME>Cont</SHORT-NAME>'
			'<PARAMETERS>'
			'<ECUC-INTEGER-PARAM-DEF><SHORT-NAME>Count</SHORT-NAME><MAX>10</MAX><MIN>1</MIN></ECUC-INTEGER-PARAM-DEF>'
			'<ECUC-INTEGER-PARAM-DEF><SHORT-NAME>Count2</SHORT-NAME><MAX>10</MAX><MIN>1</MIN></ECUC-INTEGER-PARAM-DEF>'
			'<ECUC-STRING-PARAM-DEF><SHORT-NAME>Name</SHORT-NAME>'
			'<ECUC-STRING-PARAM-DEF-VARIANTS><ECUC-STRING-PARAM-DEF-CONDITIONAL>'
			'<REGULAR-EXPRESSION>[A-Z][a-z]+</REGULAR-EXPRESSION>'
			'</ECUC-STRING-PARAM-DEF-CONDITIONAL></ECUC-STRING-PARAM-DEF-VARIANTS>'
			'</ECUC-STRING-PARAM-DEF>'
			'<ECUC-ENUMERATION-PARAM-DEF><SHORT-NAME>Mode</SHORT-NAME><LITERALS>'
			'<ECUC-ENUMERATION-LITERAL-DEF><SHORT-NAME>FAST</SHORT-NAME></ECUC-ENUMERATION-LITERAL-DEF>'
			'<ECUC-ENUMERATION-LITERAL-DEF><SHORT-NAME>SLOW</SHORT-NAME></ECUC-ENUMERATION-LITERAL-DEF>'
			'</LITERALS></ECUC-ENUMERATION-PARAM-DEF>'
			'</PARAMETERS>'
			'</ECUC-PARAM-CONF-CONTAINER-DEF></CONTAINERS></ECUC-MODULE-DEF>'
			'<ECUC-MODULE-CONFIGURATION-VALUES><SHORT-NAME>Cfg</SHORT-NAME>'
			'<DEFINITION-REF DEST="ECUC-MODULE-DEF">/P/Def</DEFINITION-REF>'
			'<CONTAINERS><ECUC-CONTAINER-VALUE><SHORT-NAME>Cont</SHORT-NAME>'
			'<DEFINITION-REF DEST="ECUC-PARAM-CONF-CONTAINER-DEF">/P/Def/Cont</DEFINITION-REF>'
			'<PARAMETER-VALUES>'
			'<ECUC-NUMERICAL-PARAM-VALUE><DEFINITION-REF DEST="ECUC-INTEGER-PARAM-DEF">/P/Def/Cont/Count</DEFINITION-REF><VALUE>5</VALUE></ECUC-NUMERICAL-PARAM-VALUE>'
			'<ECUC-TEXTUAL-PARAM-VALUE><DEFINITION-REF DEST="ECUC-STRING-PARAM-DEF">/P/Def/Cont/Name</DEFINITION-REF><VALUE>Abc</VALUE></ECUC-TEXTUAL-PARAM-VALUE>'
			'<ECUC-TEXTUAL-PARAM-VALUE><DEFINITION-REF DEST="ECUC-ENUMERATION-PARAM-DEF">/P/Def/Cont/Mode</DEFINITION-REF><VALUE>FAST</VALUE></ECUC-TEXTUAL-PARAM-VALUE>'
			'</PARAMETER-VALUES>'
			'</ECUC-CONTAINER-VALUE></CONTAINERS>'
			'</ECUC-MODULE-CONFIGURATION-VALUES>'
			'</ELEMENTS></AR-PACKAGE></AR-PACKAGES>\n</AUTOSAR>\n')
		LoadFile(self.path)
		self.cont = autosar.P.Cfg.Cont

	def tearDown(self):
		unloadallfiles()
		os.unlink(self.path)

	def test_integer_out_of_range_rejected(self):
		# The def's MIN/MAX (1..10) tightens the write far beyond what the
		# value's simple type admits: 99 is a perfectly fine (Positive)Integer,
		# but the TIGHTEST limit -- the aggregation's definition -- wins.
		with self.assertRaises(_INVALID):
			self.cont.editor().Count = 99		# above def MAX 10 (type-valid)
		self.assertEqual(int(self.cont.Count.val()), 5)
		with self.assertRaises(_INVALID):
			self.cont.editor().Count = 0		# below def MIN 1 (type-valid)
		self.assertEqual(int(self.cont.Count.val()), 5)
		# An acceptable value (the def's boundary) is written.
		self.cont.editor().Count = 10
		self.assertEqual(int(self.cont.Count.val()), 10)

	def test_integer_create_out_of_range_rejected(self):
		# Count2 has no value yet -- the CREATE path must validate too.
		with self.assertRaises(_INVALID):
			self.cont.editor().Count2 = 99
		self.assertIs(self.cont.Count2, ModelNone,
				'the rejected write left a half-created parameter value behind')
		self.assertNotIn(b'99', self.cont._node().tostring())
		# An acceptable value creates the parameter.
		self.cont.editor().Count2 = 1
		self.assertEqual(int(self.cont.Count2.val()), 1)

	def test_string_regex_violation_rejected(self):
		with self.assertRaises(_INVALID):
			self.cont.editor().Name = 'lowercase_only!'	# regex is [A-Z][a-z]+
		self.assertEqual(self.cont.Name.val(), 'Abc')
		# An acceptable value is written.
		self.cont.editor().Name = 'Good'
		self.assertEqual(self.cont.Name.val(), 'Good')

	def test_enum_literal_rejected(self):
		with self.assertRaises(_INVALID):
			self.cont.editor().Mode = 'TURBO'	# not a literal of the def
		self.assertEqual(self.cont.Mode.val(), 'FAST')
		# An acceptable literal is written.
		self.cont.editor().Mode = 'SLOW'
		self.assertEqual(self.cont.Mode.val(), 'SLOW')

	def test_valid_writes_still_accepted(self):
		ed = self.cont.editor()
		ed.Count = 7
		ed.Count2 = 2
		ed.Name = 'Xyz'
		ed.Mode = 'SLOW'
		self.assertEqual(int(self.cont.Count.val()), 7)
		self.assertEqual(int(self.cont.Count2.val()), 2)
		self.assertEqual(self.cont.Name.val(), 'Xyz')
		self.assertEqual(self.cont.Mode.val(), 'SLOW')


if __name__ == '__main__':
	unittest.main()
