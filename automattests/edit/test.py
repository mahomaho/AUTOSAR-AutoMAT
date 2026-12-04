"""Edit suite: creating new sub-containers and elements via the editor.

The default model-walking style is the **named chain through the editor**
— `autosar.editor().EditTest.arPackage['NewPkg']`,
`autosar.editor().EditTest.SrIf.dataElement[-1]` etc. — equivalent to
the read-side `autosar.X.Y` chain but yielding `Editor` wrappers that
support creation/mutation.

Three creation idioms are exercised:

* **short-form string indexing** — `editor.arPackage['NewPkg']`. For
  collections with multiple subtypes, the type filter selects the kind:
  `editor.element.SwBaseType['NewBase']`.
* **append form** — `editor.arPackage.append('NewPkg')`. Same rules apply
  with the type filter for multi-subtype collections.
* **integer indexing** — `editor.arPackage[5]` pads the list to that
  position with default-named entries; `editor.arPackage[-1]` reads the
  last existing entry's editor (standard Python negative indexing).

Sorted insertion is verified by integer-indexed reads after each create.
"""
import os
import shutil
import tempfile
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles
from AutoMAT.support import ModelNone

DATA = os.path.join(os.path.dirname(__file__), 'data.xml')
REFERENCE_SAVE = os.path.join(os.path.dirname(__file__), 'reference_save.xml')

# BSW refined-module fixture shared with automattests.bsw — exercises the
# editor's read-side fall-through on an Ecuc container whose definition
# refines a base module def. data_def.xml declares parameters /
# references / sub-containers that the refined module re-declares only
# in part; the editor reads of the dropped names must return ModelNone
# rather than raising.
_BSW_DIR        = os.path.join(os.path.dirname(__file__), '..', 'bsw')
BSW_DEFFILE     = os.path.join(_BSW_DIR, 'data_def.xml')
BSW_REFINEDFILE = os.path.join(_BSW_DIR, 'data_refined.xml')
BSW_CONFIGFILE  = os.path.join(_BSW_DIR, 'data_config.xml')


class EditSuite(unittest.TestCase):
	"""Each test gets a fresh model load via setUp / tearDown so the
	creation operations don't leak between tests."""

	def setUp(self):
		LoadFile(DATA)

	def tearDown(self):
		unloadallfiles()

	# ---- short form: single child type ----------------------------------
	# `arPackage` under an AR-PACKAGE has a single child type
	# (AR-PACKAGE), so the short form `editor().…arPackage['Name']`
	# unambiguously creates a new sub-package.

	def test_short_form_creates_subpackage(self):
		"""editor chain ending in `.arPackage['NewPkg']` creates a new
		sub-package."""
		autosar.editor().EditTest.arPackage['NewPkg']
		self.assertEqual(
			autosar.EditTest.arPackage.shortName.val(),
			['Alpha', 'Mike', 'NewPkg', 'Zulu'],
		)
		self.assertEqual(autosar.EditTest.arPackage['NewPkg'].shortName.val(), 'NewPkg')

	def test_append_top_level_package_auto_names(self):
		"""Regression: appending a TOP-LEVEL package with no name —
		`editor(file).arPackage.append()` — must auto-generate a unique
		shortName, not hang. The auto-name walk-up looks for the nearest
		Referrable ancestor to check name uniqueness, but a top-level
		package's parent is the AUTOSAR root, which is NOT Referrable; the
		walk must stop there instead of spinning on ModelNone.parent()."""
		before = autosar.arPackage.shortName.val()
		autosar.editor(DATA).arPackage.append()
		after = autosar.arPackage.shortName.val()
		self.assertEqual(len(after), len(before) + 1)
		new = [n for n in after if n not in before]
		self.assertEqual(len(new), 1)
		self.assertTrue(new[0].startswith('ARPackage_'),
				f'expected auto-named ARPackage_*, got {new[0]!r}')

	def test_create_then_delete_then_create_same_name(self):
		"""Regression (SecOC build): create a top-level package by name via
		`editor(file).arPackage['X']`, `.delete()` it, then create the same
		name again — the second create must succeed. The generated cclass
		_unload methods (e.g. ARPackage._unload) clear their own child slots
		but do not chain to super()._unload(), so the Referrable-level
		cleanup of `parent._named_childs` never runs. Without explicit
		cleanup in the editor's delete path the stale entry remains in
		_named_childs, the second create's `setdefault` finds the deleted
		object, and the warning's str(stale) crashes in _name_parts."""
		NAME = 'AUTOSAR_RegressionPkg'
		# Step 1: create
		autosar.editor(DATA).arPackage[NAME]
		self.assertIn(NAME, autosar._named_childs() or {})
		# Step 2: delete
		autosar.editor(DATA).arPackage[NAME].delete()
		self.assertNotIn(NAME, autosar._named_childs() or {},
				'_named_childs must be cleaned up by delete()')
		self.assertNotIn(NAME, [p.shortName.val() for p in autosar.arPackage])
		# Step 3: create again — must not raise
		autosar.editor(DATA).arPackage[NAME]
		self.assertIn(NAME, autosar._named_childs() or {})
		self.assertIn(NAME, [p.shortName.val() for p in autosar.arPackage])

	def test_short_form_inserts_sorted_index_front(self):
		"""'Aaa' lands at index 0."""
		autosar.editor().EditTest.arPackage['Aaa']
		self.assertEqual(autosar.EditTest.arPackage[0].shortName.val(), 'Aaa')

	def test_short_form_inserts_sorted_index_middle(self):
		"""'Papa' lands at index 2 — between Mike and Zulu."""
		autosar.editor().EditTest.arPackage['Papa']
		self.assertEqual(autosar.EditTest.arPackage[2].shortName.val(), 'Papa')

	def test_short_form_inserts_sorted_index_end(self):
		"""'Zzz' lands at the last index — index 3 after the original 3."""
		autosar.editor().EditTest.arPackage['Zzz']
		self.assertEqual(autosar.EditTest.arPackage[3].shortName.val(), 'Zzz')

	def test_short_form_multiple_inserts_all_sorted(self):
		"""Three new packages: 'Aaa', 'Papa', 'Zzz' inserted in that
		order — final list sorted case-insensitively."""
		ed = autosar.editor().EditTest
		ed.arPackage['Aaa']
		ed.arPackage['Papa']
		ed.arPackage['Zzz']
		self.assertEqual(
			autosar.EditTest.arPackage.shortName.val(),
			['Aaa', 'Alpha', 'Mike', 'Papa', 'Zulu', 'Zzz'],
		)

	# ---- short form: multi child type ----------------------------------

	def test_short_form_multitype_creates_swbasetype(self):
		"""`editor.…element.SwBaseType['NewBase']` creates a SW-BASE-TYPE."""
		autosar.editor().EditTest.element.SwBaseType['NewBase']
		from AutoMAT import autosar_r4p0
		self.assertIsInstance(
			autosar.EditTest.element['NewBase'],
			autosar_r4p0.SwBaseType,
		)

	def test_short_form_multitype_creates_application_primitive(self):
		"""Same chain picks ApplicationPrimitiveDataType when asked."""
		autosar.editor().EditTest.element.ApplicationPrimitiveDataType['NewSignal']
		from AutoMAT import autosar_r4p0
		self.assertIsInstance(
			autosar.EditTest.element['NewSignal'],
			autosar_r4p0.ApplicationPrimitiveDataType,
		)

	def test_create_does_not_false_collide_with_diff_type_same_shortname(self):
		"""The bisect inside `_createchild` must key each EXISTING entry
		by its own type, not by the new entry's type — otherwise any
		same-shortname entry of a different type produces a false
		positive on the `unique split key` assertion.

		Reproducer for the user-script crash where
		`editor.element.<TypeA>['Rte']` raised
		`AssertionError: trying to create a splitable container without
		a unique split key` because the list already held an entry
		named 'Rte' of a different type."""
		# 'uint8' pre-exists in element as SwBaseType. Triggering a
		# create of a same-shortname entry of a different type must
		# walk the bisect path without the buggy collision. Downstream
		# uniqueness checks may still reject the result — we care only
		# that the bisect itself doesn't false-positive.
		try:
			autosar.editor().EditTest.element.ApplicationPrimitiveDataType['uint8']
		except AssertionError as e:
			if 'unique split key' in str(e):
				self.fail(f'bisect false-positive collision: {e}')
			raise

	def test_short_form_multitype_sorted_insertion(self):
		"""Inserts case-insensitively. Pre-existing element shortNames sort
		to ['SignalA', 'SrIf', 'uint8']; new SwBaseType inserts land in
		case-insensitive order interleaved with them."""
		ed = autosar.editor().EditTest
		ed.element.SwBaseType['Aaaaa']
		ed.element.SwBaseType['Tango']
		ed.element.SwBaseType['Zzzzz']
		self.assertEqual(
			autosar.EditTest.element.shortName.val(),
			['Aaaaa', 'SignalA', 'SrIf', 'Tango', 'uint8', 'Zzzzz'],
		)
		self.assertEqual(autosar.EditTest.element[0].shortName.val(), 'Aaaaa')
		self.assertEqual(autosar.EditTest.element[3].shortName.val(), 'Tango')
		self.assertEqual(autosar.EditTest.element[5].shortName.val(), 'Zzzzz')

	# ---- append() form --------------------------------------------------

	def test_append_creates_subpackage(self):
		"""editor chain `.arPackage.append('NewPkg')` creates a sub-package."""
		autosar.editor().EditTest.arPackage.append('NewPkg')
		self.assertEqual(
			autosar.EditTest.arPackage.shortName.val(),
			['Alpha', 'Mike', 'NewPkg', 'Zulu'],
		)

	def test_append_inserts_sorted_index_front(self):
		autosar.editor().EditTest.arPackage.append('Aaa')
		self.assertEqual(autosar.EditTest.arPackage[0].shortName.val(), 'Aaa')

	def test_append_inserts_sorted_index_middle(self):
		autosar.editor().EditTest.arPackage.append('Papa')
		self.assertEqual(autosar.EditTest.arPackage[2].shortName.val(), 'Papa')

	def test_append_inserts_sorted_index_end(self):
		autosar.editor().EditTest.arPackage.append('Zzz')
		self.assertEqual(autosar.EditTest.arPackage[3].shortName.val(), 'Zzz')

	def test_append_multitype_creates_swbasetype(self):
		"""Append on a multi-type DictElements goes through the type filter."""
		autosar.editor().EditTest.element.SwBaseType.append('NewBase')
		from AutoMAT import autosar_r4p0
		self.assertIsInstance(
			autosar.EditTest.element['NewBase'],
			autosar_r4p0.SwBaseType,
		)

	def test_append_multiple_inserts_all_sorted(self):
		ed = autosar.editor().EditTest
		ed.arPackage.append('Aaa')
		ed.arPackage.append('Papa')
		ed.arPackage.append('Zzz')
		self.assertEqual(
			autosar.EditTest.arPackage.shortName.val(),
			['Aaa', 'Alpha', 'Mike', 'Papa', 'Zulu', 'Zzz'],
		)

	# ---- integer indexing -----------------------------------------------
	# Editor `[N]` semantics:
	#   * N >= length      → pad with default-named entries up through N,
	#     return editor for the last new one.
	#   * N <  length      → editor for the existing entry at N (read).
	#   * negative N       → standard Python last-N behaviour, no creation.

	def test_create_via_positive_index_beyond_length(self):
		"""`editor.arPackage[5]` on a 3-element list pads with three
		default-named ARPackage_0..ARPackage_2 entries and returns the
		editor for the last-created one."""
		autosar.editor().EditTest.arPackage[5]
		names = autosar.EditTest.arPackage.shortName.val()
		self.assertEqual(len(names), 6)
		# Three default-named entries created.
		default_named = [n for n in names if n.startswith('ARPackage_')]
		self.assertEqual(default_named, ['ARPackage_0', 'ARPackage_1', 'ARPackage_2'])
		# The full list is case-insensitively sorted as expected.
		self.assertEqual(
			names,
			['Alpha', 'ARPackage_0', 'ARPackage_1', 'ARPackage_2', 'Mike', 'Zulu'],
		)

	def test_negative_index_reads_last_existing(self):
		"""`editor.arPackage[-1]` returns the editor for the last existing
		container (Zulu in declaration → also Zulu after sort)."""
		last = autosar.editor().EditTest.arPackage[-1]
		self.assertEqual(last.shortName.val(), 'Zulu')

	def test_negative_index_chain_to_data_element(self):
		"""The named-chain pattern `autosar.editor().<pkg>.<iface>.dataElement[-1]`
		— the typical 'edit the last existing data element' walk — yields
		the right model object on a list of length two."""
		last_de = autosar.editor().EditTest.SrIf.dataElement[-1]
		self.assertEqual(last_de.shortName.val(), 'elemB')

	def test_negative_index_then_inner_create(self):
		"""Combining negative indexing with further creation: pick the
		last sub-package, create a new sub-element under it via the short
		form."""
		autosar.editor().EditTest.arPackage[-1].arPackage['NewLeaf']
		# 'NewLeaf' lands as the only sub-package of Zulu.
		self.assertEqual(
			autosar.EditTest.Zulu.arPackage.shortName.val(),
			['NewLeaf'],
		)

	def test_positive_index_beyond_length_then_negative_index(self):
		"""After padding with `arPackage[5]` (creates three new), reading
		`arPackage[-1]` returns the editor for the alphabetically-last
		(Zulu, since 'Z' sorts after 'ARPackage_*' and 'Mike')."""
		ed = autosar.editor().EditTest
		ed.arPackage[5]
		last = ed.arPackage[-1]
		self.assertEqual(last.shortName.val(), 'Zulu')

	def test_positive_index_within_length_reads(self):
		"""Positive index within bounds reads — no creation."""
		mid = autosar.editor().EditTest.arPackage[1]
		self.assertEqual(mid.shortName.val(), 'Mike')
		# Length unchanged.
		self.assertEqual(len(autosar.EditTest.arPackage), 3)

	# ---- equivalence between the two name-creation forms ----------------

	def test_short_form_and_append_equivalent(self):
		"""Two fresh runs (short form vs append) produce identical state."""
		autosar.editor().EditTest.arPackage['ViaShort']
		short_names = autosar.EditTest.arPackage.shortName.val()

		unloadallfiles()
		LoadFile(DATA)
		autosar.editor().EditTest.arPackage.append('ViaShort')
		append_names = autosar.EditTest.arPackage.shortName.val()

		self.assertEqual(short_names, append_names)

	# ---- editor creates atpVariation walk-up containers (`_inParent`) -
	# `SwDataDefProps.displayFormat` is declared with `_inParent =
	# 'swDataDefPropsVariant'` — physically it lives inside a
	# `SwDataDefPropsConditional` child, but consumer code addresses it
	# on the `SwDataDefProps` parent. When the conditional doesn't exist
	# yet, the editor must auto-create it (the only legitimate runtime
	# use of `_inParent` on the binding) and then route the new value
	# into the conditional's storage.

	def test_editor_inParent_creates_conditional_then_sets_value(self):
		"""Setting `displayFormat` on a fresh `SwDataDefProps` (no
		variants yet) must create a `SwDataDefPropsConditional` under
		`swDataDefPropsVariant` and place the value there."""
		# SignalA starts with no <SW-DATA-DEF-PROPS>.
		self.assertFalse(autosar.EditTest.element['SignalA'].swDataDefProps)

		# Editor chain reaches the parent's displayFormat — under the hood
		# this needs to create swDataDefProps, then swDataDefPropsVariant,
		# then a SwDataDefPropsConditional inside it.
		autosar.editor().EditTest.element['SignalA'].swDataDefProps.displayFormat = '%12.3f'

		props = autosar.EditTest.element['SignalA'].swDataDefProps
		self.assertTrue(props, 'swDataDefProps was not created')

		# Exactly one conditional in the variant list.
		self.assertEqual(len(props.swDataDefPropsVariant), 1,
				'expected one SwDataDefPropsConditional under swDataDefPropsVariant')

		# Value reachable through the parent's @property (which walks down
		# to the conditional's storage via `_inParent_displayFormat`).
		self.assertEqual(props.displayFormat.val(), '%12.3f')

	def test_editor_inParent_reuses_existing_conditional(self):
		"""When a `SwDataDefPropsConditional` already exists under the
		variant list, the editor must reuse it (not append a second one)
		when setting another inParent-bound value."""
		# Seed by setting one inParent value first.
		autosar.editor().EditTest.element['SignalA'].swDataDefProps.displayFormat = '%12.3f'
		props = autosar.EditTest.element['SignalA'].swDataDefProps
		self.assertEqual(len(props.swDataDefPropsVariant), 1)

		# Now set another inParent value. It must land in the same
		# conditional — not create a sibling.
		autosar.editor().EditTest.element['SignalA'].swDataDefProps.swCalibrationAccess = 'READ-ONLY'
		props = autosar.EditTest.element['SignalA'].swDataDefProps
		self.assertEqual(len(props.swDataDefPropsVariant), 1,
				'editor created a duplicate conditional instead of reusing the existing one')
		self.assertEqual(props.displayFormat.val(), '%12.3f')
		self.assertEqual(props.swCalibrationAccess.val().value, 'READ-ONLY')

	# ---- editor chain into property bindings without a value ---------
	# Bindings with `_property=True` (single-value-ish bindings like
	# `desc` and `nativeDeclaration`) used to short-circuit
	# `_createchild` with `return ModelNone` when no value was passed —
	# fine for the value-write path, but it broke editor chaining: the
	# Editor's `_complement()` would assign ModelNone into `_instance`
	# (so `repr(editor.desc)` became `ModelNone.editor(...)`), and for
	# non-ComplexTypeBase targets the chained `__getattr__` returned
	# bare `ModelNone` instead of an Editor. Both cases now create the
	# child container (empty / no text) on access and let the value be
	# filled in via `.set()` or `__setattr__` afterwards.

	def test_editor_chain_into_complex_property_creates_container(self):
		"""`editor.desc` on a container whose <DESC> doesn't yet exist
		returns a chainable Editor pointing at the freshly-created
		`MultiLanguageOverviewParagraph`, not a `ModelNone.editor(...)`
		placeholder."""
		# Precondition: SignalA has no <DESC>.
		self.assertFalse(autosar.EditTest.element['SignalA'].desc)
		desc_ed = autosar.editor().EditTest.element['SignalA'].desc
		# Editor's repr threads through the binding path; ModelNone is gone.
		r = repr(desc_ed)
		self.assertNotIn('ModelNone', r)
		self.assertIn('SignalA', r)
		self.assertIn('desc', r)
		# The container actually exists in the model after the chain.
		self.assertTrue(autosar.EditTest.element['SignalA'].desc)

	def test_editor_chain_into_simple_property_returns_modelnone(self):
		"""`editor.nativeDeclaration` on a SwBaseType whose
		<NATIVE-DECLARATION> doesn't yet exist reads as ModelNone -- a leaf
		value's destination type is not a ComplexTypeBase, so `__getattr__`
		returns ModelNone, matching the plain model. The value is created via
		assignment (`__setattr__` -> `_createchild`), not by chaining `.set()`
		onto a placeholder Editor."""
		# Precondition: uint8 has no <NATIVE-DECLARATION>.
		self.assertFalse(autosar.EditTest.element['uint8'].nativeDeclaration)
		nd = autosar.editor().EditTest.element['uint8'].nativeDeclaration
		self.assertIs(nd, ModelNone,
				'unset leaf-value property reads as ModelNone, not an Editor')
		# Create + set via assignment.
		autosar.editor().EditTest.element['uint8'].nativeDeclaration = 'uint8_t'
		self.assertEqual(
				autosar.EditTest.element['uint8'].nativeDeclaration.val(),
				'uint8_t',
		)

	# ---- DictElements at maxOccurs=1: create + delete -----------------
	# `VariableDataPrototype.initValue` is a DictElements binding (the
	# XSD wraps a `<xs:choice>` of value-spec subtypes) but with
	# maxOccurs=1, so the type-class @property lazy-creates an empty
	# ElementList. Editor-side creation goes via subtype filter
	# (`.NumericalValueSpecification`) followed by `.append()` since
	# value-spec subtypes carry `shortLabel`, not `shortName`. Delete
	# uses the standard `_delete` path on the child.

	def test_create_dictelements_max1_child(self):
		"""`elemA` has no <INIT-VALUE> yet. Selecting a subtype on a
		max=1 DictElements aggregation editor auto-creates the single
		child (the editor's `__getattr__` returns `Editor(ret,…)[0]`
		which falls through to the pad-and-append path when the list
		is empty)."""
		from AutoMAT import autosar_r4p0
		elem = autosar.EditTest.SrIf.dataElement['elemA']
		self.assertEqual(len(elem.initValue), 0)
		# Selecting the subtype auto-creates the single child.
		autosar.editor().EditTest.SrIf.dataElement['elemA'].initValue.NumericalValueSpecification
		elem = autosar.EditTest.SrIf.dataElement['elemA']
		self.assertEqual(len(elem.initValue), 1)
		self.assertIsInstance(elem.initValue[0], autosar_r4p0.NumericalValueSpecification)

	def test_delete_dictelements_max1_child(self):
		"""After creating the initValue subcontainer, deleting it
		empties the ElementList again."""
		autosar.editor().EditTest.SrIf.dataElement['elemA'].initValue.NumericalValueSpecification
		elem = autosar.EditTest.SrIf.dataElement['elemA']
		self.assertEqual(len(elem.initValue), 1)
		elem.initValue[0]._delete(None)
		elem = autosar.EditTest.SrIf.dataElement['elemA']
		self.assertEqual(len(elem.initValue), 0)

	# ---- indexing a subtype editor ([0]/[idx]) --------------------------
	# Generator scripts write `arg.value.NumericalValueSpecification[0].value`.
	# `.NumericalValueSpecification` resolves the subtype; the trailing
	# `[idx]` must work whether that resolved to a single (max=1) child or a
	# list (max>1). The compiled container cclass has no working len()/[]
	# slot (both inherited from a pure-Python base), so `__getitem__` must
	# handle the single case directly instead of delegating to len()/[].

	def test_index_max1_subtype_addresses_single(self):
		"""On a max=1 element, `.SubType` already resolves to the single
		auto-created child; `[0]`/`[-1]` address that same child (it is not
		a list) and writing through it sets the value. This is exactly the
		`arg.value.NumericalValueSpecification[0].value = v` pattern."""
		from AutoMAT import autosar_r4p0
		ed = autosar.editor()
		nv0 = ed.EditTest.SrIf.dataElement['elemA'].initValue.NumericalValueSpecification[0]
		# The access + [0] must auto-create exactly one child (no duplicate).
		elem = autosar.EditTest.SrIf.dataElement['elemA']
		self.assertEqual(len(elem.initValue), 1)
		self.assertIsInstance(nv0.model(), autosar_r4p0.NumericalValueSpecification)
		# [-1] addresses the very same single child.
		nvm1 = ed.EditTest.SrIf.dataElement['elemA'].initValue.NumericalValueSpecification[-1]
		self.assertIs(nvm1.model(), elem.initValue[0])
		# Writing through the [0] editor sets the value.
		nv0.value = 42
		self.assertIn(b'<VALUE>42</VALUE>',
			autosar.EditTest.SrIf.dataElement['elemA'].initValue[0]._node().tostring())
		# Out-of-range index on a single (non-list) element is rejected.
		with self.assertRaises((AssertionError, IndexError)):
			ed.EditTest.SrIf.dataElement['elemA'].initValue.NumericalValueSpecification[1]

	def test_index_list_subtype_autocreates_elements(self):
		"""Indexing an editor of a *list* (max>1) subtype auto-creates the
		array elements up to the index if they don't exist yet:
		`arr.element.NumericalValueSpecification[2]` pads ELEMENTS to 3."""
		from AutoMAT import autosar_r4p0
		ed = autosar.editor()
		arr = ed.EditTest.SrIf.dataElement['elemA'].initValue.ArrayValueSpecification
		# `element` is ELEMENTS (max>1), so `.SubType` stays a list editor
		# whose [idx] pads-and-appends.
		arr.element.NumericalValueSpecification[2].value = 99
		arr.element.NumericalValueSpecification[0].value = 11
		elements = autosar.EditTest.SrIf.dataElement['elemA'].initValue.ArrayValueSpecification.element
		self.assertEqual(len(elements), 3)
		self.assertTrue(all(isinstance(e, autosar_r4p0.NumericalValueSpecification) for e in elements))
		self.assertIn(b'<VALUE>11</VALUE>', elements[0]._node().tostring())
		self.assertIn(b'<VALUE>99</VALUE>', elements[2]._node().tostring())

	# ---- save: serialised output matches a checked-in reference -------
	# After a fixed sequence of edits, `editor().save(tofile=…)` writes a
	# flattened single-file canonical-XML view of the whole model. The
	# byte content is deterministic (c14n + indent + sortxml), so an
	# exact-bytes compare against a reference file catches any drift in
	# either the save path or the edits that fed it.

	def test_save_matches_reference_after_edits(self):
		"""Edit, save in-place, byte-compare against reference_save.xml.
		Saving without `tofile` writes back to the file the model was
		loaded from — exercising the path where the existing root (and
		its original schemaLocation) is preserved."""
		# Use a copy of data.xml so we don't mutate the shared input.
		unloadallfiles()
		out_fd, out_path = tempfile.mkstemp(suffix='.arxml')
		os.close(out_fd)
		shutil.copyfile(DATA, out_path)
		try:
			LoadFile(out_path)
			ed = autosar.editor()
			ed.EditTest.arPackage['NewLeaf']
			ed.EditTest.element.SwBaseType['NewBase']
			ed.EditTest.element.ApplicationPrimitiveDataType['NewSignal']
			ed.save()
			with open(out_path, 'rb') as f:
				actual = f.read()
			with open(REFERENCE_SAVE, 'rb') as f:
				expected = f.read()
			self.assertEqual(actual, expected,
				f'Saved output differs from {REFERENCE_SAVE}. '
				f'If the change is intended, regenerate the reference.')
		finally:
			os.unlink(out_path)


class EditEcucRefinedReadFallthroughSuite(unittest.TestCase):
	"""Editor read-side fall-through on a refined Ecuc container.

	Mirrors the BSW suite's `test_config_read_dropped_*` tests but goes
	through the Editor wrapper: getting a name that's dropped by the
	refinement but still present on the base def must return ModelNone
	(not raise), and a typo must still raise AttributeError."""

	@classmethod
	def setUpClass(cls):
		LoadFile(BSW_DEFFILE)
		LoadFile(BSW_REFINEDFILE)
		LoadFile(BSW_CONFIGFILE)

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	def _cont_editor(self):
		"""Editor wrapping the refined TestContCfg container."""
		return autosar.editor().BswCfg.TestModCfg.TestContCfg

	def test_editor_present_in_refined_returns_editor(self):
		"""Sanity: a name present on the refined def returns an Editor
		(not ModelNone)."""
		ed = self._cont_editor().IntParam
		self.assertIsNot(ed, ModelNone)

	def test_editor_dropped_parameter_returns_modelnone(self):
		"""MultilineParam is base-only; the editor read must return
		ModelNone, not raise."""
		self.assertIs(self._cont_editor().MultilineParam, ModelNone)

	def test_editor_dropped_reference_returns_modelnone(self):
		"""SymRef is base-only; the editor read must return ModelNone."""
		self.assertIs(self._cont_editor().SymRef, ModelNone)

	def test_editor_dropped_subcontainer_returns_modelnone(self):
		"""BaseOnlySubCont is base-only; the editor read must return
		ModelNone."""
		self.assertIs(self._cont_editor().BaseOnlySubCont, ModelNone)

	def test_editor_unknown_name_raises(self):
		"""A name that exists nowhere on the refined→base chain must
		still raise — distinguishes dropped names (ModelNone) from
		typos (AttributeError)."""
		with self.assertRaises(AttributeError):
			_ = self._cont_editor().NotARealName

	def test_editor_assign_to_dropped_name_is_silently_dropped(self):
		"""Writing a string value to a name that's dropped by the
		refinement must be silently accepted (no exception). The
		assignment cannot land in the model because the refined def
		has no slot for the name, so a subsequent read still returns
		ModelNone. MultilineParam is ECUC-MULTILINE-STRING-PARAM-DEF
		on the base and is not re-declared by the refined module."""
		# Pre-state: read returns ModelNone.
		self.assertIs(self._cont_editor().MultilineParam, ModelNone)
		# Write is silently accepted — no exception, no Det, no model
		# change. Doing this through the editor mirrors how a
		# generic walk (e.g. a GoMAT field setter) would attempt to
		# write through to a name the user typed.
		self._cont_editor().MultilineParam = "ss"
		# Post-state: read still returns ModelNone (the write had
		# nowhere to land because the refinement dropped the slot).
		self.assertIs(self._cont_editor().MultilineParam, ModelNone)


if __name__ == '__main__':
	unittest.main()
