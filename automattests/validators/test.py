"""Validators suite: @validator and @aggregation_validator end-to-end.

Covers every decoration target supported by the runtime:

* `@validator(Group.X)`           — per-instance rule on a Group class
* `@validator(autosar_r4p0.X)`    — per-instance rule on a concrete type cclass
* `@validator(some_ecuc_def)`     — per-instance rule on a BSW parameter def
* `@aggregation_validator(Group.X.binding)`         — per-aggregation on Group binding
* `@aggregation_validator(autosar_r4p0.X.binding)`  — per-aggregation on type binding
* `@aggregation_validator(some_ecuc_cont_def)`      — per-aggregation on BSW container def

Multiple rules attached to the same target must all fire. For aggregation
validators, stacking rules on a Group binding *and* on one inheriting type
class must result in both running on instances of that type, while a
different inheriting type only sees the Group-level rule.

What `validate()` returns is covered on `data_findings.xml`: None for a
model that holds, else the most severe finding (Error, Warning, Info) of
its built-in checks and its rules, and how the validator.py script reports
and counts those findings.
"""
import contextlib
import io
import os
import unittest

from AutoMAT import autosar, autosar_r4p0, LoadFile, support
from AutoMAT.files import unloadallfiles
from AutoMAT.support import validator, aggregation_validator, Error, Warning, Info
from AutoMAT import validate as validator_script

DATA = os.path.join(os.path.dirname(__file__), 'data.xml')
DATA_FINDINGS = os.path.join(os.path.dirname(__file__), 'data_findings.xml')


def _clear(cls, attr_name):
	"""Remove `attr_name` from `cls` or any MRO ancestor where it lives.
	Validator writers fall back to `__mro__[2]` when the target class is
	an immutable cclass, so cleanup must follow the same indirection."""
	for c in cls.__mro__:
		try:
			if attr_name in c.__dict__:
				delattr(c, attr_name)
		except (AttributeError, TypeError):
			pass


def _clear_instance_attr(obj, attr_name):
	"""Clear a slot/attr on an Ecuc-definition instance."""
	try:
		setattr(obj, attr_name, None)
	except (AttributeError, TypeError):
		pass


class ValidatorsSuite(unittest.TestCase):
	"""Feature: `@validator` and `@aggregation_validator` end-to-end across every decoration target -- Group class, concrete type cclass, BSW param def; Group binding, type binding, BSW container def -- including multiple rules all firing and aggregation-validator inheritance on subclasses."""

	@classmethod
	def setUpClass(cls):
		LoadFile(DATA)
		cls.sigA       = autosar.ValPkg.SigA      # ApplicationPrimitiveDataType
		cls.sigB       = autosar.ValPkg.SigB      # ApplicationPrimitiveDataType
		cls.uint8      = autosar.ValPkg.uint8     # SwBaseType
		cls.uint16     = autosar.ValPkg.uint16    # SwBaseType
		cls.modDef     = autosar.ValDef.ValMod
		cls.contDef    = autosar.ValDef.ValMod.container['ValCont']
		cls.countDef   = cls.contDef.parameter['Count']
		cls.modCfg     = autosar.ValCfg.ValModCfg
		cls.contCfg    = cls.modCfg.ValContCfg

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	# ---- @validator on a Group class -----------------------------------

	def test_validator_on_group_class_fires(self):
		"""@validator on Group.SwBaseType runs on every SwBaseType instance's
		.validate()."""
		called = []
		@validator(autosar_r4p0.Group.SwBaseType)
		def rule(self):
			called.append(self)
		self.addCleanup(_clear, autosar_r4p0.Group.SwBaseType, '_validator')

		self.uint8.validate()
		self.assertIn(self.uint8, called)

	def test_validator_on_group_class_multiple_rules_all_fire(self):
		"""Two @validators on the same Group class — both run on validate()."""
		called = []
		@validator(autosar_r4p0.Group.SwBaseType)
		def rule_a(self):
			called.append(('a', self))
		@validator(autosar_r4p0.Group.SwBaseType)
		def rule_b(self):
			called.append(('b', self))
		self.addCleanup(_clear, autosar_r4p0.Group.SwBaseType, '_validator')

		self.uint8.validate()
		labels = sorted(label for label, _ in called)
		self.assertEqual(labels, ['a', 'b'])

	# ---- @validator on a concrete type ---------------------------------

	def test_validator_on_concrete_type_fires(self):
		"""@validator on the concrete cclass (autosar_r4p0.SwBaseType) also
		runs on instances of that type."""
		called = []
		@validator(autosar_r4p0.SwBaseType)
		def rule(self):
			called.append(self)
		self.addCleanup(_clear, autosar_r4p0.SwBaseType, '_validator')

		self.uint8.validate()
		self.assertIn(self.uint8, called)

	# ---- @validator on a BSW parameter definition ----------------------
	# The Ecuc definition instance is a ContainerBase, so support.py routes
	# the validator into the def's `_validationConds` slot. It then fires
	# when the corresponding EcucIndexableValue is validated.

	def test_validator_on_bsw_param_def_fires(self):
		"""@validator on an Ecuc parameter def runs when the parameter
		value's validate() is invoked."""
		called = []
		@validator(self.countDef)
		def rule(self):
			called.append(self)
		self.addCleanup(_clear_instance_attr, self.countDef, '_validationConds')

		# Get the EcucNumericalParamValue and validate it.
		count_val = self.contCfg.Count[0]
		count_val.validate()
		self.assertIn(count_val, called)

	def test_validator_on_bsw_param_def_multiple_rules_all_fire(self):
		"""Multiple @validator decorations on the same Ecuc parameter def
		all fire on validate()."""
		called = []
		@validator(self.countDef)
		def rule_a(self):
			called.append('a')
		@validator(self.countDef)
		def rule_b(self):
			called.append('b')
		self.addCleanup(_clear_instance_attr, self.countDef, '_validationConds')

		self.contCfg.Count[0].validate()
		self.assertEqual(sorted(called), ['a', 'b'])

	# ---- @aggregation_validator on a Group binding ---------------------

	def test_aggregation_validator_on_group_binding_fires(self):
		"""@aggregation_validator on Group.Identifiable.annotation runs when
		that aggregation is validated on any Identifiable subclass instance."""
		called = []
		@aggregation_validator(autosar_r4p0.Group.Identifiable.annotation)
		def rule(parent, aggr):
			called.append(parent)
		# Cleanup: remove the descriptor we set on Group.Identifiable.
		self.addCleanup(_clear, autosar_r4p0.Group.Identifiable, '_validatorannotation')

		self.uint8.annotation.validate()
		self.assertIn(self.uint8, called)

	def test_aggregation_validator_on_group_binding_multiple_rules_all_fire(self):
		"""Multiple @aggregation_validators on the same Group binding all
		run on validate()."""
		called = []
		@aggregation_validator(autosar_r4p0.Group.Identifiable.annotation)
		def rule_a(parent, aggr):
			called.append('a')
		@aggregation_validator(autosar_r4p0.Group.Identifiable.annotation)
		def rule_b(parent, aggr):
			called.append('b')
		self.addCleanup(_clear, autosar_r4p0.Group.Identifiable, '_validatorannotation')

		self.uint8.annotation.validate()
		self.assertEqual(sorted(called), ['a', 'b'])

	# ---- @aggregation_validator on a concrete type's binding -----------

	def test_aggregation_validator_on_concrete_binding_fires(self):
		"""@aggregation_validator on a concrete-type binding
		(`autosar_r4p0.SwBaseType.annotation`) runs when that aggregation
		is validated on a SwBaseType instance."""
		called = []
		@aggregation_validator(autosar_r4p0.SwBaseType.annotation)
		def rule(parent, aggr):
			called.append(parent)
		self.addCleanup(_clear, autosar_r4p0.SwBaseType, '_validatorannotation')

		self.uint8.annotation.validate()
		self.assertIn(self.uint8, called)

	# ---- @aggregation_validator on a BSW container definition ----------
	# BSW container definitions are ContainerBase instances; support.py
	# routes the validator into `_validationCondGrouped` and it fires when
	# the EcucAggregation for that definition is validated.

	def _validate_bsw_aggregation_for(self, definition):
		"""Trigger EcucAggregation.validate() on the aggregation whose
		definition matches `definition` (an Ecuc container/param/ref def).
		Uses the runtime API the real validator script uses
		(`ecucAggregations()`)."""
		for aggr in self.modCfg.ecucAggregations():
			if aggr.definition() is definition:
				aggr.validate()
				return
		self.fail(f'no EcucAggregation found for {definition}')

	def test_aggregation_validator_on_bsw_container_def_fires(self):
		"""@aggregation_validator on an Ecuc container def runs when the
		corresponding aggregation in a config is validated."""
		called = []
		@aggregation_validator(self.contDef)
		def rule(self_):
			called.append(self_)
		self.addCleanup(_clear_instance_attr, self.contDef, '_validationCondGrouped')

		self._validate_bsw_aggregation_for(self.contDef)
		self.assertTrue(called, 'aggregation_validator on BSW container def did not fire')

	def test_aggregation_validator_on_bsw_container_def_multiple_rules_all_fire(self):
		"""Multiple aggregation validators on the same Ecuc container def
		all fire."""
		called = []
		@aggregation_validator(self.contDef)
		def rule_a(self_):
			called.append('a')
		@aggregation_validator(self.contDef)
		def rule_b(self_):
			called.append('b')
		self.addCleanup(_clear_instance_attr, self.contDef, '_validationCondGrouped')

		self._validate_bsw_aggregation_for(self.contDef)
		self.assertEqual(sorted(called), ['a', 'b'])

	# ---- inheritance: Group + concrete type aggregation validators -----
	# A rule decorated on `Group.Identifiable.annotation` (the Group binding)
	# must run on every Identifiable subclass instance. A rule decorated on
	# `autosar_r4p0.SwBaseType.annotation` (a specific subclass binding)
	# must ALSO run on SwBaseType instances, while ApplicationPrimitiveDataType
	# instances only see the Group-level rule.

	def test_aggregation_validator_inheritance_both_fire_on_subclass(self):
		"""Validators decorated on both Group.Identifiable.annotation AND
		autosar_r4p0.SwBaseType.annotation both fire on a SwBaseType
		instance's annotation aggregation."""
		called = []
		@aggregation_validator(autosar_r4p0.Group.Identifiable.annotation)
		def group_rule(parent, aggr):
			called.append('group')
		@aggregation_validator(autosar_r4p0.SwBaseType.annotation)
		def type_rule(parent, aggr):
			called.append('type')
		self.addCleanup(_clear, autosar_r4p0.Group.Identifiable, '_validatorannotation')
		self.addCleanup(_clear, autosar_r4p0.SwBaseType, '_validatorannotation')

		self.uint8.annotation.validate()
		self.assertEqual(sorted(called), ['group', 'type'])

	def test_aggregation_validator_inheritance_only_group_on_other_subclass(self):
		"""With the same two validators decorated as above, an
		ApplicationPrimitiveDataType instance only sees the Group-level rule
		— the SwBaseType-specific rule must not fire."""
		called = []
		@aggregation_validator(autosar_r4p0.Group.Identifiable.annotation)
		def group_rule(parent, aggr):
			called.append('group')
		@aggregation_validator(autosar_r4p0.SwBaseType.annotation)
		def type_rule(parent, aggr):
			called.append('type')
		self.addCleanup(_clear, autosar_r4p0.Group.Identifiable, '_validatorannotation')
		self.addCleanup(_clear, autosar_r4p0.SwBaseType, '_validatorannotation')

		self.sigA.annotation.validate()
		self.assertEqual(called, ['group'])


class AggregationValidatorBindingKindsSuite(unittest.TestCase):
	"""Aggregation-validator coverage across binding kinds × walk-up state.

	Six cells (3 kinds × 2 inParent settings); one is dead in
	AUTOSAR_00054 and AUTOSAR_00055 and explicitly skipped:

	|              | non-walk-up                       | walk-up                     |
	| Element      | Group.MultilanguageReferrable.longName | Group.SwDataDefProps.displayFormat |
	| Elements     | Group.MultilanguageLongName.l4    | (no schema instance)        |
	| DictElements | Group.Identifiable.annotation     | Group.SwDataDefProps.annotation |

	All decorations use the Group-level binding (not the cclass
	`@property` shadow) so they bypass the pre-existing
	`__objclass__`-on-property crash documented in the three
	`SwBaseType.annotation`-using tests above.

	For singular Element targets the validator runner-equivalent is
	`obj.aggregations().<name>.validate()` — `obj.<name>` would return
	the raw child, not the Aggregation.
	"""

	@classmethod
	def setUpClass(cls):
		LoadFile(DATA)
		cls.sigA = autosar.ValPkg.SigA
		cls.sdp  = cls.sigA.swDataDefProps

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	# ---- non-walk-up bindings ------------------------------------------

	def test_aggregation_validator_on_element_nonwalkup(self):
		"""Element non-walk-up: Group.MultilanguageReferrable.longName.
		Validator stored on Group.MultilanguageReferrable; fires when
		the longName aggregation is validated on a SigA instance."""
		called = []
		@aggregation_validator(autosar_r4p0.Group.MultilanguageReferrable.longName)
		def rule(parent, aggr):
			called.append(parent)
		self.addCleanup(_clear, autosar_r4p0.Group.MultilanguageReferrable,
			'_validatorlongName')

		self.sigA.aggregations().longName.validate()
		self.assertIn(self.sigA, called)

	def test_aggregation_validator_on_elements_nonwalkup(self):
		"""Plural Elements non-walk-up: Group.MultilanguageLongName.l4.
		Validator fires on `sigA.longName.l4.validate()` (ElementList
		is itself an Aggregation, so `.validate()` works directly)."""
		called = []
		@aggregation_validator(autosar_r4p0.Group.MultilanguageLongName.l4)
		def rule(parent, aggr):
			called.append(parent)
		self.addCleanup(_clear, autosar_r4p0.Group.MultilanguageLongName,
			'_validatorl4')

		self.sigA.longName.l4.validate()
		self.assertIn(self.sigA.longName, called)

	def test_aggregation_validator_on_dictelements_nonwalkup(self):
		"""DictElements non-walk-up: Group.Identifiable.annotation
		(unbounded, no walk-up). Mirrors the existing
		`test_aggregation_validator_on_group_binding_fires` —
		here as the explicit "non-walk-up DictElements" cell of the
		matrix so the kind × inParent grid is complete."""
		called = []
		@aggregation_validator(autosar_r4p0.Group.Identifiable.annotation)
		def rule(parent, aggr):
			called.append(parent)
		self.addCleanup(_clear, autosar_r4p0.Group.Identifiable,
			'_validatorannotation')

		self.sigA.annotation.validate()
		self.assertIn(self.sigA, called)

	# ---- walk-up bindings ----------------------------------------------

	def test_aggregation_validator_on_element_walkup(self):
		"""Singular Element walk-up: Group.SwDataDefProps.displayFormat.
		The binding's `_owner` is the props (Group.SwDataDefProps),
		never the variant — so validator storage lands on the props
		class and the lookup against the SwDataDefProps instance's MRO
		resolves it. The post-fix Aggregation's `_instance` is the props
		(rev 1225), matching the validator-store class."""
		called = []
		@aggregation_validator(autosar_r4p0.Group.SwDataDefProps.displayFormat)
		def rule(parent, aggr):
			called.append(parent)
		self.addCleanup(_clear, autosar_r4p0.Group.SwDataDefProps,
			'_validatordisplayFormat')

		self.sdp.aggregations().displayFormat.validate()
		self.assertIn(self.sdp, called)

	def test_aggregation_validator_on_elements_walkup_unavailable(self):
		"""No XSD instance of plural Elements walk-up exists in
		AUTOSAR_00054 or AUTOSAR_00055 — every plural walk-up in the schema is a
		DictElements (generator branch `AutoMAT2p0.py:1611` is
		reachable but dead in this release)."""
		self.skipTest('no plural Elements walk-up in AUTOSAR_00054 or AUTOSAR_00055')

	def test_aggregation_validator_on_dictelements_walkup(self):
		"""Plural DictElements walk-up: Group.SwDataDefProps.annotation
		(distinct from Group.Identifiable.annotation — different
		descriptor declared on the props, with `_inParent` pointing
		at `swDataDefPropsVariant`). Validator stored on the props
		class; fires when `sdp.annotation.validate()` runs."""
		called = []
		@aggregation_validator(autosar_r4p0.Group.SwDataDefProps.annotation)
		def rule(parent, aggr):
			called.append(parent)
		self.addCleanup(_clear, autosar_r4p0.Group.SwDataDefProps,
			'_validatorannotation')

		self.sdp.annotation.validate()
		self.assertIn(self.sdp, called)


class FindingsSuite(unittest.TestCase):
	"""Feature: `validate()` returns None for a model that holds, else its most severe finding -- an Error, a Warning or an Info returned by a rule, or an Error for a built-in check or a rule's assert that fails."""

	@classmethod
	def setUpClass(cls):
		LoadFile(DATA_FINDINGS)
		cls.uint8   = autosar.FindPkg.uint8
		cls.contDef = autosar.FindDef.Mod.container['Cont']
		cls.contCfg = autosar.FindCfg.ModCfg.ContCfg

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	def _swBaseTypeRule(self, rule):
		"""Register `rule` for every SwBaseType until the test ends."""
		validator(autosar_r4p0.Group.SwBaseType)(rule)
		self.addCleanup(_clear, autosar_r4p0.Group.SwBaseType, '_validator')

	# ---- the finding itself ---------------------------------------------

	def test_finding_carries_its_description_and_requirements(self):
		finding = Error('baseTypeSize must be set', 'constr_1012', 'constr_1014')
		self.assertEqual(finding.descr, 'baseTypeSize must be set')
		self.assertEqual(finding.reqs, ('constr_1012', 'constr_1014'))
		self.assertEqual(str(finding), '[constr_1012] [constr_1014] baseTypeSize must be set')
		self.assertEqual(repr(finding), "Error('baseTypeSize must be set', 'constr_1012', 'constr_1014')")
		self.assertEqual(str(Warning('no requirement given')), 'no requirement given')

	def test_findings_are_exported_to_rule_files(self):
		"""A rule file gets the three classes from `from AutoMAT import *`."""
		namespace = {}
		exec('from AutoMAT import *', namespace)
		self.assertIs(namespace['Error'], Error)
		self.assertIs(namespace['Warning'], Warning)
		self.assertIs(namespace['Info'], Info)

	# ---- what a rule returns --------------------------------------------

	def test_model_that_holds_validates_to_none(self):
		self._swBaseTypeRule(lambda basetype: None)
		self.assertIsNone(self.uint8.validate())
		self.assertIsNone(self.contCfg.Count.validate())

	def test_finding_a_rule_returns_is_what_validate_returns(self):
		self.addCleanup(_clear, autosar_r4p0.Group.SwBaseType, '_validator')
		for finding in (Error('not valid'), Warning('unusual', 'REQ_1'), Info('for information')):
			validator(autosar_r4p0.Group.SwBaseType)(lambda basetype, finding=finding: finding)
			self.assertIs(self.uint8.validate(), finding)
			_clear(autosar_r4p0.Group.SwBaseType, '_validator')

	def test_failed_assert_of_a_rule_is_an_error(self):
		"""Rules written before findings existed assert their condition."""
		def rule(basetype):
			assert basetype.baseTypeSize.val() == 16, 'Size must be 16'
		self._swBaseTypeRule(rule)
		finding = self.uint8.validate()
		self.assertIsInstance(finding, Error)
		self.assertEqual(str(finding), 'Size must be 16')

	def test_other_value_a_rule_returns_is_no_finding(self):
		"""Rules written before findings existed may return a value of their own."""
		self._swBaseTypeRule(lambda basetype: 'PDUR_TP')
		self.assertIsNone(self.uint8.validate())

	def test_most_severe_finding_of_the_rules_wins(self):
		info, warning, error = Info('for information'), Warning('unusual'), Error('not valid')
		self._swBaseTypeRule(lambda basetype: info)
		self._swBaseTypeRule(lambda basetype: warning)
		self.assertIs(self.uint8.validate(), warning)
		self._swBaseTypeRule(lambda basetype: error)
		self.assertIs(self.uint8.validate(), error)

	def test_most_severe_finding_wins_in_whatever_order_the_rules_run(self):
		"""The rules of a target are kept in a set, so validate() cannot rely on their order."""
		warning, error = Warning('unusual'), Error('not valid')
		self.assertIs(support._worstFinding([lambda: warning, lambda: error]), error)
		self.assertIs(support._worstFinding([lambda: error, lambda: warning]), error)

	def test_every_rule_runs_although_one_has_a_finding(self):
		called = []
		def failing(basetype):
			called.append('failing')
			return Error('not valid')
		def holding(basetype):
			called.append('holding')
		self._swBaseTypeRule(failing)
		self._swBaseTypeRule(holding)
		self.uint8.validate()
		self.assertEqual(sorted(called), ['failing', 'holding'])

	# ---- a rule that raises ------------------------------------------------

	def _raisingRule(self):
		"""Register a rule that reads a role SwBaseType does not have; returns its name and the line that raises."""
		def raising(basetype):
			return basetype.noSuchRole
		self._swBaseTypeRule(raising)
		return raising.__qualname__, raising.__code__.co_firstlineno + 1

	def test_rule_that_raises_is_an_error_naming_rule_exception_and_line(self):
		"""validate() returns an Error naming the rule, the exception, the validated element and the rule's own line."""
		self.assertIsNone(self.uint8.validate())
		name, line = self._raisingRule()
		with contextlib.redirect_stderr(io.StringIO()):
			finding = self.uint8.validate()
		self.assertIsInstance(finding, Error)
		self.assertIn(f'Rule {name} raised AttributeError validating {self.uint8!r}', str(finding))
		self.assertIn('noSuchRole', str(finding))
		self.assertTrue(str(finding).endswith(f'({__file__}:{line})'), str(finding))

	def test_rule_that_raises_is_printed_with_its_source_line(self):
		"""The report on stderr names where the rule is defined and shows the rule's line that raised."""
		name, line = self._raisingRule()
		err = io.StringIO()
		with contextlib.redirect_stderr(err):
			self.uint8.validate()
		report = err.getvalue()
		self.assertIn(f'Rule {name} raised AttributeError', report)
		self.assertIn(f'rule defined at {__file__}:{line - 1}', report)
		self.assertIn(f'raised at {__file__}:{line}: return basetype.noSuchRole', report)

	def test_other_rules_still_run_after_one_raises(self):
		"""A rule that raises does not stop the others; its Error is the most severe finding."""
		called = []
		def warning(basetype):
			called.append('warning')
			return Warning('unusual')
		self._raisingRule()
		self._swBaseTypeRule(warning)
		with contextlib.redirect_stderr(io.StringIO()):
			finding = self.uint8.validate()
		self.assertEqual(called, ['warning'])
		self.assertIsInstance(finding, Error)
		self.assertIn('raised AttributeError', str(finding))

	# ---- schema aggregations ---------------------------------------------

	def test_schema_aggregation_rule_finding_is_returned(self):
		finding = Warning('annotated')
		@aggregation_validator(autosar_r4p0.Group.Identifiable.annotation)
		def rule(parent, aggr):
			return finding
		self.addCleanup(_clear, autosar_r4p0.Group.Identifiable, '_validatorannotation')
		self.assertIs(self.uint8.annotation.validate(), finding)

	def test_schema_multiplicity_is_an_error(self):
		"""The annotation of uint8 has no ANNOTATION-TEXT: an error where the schema requires one (R25-11), none where it is optional (R26-11)."""
		finding = self.uint8.annotation[0].aggregations().annotationText.validate()
		if autosar_r4p0.Group.GeneralAnnotation.annotationText._numInstancesMin:
			self.assertIsInstance(finding, Error)
			self.assertEqual(str(finding), 'multiplicity low')
		else:
			self.assertIsNone(finding)

	# ---- BSW configuration ----------------------------------------------

	def test_ecuc_value_its_definition_rejects_is_an_error(self):
		"""Limit is configured above the MAX of its definition."""
		finding = self.contCfg.Limit.validate()
		self.assertIsInstance(finding, Error)
		self.assertEqual(str(finding), 'Value above max 10')

	def test_ecuc_rules_do_not_run_on_a_value_its_definition_rejects(self):
		"""A rule may rely on the value being one its definition allows."""
		called = []
		limitDef = self.contDef.parameter['Limit']
		@validator(limitDef)
		def rule(val):
			called.append(val)
		self.addCleanup(_clear_instance_attr, limitDef, '_validationConds')
		self.contCfg.Limit.validate()
		self.assertEqual(called, [])

	def test_ecuc_definition_rule_finding_is_returned(self):
		finding = Warning('Count is unusual', 'REQ_2')
		countDef = self.contDef.parameter['Count']
		@validator(countDef)
		def rule(val):
			return finding
		self.addCleanup(_clear_instance_attr, countDef, '_validationConds')
		self.assertIs(self.contCfg.Count.validate(), finding)

	def test_ecuc_default_value_rule_finding_is_returned(self):
		"""Dflt is not configured, so it is its default value that is validated."""
		finding = Info('default in use')
		dfltDef = self.contDef.parameter['Dflt']
		@validator(dfltDef)
		def rule(val):
			return finding
		self.addCleanup(_clear_instance_attr, dfltDef, '_validationConds')
		self.assertIs(self.contCfg.Dflt.validate(), finding)

	def test_ecuc_multiplicity_is_an_error(self):
		"""Needed is mandatory and not configured."""
		finding = self.contCfg.ecucAggregations().Needed.validate()
		self.assertIsInstance(finding, Error)
		self.assertEqual(str(finding), 'multiplicity low')

	def test_ecuc_aggregation_rule_finding_is_returned(self):
		finding = Warning('one Count only')
		countDef = self.contDef.parameter['Count']
		@aggregation_validator(countDef)
		def rule(aggr):
			return finding
		self.addCleanup(_clear_instance_attr, countDef, '_validationCondGrouped')
		self.assertIs(self.contCfg.ecucAggregations().Count.validate(), finding)


class ValidatorScriptSuite(unittest.TestCase):
	"""Feature: validator.py prints every finding with its severity and counts them -- errors fail the validation, warnings only when -W treats them as errors, infos never."""

	@classmethod
	def setUpClass(cls):
		LoadFile(DATA_FINDINGS)
		contDef = autosar.FindDef.Mod.container['Cont']
		validator(contDef)(lambda val: Info('Cont is configured'))
		validator(contDef.parameter['Count'])(lambda val: Warning('Count is unusual', 'REQ_2'))

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	def _run(self, *argv):
		"""Run the script on the module configuration; returns (its result, the lines it printed)."""
		validator_script.num_errors = validator_script.num_warnings = 0
		out = io.StringIO()
		with contextlib.redirect_stdout(out):
			result = validator_script.main(['-r', '/FindCfg/ModCfg', *argv])
		return result, out.getvalue().splitlines()

	def test_findings_are_printed_with_their_severity(self):
		_, lines = self._run()
		self.assertIn('Error in /FindCfg/ModCfg/ContCfg/Limit : Value above max 10', lines)
		self.assertIn('Error in /FindCfg/ModCfg/ContCfg/Needed : multiplicity low', lines)
		self.assertIn('Warning in /FindCfg/ModCfg/ContCfg/Count : [REQ_2] Count is unusual', lines)
		self.assertIn('Info in /FindCfg/ModCfg/ContCfg : Cont is configured', lines)

	def test_only_errors_fail_the_validation(self):
		result, lines = self._run()
		self.assertEqual(result, 2)
		self.assertIn('Validation gave total 1 warnings', lines)
		self.assertIn('Validation failed with total 2 errors', lines)

	def test_warnings_fail_the_validation_when_treated_as_errors(self):
		result, lines = self._run('-W')
		self.assertEqual(result, 3)
		self.assertIn('Warning in /FindCfg/ModCfg/ContCfg/Count : [REQ_2] Count is unusual', lines)
		self.assertIn('Validation failed with total 3 errors', lines)
		self.assertNotIn('Validation gave total 1 warnings', lines)


if __name__ == '__main__':
	unittest.main()
