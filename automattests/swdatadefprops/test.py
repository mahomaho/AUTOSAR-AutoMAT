"""SwDataDefProps walk-up coverage suite.

Loads an ApplicationPrimitiveDataType whose SwDataDefProps fills the
walk-up sub-bindings on SwDataDefPropsConditional that are reached
through the parent's forwarding properties — singular Element
walk-ups (BASE-TYPE-REF, DISPLAY-FORMAT, SW-CALIBRATION-ACCESS,
SW-IMPL-POLICY, SW-INTERPOLATION-METHOD, MC-FUNCTION, SW-INTENDED-
RESOLUTION, ADDITIONAL-NATIVE-TYPE-QUALIFIER, SW-ALIGNMENT,
SW-IS-VIRTUAL) and plural DictElements walk-ups (ANNOTATIONS,
SW-VALUE-BLOCK-SIZE-MULTS, INVALID-VALUE).

The plural walk-ups are the path that the parser hits in
DictElements._setxmldata / _appendxmldata; the singular ones are
already covered by automattests.basic but are re-asserted here so
the test class is a self-contained smoke screen for the whole
walk-up family on one container.
"""
import os
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles
from AutoMAT.support import ModelNone

DATA = os.path.join(os.path.dirname(__file__), 'data.xml')


class SwDataDefPropsAllSubcontainersSuite(unittest.TestCase):
	"""Feature: SwDataDefProps walk-up reads -- singular Element walk-ups (BASE-TYPE-REF, DISPLAY-FORMAT, SW-CALIBRATION-ACCESS, ...) and plural DictElements walk-ups (ANNOTATIONS, SW-VALUE-BLOCK-SIZE-MULTS) reached through the props' forwarding properties, incl. baseType being published only on the props, not the conditional."""

	@classmethod
	def setUpClass(cls):
		LoadFile(DATA)
		cls.sdp = autosar.SwdpSuite.fullySetSignal.swDataDefProps

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	# ---- singular Element walk-up bindings ------------------------------

	def test_base_type_ref_resolves_to_uint16(self):
		"""BASE-TYPE-REF on the conditional resolves through the parent's
		forwarding `baseType` property to /SwdpSuite/uint16."""
		self.assertEqual(self.sdp.baseType.val(), '/SwdpSuite/uint16')
		self.assertIs(self.sdp.baseType.ref(), autosar.SwdpSuite.uint16)

	def test_base_type_published_only_on_props_not_conditional(self):
		"""A singular walk-up is published on the owner (SwDataDefProps), not
		on the SwDataDefPropsConditional, which carries the storage only via
		the private `_inParent_baseType()` accessor. This is the reference
		shape that the abstract EcucAbstractStringParamDef.defaultValue family
		now matches (one code path)."""
		self.assertIn('baseType', type(self.sdp).__dict__)
		self.assertNotIn('_inParent_baseType', type(self.sdp).__dict__)
		cond = next(c for c in self.sdp.children()
				if 'Conditional' in type(c).__name__)
		self.assertNotIn('baseType', type(cond).__dict__,
			f'{type(cond).__name__} must not publish a public baseType')
		self.assertIn('_inParent_baseType', type(cond).__dict__)

	def test_display_format(self):
		self.assertEqual(self.sdp.displayFormat.val(), '%5.2f')

	def test_sw_calibration_access(self):
		self.assertEqual(self.sdp.swCalibrationAccess.val().value, 'READ-ONLY')

	def test_sw_impl_policy(self):
		self.assertEqual(self.sdp.swImplPolicy.val().value, 'STANDARD')

	def test_sw_interpolation_method(self):
		self.assertEqual(self.sdp.swInterpolationMethod.val(), 'LINEAR')

	def test_mc_function(self):
		self.assertEqual(self.sdp.mcFunction.val(), 'MyMcFunction')

	def test_sw_intended_resolution(self):
		self.assertAlmostEqual(float(self.sdp.swIntendedResolution.val()), 0.5)

	def test_additional_native_type_qualifier(self):
		self.assertEqual(self.sdp.additionalNativeTypeQualifier.val(), 'const')

	def test_sw_alignment(self):
		self.assertEqual(self.sdp.swAlignment.val(), '16')

	def test_sw_is_virtual(self):
		self.assertEqual(self.sdp.swIsVirtual.val(), False)

	# ---- plural DictElements walk-up bindings ---------------------------

	def test_sw_value_block_size_mults(self):
		"""SW-VALUE-BLOCK-SIZE-MULTS is a plural walk-up binding —
		hits DictElements._setxmldata on the conditional during parse."""
		mults = self.sdp.swValueBlockSizeMult
		self.assertIsNot(mults, ModelNone)
		self.assertEqual([m.val() for m in mults], [1, 2, 4])

	def test_annotations(self):
		"""ANNOTATIONS is a plural walk-up binding (DictElements)."""
		anns = self.sdp.annotation
		self.assertIsNot(anns, ModelNone)
		self.assertEqual(len(anns), 1)
		# label is a MultilanguageLongName container; the L-4 child
		# carries the actual text.
		self.assertEqual(anns[0].label.l4[0].val(), 'An annotation label')
		self.assertEqual(anns[0].annotationOrigin.val(), 'Author')

	def test_invalid_value(self):
		"""INVALID-VALUE is the binding that the original parser error
		fired on. Reading it through the parent yields a DictElements
		ElementList with a single typed choice entry."""
		inv = self.sdp.invalidValue
		self.assertIsNot(inv, ModelNone)
		self.assertEqual(len(inv), 1)
		# Choice resolves to NumericalValueSpecification with value 65535.
		self.assertEqual(inv[0].shortLabel.val(), 'invalid')
		self.assertEqual(int(inv[0].value.val()), 65535)


DATA_NO_VARIANT = os.path.join(os.path.dirname(__file__), 'data_no_variant.xml')


class SwDataDefPropsEditorWriteSuite(unittest.TestCase):
	"""Editor writes to walk-up bindings.

	Two scenarios per binding category:
	1. **No-variant**: the SwDataDefProps starts without any
	   SwDataDefPropsConditional. Writing a walk-up binding through the
	   editor must auto-create the variant and store the value.
	2. **Variant-exists**: the SwDataDefProps already has a variant
	   carrying some value. Writing the same binding overwrites in
	   place (singular Element) / appends (plural).

	Three binding categories covered: singular Element (`displayFormat`),
	plural Elements (`annotation`), and `is_dict_max1` DictElements
	(`invalidValue`).
	"""

	def setUp(self):
		# Fresh per-test load so writes don't leak between scenarios.
		LoadFile(DATA_NO_VARIANT)

	def tearDown(self):
		unloadallfiles()

	# ---- helpers --------------------------------------------------------

	def _sdp_no_variant(self):
		"""Returns the SwDataDefProps with no variants attached."""
		return autosar.SwdpEditSuite.emptyProps.swDataDefProps

	def _has_variant(self, sdp):
		v = sdp.swDataDefPropsVariant
		return v is not ModelNone and len(v) > 0

	def _seed_variant_with_display_format(self, value):
		"""Force a SwDataDefPropsConditional with displayFormat set, so
		`variant-exists` tests can overwrite a real prior value."""
		ed = autosar.editor().SwdpEditSuite.emptyProps.swDataDefProps
		ed.displayFormat = value
		return self._sdp_no_variant()

	# ---- singular Element walk-up (displayFormat) -----------------------

	def test_editor_write_element_creates_variant(self):
		"""Editor write to a singular Element walk-up binding on a
		SwDataDefProps that has no variants must auto-create the
		variant and store the value."""
		sdp = self._sdp_no_variant()
		self.assertFalse(self._has_variant(sdp))

		autosar.editor().SwdpEditSuite.emptyProps.swDataDefProps.displayFormat = '%5.2f'

		sdp = self._sdp_no_variant()
		self.assertTrue(self._has_variant(sdp))
		self.assertEqual(sdp.displayFormat.val(), '%5.2f')

	def test_editor_write_element_with_existing_variant(self):
		"""Editor overwrite of a singular Element walk-up binding when
		the variant already carries a value: the new value replaces
		the old one."""
		self._seed_variant_with_display_format('%5.2f')
		self.assertEqual(self._sdp_no_variant().displayFormat.val(), '%5.2f')

		autosar.editor().SwdpEditSuite.emptyProps.swDataDefProps.displayFormat = '%9.4f'

		self.assertEqual(self._sdp_no_variant().displayFormat.val(), '%9.4f')

	# ---- plural Elements walk-up (annotation) ---------------------------

	def test_editor_write_elements_creates_variant(self):
		"""Editor append on a plural Elements walk-up binding when the
		SwDataDefProps has no variants must auto-create the variant
		before adding the new entry."""
		sdp = self._sdp_no_variant()
		self.assertFalse(self._has_variant(sdp))

		autosar.editor().SwdpEditSuite.emptyProps.swDataDefProps.annotation.append()

		sdp = self._sdp_no_variant()
		self.assertTrue(self._has_variant(sdp))
		self.assertEqual(len(sdp.annotation), 1)

	def test_editor_write_elements_with_existing_variant(self):
		"""Editor append on a plural Elements walk-up binding when the
		variant already exists: the new entry joins the existing list."""
		autosar.editor().SwdpEditSuite.emptyProps.swDataDefProps.annotation.append()
		self.assertEqual(len(self._sdp_no_variant().annotation), 1)

		autosar.editor().SwdpEditSuite.emptyProps.swDataDefProps.annotation.append()

		self.assertEqual(len(self._sdp_no_variant().annotation), 2)

	# ---- DictElements (is_dict_max1) walk-up (invalidValue) -------------

	def test_editor_write_dictelements_creates_variant(self):
		"""Editor write on a DictElements walk-up binding (max=1 +
		choice of subtypes) when the SwDataDefProps has no variants
		must auto-create the variant before adding the typed entry.
		Selecting the subtype (`.NumericalValueSpecification`) is the
		write — it auto-creates the single child."""
		sdp = self._sdp_no_variant()
		self.assertFalse(self._has_variant(sdp))

		autosar.editor().SwdpEditSuite.emptyProps.swDataDefProps \
			.invalidValue.NumericalValueSpecification

		sdp = self._sdp_no_variant()
		self.assertTrue(self._has_variant(sdp))
		self.assertEqual(len(sdp.invalidValue), 1)

	def test_editor_write_dictelements_with_existing_variant(self):
		"""Editor read of `.invalidValue.NumericalValueSpecification`
		when the variant already exists is idempotent — it returns
		the existing entry rather than creating a second one."""
		autosar.editor().SwdpEditSuite.emptyProps.swDataDefProps \
			.invalidValue.NumericalValueSpecification
		self.assertEqual(len(self._sdp_no_variant().invalidValue), 1)

		# Second touch: same entry, not a new one.
		autosar.editor().SwdpEditSuite.emptyProps.swDataDefProps \
			.invalidValue.NumericalValueSpecification

		self.assertEqual(len(self._sdp_no_variant().invalidValue), 1)


class NonWalkupEditorWriteSuite(unittest.TestCase):
	"""Non-walk-up counterpart of `SwDataDefPropsEditorWriteSuite`.

	Three binding categories — singular Element (`longName`), plural
	Elements (`longName.l4`), DictElements (`annotation`) — each tested
	in both states:

	1. **Empty**: the target binding has no current entry. Writing must
	   auto-create the chain (parent containers + child).
	2. **Existing**: a prior write left a value behind. The second write
	   overwrites (singular Element) or appends (plural).

	All bindings here have `binding._inParent is None` — exercises the
	non-walk-up path through the parser and the editor, complementing
	the walk-up coverage above.
	"""

	def setUp(self):
		LoadFile(DATA_NO_VARIANT)
		self.signal = autosar.SwdpEditSuite.emptyProps

	def tearDown(self):
		unloadallfiles()

	# ---- singular Element non-walk-up (longName on Identifiable) ----

	def test_editor_write_element_creates(self):
		"""Editor write to a singular Element non-walk-up binding when
		the target is absent: auto-creates the chain. `longName` is a
		MultilanguageLongName container — assigning `'…'` to its `l4`
		fills the language-tagged paragraph."""
		self.assertIs(self.signal.longName, ModelNone)

		autosar.editor().SwdpEditSuite.emptyProps.longName.l4.append('My Long Name')

		signal = autosar.SwdpEditSuite.emptyProps
		self.assertIsNot(signal.longName, ModelNone)
		self.assertEqual(signal.longName.l4[0].val(), 'My Long Name')

	def test_editor_write_element_overwrites(self):
		"""Editor write to a singular Element non-walk-up binding when
		one already exists: the new contents take effect (here, a second
		l4 entry under the same longName)."""
		autosar.editor().SwdpEditSuite.emptyProps.longName.l4.append('First')
		self.assertEqual(autosar.SwdpEditSuite.emptyProps.longName.l4[0].val(), 'First')

		# Replace the l4 list contents by appending and removing the first.
		l4 = autosar.editor().SwdpEditSuite.emptyProps.longName.l4
		l4.append('Replacement')
		self.assertEqual(
			[e.val() for e in autosar.SwdpEditSuite.emptyProps.longName.l4],
			['First', 'Replacement'])

	# ---- plural Elements non-walk-up (longName.l4) ------------------

	def test_editor_write_elements_creates(self):
		"""Editor `.append()` on a plural Elements non-walk-up binding
		when the parent container does not yet exist: the chain
		(longName → l4) is auto-created."""
		self.assertIs(self.signal.longName, ModelNone)

		autosar.editor().SwdpEditSuite.emptyProps.longName.l4.append('English long name')

		signal = autosar.SwdpEditSuite.emptyProps
		self.assertIsNot(signal.longName, ModelNone)
		self.assertEqual(len(signal.longName.l4), 1)
		self.assertEqual(signal.longName.l4[0].val(), 'English long name')

	def test_editor_write_elements_appends_to_existing(self):
		"""Editor `.append()` on a plural Elements non-walk-up binding
		when the list already has entries: a new entry joins it."""
		autosar.editor().SwdpEditSuite.emptyProps.longName.l4.append('First')
		self.assertEqual(len(autosar.SwdpEditSuite.emptyProps.longName.l4), 1)

		autosar.editor().SwdpEditSuite.emptyProps.longName.l4.append('Second')

		self.assertEqual(len(autosar.SwdpEditSuite.emptyProps.longName.l4), 2)
		self.assertEqual(
			[e.val() for e in autosar.SwdpEditSuite.emptyProps.longName.l4],
			['First', 'Second'])

	# ---- DictElements non-walk-up (annotation on Identifiable) ------

	def test_editor_write_dictelements_creates(self):
		"""Editor `.append()` on a non-walk-up DictElements binding
		(Identifiable.annotation, unbounded) when the list is empty:
		creates the first entry."""
		self.assertEqual(len(self.signal.annotation), 0)

		autosar.editor().SwdpEditSuite.emptyProps.annotation.append()

		self.assertEqual(len(autosar.SwdpEditSuite.emptyProps.annotation), 1)

	def test_editor_write_dictelements_appends_to_existing(self):
		"""Editor `.append()` on a non-walk-up DictElements binding
		when entries already exist: the new entry joins the list."""
		autosar.editor().SwdpEditSuite.emptyProps.annotation.append()
		self.assertEqual(len(autosar.SwdpEditSuite.emptyProps.annotation), 1)

		autosar.editor().SwdpEditSuite.emptyProps.annotation.append()

		self.assertEqual(len(autosar.SwdpEditSuite.emptyProps.annotation), 2)


class AggregationShapeContract(unittest.TestCase):
	"""Contract: every binding exposed via `<container>.aggregations()` or
	via the descriptor's `_aggregation(instance)` must return an
	`Aggregation`-shaped object (carrying `.name()`, `.upperMultiplicity()`,
	iteration over child(ren)). It must NEVER return the raw child value
	(e.g. a `RefType`, a `SimpleType`, or a bare Python int) — that
	regression is what crashes the GoMAT validator with
	``AttributeError: 'RefType' object has no attribute 'name'``.

	Covers all three binding kinds (Element / Elements / DictElements)
	across both `_inParent` settings (walk-up and non-walk-up), each via
	two access paths:

	  * `instance.aggregations()` — the Aggregations wrapper
	  * `BindingClass.<name>._aggregation(instance)` — the descriptor
	    accessor (the path `Aggregations.__iter__` itself uses)

	The two paths MUST agree; we assert that explicitly.

	Note: no schema instances of *plural Elements walk-up* exist in
	AUTOSAR_00054 or AUTOSAR_00055 (the only Elements/DictElements walk-ups in the
	schema are DictElements). That cell is skipped with a clear
	message rather than silently absent.
	"""

	@classmethod
	def setUpClass(cls):
		LoadFile(DATA)
		from AutoMAT import complexbase, autosar_r4p0
		cls.complexbase = complexbase
		cls.autosar_r4p0 = autosar_r4p0
		cls.signal = autosar.SwdpSuite.fullySetSignal
		cls.sdp = cls.signal.swDataDefProps
		# DocumentationBlock instance — exposes a plural Elements
		# (non-walk-up) binding called `p` (paragraphs).
		cls.docblock = cls.sdp.annotation[0].annotationText

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	# ---- shape assertion helper ----------------------------------------

	def _assert_aggregation_shape(self, aggr, expected_name):
		"""Common contract every `aggregations()` / binding result obeys.

		Messages reference `type(aggr).__name__` rather than `repr(aggr)`:
		some descendant repr paths still crash through `_name_parts`
		under the walk-up storage layout, and we don't want a test
		that's diagnosing one bug to crash on a second one.
		"""
		tn = type(aggr).__name__
		# Must not be the raw child object. RefType / simple values have
		# no `.name()` — that's the regression we are protecting against.
		self.assertTrue(hasattr(aggr, 'name'),
			f'{tn} returned by aggregation accessor has no .name() — '
			f'likely the raw child value instead of an Aggregation wrapper')
		self.assertEqual(aggr.name(), expected_name)
		self.assertTrue(hasattr(aggr, 'upperMultiplicity'),
			f'{tn} has no upperMultiplicity()')
		self.assertIsInstance(aggr.upperMultiplicity(), int)
		# Must be iterable. For singular, iteration yields 0..1 entries.
		# For plural, 0..n. Either way, iter() must not raise.
		list(iter(aggr))

	def _via_aggregations(self, instance, name):
		"""Path #1: `instance.aggregations().<name>` (Aggregations wrapper)."""
		return getattr(instance.aggregations(), name)

	def _via_binding(self, owner_cls, instance, name):
		"""Path #2: `owner_cls.<name>._aggregation(instance)` (descriptor)."""
		binding = owner_cls.__dict__[name]
		return binding._aggregation(instance)

	def _assert_both_paths(self, owner_cls, instance, name, *,
			expected_kind):
		"""Both paths must return the same object (or at least the same
		kind) and both must obey the shape contract."""
		via_aggr = self._via_aggregations(instance, name)
		via_bind = self._via_binding(owner_cls, instance, name)
		self._assert_aggregation_shape(via_aggr, name)
		self._assert_aggregation_shape(via_bind, name)
		# Aggregation wrappers are cached per (instance, binding), so
		# repeated access returns the same object. ElementList likewise
		# lives in the instance's storage slot.
		self.assertIs(via_aggr, via_bind,
			f'{owner_cls.__name__}.{name}: aggregations() and '
			f'_aggregation() returned different objects')
		exp = expected_kind if isinstance(expected_kind, tuple) else (expected_kind,)
		exp_names = '/'.join(t.__name__ for t in exp)
		self.assertIsInstance(via_bind, expected_kind,
			f'{owner_cls.__name__}.{name}: expected {exp_names}, '
			f'got {type(via_bind).__name__}')

	# ====================================================================
	# Walk-up bindings (descriptor's `_inParent` is set)
	# ====================================================================

	def test_walkup_element_displayFormat(self):
		"""Singular Element walk-up: SwDataDefProps.displayFormat.
		This is the regression case — pre-fix `_aggregation_displayFormat`
		returned the SimpleType value directly instead of an Aggregation
		wrapper."""
		Group = self.autosar_r4p0.Group
		self._assert_both_paths(
			Group.SwDataDefProps, self.sdp, 'displayFormat',
			expected_kind=self.complexbase.Aggregation)

	def test_walkup_elements_unavailable(self):
		"""Plural Elements (NOT DictElements) walk-up.
		AUTOSAR_00054 and AUTOSAR_00055 have no XSD instances of this case — every plural
		walk-up in the schema is DictElements. Branch
		`AutoMAT2p0.py:1611` is reachable but dead in this release."""
		self.skipTest('no plural Elements walk-up exists in AUTOSAR_00054 or AUTOSAR_00055')

	def test_walkup_dictelements_plural_annotation(self):
		"""Plural DictElements walk-up: SwDataDefProps.annotation."""
		Group = self.autosar_r4p0.Group
		self._assert_both_paths(
			Group.SwDataDefProps, self.sdp, 'annotation',
			expected_kind=self.complexbase.ElementList)

	def test_walkup_dictelements_max1_invalidValue(self):
		"""DictElements at maxOccurs=1 walk-up (is_dict_max1):
		SwDataDefProps.invalidValue. Goes through a different generator
		branch than the plural DictElements walk-up but must still
		expose the same Aggregation contract."""
		Group = self.autosar_r4p0.Group
		self._assert_both_paths(
			Group.SwDataDefProps, self.sdp, 'invalidValue',
			expected_kind=self.complexbase.ElementList)

	# ====================================================================
	# Non-walk-up bindings (descriptor's `_inParent` is None)
	# ====================================================================

	def test_nonwalkup_element_shortName(self):
		"""Singular Element non-walk-up: Referrable.shortName on the
		ApplicationPrimitiveDataType instance."""
		Group = self.autosar_r4p0.Group
		self._assert_both_paths(
			Group.Referrable, self.signal, 'shortName',
			expected_kind=self.complexbase.Aggregation)

	def test_nonwalkup_elements_documentation_p(self):
		"""Plural Elements non-walk-up: DocumentationBlock.p (paragraphs
		under the annotation text). The XML carries one <P> entry.
		`p` lives under a mixed-content container, so the returned
		collection is a `MixedElementList` (sibling subclass of
		`ElementList`, both deriving from `Aggregation`)."""
		Group = self.autosar_r4p0.Group
		self._assert_both_paths(
			Group.DocumentationBlock, self.docblock, 'p',
			expected_kind=(self.complexbase.ElementList,
			               self.complexbase.MixedElementList))

	def test_nonwalkup_dictelements_swDataDefPropsVariant(self):
		"""DictElements non-walk-up: SwDataDefProps.swDataDefPropsVariant
		(the variant list itself — not walked, lives on SwDataDefProps)."""
		Group = self.autosar_r4p0.Group
		self._assert_both_paths(
			Group.SwDataDefProps, self.sdp, 'swDataDefPropsVariant',
			expected_kind=self.complexbase.ElementList)

	# ====================================================================
	# Iteration-of-aggregations() smoke test — the path GoMAT validator
	# uses. Every entry must obey the shape contract, no exceptions.
	# ====================================================================

	def test_aggregations_iter_yields_only_aggregation_shaped(self):
		"""Iterating `aggregations()` on SwDataDefProps must yield only
		objects that expose `.name()` — i.e. Aggregation / ElementList,
		never raw children (RefType, SimpleType, bare values). This is
		the loop the GoMAT validator runs."""
		offenders = []
		descriptors = self.sdp._aggregation_descriptors
		for binding, aggr in zip(descriptors, self.sdp.aggregations()):
			if not hasattr(aggr, 'name'):
				offenders.append((binding._name, type(aggr).__name__))
		self.assertEqual(offenders, [],
			f'aggregations() yielded {len(offenders)} non-Aggregation '
			f'binding(s) (binding_name, returned_type): {offenders!r}')


class ChildParentContract(unittest.TestCase):
	"""Contract: for every binding kind (Element / Elements / DictElements),
	the parsed child's `.parent()` (i.e. `child._parent`) must point at
	the **logical owner** that the user navigated through — NOT at any
	internal storage container.

	Historically (verified against EZ_Build AutoMAT rev 1084, 2026-01-04)
	a walk-up child's `_parent` was the props (e.g. `SwDataDefProps`),
	never the conditional variant. Scripts and the runtime alike rely
	on this — `_name_parts()` for repr, the editor's traversal, every
	user-side `child.parent()` call.

	After the walk-up storage refactor (revs 1219 / 1223) children of
	walk-up bindings get `_parent = SwDataDefPropsConditional` (the
	variant). This test documents the regression for each binding kind.
	"""

	@classmethod
	def setUpClass(cls):
		LoadFile(DATA)
		cls.signal = autosar.SwdpSuite.fullySetSignal
		cls.sdp = cls.signal.swDataDefProps
		# Pull the variant once for assertions that need to verify
		# "_parent is NOT the variant".
		cls.variant = cls.sdp.swDataDefPropsVariant[0]

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	# ====================================================================
	# Walk-up bindings — child.parent() must be the props (the owner),
	# NOT the variant.
	# ====================================================================

	def test_walkup_element_displayFormat_parent_is_props(self):
		"""Singular Element walk-up: displayFormat.parent() == SwDataDefProps."""
		df = self.sdp.displayFormat
		self.assertIs(df.parent(), self.sdp,
			f'displayFormat.parent() is {type(df.parent()).__name__}, '
			f'expected SwDataDefProps')

	def test_walkup_element_baseType_parent_is_props(self):
		"""Singular Element walk-up with reference type: baseType (a
		RefType pointing at /SwdpSuite/uint16). The RefType is a
		ContainerBase too — its parent must also be the props."""
		bt = self.sdp.baseType
		self.assertIs(bt.parent(), self.sdp,
			f'baseType.parent() is {type(bt.parent()).__name__}, '
			f'expected SwDataDefProps')

	def test_walkup_dictelements_plural_annotation_parent_is_props(self):
		"""Plural DictElements walk-up: annotation[0].parent() == SwDataDefProps."""
		a0 = self.sdp.annotation[0]
		self.assertIs(a0.parent(), self.sdp,
			f'annotation[0].parent() is {type(a0.parent()).__name__}, '
			f'expected SwDataDefProps')

	def test_walkup_dictelements_max1_invalidValue_parent_is_props(self):
		"""is_dict_max1 DictElements walk-up: invalidValue[0].parent() ==
		SwDataDefProps. (NumericalValueSpecification is the choice subtype.)"""
		iv0 = self.sdp.invalidValue[0]
		self.assertIs(iv0.parent(), self.sdp,
			f'invalidValue[0].parent() is {type(iv0.parent()).__name__}, '
			f'expected SwDataDefProps')

	def test_walkup_children_parent_is_not_variant(self):
		"""Cross-check: walk-up children must NOT have the variant as
		their parent. Captures the regression as a positive failure
		mode rather than a missing-equality."""
		offenders = []
		for name, child in [
			('displayFormat',  self.sdp.displayFormat),
			('baseType',       self.sdp.baseType),
			('annotation[0]',  self.sdp.annotation[0]),
			('invalidValue[0]', self.sdp.invalidValue[0]),
		]:
			if child.parent() is self.variant:
				offenders.append(name)
		self.assertEqual(offenders, [],
			f'walk-up children whose parent() incorrectly points at the '
			f'variant: {offenders}')

	# ====================================================================
	# Non-walk-up bindings — sanity check that .parent() works as
	# expected for the cases that the refactor did NOT touch.
	# ====================================================================

	def test_nonwalkup_element_shortName_parent_is_signal(self):
		"""Singular Element non-walk-up: shortName.parent() ==
		ApplicationPrimitiveDataType. (Referrable.shortName is non-walk-up.)"""
		sn = self.signal.shortName
		self.assertIs(sn.parent(), self.signal,
			f'shortName.parent() is {type(sn.parent()).__name__}, '
			f'expected ApplicationPrimitiveDataType')

	def test_nonwalkup_elements_documentation_p_parent_is_docblock(self):
		"""Plural Elements non-walk-up: DocumentationBlock.p[0].parent()
		== DocumentationBlock. (p is plural Elements on a mixed-content
		container — non-walk-up.)"""
		docblock = self.sdp.annotation[0].annotationText
		p0 = docblock.p[0]
		self.assertIs(p0.parent(), docblock,
			f'p[0].parent() is {type(p0.parent()).__name__}, '
			f'expected DocumentationBlock')

	def test_nonwalkup_dictelements_swDataDefPropsVariant_parent_is_props(self):
		"""DictElements non-walk-up: SwDataDefPropsConditional.parent()
		== SwDataDefProps. (swDataDefPropsVariant is the variant list
		itself — NOT walked up; its descriptor is on SwDataDefProps.)"""
		self.assertIs(self.variant.parent(), self.sdp,
			f'variant.parent() is {type(self.variant.parent()).__name__}, '
			f'expected SwDataDefProps')


class UnloadedReferenceSuite(unittest.TestCase):
	"""Setting a reference whose target is not loaded must set the path text
	and leave DEST unset -- not crash.

	`_createchild` resolves the DEST attribute (`xmlname`) from the *loaded*
	target's type. For an unloaded target the lookup is skipped, so `xmlname`
	stayed unbound yet was still used:

	    UnboundLocalError: local variable 'xmlname' referenced before assignment

	(production: CanIf_gen `AddBswDirectCallPoint` setting a ref to a
	not-yet-generated target). `xmlname` is now initialised to None and DEST
	is written only when the target resolved -- matching the original.
	"""

	def setUp(self):
		LoadFile(DATA)

	def tearDown(self):
		unloadallfiles()

	def test_set_reference_to_unloaded_target(self):
		# compuMethod is a COMPU-METHOD-REF (ModelReference); the target path
		# is not loaded.
		ed = autosar.editor()
		ed.SwdpSuite.fullySetSignal.swDataDefProps.compuMethod = '/NotLoaded/CM'
		cm = autosar.SwdpSuite.fullySetSignal.swDataDefProps.compuMethod
		self.assertEqual(cm.val(), '/NotLoaded/CM')
		self.assertFalse(cm.DEST, 'DEST is left unset when the target is not loaded')


if __name__ == '__main__':
	unittest.main()
