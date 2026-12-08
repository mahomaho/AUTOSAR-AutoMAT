"""LimitValueVariationPoint loading and val() parsing.

Limit texts are parsed as the Limit type: every notation its regex admits
(INF/-INF, decimal, scientific, hex, octal, binary) reads as its number.
A limit given as a formula, which AutoMAT does not evaluate, or as
'undefined', AUTOSAR's placeholder in its blueprints, constrains nothing:
it reads as unbounded for its side and stays in the file. Any other text
the regex rejects is not loaded and is deleted, as for any other value.

DataConstr internal constraints carry the LimitValueVariationPoint-typed
lowerLimit/upperLimit bindings.
"""
import math
import os
import shutil
import tempfile
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles
from AutoMAT.support import ModelNone


def _constr(name, lower, upper, interval='CLOSED'):
	return (f'<DATA-CONSTR><SHORT-NAME>{name}</SHORT-NAME>'
		'<DATA-CONSTR-RULES><DATA-CONSTR-RULE><INTERNAL-CONSTRS>'
		f'<LOWER-LIMIT INTERVAL-TYPE="{interval}">{lower}</LOWER-LIMIT>'
		f'<UPPER-LIMIT INTERVAL-TYPE="{interval}">{upper}</UPPER-LIMIT>'
		'</INTERNAL-CONSTRS></DATA-CONSTR-RULE></DATA-CONSTR-RULES>'
		'</DATA-CONSTR>')

_ARXML = ('<?xml version="1.0" encoding="utf-8"?>\n'
	'<AUTOSAR xmlns="http://autosar.org/schema/r4.0">'
	'<AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME><ELEMENTS>'
	+ _constr('Undef', 'undefined', 'undefined')
	+ _constr('Bad', 'unknown', 'unknown')
	+ _constr('Inf', '-INF', 'INF')
	+ _constr('Hex', '0x1', '0X1F')
	+ _constr('Flt', '-1.5', '1.5E2')
	+ _constr('Open', '1', '10', interval='OPEN')
	+ _constr('Uint64', '0', '18446744073709551615')
	+ _constr('Uint64Hex', '0', '0xffffffffffffffff')
	+ _constr('Write', '0', '1')
	+ _constr('OpenUint64', '0', '18446744073709551615', interval='OPEN')
	+ _constr('OpenSint64', '-9223372036854775808', '9223372036854775807', interval='OPEN')
	+ _constr('Formula', '0', '<SYSC-REF DEST="SW-SYSTEMCONST">/P/Max</SYSC-REF>-1')
	+ '</ELEMENTS></AR-PACKAGE></AR-PACKAGES></AUTOSAR>\n')


class LimitValueSuite(unittest.TestCase):

	@classmethod
	def setUpClass(cls):
		cls.dir = tempfile.mkdtemp()
		path = os.path.join(cls.dir, 'constrs.arxml')
		with open(path, 'w', encoding='utf-8') as f:
			f.write(_ARXML)
		LoadFile(path)

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()
		shutil.rmtree(cls.dir, ignore_errors=True)

	@staticmethod
	def _limits(name):
		ic = getattr(autosar.P, name).dataConstrRule[0].internalConstrs
		return ic.lowerLimit.val(), ic.upperLimit.val()

	def test_invalid_limit_is_not_loaded_and_deleted(self):
		ic = autosar.P.Bad.dataConstrRule[0].internalConstrs
		self.assertIs(ic.lowerLimit, ModelNone)
		self.assertIs(ic.upperLimit, ModelNone)
		self.assertNotIn(b'unknown', ic._node().tostring())

	def test_undefined_limit_reads_unbounded_and_is_kept(self):
		self.assertEqual(self._limits('Undef'), (-math.inf, math.inf))
		self.assertEqual(autosar.P.Undef.dataConstrRule[0].internalConstrs._node().tostring().count(b'undefined'), 2)

	def test_formula_limit_reads_unbounded_and_is_kept(self):
		self.assertEqual(self._limits('Formula'), (0, math.inf))
		self.assertIn(b'<SYSC-REF DEST="SW-SYSTEMCONST">/P/Max</SYSC-REF>-1', autosar.P.Formula.dataConstrRule[0].internalConstrs._node().tostring())

	def test_inf_literals(self):
		self.assertEqual(self._limits('Inf'), (-math.inf, math.inf))

	def test_hex_literals(self):
		self.assertEqual(self._limits('Hex'), (1, 31))

	def test_float_literals(self):
		self.assertEqual(self._limits('Flt'), (-1.5, 150.0))

	def test_open_interval_excludes_bounds(self):
		lo, hi = self._limits('Open')
		self.assertEqual(lo, math.nextafter(1.0, math.inf))
		self.assertEqual(hi, math.nextafter(10.0, -math.inf))

	# 2**64 - 1 is no double: as a float it would read and write as 2**64
	def test_integer_beyond_double_reads_exact(self):
		self.assertEqual(self._limits('Uint64'), (0, 2**64 - 1))
		self.assertEqual(self._limits('Uint64Hex'), (0, 2**64 - 1))

	def test_integer_beyond_double_writes_exact(self):
		ic = autosar.P.Write.dataConstrRule[0].internalConstrs
		ic.editor().upperLimit = 2**64 - 1
		self.assertEqual(ic.upperLimit._text(), '18446744073709551615')
		self.assertEqual(ic.upperLimit.val(), 2**64 - 1)

	# the float next to a limit beyond 2**53 would exclude integers inside the interval
	def test_open_interval_beyond_double_excludes_only_the_bound(self):
		self.assertEqual(self._limits('OpenUint64'), (math.nextafter(0.0, math.inf), 2**64 - 2))
		self.assertEqual(self._limits('OpenSint64'), (-2**63 + 1, 2**63 - 2))


if __name__ == '__main__':
	unittest.main()
