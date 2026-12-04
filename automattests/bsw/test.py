"""BSW configuration suite.

Exercises three artefacts that together model an AUTOSAR ECUC chain:

* `data_def.xml` — base module def `BswDef.TestMod`. Holds one container
  with one of every configurable parameter and reference type.
* `data_refined.xml` — `BswRefined.TestMod`. Refines the base via
  `REFINED-MODULE-DEF-REF` and re-declares the same parameters with new
  `DEFAULT-VALUE`s where they apply.
* `data_config.xml` — `BswCfg.TestModCfg`, an `EcucModuleConfigurationValues`
  whose `DEFINITION-REF`s target the refined module def. Holds concrete
  values for every parameter, one reference value, and two `SubA`/`SubB`
  sub-container instances.

Tests cover: base parameter types and their defaults, refinement chain
(`refinedModuleDef.ref()` round-trips to the base module), refined defaults
overriding base defaults, configuration values read via the BSW named API
(`cfg.TestContCfg.IntParam.val()` etc.), and reference-value resolution.
"""
import os
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles
from AutoMAT.support import ModelNone

DEFFILE     = os.path.join(os.path.dirname(__file__), 'data_def.xml')
REFINEDFILE = os.path.join(os.path.dirname(__file__), 'data_refined.xml')
CONFIGFILE  = os.path.join(os.path.dirname(__file__), 'data_config.xml')


class BswSuite(unittest.TestCase):
	"""Feature: the AUTOSAR ECUC chain -- base module def, refined module def (overriding DEFAULT-VALUEs), and a configuration that sets values. Covers parameter/reference/enum reads, default vs configured values, refinement overrides, and read fall-through for parameters/references/sub-containers dropped by the refinement (ModelNone / raises on typo)."""

	@classmethod
	def setUpClass(cls):
		LoadFile(DEFFILE)
		LoadFile(REFINEDFILE)
		LoadFile(CONFIGFILE)
		cls.base    = autosar.BswDef.TestMod
		cls.refined = autosar.BswRefined.TestMod
		cls.cfg     = autosar.BswCfg.TestModCfg

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	# ---- base definition: structure --------------------------------------

	def test_module_def_loaded(self):
		"""The base module def is reachable from autosar."""
		self.assertIsNot(self.base, ModelNone)
		self.assertEqual(self.base.shortName.val(), 'TestMod')

	def test_param_types_present(self):
		"""All Ecuc parameter types appear on the base TestCont definition."""
		params = self.base.container['TestCont'].parameter
		names = params.shortName.val()
		expected = {
			'IntParam', 'BoolParam', 'FloatParam', 'StringParam',
			'EnumParam', 'FuncParam', 'LinkerParam', 'MultilineParam',
			'AddInfoParam',
		}
		self.assertTrue(expected.issubset(set(names)),
				f'missing param types: {expected - set(names)}')

	def test_reference_types_present(self):
		"""Both reference types appear on the base TestCont."""
		refs = self.base.container['TestCont'].reference.shortName.val()
		self.assertIn('ForeignRef', refs)
		self.assertIn('SymRef', refs)

	def test_sub_container_present(self):
		"""SubCont and BaseOnlySubCont are both declared on the base def."""
		subs = self.base.container['TestCont'].subContainer.shortName.val()
		self.assertIn('SubCont', subs)
		self.assertIn('BaseOnlySubCont', subs)

	def test_enum_literals_present(self):
		"""EnumParam declares its literal options."""
		enum = self.base.container['TestCont'].parameter['EnumParam']
		self.assertEqual(enum.literal.shortName.val(), ['OptionA', 'OptionB'])

	# ---- defaultValue on the base def ------------------------------------

	def test_base_int_defaultvalue(self):
		self.assertEqual(self.base.container['TestCont'].parameter['IntParam'].defaultValue.val(), 10)

	def test_base_bool_defaultvalue(self):
		self.assertEqual(self.base.container['TestCont'].parameter['BoolParam'].defaultValue.val(), True)

	def test_base_float_defaultvalue(self):
		self.assertAlmostEqual(self.base.container['TestCont'].parameter['FloatParam'].defaultValue.val(), 3.14)

	def test_base_enum_defaultvalue(self):
		self.assertEqual(self.base.container['TestCont'].parameter['EnumParam'].defaultValue.val(), 'OptionA')

	def test_base_subcont_int_defaultvalue(self):
		"""DefaultValue is reachable on parameters inside sub-containers too."""
		sub = self.base.container['TestCont'].subContainer['SubCont']
		self.assertEqual(sub.parameter['SubId'].defaultValue.val(), 0)

	def test_param_without_defaultvalue(self):
		"""Parameters with no <DEFAULT-VALUE> evaluate falsy."""
		string_param = self.base.container['TestCont'].parameter['StringParam']
		self.assertFalse(string_param.defaultValue)

	# ---- refinement chain ------------------------------------------------

	def test_refined_points_to_base(self):
		"""The refined module def's REFINED-MODULE-DEF-REF resolves to the base."""
		self.assertEqual(self.refined.refinedModuleDef.val(), '/BswDef/TestMod')
		self.assertIs(self.refined.refinedModuleDef.ref(), self.base)

	def test_refined_overrides_int_default(self):
		"""Refined IntParam's defaultValue overrides the base's (10 → 42)."""
		self.assertEqual(
			self.refined.container['TestCont'].parameter['IntParam'].defaultValue.val(), 42)

	def test_refined_overrides_bool_default(self):
		"""Refined BoolParam default is false; base was true."""
		self.assertEqual(
			self.refined.container['TestCont'].parameter['BoolParam'].defaultValue.val(), False)

	def test_refined_overrides_float_default(self):
		"""Refined FloatParam default is 1.5; base was 3.14."""
		self.assertAlmostEqual(
			self.refined.container['TestCont'].parameter['FloatParam'].defaultValue.val(), 1.5)

	def test_refined_overrides_enum_default(self):
		"""Refined EnumParam default is OptionB; base was OptionA."""
		self.assertEqual(
			self.refined.container['TestCont'].parameter['EnumParam'].defaultValue.val(), 'OptionB')

	def test_refined_subcont_default_distinct(self):
		"""Sub-container's SubId default differs (refined=1 vs base=0)."""
		self.assertEqual(
			self.refined.container['TestCont'].subContainer['SubCont']
				.parameter['SubId'].defaultValue.val(), 1)

	# ---- configuration ---------------------------------------------------

	def test_config_definition_targets_refined(self):
		"""ECUC-MODULE-CONFIGURATION-VALUES.DEFINITION-REF resolves to the
		refined module def, not the base."""
		self.assertIs(self.cfg.definition.ref(), self.refined)

	def test_config_container_definition(self):
		"""TestContCfg's DEFINITION-REF resolves to the refined TestCont."""
		self.assertIs(
			self.cfg.TestContCfg.definition.ref(),
			self.refined.container['TestCont'],
		)

	def test_configured_int_value(self):
		"""Numerical parameter value reachable via the named ECUC API."""
		self.assertEqual(self.cfg.TestContCfg.IntParam.val(), 77)

	def test_configured_bool_value(self):
		self.assertEqual(self.cfg.TestContCfg.BoolParam.val(), False)

	def test_configured_float_value(self):
		self.assertAlmostEqual(float(self.cfg.TestContCfg.FloatParam.val()), 2.71)

	def test_configured_string_value(self):
		self.assertEqual(self.cfg.TestContCfg.StringParam.val(), 'configured-string')

	def test_configured_enum_value(self):
		self.assertEqual(self.cfg.TestContCfg.EnumParam.val(), 'OptionB')

	def test_configured_function_name(self):
		self.assertEqual(self.cfg.TestContCfg.FuncParam.val(), 'ConfiguredFunction')

	def test_configured_linker_symbol(self):
		self.assertEqual(self.cfg.TestContCfg.LinkerParam.val(), 'configured_symbol')

	def test_foreign_reference_value(self):
		"""ECUC-REFERENCE-VALUE resolves across packages."""
		ref = self.cfg.TestContCfg.ForeignRef
		self.assertEqual(ref.val(), '/BswCfg/TargetType')
		self.assertIs(ref.ref(), autosar.BswCfg.TargetType)

	def test_multiple_sub_containers(self):
		"""SubCont's UPPER-MULTIPLICITY-INFINITE permits two SubA/SubB
		instances; each carries its own SubId value."""
		self.assertEqual(self.cfg.TestContCfg.SubA.SubId.val(), 5)
		self.assertEqual(self.cfg.TestContCfg.SubB.SubId.val(), 9)

	def test_value_overrides_default(self):
		"""Configured value differs from the defaultValue defined on the
		(refined) parameter — the configuration genuinely overrides."""
		int_def = self.refined.container['TestCont'].parameter['IntParam']
		self.assertEqual(int_def.defaultValue.val(), 42)
		self.assertEqual(self.cfg.TestContCfg.IntParam.val(), 77)

	# ---- access semantics for parameters absent in the refined def ------
	# `MultilineParam`, `AddInfoParam`, and `SymRef` are declared on the
	# base TestMod's TestCont, but the refined TestMod re-declares only a
	# subset and drops these. The configuration is anchored on the refined
	# def, so reads of those names on the config must return ModelNone —
	# not raise AttributeError, and not transparently fall back to the
	# base definition.

	def test_dropped_param_present_on_base(self):
		"""Sanity: MultilineParam, AddInfoParam, BaseOnlySubCont and SymRef
		all exist on the base def."""
		base = self.base.container['TestCont']
		base_params = base.parameter.shortName.val()
		self.assertIn('MultilineParam', base_params)
		self.assertIn('AddInfoParam', base_params)
		self.assertIn('SymRef', base.reference.shortName.val())
		self.assertIn('BaseOnlySubCont', base.subContainer.shortName.val())

	def test_dropped_param_absent_on_refined(self):
		"""Refined def re-declares only a subset; the base's MultilineParam,
		AddInfoParam, SymRef and BaseOnlySubCont are intentionally not
		re-declared by the refinement."""
		refined = self.refined.container['TestCont']
		refined_params = refined.parameter.shortName.val()
		self.assertNotIn('MultilineParam', refined_params)
		self.assertNotIn('AddInfoParam', refined_params)
		self.assertNotIn('SymRef', refined.reference.shortName.val())
		self.assertNotIn('BaseOnlySubCont', refined.subContainer.shortName.val())

	def test_config_read_dropped_param_returns_modelnone(self):
		"""Reading a base-only parameter on the config returns ModelNone —
		the config follows the refined def, doesn't fall through to base."""
		cont = self.cfg.TestContCfg
		self.assertIs(cont.MultilineParam, ModelNone)
		self.assertIs(cont.AddInfoParam,   ModelNone)

	def test_config_read_dropped_reference_returns_modelnone(self):
		"""Same rule for references: SymRef is base-only → ModelNone."""
		self.assertIs(self.cfg.TestContCfg.SymRef, ModelNone)

	def test_config_read_dropped_subcontainer_returns_modelnone(self):
		"""Same rule for sub-containers: BaseOnlySubCont is base-only →
		ModelNone on the config (anchored on the refined def)."""
		self.assertIs(self.cfg.TestContCfg.BaseOnlySubCont, ModelNone)

	def test_config_read_unknown_ecuc_name_raises(self):
		"""An ECUC virtual-parameter name that doesn't exist anywhere on
		the refined→base chain raises AttributeError — distinguishing a
		real-but-dropped parameter (ModelNone) from a typo."""
		with self.assertRaises(AttributeError):
			_ = self.cfg.TestContCfg.NotARealName

	# ---- ecucAggregations() must follow the same dropped-in-refined rule
	# `ecucAggregations()` exposes the per-definition aggregation handles
	# on a container. The handles must follow the same refined→base rule
	# as direct attribute access: a name dropped by the refinement but
	# still present on the base def returns ModelNone (not AttributeError),
	# and a name that doesn't exist anywhere still raises.

	def test_ecucaggregations_present_in_refined_returns_aggregation(self):
		"""Sanity: a name present on the refined def returns a real
		aggregation handle, not ModelNone."""
		agg = self.cfg.TestContCfg.ecucAggregations().IntParam
		self.assertIsNot(agg, ModelNone)

	def test_ecucaggregations_dropped_subcontainer_returns_modelnone(self):
		"""BaseOnlySubCont exists on the base TestCont but the refined
		TestCont dropped it; ecucAggregations() on the config (which is
		anchored on the refined def) must return ModelNone for the name,
		not raise."""
		self.assertIs(
			self.cfg.TestContCfg.ecucAggregations().BaseOnlySubCont,
			ModelNone)

	def test_ecucaggregations_dropped_parameter_returns_modelnone(self):
		"""Same rule for parameters: MultilineParam is base-only →
		ecucAggregations().MultilineParam → ModelNone."""
		self.assertIs(
			self.cfg.TestContCfg.ecucAggregations().MultilineParam,
			ModelNone)

	def test_ecucaggregations_dropped_reference_returns_modelnone(self):
		"""Same rule for references: SymRef is base-only →
		ecucAggregations().SymRef → ModelNone."""
		self.assertIs(
			self.cfg.TestContCfg.ecucAggregations().SymRef,
			ModelNone)

	def test_ecucaggregations_unknown_name_raises(self):
		"""A name that doesn't exist anywhere on the refined→base chain
		must still raise — distinguishes a real-but-dropped name
		(ModelNone) from a typo (AttributeError)."""
		with self.assertRaises(AttributeError):
			_ = self.cfg.TestContCfg.ecucAggregations().NotARealName


if __name__ == '__main__':
	unittest.main()
