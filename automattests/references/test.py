"""`.references()` returns every `ModelReference` whose stored path
text points at this Referrable.

Fixture:
  /RefPkg/uint8           — SwBaseType, target of SignalA and SignalB.
  /RefPkg/uint16          — SwBaseType, target of SignalC.
  /RefPkg/SignalA         — APDT, BASE-TYPE-REF=/RefPkg/uint8.
  /RefPkg/SignalB         — APDT, BASE-TYPE-REF=/RefPkg/uint8.
  /RefPkg/SignalC         — APDT, BASE-TYPE-REF=/RefPkg/uint16.

So `uint8.references()` should list 2 refs (SignalA, SignalB), and
`uint16.references()` should list 1 (SignalC). The list is keyed by
the ref's stored path text (`val()`), not by the current resolved
target — so after a rename of the target, refs still appear under
the old path; after editing a ref's value, it moves to the new
target's `.references()`.
"""
import os
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles


DATA = os.path.join(os.path.dirname(__file__), 'data.xml')


class ReferencesSuite(unittest.TestCase):
	"""Feature: `.references()` returns every ModelReference whose stored path points at a given Referrable, and editing a ref's value moves it into the new target's reference set."""

	def setUp(self):
		LoadFile(DATA)

	def tearDown(self):
		unloadallfiles()

	def _props_baseType(self, signal_name):
		return getattr(autosar.RefPkg, signal_name).swDataDefProps.baseType

	def test_two_refs_point_at_uint8(self):
		refs = list(autosar.RefPkg.uint8.references())
		self.assertEqual(len(refs), 2)
		# Each ref's resolved target is uint8.
		for r in refs:
			self.assertIs(r.ref(), autosar.RefPkg.uint8)
		# And the two refs are SignalA's and SignalB's baseType.
		signal_a_ref = self._props_baseType('SignalA')
		signal_b_ref = self._props_baseType('SignalB')
		self.assertEqual({id(r) for r in refs}, {id(signal_a_ref), id(signal_b_ref)})

	def test_one_ref_points_at_uint16(self):
		refs = list(autosar.RefPkg.uint16.references())
		self.assertEqual(len(refs), 1)
		self.assertIs(refs[0].ref(), autosar.RefPkg.uint16)
		signal_c_ref = self._props_baseType('SignalC')
		self.assertIs(refs[0], signal_c_ref)

	def test_unreferenced_target_has_empty_references(self):
		# SignalA is not a target of any ref (only APDTs reference
		# SwBaseTypes here).
		self.assertEqual(len(list(autosar.RefPkg.SignalA.references())), 0)

	def test_edit_ref_value_moves_it_to_new_target(self):
		# Move SignalA's baseType ref from uint8 → uint16.
		autosar.editor().RefPkg.SignalA.swDataDefProps.baseType = autosar.RefPkg.uint16
		# uint8 now has only SignalB; uint16 now has SignalA + SignalC.
		uint8_refs = list(autosar.RefPkg.uint8.references())
		uint16_refs = list(autosar.RefPkg.uint16.references())
		self.assertEqual(len(uint8_refs), 1)
		self.assertEqual(len(uint16_refs), 2)
		self.assertIs(uint8_refs[0], self._props_baseType('SignalB'))
		self.assertEqual(
			{id(r) for r in uint16_refs},
			{id(self._props_baseType('SignalA')), id(self._props_baseType('SignalC'))},
		)


class InstancesSuite(unittest.TestCase):
	"""`Class.instances()` returns every loaded instance of that class
	(from `_instances` populated by `_setxml` / `_setup`)."""

	def setUp(self):
		LoadFile(DATA)

	def tearDown(self):
		unloadallfiles()

	def test_swbasetype_instances(self):
		from AutoMAT import autosar_r4p0
		insts = list(autosar_r4p0.SwBaseType.instances())
		# Exactly the two SwBaseTypes from the fixture.
		paths = sorted(str(i) for i in insts)
		self.assertEqual(paths, ['/RefPkg/uint16', '/RefPkg/uint8'])

	def test_application_primitive_data_type_instances(self):
		from AutoMAT import autosar_r4p0
		insts = list(autosar_r4p0.ApplicationPrimitiveDataType.instances())
		paths = sorted(str(i) for i in insts)
		self.assertEqual(paths,
			['/RefPkg/SignalA', '/RefPkg/SignalB', '/RefPkg/SignalC'])

	def test_instances_cleared_after_unload(self):
		from AutoMAT import autosar_r4p0
		# Pre-condition: instances loaded.
		self.assertEqual(len(list(autosar_r4p0.SwBaseType.instances())), 2)
		# Tear down the model.
		unloadallfiles()
		self.assertEqual(len(list(autosar_r4p0.SwBaseType.instances())), 0)
		# Restore for tearDown.
		LoadFile(DATA)


if __name__ == '__main__':
	unittest.main()
