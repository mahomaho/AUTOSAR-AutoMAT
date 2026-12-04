"""A parameter or reference value without its value child cannot be
evaluated, so the ecuc access layer treats it as non-existing: reading it
through its container gives ModelNone (an empty list for multi-valued
definitions), dir() does not advertise it, and its ecucAggregations()
entry holds no values. The element itself is NOT touched: it stays in the
raw parameterValue/referenceValue lists and in the xml, and a save writes
it back unchanged.

One suite per value kind: every subcontainer of <PARAMETER-VALUES>
(ECUC-TEXTUAL-PARAM-VALUE, ECUC-NUMERICAL-PARAM-VALUE,
ECUC-ADD-INFO-PARAM-VALUE) and of <REFERENCE-VALUES>
(ECUC-REFERENCE-VALUE, ECUC-INSTANCE-REFERENCE-VALUE).
"""
import contextlib
import io
import os
import tempfile
import unittest

from AutoMAT import autosar, LoadFile, ModelNone
from AutoMAT.files import unloadallfiles

_HDR = ('<?xml version="1.0" encoding="utf-8"?>\n'
        '<AUTOSAR xmlns="http://autosar.org/schema/r4.0">\n')

# One module def with a definition for every value kind under test, plus
# the Keep string param that pins that valid siblings stay readable.
_DEFS = (
	'<ECUC-MODULE-DEF><SHORT-NAME>Def</SHORT-NAME>'
	'<CONTAINERS><ECUC-PARAM-CONF-CONTAINER-DEF><SHORT-NAME>Cont</SHORT-NAME>'
	'<PARAMETERS>'
	'<ECUC-STRING-PARAM-DEF><SHORT-NAME>Txt</SHORT-NAME></ECUC-STRING-PARAM-DEF>'
	'<ECUC-INTEGER-PARAM-DEF><SHORT-NAME>Num</SHORT-NAME></ECUC-INTEGER-PARAM-DEF>'
	'<ECUC-INTEGER-PARAM-DEF><SHORT-NAME>Multi</SHORT-NAME><UPPER-MULTIPLICITY>2</UPPER-MULTIPLICITY></ECUC-INTEGER-PARAM-DEF>'
	'<ECUC-ADD-INFO-PARAM-DEF><SHORT-NAME>Info</SHORT-NAME></ECUC-ADD-INFO-PARAM-DEF>'
	'<ECUC-STRING-PARAM-DEF><SHORT-NAME>Keep</SHORT-NAME></ECUC-STRING-PARAM-DEF>'
	'</PARAMETERS>'
	'<REFERENCES>'
	'<ECUC-REFERENCE-DEF><SHORT-NAME>Ref</SHORT-NAME></ECUC-REFERENCE-DEF>'
	'<ECUC-INSTANCE-REFERENCE-DEF><SHORT-NAME>IRef</SHORT-NAME></ECUC-INSTANCE-REFERENCE-DEF>'
	'</REFERENCES>'
	'</ECUC-PARAM-CONF-CONTAINER-DEF></CONTAINERS></ECUC-MODULE-DEF>'
)

_KEEP = ('<ECUC-TEXTUAL-PARAM-VALUE>'
         '<DEFINITION-REF DEST="ECUC-STRING-PARAM-DEF">/P/Def/Cont/Keep</DEFINITION-REF>'
         '<VALUE>keepme</VALUE></ECUC-TEXTUAL-PARAM-VALUE>')


def _arxml(parameter_values='', reference_values=''):
	body = ''
	if parameter_values:
		body += '<PARAMETER-VALUES>' + parameter_values + '</PARAMETER-VALUES>'
	if reference_values:
		body += '<REFERENCE-VALUES>' + reference_values + '</REFERENCE-VALUES>'
	return (_HDR +
		'<AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME><ELEMENTS>'
		+ _DEFS +
		'<ECUC-MODULE-CONFIGURATION-VALUES><SHORT-NAME>Cfg</SHORT-NAME>'
		'<DEFINITION-REF DEST="ECUC-MODULE-DEF">/P/Def</DEFINITION-REF>'
		'<CONTAINERS><ECUC-CONTAINER-VALUE><SHORT-NAME>Cont</SHORT-NAME>'
		'<DEFINITION-REF DEST="ECUC-PARAM-CONF-CONTAINER-DEF">/P/Def/Cont</DEFINITION-REF>'
		+ body +
		'</ECUC-CONTAINER-VALUE></CONTAINERS>'
		'</ECUC-MODULE-CONFIGURATION-VALUES>'
		'</ELEMENTS></AR-PACKAGE></AR-PACKAGES>\n</AUTOSAR>\n')


class _ValuelessBase(unittest.TestCase):
	"""Shared load + assertions; subclasses set the value-less element."""

	# Subclass configuration.
	name = None				# the parameter/reference name, e.g. 'Txt'
	valueless = None		# the value-less element, as arxml text
	in_references = False	# valueless element goes into REFERENCE-VALUES

	@classmethod
	def setUpClass(cls):
		if cls is _ValuelessBase:
			raise unittest.SkipTest('base class')

	def setUp(self):
		fd, self.path = tempfile.mkstemp(suffix='.arxml')
		os.close(fd)
		if self.in_references:
			text = _arxml(parameter_values=_KEEP, reference_values=self.valueless)
		else:
			text = _arxml(parameter_values=self.valueless + _KEEP)
		with open(self.path, 'w', encoding='utf-8') as f:
			f.write(text)
		buf = io.StringIO()
		with contextlib.redirect_stdout(buf):
			LoadFile(self.path)
		self.load_output = buf.getvalue()
		self.cont = autosar.P.Cfg.Cont

	def tearDown(self):
		unloadallfiles()
		os.unlink(self.path)

	def test_read_gives_modelnone(self):
		self.assertEqual(self.load_output, '', 'the load must not complain')
		self.assertIs(getattr(self.cont, self.name), ModelNone,
			'a value-less value must read as not configured')
		self.assertEqual(self.cont.Keep.val(), 'keepme',
			'the valid sibling must stay readable')

	def test_not_advertised_by_dir(self):
		self.assertNotIn(self.name, dir(self.cont))
		self.assertIn('Keep', dir(self.cont))

	def test_ecuc_aggregation_holds_no_values(self):
		agg = getattr(self.cont.ecucAggregations(), self.name)
		self.assertFalse(agg)
		self.assertEqual(list(agg), [])

	def test_model_and_xml_untouched(self):
		# The element is only hidden from the ecuc layer -- the raw binding
		# lists and the xml keep it, and a save writes it back unchanged.
		raw = (self.cont.referenceValue if self.in_references
		       else self.cont.parameterValue)
		self.assertEqual(len(list(raw)), 1 if self.in_references else 2)
		self.assertIn(f'/P/Def/Cont/{self.name}'.encode(),
			self.cont._node().tostring())
		self.cont.editor().Keep = 'edited'
		autosar.editor().save()
		with open(self.path, encoding='utf-8') as f:
			self.assertIn(f'/P/Def/Cont/{self.name}', f.read())

	def test_editor_write_makes_it_readable(self):
		if self.in_references:
			self.cont.editor().Ref = self.cont
			self.assertEqual(str(self.cont.Ref.val()), '/P/Cfg/Cont')
		else:
			self.cont.editor().Txt = 'written'
			self.assertEqual(self.cont.Txt.val(), 'written')


class TextualParamValueSuite(_ValuelessBase):
	name = 'Txt'
	valueless = ('<ECUC-TEXTUAL-PARAM-VALUE>'
	             '<DEFINITION-REF DEST="ECUC-STRING-PARAM-DEF">/P/Def/Cont/Txt</DEFINITION-REF>'
	             '</ECUC-TEXTUAL-PARAM-VALUE>')


class NumericalParamValueSuite(_ValuelessBase):
	name = 'Num'
	valueless = ('<ECUC-NUMERICAL-PARAM-VALUE>'
	             '<DEFINITION-REF DEST="ECUC-INTEGER-PARAM-DEF">/P/Def/Cont/Num</DEFINITION-REF>'
	             '</ECUC-NUMERICAL-PARAM-VALUE>')


class AddInfoParamValueSuite(_ValuelessBase):
	name = 'Info'
	valueless = ('<ECUC-ADD-INFO-PARAM-VALUE>'
	             '<DEFINITION-REF DEST="ECUC-ADD-INFO-PARAM-DEF">/P/Def/Cont/Info</DEFINITION-REF>'
	             '</ECUC-ADD-INFO-PARAM-VALUE>')


class ReferenceValueSuite(_ValuelessBase):
	name = 'Ref'
	in_references = True
	valueless = ('<ECUC-REFERENCE-VALUE>'
	             '<DEFINITION-REF DEST="ECUC-REFERENCE-DEF">/P/Def/Cont/Ref</DEFINITION-REF>'
	             '</ECUC-REFERENCE-VALUE>')


class InstanceReferenceValueSuite(_ValuelessBase):
	name = 'IRef'
	in_references = True
	valueless = ('<ECUC-INSTANCE-REFERENCE-VALUE>'
	             '<DEFINITION-REF DEST="ECUC-INSTANCE-REFERENCE-DEF">/P/Def/Cont/IRef</DEFINITION-REF>'
	             '</ECUC-INSTANCE-REFERENCE-VALUE>')


class MultiValuedSuite(unittest.TestCase):
	"""On a multi-valued definition, value-less members are filtered out of
	the list view; the list is empty (and falsy) when no member has a value."""

	def _load(self, values):
		fd, self.path = tempfile.mkstemp(suffix='.arxml')
		os.close(fd)
		with open(self.path, 'w', encoding='utf-8') as f:
			f.write(_arxml(parameter_values=values + _KEEP))
		LoadFile(self.path)
		return autosar.P.Cfg.Cont

	def tearDown(self):
		unloadallfiles()
		os.unlink(self.path)

	_MULTI_VALUELESS = ('<ECUC-NUMERICAL-PARAM-VALUE>'
	                    '<DEFINITION-REF DEST="ECUC-INTEGER-PARAM-DEF">/P/Def/Cont/Multi</DEFINITION-REF>'
	                    '</ECUC-NUMERICAL-PARAM-VALUE>')
	_MULTI_VALID = ('<ECUC-NUMERICAL-PARAM-VALUE>'
	                '<DEFINITION-REF DEST="ECUC-INTEGER-PARAM-DEF">/P/Def/Cont/Multi</DEFINITION-REF>'
	                '<VALUE>5</VALUE></ECUC-NUMERICAL-PARAM-VALUE>')

	def test_valueless_member_filtered_from_list(self):
		cont = self._load(self._MULTI_VALUELESS + self._MULTI_VALID)
		self.assertEqual([int(v.val()) for v in cont.Multi], [5])
		self.assertIn('Multi', dir(cont))
		self.assertEqual(len(list(cont.parameterValue)), 3,
			'the raw list must keep the value-less member')

	def test_all_valueless_reads_empty_and_hidden(self):
		cont = self._load(self._MULTI_VALUELESS)
		self.assertFalse(cont.Multi)
		self.assertEqual(list(cont.Multi), [])
		self.assertNotIn('Multi', dir(cont))


if __name__ == '__main__':
	unittest.main()
