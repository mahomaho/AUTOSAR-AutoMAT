"""LimitValueVariationPoint.val() parsing.

Limit texts are parsed deliberately (INF/-INF, decimal, scientific, hex)
-- never eval()'d as Python. Non-numeric text (vendor defs write e.g.
'undefined'; a variation-point limit may carry an unresolved
system-constant formula) constrains nothing: it reads as the unbounded
value for its side, instead of raising NameError from inside eval.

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
	+ _constr('Inf', '-INF', 'INF')
	+ _constr('Hex', '-0x10', '0x10')
	+ _constr('Flt', '-1.5', '1.5E2')
	+ _constr('Open', '1', '10', interval='OPEN')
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

	def test_non_numeric_reads_unbounded(self):
		self.assertEqual(self._limits('Undef'), (-math.inf, math.inf))

	def test_inf_literals(self):
		self.assertEqual(self._limits('Inf'), (-math.inf, math.inf))

	def test_hex_literals(self):
		self.assertEqual(self._limits('Hex'), (-16.0, 16.0))

	def test_float_literals(self):
		self.assertEqual(self._limits('Flt'), (-1.5, 150.0))

	def test_open_interval_excludes_bounds(self):
		lo, hi = self._limits('Open')
		self.assertEqual(lo, math.nextafter(1.0, math.inf))
		self.assertEqual(hi, math.nextafter(10.0, -math.inf))


if __name__ == '__main__':
	unittest.main()
