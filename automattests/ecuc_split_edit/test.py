"""Cross-file edits of BSW (Ecuc) values on a split container.

The ECUC container MySignal is split-merged across a.arxml and b.arxml;
its parameter (ComSignalLength = 31) and reference (ComSignalRef ->
/P/Cfg/Target) are set in a.arxml ONLY. Two scenarios, each for both
the parameter and the reference:

  1. Assigning the SAME value through an editor pinned to b.arxml
     complements the value into b.arxml -- it then resides in both files
     (model and saved file).
  2. Assigning a DIFFERENT value through the b.arxml editor is refused
     with "Cannot assign a different value to splitted container ...";
     the value still resides in a.arxml only.
"""
import os
import shutil
import tempfile
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

_HDR = ('<?xml version="1.0" encoding="utf-8"?>\n'
        '<AUTOSAR xmlns="http://autosar.org/schema/r4.0">\n')

_FILE_A = (_HDR +
	'<AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME><ELEMENTS>'
	'<ECUC-MODULE-DEF><SHORT-NAME>Def</SHORT-NAME><CONTAINERS>'
	'<ECUC-PARAM-CONF-CONTAINER-DEF><SHORT-NAME>ComSignal</SHORT-NAME>'
	'<PARAMETERS>'
	'<ECUC-INTEGER-PARAM-DEF><SHORT-NAME>ComSignalLength</SHORT-NAME></ECUC-INTEGER-PARAM-DEF>'
	'</PARAMETERS>'
	'<REFERENCES>'
	'<ECUC-REFERENCE-DEF><SHORT-NAME>ComSignalRef</SHORT-NAME></ECUC-REFERENCE-DEF>'
	'</REFERENCES>'
	'</ECUC-PARAM-CONF-CONTAINER-DEF>'
	'<ECUC-PARAM-CONF-CONTAINER-DEF><SHORT-NAME>Target</SHORT-NAME></ECUC-PARAM-CONF-CONTAINER-DEF>'
	'<ECUC-PARAM-CONF-CONTAINER-DEF><SHORT-NAME>Target2</SHORT-NAME></ECUC-PARAM-CONF-CONTAINER-DEF>'
	'</CONTAINERS></ECUC-MODULE-DEF>'
	'<ECUC-MODULE-CONFIGURATION-VALUES><SHORT-NAME>Cfg</SHORT-NAME>'
	'<DEFINITION-REF DEST="ECUC-MODULE-DEF">/P/Def</DEFINITION-REF><CONTAINERS>'
	'<ECUC-CONTAINER-VALUE><SHORT-NAME>MySignal</SHORT-NAME>'
	'<DEFINITION-REF DEST="ECUC-PARAM-CONF-CONTAINER-DEF">/P/Def/ComSignal</DEFINITION-REF>'
	'<PARAMETER-VALUES><ECUC-NUMERICAL-PARAM-VALUE>'
	'<DEFINITION-REF DEST="ECUC-INTEGER-PARAM-DEF">/P/Def/ComSignal/ComSignalLength</DEFINITION-REF>'
	'<VALUE>31</VALUE></ECUC-NUMERICAL-PARAM-VALUE></PARAMETER-VALUES>'
	'<REFERENCE-VALUES><ECUC-REFERENCE-VALUE>'
	'<DEFINITION-REF DEST="ECUC-REFERENCE-DEF">/P/Def/ComSignal/ComSignalRef</DEFINITION-REF>'
	'<VALUE-REF DEST="ECUC-CONTAINER-VALUE">/P/Cfg/Target</VALUE-REF>'
	'</ECUC-REFERENCE-VALUE></REFERENCE-VALUES>'
	'</ECUC-CONTAINER-VALUE>'
	'<ECUC-CONTAINER-VALUE><SHORT-NAME>Target</SHORT-NAME>'
	'<DEFINITION-REF DEST="ECUC-PARAM-CONF-CONTAINER-DEF">/P/Def/Target</DEFINITION-REF></ECUC-CONTAINER-VALUE>'
	'<ECUC-CONTAINER-VALUE><SHORT-NAME>Target2</SHORT-NAME>'
	'<DEFINITION-REF DEST="ECUC-PARAM-CONF-CONTAINER-DEF">/P/Def/Target2</DEFINITION-REF></ECUC-CONTAINER-VALUE>'
	'</CONTAINERS></ECUC-MODULE-CONFIGURATION-VALUES>'
	'</ELEMENTS></AR-PACKAGE></AR-PACKAGES>\n</AUTOSAR>\n')

# The same split container, but with no parameter/reference values.
_FILE_B = (_HDR +
	'<AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME><ELEMENTS>'
	'<ECUC-MODULE-CONFIGURATION-VALUES><SHORT-NAME>Cfg</SHORT-NAME>'
	'<DEFINITION-REF DEST="ECUC-MODULE-DEF">/P/Def</DEFINITION-REF><CONTAINERS>'
	'<ECUC-CONTAINER-VALUE><SHORT-NAME>MySignal</SHORT-NAME>'
	'<DEFINITION-REF DEST="ECUC-PARAM-CONF-CONTAINER-DEF">/P/Def/ComSignal</DEFINITION-REF>'
	'</ECUC-CONTAINER-VALUE></CONTAINERS></ECUC-MODULE-CONFIGURATION-VALUES>'
	'</ELEMENTS></AR-PACKAGE></AR-PACKAGES>\n</AUTOSAR>\n')


def _files_of(obj):
	return sorted(os.path.basename(n.base) for n in obj._nodes())


class _SplitEditBase(unittest.TestCase):

	def setUp(self):
		self.dir = tempfile.mkdtemp()
		self.fa = os.path.join(self.dir, 'a.arxml')
		self.fb = os.path.join(self.dir, 'b.arxml')
		with open(self.fa, 'w', encoding='utf-8') as f:
			f.write(_FILE_A)
		with open(self.fb, 'w', encoding='utf-8') as f:
			f.write(_FILE_B)
		LoadFile(self.fa)
		LoadFile(self.fb)
		self.cont = autosar.P.Cfg.MySignal
		# Precondition of every scenario: the container is split across
		# both files, its values live in a.arxml only.
		self.assertEqual(_files_of(self.cont), ['a.arxml', 'b.arxml'])
		self.assertEqual(_files_of(self.cont.ComSignalLength), ['a.arxml'])
		self.assertEqual(_files_of(self.cont.ComSignalRef), ['a.arxml'])

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.dir, ignore_errors=True)

	def _saved_b(self):
		autosar.editor().save()
		with open(self.fb, encoding='utf-8') as f:
			return f.read()


class SameValueJoinsFileSuite(_SplitEditBase):
	"""Scenario 1: assigning the value already set in a.arxml through a
	b.arxml editor complements the value into b.arxml."""

	def test_parameter(self):
		MyComSignalEditor = self.cont.editor(file=self.fb)
		MyComSignalEditor.ComSignalLength = 31
		param = self.cont.ComSignalLength
		self.assertEqual(int(param.val()), 31)
		self.assertEqual(_files_of(param), ['a.arxml', 'b.arxml'])
		self.assertEqual(_files_of(param.value), ['a.arxml', 'b.arxml'])
		saved = self._saved_b()
		self.assertIn('ComSignalLength', saved)
		self.assertIn('<VALUE>31</VALUE>', saved)

	def test_reference(self):
		MyComSignalEditor = self.cont.editor(file=self.fb)
		MyComSignalEditor.ComSignalRef = autosar.P.Cfg.Target
		ref = self.cont.ComSignalRef
		self.assertEqual(str(ref.val()), '/P/Cfg/Target')
		self.assertIs(ref.ref(), autosar.P.Cfg.Target)
		self.assertEqual(_files_of(ref), ['a.arxml', 'b.arxml'])
		self.assertEqual(_files_of(ref.value), ['a.arxml', 'b.arxml'])
		saved = self._saved_b()
		self.assertIn('ComSignalRef', saved)
		self.assertIn('/P/Cfg/Target', saved)


class DifferentValueRefusedSuite(_SplitEditBase):
	"""Scenario 2: assigning a DIFFERENT value through the b.arxml editor
	must raise, and the value must still reside in a.arxml only."""

	def test_parameter(self):
		MyComSignalEditor = self.cont.editor(file=self.fb)
		with self.assertRaisesRegex(AssertionError,
				'Cannot assign a different value to splitted container'):
			MyComSignalEditor.ComSignalLength = 32
		param = self.cont.ComSignalLength
		self.assertEqual(int(param.val()), 31)
		self.assertEqual(_files_of(param), ['a.arxml'])
		self.assertEqual(_files_of(param.value), ['a.arxml'])
		self.assertEqual(len(list(self.cont.parameterValue)), 1)
		self.assertNotIn('ComSignalLength', self._saved_b())

	def test_reference(self):
		MyComSignalEditor = self.cont.editor(file=self.fb)
		with self.assertRaisesRegex(AssertionError,
				'Cannot assign a different value to splitted container'):
			MyComSignalEditor.ComSignalRef = autosar.P.Cfg.Target2
		ref = self.cont.ComSignalRef
		self.assertEqual(str(ref.val()), '/P/Cfg/Target')
		self.assertIs(ref.ref(), autosar.P.Cfg.Target,
			'the rejected write must leave the reference resolvable')
		self.assertEqual(_files_of(ref), ['a.arxml'])
		self.assertEqual(len(list(self.cont.referenceValue)), 1)
		self.assertNotIn('ComSignalRef', self._saved_b())


class UnpinnedCreateOnSplitModuleSuite(_SplitEditBase):
	"""Setting a previously unset upper-multiplicity-1 property on a SPLIT
	module configuration WITHOUT a pinned file creates the same value in
	every contributor file (the GoMAT 'all parents' choice)."""

	def test_category_created_in_both_files(self):
		cfg = autosar.P.Cfg
		self.assertEqual(_files_of(cfg), ['a.arxml', 'b.arxml'])
		self.assertFalse(cfg.category)
		cfg.editor().category = 'STANDARD'
		self.assertEqual(cfg.category.val(), 'STANDARD')
		self.assertEqual(_files_of(cfg.category), ['a.arxml', 'b.arxml'])
		autosar.editor().save()
		for path in (self.fa, self.fb):
			with open(path, encoding='utf-8') as f:
				self.assertIn('<CATEGORY>STANDARD</CATEGORY>', f.read(),
					'the value must be saved into ' + path)


if __name__ == '__main__':
	unittest.main()
