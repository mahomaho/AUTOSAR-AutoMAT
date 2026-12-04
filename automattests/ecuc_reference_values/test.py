"""ECUC reference candidates: what a reference parameter of a container can be set to, from its definition.

An instance reference's definition names its context as a chain of types separated by spaces, and a foreign
reference's definition may name a type no reference can point to. Neither has candidates; looking them up raised,
which left GoMAT's property view without an editor for every parameter shown after it.
"""
import os
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

DATA = os.path.join(os.path.dirname(__file__), 'data.xml')


class ReferenceValuesSuite(unittest.TestCase):
	"""Feature: the candidates of an ECUC reference come from its definition, and a definition naming no usable type has none."""

	@classmethod
	def setUpClass(cls):
		unloadallfiles()
		LoadFile(DATA)
		cls.aggregations = autosar.Cfg.MCfg.General.ecucAggregations()

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	def test_foreign_reference_lists_the_elements_of_its_type(self):
		"""A foreign reference to SW-BASE-TYPE offers the base type of the model."""
		self.assertEqual([str(v) for v in self.aggregations.Base.values()], ['/Cfg/uint8'])

	def test_foreign_reference_to_an_unknown_type_has_none(self):
		"""A foreign reference to a type no reference can point to offers nothing."""
		self.assertEqual(list(self.aggregations.Unknown.values()), [])

	def test_instance_reference_with_a_context_chain_has_none(self):
		"""An instance reference whose context is a chain of types offers nothing."""
		self.assertEqual(list(self.aggregations.Chain.values()), [])


if __name__ == '__main__':
	unittest.main()
