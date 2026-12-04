"""GoMAT's inline-editor decision chain over ECUC parameter values.

GoMAT's Delegate.createEditor probes `binding._get_desttype_class()` to
detect documentation-style content (edited via the rich-text dialog). For
ECUC parameters the binding is an EcucAggregation whose desttype dict is
empty (the Ecuc DEFINITION decides the value type, not an XSD union) --
`next(iter({}.values()))` raised StopIteration, escaped createEditor, and
Qt silently aborted editor creation: double-clicking any ECUC parameter in
GoMAT did nothing.

The tests replicate the delegate's decision chain (without Qt) across the
ECUC parameter kinds and pin that each one resolves to an editor.
"""
import os
import tempfile
import unittest

from AutoMAT import autosar, LoadFile, complexbase, autosar_r4p0
from AutoMAT.files import unloadallfiles

_HDR = ('<?xml version="1.0" encoding="utf-8"?>\n'
        '<AUTOSAR xmlns="http://autosar.org/schema/r4.0">\n')


def _editor_kind(automat):
	"""Mirror GoMAT Delegate.createEditor's decision chain; returns the kind
	of editor it would build, or 'none' where it returns no editor."""
	if isinstance(automat, autosar_r4p0.Group.EcucIndexableValue):
		binding = automat.ecucBinding()
	elif isinstance(automat, complexbase.ContainerBase):
		binding = automat.binding()
	else:
		binding = automat
		if automat and binding.upperMultiplicity() == 1:
			automat = automat[0]
	try:
		_dtc = binding._get_desttype_class()
		complex_prop = (isinstance(_dtc, type)
			and not issubclass(_dtc, complexbase.ModelReference)
			and not hasattr(_dtc, '_valueType'))
	except (AttributeError, StopIteration):
		complex_prop = False
	if not binding.isProperty():
		return 'combo-types'
	elif complex_prop:
		return 'none'
	elif binding.values:
		vals = binding.values()
		return 'none' if len(vals) == 0 else 'combo'
	return 'lineedit'


class EcucParameterEditorChainSuite(unittest.TestCase):

	def setUp(self):
		fd, self.path = tempfile.mkstemp(suffix='.arxml')
		os.close(fd)
		with open(self.path, 'w', encoding='utf-8') as f:
			f.write(_HDR +
				'<AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME><ELEMENTS>'
				'<ECUC-MODULE-DEF><SHORT-NAME>Def</SHORT-NAME>'
				'<CONTAINERS><ECUC-PARAM-CONF-CONTAINER-DEF><SHORT-NAME>Cont</SHORT-NAME>'
				'<PARAMETERS>'
				'<ECUC-INTEGER-PARAM-DEF><SHORT-NAME>Count</SHORT-NAME><MAX>10</MAX><MIN>1</MIN></ECUC-INTEGER-PARAM-DEF>'
				'<ECUC-BOOLEAN-PARAM-DEF><SHORT-NAME>Flag</SHORT-NAME></ECUC-BOOLEAN-PARAM-DEF>'
				'<ECUC-ENUMERATION-PARAM-DEF><SHORT-NAME>Mode</SHORT-NAME><LITERALS>'
				'<ECUC-ENUMERATION-LITERAL-DEF><SHORT-NAME>FAST</SHORT-NAME></ECUC-ENUMERATION-LITERAL-DEF>'
				'<ECUC-ENUMERATION-LITERAL-DEF><SHORT-NAME>SLOW</SHORT-NAME></ECUC-ENUMERATION-LITERAL-DEF>'
				'</LITERALS></ECUC-ENUMERATION-PARAM-DEF>'
				'<ECUC-STRING-PARAM-DEF><SHORT-NAME>Name</SHORT-NAME></ECUC-STRING-PARAM-DEF>'
				'</PARAMETERS>'
				'</ECUC-PARAM-CONF-CONTAINER-DEF></CONTAINERS></ECUC-MODULE-DEF>'
				'<ECUC-MODULE-CONFIGURATION-VALUES><SHORT-NAME>Cfg</SHORT-NAME>'
				'<DEFINITION-REF DEST="ECUC-MODULE-DEF">/P/Def</DEFINITION-REF>'
				'<CONTAINERS><ECUC-CONTAINER-VALUE><SHORT-NAME>Cont</SHORT-NAME>'
				'<DEFINITION-REF DEST="ECUC-PARAM-CONF-CONTAINER-DEF">/P/Def/Cont</DEFINITION-REF>'
				'<PARAMETER-VALUES>'
				'<ECUC-NUMERICAL-PARAM-VALUE><DEFINITION-REF DEST="ECUC-INTEGER-PARAM-DEF">/P/Def/Cont/Count</DEFINITION-REF><VALUE>5</VALUE></ECUC-NUMERICAL-PARAM-VALUE>'
				'<ECUC-NUMERICAL-PARAM-VALUE><DEFINITION-REF DEST="ECUC-BOOLEAN-PARAM-DEF">/P/Def/Cont/Flag</DEFINITION-REF><VALUE>1</VALUE></ECUC-NUMERICAL-PARAM-VALUE>'
				'<ECUC-TEXTUAL-PARAM-VALUE><DEFINITION-REF DEST="ECUC-ENUMERATION-PARAM-DEF">/P/Def/Cont/Mode</DEFINITION-REF><VALUE>FAST</VALUE></ECUC-TEXTUAL-PARAM-VALUE>'
				'<ECUC-TEXTUAL-PARAM-VALUE><DEFINITION-REF DEST="ECUC-STRING-PARAM-DEF">/P/Def/Cont/Name</DEFINITION-REF><VALUE>Abc</VALUE></ECUC-TEXTUAL-PARAM-VALUE>'
				'</PARAMETER-VALUES>'
				'</ECUC-CONTAINER-VALUE></CONTAINERS>'
				'</ECUC-MODULE-CONFIGURATION-VALUES>'
				'</ELEMENTS></AR-PACKAGE></AR-PACKAGES>\n</AUTOSAR>\n')
		LoadFile(self.path)
		self.params = {pv.definition.ref().shortName.val(): pv
				for pv in autosar.P.Cfg.Cont.parameterValue}

	def tearDown(self):
		unloadallfiles()
		os.unlink(self.path)

	def test_get_desttype_class_does_not_raise_for_ecuc_bindings(self):
		# The regression: next(iter({}.values())) raised StopIteration, which
		# escaped GoMAT's createEditor and killed inline editing.
		for name, pv in self.params.items():
			dtc = pv.ecucBinding()._get_desttype_class()
			self.assertIsNone(dtc, f'{name}: expected None for an Ecuc binding')

	def test_every_ecuc_parameter_kind_resolves_an_editor(self):
		expected = {'Count': 'lineedit',	# integer -> free text with validator
					'Flag': 'combo',		# boolean -> true/false
					'Mode': 'combo',		# enumeration -> literals
					'Name': 'lineedit'}		# string -> free text
		for name, kind in expected.items():
			self.assertEqual(_editor_kind(self.params[name]), kind,
					f'{name}: no usable editor -- double-click would do nothing')


if __name__ == '__main__':
	unittest.main()
