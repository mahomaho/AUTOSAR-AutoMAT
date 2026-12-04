"""GoMAT property-view tooltips: the `_ecuc_doc` text source.

Property-row tooltips funnel through GoMAT's `_ecuc_doc(binding)`: an ecuc
binding shows its parameter DEFINITION's desc/introduction, anything else
falls back to the binding's descriptor docstring (the XSD documentation).

The regression: the ecuc-vs-plain discrimination was `getattr(binding,
'_definition', None) is None` -- but a plain Aggregation inherits
ModelList's attribute projection, so the unknown `_definition` reads as
ModelNone (never None). The identity test sent every non-ecuc property down
the ecuc path, which found no desc/introduction on ModelNone and returned
'' : all property tooltips went blank.

The function under test is extracted LIVE from GoMAT.py (ast), so this
suite pins the shipped code, not a replica. `_container_to_plaintext` is
stubbed -- the contract under test is the branch selection, not the
plaintext rendering.
"""
import ast
import os
import shutil
import tempfile
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

_HDR = ('<?xml version="1.0" encoding="utf-8"?>\n'
        '<AUTOSAR xmlns="http://autosar.org/schema/r4.0">\n')

_GOMAT = os.path.join(os.path.dirname(__file__), '..', '..', 'GoMAT.py')


def _extract_ecuc_doc():
	"""The live `_ecuc_doc` from GoMAT.py, with plaintext rendering stubbed."""
	src = open(_GOMAT, encoding='utf-8').read()
	fn = next(n for n in ast.walk(ast.parse(src))
			if isinstance(n, ast.FunctionDef) and n.name == '_ecuc_doc')
	ns = {'_container_to_plaintext':
			lambda c: str(c.l2[0].val()) if getattr(c, 'l2', None) else ''}
	exec(compile(ast.Module(body=[fn], type_ignores=[]), 'GoMAT.py', 'exec'), ns)
	return ns['_ecuc_doc']


class EcucDocTooltipSuite(unittest.TestCase):

	def setUp(self):
		self.dir = tempfile.mkdtemp()
		self.path = os.path.join(self.dir, 'a.arxml')
		with open(self.path, 'w', encoding='utf-8') as f:
			f.write(_HDR +
				'<AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME><ELEMENTS>'
				'<SW-BASE-TYPE><SHORT-NAME>B</SHORT-NAME><BASE-TYPE-SIZE>8</BASE-TYPE-SIZE></SW-BASE-TYPE>'
				'<ECUC-MODULE-DEF><SHORT-NAME>Def</SHORT-NAME><CONTAINERS>'
				'<ECUC-PARAM-CONF-CONTAINER-DEF><SHORT-NAME>Cont</SHORT-NAME><PARAMETERS>'
				'<ECUC-INTEGER-PARAM-DEF><SHORT-NAME>Count</SHORT-NAME>'
				'<DESC><L-2 L="EN">The count parameter doc.</L-2></DESC>'
				'</ECUC-INTEGER-PARAM-DEF></PARAMETERS></ECUC-PARAM-CONF-CONTAINER-DEF>'
				'</CONTAINERS></ECUC-MODULE-DEF>'
				'<ECUC-MODULE-CONFIGURATION-VALUES><SHORT-NAME>Cfg</SHORT-NAME>'
				'<DEFINITION-REF DEST="ECUC-MODULE-DEF">/P/Def</DEFINITION-REF>'
				'<CONTAINERS><ECUC-CONTAINER-VALUE><SHORT-NAME>Cont</SHORT-NAME>'
				'<DEFINITION-REF DEST="ECUC-PARAM-CONF-CONTAINER-DEF">/P/Def/Cont</DEFINITION-REF>'
				'<PARAMETER-VALUES><ECUC-NUMERICAL-PARAM-VALUE>'
				'<DEFINITION-REF DEST="ECUC-INTEGER-PARAM-DEF">/P/Def/Cont/Count</DEFINITION-REF>'
				'<VALUE>5</VALUE>'
				'</ECUC-NUMERICAL-PARAM-VALUE></PARAMETER-VALUES>'
				'</ECUC-CONTAINER-VALUE></CONTAINERS></ECUC-MODULE-CONFIGURATION-VALUES>'
				'</ELEMENTS></AR-PACKAGE></AR-PACKAGES>\n</AUTOSAR>\n')
		LoadFile(self.path)
		self.ecuc_doc = _extract_ecuc_doc()

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.dir, ignore_errors=True)

	def test_plain_property_tooltip_is_binding_docstring(self):
		agg = next(a for a in autosar.P.B.aggregations() if a.name() == 'baseTypeSize')
		doc = self.ecuc_doc(agg)
		self.assertTrue(doc, 'plain property tooltip is blank (regression: '
				'ModelNone _definition mistaken for an ecuc binding)')
		self.assertEqual(doc, agg.__doc__)

	def test_ecuc_binding_tooltip_is_definition_desc(self):
		pv = next(iter(autosar.P.Cfg.Cont.parameterValue))
		self.assertEqual(self.ecuc_doc(pv.ecucBinding()), 'The count parameter doc.')


if __name__ == '__main__':
	unittest.main()
