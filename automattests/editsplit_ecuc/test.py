"""ECUC cross-file edit suite.

Mirrors the 4-step scenario from `automattests.editsplit.test
::CrossFilePropertySetSuite` / `CrossFileRefSetSuite` but for an EcuC
parameter value and an EcuC reference value respectively, against a
shared `MyCont` ECUC container that is split-merged across data1.xml
and data2.xml.

Scenario (same shape for both suites):

  1. editor(F1).<cont>.<param-or-ref> = X     # creates the value in F1
  2. editor(F2).<cont>.<param-or-ref> = X     # same value via F2; complement
  3. editor(F2).<cont>.<param-or-ref> = Y     # different value in ONE file:
     VALUE / VALUE-REF is part of the split key, so F2's contributor re-keys
     and SPLITS off into its own value (F1 keeps X, F2 gets Y).

Each step asserts `val()` and `file()` (and `ref()` for the ref suite).
"""
import os
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles
from AutoMAT.support import ModelNone


DATA1 = os.path.join(os.path.dirname(__file__), 'data1.xml')
DATA2 = os.path.join(os.path.dirname(__file__), 'data2.xml')


def _basename(p):
	return os.path.basename(str(p))


def _files_of(obj):
	return sorted(_basename(f) for f in obj.file())


class CrossFileEcucValueSuite(unittest.TestCase):
	"""ECUC numerical parameter value across a split container."""

	def setUp(self):
		LoadFile(DATA1)
		LoadFile(DATA2)

	def tearDown(self):
		unloadallfiles()

	def _count(self):
		"""The EcucParameterValue for the Count param (or ModelNone)."""
		return autosar.EcucPkg.EcucCfg.MyCont.Count

	def test_param_value_cross_file_set_sequence(self):
		# Precondition: MyCont is split across both files.
		self.assertEqual(_files_of(autosar.EcucPkg.EcucCfg.MyCont),
				['data1.xml', 'data2.xml'])
		# No Count value set yet.
		self.assertIs(self._count(), ModelNone)

		# --- Step 1: first set, pinned to F1 -----------------------------
		autosar.editor(DATA1).EcucPkg.EcucCfg.MyCont.Count = 5
		self.assertEqual(int(self._count().val()), 5)
		self.assertEqual(_files_of(self._count()), ['data1.xml'])

		# --- Step 2: same value, pinned to F2 -----------------------------
		autosar.editor(DATA2).EcucPkg.EcucCfg.MyCont.Count = 5
		self.assertEqual(int(self._count().val()), 5)
		self.assertEqual(_files_of(self._count()), ['data1.xml', 'data2.xml'])

		# --- Step 3: different value pinned to one file -> SPLIT ---------
		# VALUE is part of EcucNumericalParamValue's split key, so giving F2 a
		# different value re-keys F2's contributor: it splits off into its own
		# EcucParameterValue. F1 keeps 5, F2 gets 7.
		autosar.editor(DATA2).EcucPkg.EcucCfg.MyCont.Count = 7
		pvs = list(autosar.EcucPkg.EcucCfg.MyCont.parameterValue)
		self.assertEqual(len(pvs), 2)
		self.assertEqual(
			sorted((int(pv.value.val()), tuple(_files_of(pv))) for pv in pvs),
			[(5, ('data1.xml',)), (7, ('data2.xml',))])


class CrossFileEcucRefSuite(unittest.TestCase):
	"""ECUC reference value across a split container — every step also
	asserts `.ref()` resolves to the expected target container."""

	TARGETA_PATH = '/EcucPkg/EcucCfg/TargetA'
	TARGETB_PATH = '/EcucPkg/EcucCfg/TargetB'

	def setUp(self):
		LoadFile(DATA1)
		LoadFile(DATA2)

	def tearDown(self):
		unloadallfiles()

	def _port_ref(self):
		"""The EcucReferenceValue for the PortRef binding (or ModelNone)."""
		return autosar.EcucPkg.EcucCfg.MyCont.PortRef

	def test_ref_value_cross_file_set_sequence(self):
		# Precondition: TargetA in data1, TargetB in data2 — both refable.
		targetA = autosar.EcucPkg.EcucCfg.TargetA
		targetB = autosar.EcucPkg.EcucCfg.TargetB
		self.assertEqual(_files_of(targetA), ['data1.xml'])
		self.assertEqual(_files_of(targetB), ['data2.xml'])
		# No PortRef value set yet.
		self.assertIs(self._port_ref(), ModelNone)

		# --- Step 1: first set, pinned to F1 -----------------------------
		autosar.editor(DATA1).EcucPkg.EcucCfg.MyCont.PortRef = self.TARGETA_PATH
		self.assertEqual(self._port_ref().val(), self.TARGETA_PATH)
		self.assertIs(self._port_ref().ref(), targetA)
		self.assertEqual(_files_of(self._port_ref()), ['data1.xml'])

		# --- Step 2: same value, pinned to F2 -----------------------------
		autosar.editor(DATA2).EcucPkg.EcucCfg.MyCont.PortRef = self.TARGETA_PATH
		self.assertEqual(self._port_ref().val(), self.TARGETA_PATH)
		self.assertIs(self._port_ref().ref(), targetA)
		self.assertEqual(_files_of(self._port_ref()), ['data1.xml', 'data2.xml'])

		# --- Step 3: different value pinned to one file -> SPLIT ---------
		# VALUE-REF is part of EcucReferenceValue's split key, so pointing F2 at
		# a different target re-keys F2's contributor: it splits off into its own
		# EcucReferenceValue. F1 keeps TargetA, F2 gets TargetB.
		autosar.editor(DATA2).EcucPkg.EcucCfg.MyCont.PortRef = self.TARGETB_PATH
		rvs = list(autosar.EcucPkg.EcucCfg.MyCont.referenceValue)
		self.assertEqual(len(rvs), 2)
		by_file = {tuple(_files_of(rv)): rv for rv in rvs}
		self.assertEqual(by_file[('data1.xml',)].val(), self.TARGETA_PATH)
		self.assertIs(by_file[('data1.xml',)].ref(), targetA)
		self.assertEqual(by_file[('data2.xml',)].val(), self.TARGETB_PATH)
		self.assertIs(by_file[('data2.xml',)].ref(), targetB)


if __name__ == '__main__':
	unittest.main()
