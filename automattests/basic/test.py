"""Basic suite: a single ARXML, three nested packages.

Verifies that the data parses, that values are reachable via the model API,
and that an `ElementList` can be indexed both by integer position and by
shortName string. The default access pattern in these tests is the named
attribute form — `autosar.BasicSuite.Alpha.mySignal` — with the explicit
`arPackage[name]` / `element[name]` form reserved for the tests that
target that API directly.
"""
import os
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles
from AutoMAT.support import ModelNone

DATA       = os.path.join(os.path.dirname(__file__), 'data.xml')
DATA_MERGE = os.path.join(os.path.dirname(__file__), 'data_merge.xml')


def _basename(p):
	return os.path.basename(str(p))


class BasicSuite(unittest.TestCase):
	"""Feature: parse + model read of a single ARXML -- values via the named-attribute API, `ElementList` indexing by position and by shortName, references, parent chains, walk-up (inParent) reads, and DictElements-max1 (INIT-VALUE) exposed as a 1-element list."""

	@classmethod
	def setUpClass(cls):
		LoadFile(DATA)
		cls.top = autosar.BasicSuite

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	def test_top_loaded(self):
		"""data.xml's top-level AR-PACKAGE is reachable from the autosar root."""
		self.assertIsNot(self.top, ModelNone)
		self.assertEqual(self.top.shortName.val(), 'BasicSuite')

	def test_scalar_read(self):
		"""Simple element values are decoded correctly."""
		self.assertEqual(self.top.category.val(), 'TestCategory')
		# DESC is multi-language; the L-2 child carries the English text.
		desc_text = self.top.desc.l2[0].val()
		self.assertIn('Top-level package', desc_text)

	# ---- ElementList indexing API ---------------------------------------
	# These tests target `arPackage[idx]` / `arPackage[name]` directly.

	def test_index_by_position(self):
		"""ElementList supports integer indexing in declaration order."""
		children = self.top.arPackage
		self.assertEqual(len(children), 3)
		self.assertEqual(children[0].shortName.val(), 'Alpha')
		self.assertEqual(children[1].shortName.val(), 'Beta')
		self.assertEqual(children[2].shortName.val(), 'Gamma')

	def test_index_by_shortname(self):
		"""ElementList supports string indexing by shortName."""
		children = self.top.arPackage
		self.assertEqual(children['Alpha'].shortName.val(), 'Alpha')
		self.assertEqual(children['Beta'].shortName.val(), 'Beta')
		self.assertEqual(children['Gamma'].shortName.val(), 'Gamma')

	def test_index_consistency(self):
		"""Indexing by name and by position resolves to the same model object."""
		children = self.top.arPackage
		self.assertIs(children[0], children['Alpha'])
		self.assertIs(children[1], children['Beta'])
		self.assertIs(children[2], children['Gamma'])

	def test_root_lookup_by_shortname(self):
		"""autosar.arPackage[name] resolves the top-level package."""
		self.assertIs(autosar.arPackage['BasicSuite'], self.top)

	def test_missing_shortname_raises(self):
		"""Looking up an unknown shortName raises IndexError."""
		with self.assertRaises(IndexError):
			_ = self.top.arPackage['DoesNotExist']

	def test_elementlist_attribute_forwarding(self):
		"""Reading an attribute directly off the ElementList (short form)
		yields the corresponding values for every contained child. So
		`autosar.arPackage.shortName.val()` returns the list of every
		top-level package's shortName, and the same broadcast works on a
		nested ElementList — `top.arPackage.shortName.val()` lists Alpha,
		Beta, Gamma."""
		# Only one top-level package — broadcast still produces a 1-element list.
		self.assertEqual(autosar.arPackage.shortName.val(), ['BasicSuite'])
		self.assertEqual(autosar.arPackage.category.val(), ['TestCategory'])
		# Three nested packages — broadcast preserves declaration order.
		self.assertEqual(self.top.arPackage.shortName.val(), ['Alpha', 'Beta', 'Gamma'])

	# ---- swDataDefProps leaf-property reads ------------------------------
	# These exercise leaf properties emitted under `<SW-DATA-DEF-PROPS-
	# CONDITIONAL>` in the XML but reachable on the `SwDataDefProps` model
	# object (the standard atpVariation walk-up). Reads use `.val()`.

	def test_swdatadefprops_calibration_access(self):
		"""SW-CALIBRATION-ACCESS read on the swDataDefProps."""
		sdp = autosar.BasicSuite.Alpha.mySignal.swDataDefProps
		# Enum value: `.val()` returns the enum member; its `.value` is the
		# canonical XML token.
		self.assertEqual(sdp.swCalibrationAccess.val().value, 'READ-ONLY')

	def test_swdatadefprops_display_format(self):
		"""DISPLAY-FORMAT read on the swDataDefProps."""
		sdp = autosar.BasicSuite.Alpha.mySignal.swDataDefProps
		self.assertEqual(sdp.displayFormat.val(), '%12.0f')

	def test_swdatadefprops_impl_policy(self):
		"""SW-IMPL-POLICY read on the swDataDefProps."""
		sdp = autosar.BasicSuite.Alpha.mySignal.swDataDefProps
		self.assertEqual(sdp.swImplPolicy.val().value, 'STANDARD')

	def test_swdatadefprops_all_leafs_via_val(self):
		"""All leaf values read through `.val()` on the swDataDefProps —
		the conditional only carried the XML; the value is reachable on the
		swDataDefProps regardless of how many variants exist."""
		sdp = autosar.BasicSuite.Alpha.mySignal.swDataDefProps
		self.assertEqual(sdp.swCalibrationAccess.val().value, 'READ-ONLY')
		self.assertEqual(sdp.displayFormat.val(), '%12.0f')
		self.assertEqual(sdp.swImplPolicy.val().value, 'STANDARD')

	def test_uuid_attribute(self):
		"""XML attribute (UUID) — `Attribute` returns the typed value directly."""
		self.assertEqual(str(autosar.BasicSuite.uuid), 'basic-suite-top')
		self.assertEqual(str(autosar.BasicSuite.Alpha.uuid), 'basic-suite-alpha')

	# ---- reference resolution -------------------------------------------
	# BASE-TYPE-REF in the swDataDefProps points at /BasicSuite/Alpha/uint8.
	# `.val()` returns the textual path; `.ref()` resolves it to the model
	# object.

	def test_ref_path(self):
		"""`.val()` on a reference returns the textual AUTOSAR path."""
		sdp = autosar.BasicSuite.Alpha.mySignal.swDataDefProps
		self.assertEqual(sdp.baseType.val(), '/BasicSuite/Alpha/uint8')

	def test_ref_resolves_to_model_object(self):
		"""`.ref()` returns the actual referenced model object, identical to
		the one reachable by direct path traversal."""
		sdp = autosar.BasicSuite.Alpha.mySignal.swDataDefProps
		self.assertIs(sdp.baseType.ref(), autosar.BasicSuite.Alpha.uint8)

	def test_ref_target_attributes(self):
		"""Reading attributes off the resolved target round-trips against
		what was declared in the SwBaseType."""
		target = autosar.BasicSuite.Alpha.mySignal.swDataDefProps.baseType.ref()
		self.assertEqual(target.shortName.val(), 'uint8')
		self.assertEqual(target.category.val(), 'FIXED_LENGTH')
		self.assertEqual(target.baseTypeSize.val(), 8)
		self.assertEqual(target.baseTypeEncoding.val(), '2C')
		self.assertEqual(target.nativeDeclaration.val(), 'uint8')

	# ---- named-subcontainer access by shortName -------------------------
	# Direct shortName-attribute traversal; equivalence with index-style
	# lookups is what the explicit ElementList tests above already confirm.

	def test_named_top_package(self):
		"""autosar.<TopPackageShortName> resolves the top-level package."""
		self.assertIs(autosar.BasicSuite, self.top)
		self.assertEqual(autosar.BasicSuite.shortName.val(), 'BasicSuite')

	def test_named_nested_package(self):
		"""Chained shortName attributes traverse nested packages."""
		self.assertEqual(autosar.BasicSuite.Alpha.shortName.val(), 'Alpha')

	def test_named_element_in_package(self):
		"""Elements inside a package are reachable by shortName too."""
		signal = autosar.BasicSuite.Alpha.mySignal
		self.assertEqual(signal.shortName.val(), 'mySignal')
		self.assertEqual(signal.category.val(), 'VALUE')

	def test_named_path_chains_into_swdatadefprops(self):
		"""The shortName-attribute path composes with regular attribute
		access — once at the model element, normal attributes (here
		`swDataDefProps`) follow."""
		self.assertEqual(
			autosar.BasicSuite.Alpha.mySignal.swDataDefProps.displayFormat.val(),
			'%12.0f',
		)

	def test_named_sibling_package(self):
		"""Sibling packages reached the same way."""
		self.assertEqual(autosar.BasicSuite.Beta.shortName.val(), 'Beta')
		self.assertEqual(autosar.BasicSuite.Gamma.shortName.val(), 'Gamma')

	def test_named_uint8_basetype(self):
		"""SwBaseType in Alpha is reachable by shortName attribute, and
		matches what the BASE-TYPE-REF resolves to."""
		self.assertIs(
			autosar.BasicSuite.Alpha.uint8,
			autosar.BasicSuite.Alpha.mySignal.swDataDefProps.baseType.ref(),
		)

	# ---- parent() navigation --------------------------------------------
	# Every model container exposes `parent()`, returning the container one
	# level up in the model tree. The autosar root has no parent and reports
	# ModelNone.

	def test_root_parent_is_modelnone(self):
		"""The autosar root has no parent."""
		self.assertIs(autosar.parent(), ModelNone)

	def test_top_package_parent_is_root(self):
		"""A top-level AR-PACKAGE's parent is the autosar root."""
		self.assertIs(autosar.BasicSuite.parent(), autosar)

	def test_nested_package_parent(self):
		"""A nested AR-PACKAGE's parent is the enclosing package."""
		self.assertIs(autosar.BasicSuite.Alpha.parent(), autosar.BasicSuite)

	def test_element_parent_is_holding_package(self):
		"""An element inside a package returns that package as its parent."""
		self.assertIs(autosar.BasicSuite.Alpha.mySignal.parent(),
				autosar.BasicSuite.Alpha)
		self.assertIs(autosar.BasicSuite.Alpha.uint8.parent(),
				autosar.BasicSuite.Alpha)

	def test_swdatadefprops_parent_is_signal(self):
		"""swDataDefProps's parent is the data type holding it."""
		self.assertIs(autosar.BasicSuite.Alpha.mySignal.swDataDefProps.parent(),
				autosar.BasicSuite.Alpha.mySignal)

	def test_parent_chain_to_root(self):
		"""Walking parent() repeatedly reaches the autosar root and stops."""
		cur = autosar.BasicSuite.Alpha.mySignal.swDataDefProps
		hops = []
		while cur is not ModelNone:
			hops.append(cur)
			cur = cur.parent()
		# Reaches the root in exactly five hops:
		# swDataDefProps → mySignal → Alpha → BasicSuite → autosar.
		self.assertEqual(len(hops), 5)
		self.assertIs(hops[-1], autosar)

	def test_parent_round_trips_with_named_access(self):
		"""parent() inverts the named-attribute traversal: descending by
		shortName then calling parent() lands on the original container."""
		alpha = autosar.BasicSuite.Alpha
		self.assertIs(alpha.mySignal.parent(), alpha)
		self.assertIs(alpha.uint8.parent(), alpha)


	# ---- inherited / grouref-imported binding access --------------------
	# Bindings imported into a complex type via an XSD `<group ref>` from
	# a Group that is NOT one of the type's direct bases must still be
	# readable on the type. Example: physicalChannel is on
	# CommunicationCluster, but CanClusterConditional inherits it through
	# CommunicationClusterContent's grouref. Same architectural test as
	# above without needing a CanCluster in the data: displayFormat lives
	# on SwDataDefProps (the inParent owner) but the data is on
	# SwDataDefPropsConditional (the variant). Reading via the Props
	# instance must walk variants and return the data.

	def test_inherited_property_read_via_walkup(self):
		"""Reading displayFormat on a SwDataDefProps walks variants and
		returns the leaf data. The variant has the storage; the parent
		exposes the public property."""
		sdp = autosar.BasicSuite.Alpha.mySignal.swDataDefProps
		self.assertEqual(sdp.displayFormat.val(), '%12.0f')

	# ---- aggregations completeness on a NORMAL (non-inParent) class -----

	def test_aggregations_normal_class(self):
		"""On a regular complex type (ARPackage), iterating aggregations()
		yields every binding the model declares for that type — exposed
		via aggregations().<name> attribute access."""
		pkg = autosar.BasicSuite
		aggs = pkg.aggregations()
		# Spot-check a handful of bindings that ARPackage declares.
		for binding in ('shortName', 'desc', 'category', 'arPackage',
						'element', 'introduction', 'longName'):
			self.assertTrue(
				hasattr(aggs, binding),
				f'ARPackage.aggregations() missing {binding!r}',
			)

	# ---- aggregations completeness on an inParent (Props) class ---------

	def test_aggregations_inparent_class_includes_walkup_bindings(self):
		"""On an inParent owner (SwDataDefProps), the aggregations() view
		must include the walk-up bindings whose storage lives on the
		variant. displayFormat, swCalibrationAccess etc. are declared on
		Props (the owner) — the walk happens transparently."""
		sdp = autosar.BasicSuite.Alpha.mySignal.swDataDefProps
		aggs = sdp.aggregations()
		for binding in ('displayFormat', 'swCalibrationAccess',
						'swImplPolicy', 'baseType',
						'swDataDefPropsVariant'):
			self.assertTrue(
				hasattr(aggs, binding),
				f'SwDataDefProps.aggregations() missing {binding!r}',
			)

	# ---- inParent bindings should NOT be on the variant -----------------

	def test_inparent_binding_on_both_parent_and_variant(self):
		"""Only Props (parent) exposes the binding under the public name.
		The variant (SwDataDefPropsConditional) carries the storage but
		exposes it only as the internal `_inParent_<name>()` accessor —
		not as a public attribute. The parent's `<name>` property forwards
		via `v[0]._inParent_<name>()`. The variant has neither a public
		`<name>` reader nor a `_aggregation_<name>` method."""
		sdp = autosar.BasicSuite.Alpha.mySignal.swDataDefProps
		variant = sdp.swDataDefPropsVariant[0]
		self.assertNotIn(
			'displayFormat', vars(type(variant)),
			'variant must NOT expose displayFormat as a public attribute',
		)
		self.assertIn(
			'_inParent_displayFormat', vars(type(variant)),
			'variant must expose displayFormat via _inParent_displayFormat()',
		)
		self.assertIn(
			'displayFormat', vars(type(sdp)),
			'parent should expose displayFormat as the forwarding property',
		)
		# Same value via parent property vs variant's internal accessor.
		self.assertEqual(sdp.displayFormat.val(), variant._inParent_displayFormat().val())

	# ---- _name_parts walk-up through an inParent variant ----------------

	def test_repr_of_leaf_inside_inparent_variant(self):
		"""A walk-up leaf (e.g. baseType TREF) must be `repr`-able.
		Per the restored historic contract (matches EZ_Build rev 1084),
		the variant is invisible to the user: `child.parent()` is the
		props, and `repr(child)` reads ``...swDataDefProps.baseType`` —
		no `swDataDefPropsVariant[0]` segment."""
		sdp = autosar.BasicSuite.Alpha.mySignal.swDataDefProps
		leaf = sdp.swDataDefPropsVariant[0]._inParent_baseType()
		path = repr(leaf)
		# Path passes straight through the props; no variant indirection.
		self.assertNotIn('swDataDefPropsVariant', path)
		self.assertIn('swDataDefProps.baseType', path)
		self.assertTrue(str(leaf).startswith('/BasicSuite'))


	# ---- DictElements with maxOccurs=1 (e.g. `initValue`) ---------------
	# When the XSD wraps an element in a `<xs:choice>` of subtypes the
	# generator picks `DictElements` even at maxOccurs=1, because the
	# choice needs the {xmlname: subtype} dict. The type-class @property
	# emits the plural-style (lazy-create ElementList) reader so the
	# parser sees an empty list before any XML is read and the user
	# reaches the single child via `.<name>[0]`.

	def test_dictelements_max1_initvalue_is_elementlist(self):
		"""`elem.initValue` returns an `ElementList`, not the single
		child directly — that's the user-side API consequence of
		DictElements-at-max=1 emit."""
		from AutoMAT import complexbase
		elem = autosar.BasicSuite.Alpha.SrIf.dataElement['elem']
		iv = elem.initValue
		self.assertIsInstance(iv, complexbase.ElementList)
		self.assertEqual(len(iv), 1)

	def test_dictelements_max1_initvalue_subtype_and_value(self):
		"""The single child is the chosen subtype
		(NumericalValueSpecification here) with the expected values."""
		from AutoMAT import autosar_r4p0
		spec = autosar.BasicSuite.Alpha.SrIf.dataElement['elem'].initValue[0]
		self.assertIsInstance(spec, autosar_r4p0.NumericalValueSpecification)
		self.assertEqual(spec.shortLabel.val(), 'elemInit')
		# `value` is itself a NumericalValueVariationPoint atpVariation wrap;
		# `.val()` produces the int through the standard atpVariation walk.
		self.assertEqual(spec.value.val(), 42)

	def test_dictelements_max1_aggregations_listed(self):
		"""`initValue` is listed in the VariableDataPrototype's
		aggregations view alongside its other bindings."""
		elem = autosar.BasicSuite.Alpha.SrIf.dataElement['elem']
		self.assertTrue(hasattr(elem.aggregations(), 'initValue'))


class MergedDictElementsMax1Suite(unittest.TestCase):
	"""Same VariableDataPrototype with the same `<INIT-VALUE>` contributed
	by two files. `dataElement` is splittable on shortName so the VDP
	collapses to a single model object; the non-splittable `initValue`
	(DictElements max=1) requires identical content across contributors
	and merges to one entry whose `file()` reports both source files.
	"""

	@classmethod
	def setUpClass(cls):
		LoadFile(DATA)
		LoadFile(DATA_MERGE)

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	def test_merged_initvalue_single_entry(self):
		"""Identical INIT-VALUE in both files collapses to one entry."""
		iv = autosar.BasicSuite.Alpha.SrIf.dataElement['elem'].initValue
		self.assertEqual(len(iv), 1)

	def test_merged_vdp_files_lists_both(self):
		"""The VariableDataPrototype itself reports both contributing files."""
		vdp = autosar.BasicSuite.Alpha.SrIf.dataElement['elem']
		files = sorted(_basename(f) for f in vdp.file())
		self.assertEqual(files, ['data.xml', 'data_merge.xml'])

	def test_merged_initvalue_entry_files_both(self):
		"""The merged init-value subcontainer's `file()` reports both
		contributors — the non-splittable identical-content merge path."""
		spec = autosar.BasicSuite.Alpha.SrIf.dataElement['elem'].initValue[0]
		files = sorted(_basename(f) for f in spec.file())
		self.assertEqual(files, ['data.xml', 'data_merge.xml'])

	def test_merged_initvalue_value_readable(self):
		"""Value is reachable post-merge."""
		spec = autosar.BasicSuite.Alpha.SrIf.dataElement['elem'].initValue[0]
		self.assertEqual(spec.value.val(), 42)

	def test_merged_mixedstring_value_lists_both_files(self):
		"""`<VALUE>42</VALUE>` is a NumericalValueVariationPoint, which
		is a MixedString. Identical contributions from both files now
		merge as a string property (per the MixedString-only merge path
		on `MixedStringBase._appendxml`); the merged value's `file()`
		reports both contributors."""
		v = autosar.BasicSuite.Alpha.SrIf.dataElement['elem'].initValue[0].value
		files = sorted(_basename(f) for f in v.file())
		self.assertEqual(files, ['data.xml', 'data_merge.xml'])


class MergedFileAndFileLineSuite(unittest.TestCase):
	"""Direct coverage for the cross-file containers' `file()` and
	`file_line()` accessors. These read through the _xmlbridge after the
	storage flip — `_xml_hs()` yields XmlHandle, base()/sourceline()
	read libxml2 fields directly. Verifies both single-file containers
	(line + path) and split-across-files containers (one entry per
	contributor)."""

	@classmethod
	def setUpClass(cls):
		LoadFile(DATA)
		LoadFile(DATA_MERGE)

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	def test_single_file_container_file_lists_one(self):
		"""A container present in only one file reports just that file."""
		# `uint8` SwBaseType lives only in data.xml.
		uint8 = autosar.BasicSuite.Alpha.element.SwBaseType['uint8']
		self.assertEqual(
			sorted(_basename(f) for f in uint8.file()),
			['data.xml'])

	def test_single_file_container_file_line_has_line(self):
		"""`file_line()` for a single-file container yields one
		`<file>:<line>` entry whose line resolves to a positive
		integer."""
		uint8 = autosar.BasicSuite.Alpha.element.SwBaseType['uint8']
		entries = list(uint8.file_line())
		self.assertEqual(len(entries), 1)
		base, _, line = entries[0].rpartition(':')
		self.assertEqual(_basename(base), 'data.xml')
		# data.xml's uint8 SW-BASE-TYPE starts at the SHORT-NAME-bearing
		# element. Don't pin the exact line — just check it parses.
		self.assertTrue(line.isdigit(), f'sourceline not numeric: {line!r}')
		self.assertGreater(int(line), 0)

	def test_merged_container_file_lists_both(self):
		"""`SrIf` is contributed by both fixtures (splitkey on
		shortName collapsed two contributors). `file()` reports both."""
		srif = autosar.BasicSuite.Alpha.SrIf
		self.assertEqual(
			sorted(_basename(f) for f in srif.file()),
			['data.xml', 'data_merge.xml'])

	def test_merged_container_file_line_lists_both_with_lines(self):
		"""`file_line()` for a split container reports one
		`<file>:<line>` per contributor, with each line numeric and
		positive. Two contributors → two entries."""
		srif = autosar.BasicSuite.Alpha.SrIf
		entries = list(srif.file_line())
		self.assertEqual(len(entries), 2)
		seen = {}
		for entry in entries:
			base, _, line = entry.rpartition(':')
			self.assertTrue(line.isdigit(),
				f'sourceline not numeric: {entry!r}')
			self.assertGreater(int(line), 0)
			seen[_basename(base)] = int(line)
		self.assertEqual(sorted(seen), ['data.xml', 'data_merge.xml'])
		# Two different files → two different sourcelines (sanity:
		# data.xml's SrIf and data_merge.xml's SrIf can't both be on
		# the same line of their respective documents).
		self.assertEqual(len(set(seen.values())), 2)

	def test_file_line_for_deep_merged_leaf(self):
		"""The merged INIT-VALUE entry sits deep in the tree and
		also lists both contributors with line numbers."""
		spec = autosar.BasicSuite.Alpha.SrIf.dataElement['elem'].initValue[0]
		entries = list(spec.file_line())
		self.assertEqual(len(entries), 2)
		for entry in entries:
			base, _, line = entry.rpartition(':')
			self.assertIn(_basename(base), ('data.xml', 'data_merge.xml'))
			self.assertTrue(line.isdigit())
			self.assertGreater(int(line), 0)


class GoMATMixedContentInteropSuite(unittest.TestCase):
	"""Reproducer for the GoMAT regression after slice B+C:
	GoMAT's `_mixed_inner_arxml(xml_elem)` (line ~329 of GoMAT.py)
	gets the xml via `cont._xml0()` and then iterates with
	`for child in xml_elem`, passing each yielded value to
	`lxml.etree.tostring(child)`.

	Before slice B+C, `cont._xml0()` returned an `XmlHandle` that
	wrapped an `_Element`. `for child in <XmlHandle>` raised
	TypeError (not iterable), so GoMAT's loop simply didn't run on
	an empty container — and `xml.text` (a method) was truthy and
	added a stray method-repr to `parts`. The whole flow was
	broken before too, but it happened to short-circuit early on
	common data.

	After slice B+C, `cont._xml0()` returns `cont` itself (the
	container, which inherits `XmlHandle` directly). Containers
	have `ContainerBase.__iter__` which yields `self` once; so
	`for child in xml_elem` runs once with `child is cont`. lxml's
	`tostring` then refuses to serialise a container subclass and
	raises `TypeError: Type '...' cannot be serialized.`

	GoMAT (and any other caller that wants lxml `_Element`
	semantics) serialises the bridge node to bytes via
	`cont._node().tostring()` and re-parses with its own lxml — a
	string boundary that never shares an `xmlNode*` across the
	package's vendored libxml2 and GoMAT's bundled lxml."""

	@classmethod
	def setUpClass(cls):
		LoadFile(DATA)

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	def test_lxml_tostring_on_container_raises_typeerror(self):
		"""The exact GoMAT crash: lxml's `tostring` refuses to
		serialise an AUTOSAR model container. This is the symptom
		that any code path doing `_lxml_etree.tostring(child)` on
		a `_xml0()` / iteration result hits."""
		from lxml import etree as _ET
		desc = autosar.BasicSuite.desc
		with self.assertRaises(TypeError) as cm:
			_ET.tostring(desc, encoding='unicode')
		self.assertIn('cannot be serialized', str(cm.exception))

	def test_node_tostring_round_trips_through_lxml(self):
		"""The supported migration path: callers needing lxml `_Element`
		semantics serialise the bridge node to bytes
		(`cont._node().tostring()`, produced by the vendored libxml2) and
		re-parse with their own lxml. Crossing the boundary as a string —
		not a shared `xmlNode*` — is what keeps the two libxml2 copies
		from touching each other's structs (no version-mismatch hazard).
		The serialised bytes carry real ARXML text."""
		from lxml import etree as _ET
		desc = autosar.BasicSuite.desc
		raw = desc._node().tostring()
		self.assertIn(b'DESC', raw)
		self.assertIn(b'Top-level package', raw)
		el = _ET.fromstring(raw)
		s = _ET.tostring(el, encoding='unicode')
		self.assertIn('DESC', s)
		self.assertIn('Top-level package', s)


class MixedContentArxmlTextSuite(unittest.TestCase):
	"""Feature: read and write of a mixed-content element as ARXML *text* -- the core paths
	behind GoMAT's "Show ARXML" view (read) and its ARXML-mode edit (write).

	Read: `_node().tostring()` serialises the whole element to ARXML text with the markup
	intact (E/TT/SUP/... as elements interleaved with text). This is what GoMAT materialises
	via `_xml_element`; note `.val()` is NOT the text-read path -- on these string-typed mixed
	elements it stops at the first child (returns only the leading text), and the multi-language
	wrapper has no `.val()` at all, so the serialised node is the only faithful text read.

	Write: `_set_MixedBase(elem, file, text)` parses the ARXML text and replaces the element's
	whole content -- leading text, child elements, and the PCDATA tails between them -- so no old
	tail survives and the fragment's leading text is never duplicated. Works on a single L-* child
	(a MixedStringBase, GoMAT's HTML-mode target) and on the multi-language wrapper container
	(a plain ComplexTypeBase, GoMAT's ARXML-mode target that spans every language).

	Round-trip: reading an element's ARXML text and writing that same text back is a no-op."""

	def setUp(self):
		LoadFile(DATA)

	def tearDown(self):
		unloadallfiles()

	@staticmethod
	def _inner(text):
		"""Strip the outer element start/end tag, leaving the inner ARXML (what a write consumes)."""
		return text[text.index('>') + 1:text.rindex('<')]

	# ---- read as ARXML text ---------------------------------------------

	def test_read_arxml_text_of_l_child(self):
		"""An L-2 child serialises to its full ARXML text (element + attribute + content)."""
		raw = autosar.BasicSuite.desc.l2[0]._node().tostring().decode('utf-8')
		self.assertEqual(raw, '<L-2 L="EN">Top-level package used by the basic test suite.</L-2>')

	def test_read_arxml_text_preserves_markup(self):
		"""Reading a mixed element with markup keeps E/TT as elements in the text, not escaped."""
		from AutoMAT import _edit
		_edit._set_MixedBase(autosar.BasicSuite.desc.l2[0], None, 'Has <E>emph</E> and <TT>tt</TT>.')
		raw = autosar.BasicSuite.desc.l2[0]._node().tostring().decode('utf-8')
		self.assertIn('<E>emph</E>', raw)
		self.assertIn('<TT>tt</TT>', raw)
		self.assertNotIn('&lt;', raw)

	def test_read_arxml_text_of_wrapper_shows_all_languages(self):
		"""The multi-language wrapper serialises to text carrying every L-* language child."""
		from AutoMAT import _edit
		_edit._set_MixedBase(autosar.BasicSuite.desc, None, '<L-2 L="EN">Hi</L-2><L-2 L="DE">Hallo</L-2>')
		raw = autosar.BasicSuite.desc._node().tostring().decode('utf-8')
		self.assertIn('<L-2 L="EN">Hi</L-2>', raw)
		self.assertIn('<L-2 L="DE">Hallo</L-2>', raw)

	# ---- write from ARXML text ------------------------------------------

	def test_write_arxml_text_on_l_child_replaces_cleanly(self):
		"""Writing markup text to an L-2 child replaces its whole content: elements stay elements, the old text is gone, and no tail is stranded or doubled."""
		from AutoMAT import _edit
		_edit._set_MixedBase(autosar.BasicSuite.desc.l2[0], None, 'Hello <E>world</E> and <TT>code</TT>.')
		raw = autosar.BasicSuite.desc.l2[0]._node().tostring().decode('utf-8')
		self.assertEqual(raw, '<L-2 L="EN">Hello <E>world</E> and <TT>code</TT>.</L-2>')
		self.assertNotIn('&lt;', raw)
		self.assertNotIn('Top-level package', raw)

	def test_write_arxml_text_no_tail_leftover_or_duplication(self):
		"""Replacing content that had several elements with tails leaves exactly the new content -- the pre-existing tails do not survive and the new leading text appears once."""
		from AutoMAT import _edit
		_edit._set_MixedBase(autosar.BasicSuite.desc.l2[0], None, 'A <E>x</E> B <TT>y</TT> C.')
		raw = autosar.BasicSuite.desc.l2[0]._node().tostring().decode('utf-8')
		self.assertEqual(raw, '<L-2 L="EN">A <E>x</E> B <TT>y</TT> C.</L-2>')
		self.assertEqual(raw.count('<E>'), 1)
		self.assertEqual(raw.count('<TT>'), 1)

	def test_write_arxml_text_reparses_children(self):
		"""After the write the model exposes the new markup as child elements (E then TT), i.e. `_setxml` re-read the grafted fragment."""
		from AutoMAT import _edit
		child = autosar.BasicSuite.desc.l2[0]
		_edit._set_MixedBase(child, None, 'A <E>x</E> B <TT>y</TT>.')
		tags = [c._node().local_name for c in child.children()]
		self.assertEqual(tags, ['E', 'TT'])

	def test_write_arxml_text_on_wrapper_replaces_language_children(self):
		"""Writing wrapper text (multiple L-* children) to the multi-language wrapper rebuilds its whole language set -- GoMAT's ARXML-mode all-languages write."""
		from AutoMAT import _edit
		_edit._set_MixedBase(autosar.BasicSuite.desc, None, '<L-2 L="EN">One</L-2><L-2 L="DE">Zwei</L-2>')
		langs = {str(c.l): c._node().tostring().decode('utf-8') for c in autosar.BasicSuite.desc.l2}
		self.assertEqual(len(langs), 2)
		self.assertEqual(langs.get('en'), '<L-2 L="EN">One</L-2>')
		self.assertEqual(langs.get('de'), '<L-2 L="DE">Zwei</L-2>')

	# ---- read -> write -> read is a no-op --------------------------------

	def test_round_trip_l_child_is_identity(self):
		"""Reading an L-2 child's ARXML text and writing the same inner back leaves the text unchanged."""
		from AutoMAT import _edit
		_edit._set_MixedBase(autosar.BasicSuite.desc.l2[0], None, 'Keep <E>this</E> exact <TT>text</TT>.')
		before = autosar.BasicSuite.desc.l2[0]._node().tostring().decode('utf-8')
		_edit._set_MixedBase(autosar.BasicSuite.desc.l2[0], None, self._inner(before))
		after = autosar.BasicSuite.desc.l2[0]._node().tostring().decode('utf-8')
		self.assertEqual(before, after)

	def test_round_trip_wrapper_is_identity(self):
		"""Reading the wrapper's ARXML text and writing its inner back leaves every language child unchanged."""
		from AutoMAT import _edit
		_edit._set_MixedBase(autosar.BasicSuite.desc, None,
			'<L-2 L="EN">Round <E>trip</E></L-2><L-2 L="DE">Hin und <TT>zurueck</TT></L-2>')
		before = autosar.BasicSuite.desc._node().tostring().decode('utf-8')
		_edit._set_MixedBase(autosar.BasicSuite.desc, None, self._inner(before))
		after = autosar.BasicSuite.desc._node().tostring().decode('utf-8')
		self.assertEqual(before, after)

	# ---- create a not-yet-existing multi-language container, then set ARXML --------

	def test_set_nonexisting_longname_with_arxml(self):
		"""A longName that does not yet exist is created for English and populated from ARXML
		text -- the create-on-edit path GoMAT uses when you double-click an empty longName cell.
		The multi-language wrapper is created with an English (L='EN') child."""
		from AutoMAT import _edit
		pkg = autosar.BasicSuite
		self.assertFalse(pkg.longName)                       # not created yet
		lchild = pkg.editor().longName.l4.append()           # create wrapper + one L-4 child
		lchild.l = 'EN'                                      # created for English
		self.assertTrue(pkg.longName)
		self.assertEqual(str(pkg.longName.l4[0].l), 'en')
		# write the mixed content into the English child as ARXML
		_edit._set_MixedBase(pkg.longName.l4[0], None, 'Overview <E>Title</E>')
		raw = pkg.longName._node().tostring().decode('utf-8')
		self.assertEqual(raw, '<LONG-NAME><L-4 L="EN">Overview <E>Title</E></L-4></LONG-NAME>')

	def test_set_nonexisting_longname_full_wrapper_arxml(self):
		"""A non-existing longName can also be populated by writing the whole wrapper's ARXML
		(every language) -- GoMAT's ARXML-mode write for a create-on-edit."""
		from AutoMAT import _edit
		pkg = autosar.BasicSuite
		self.assertFalse(pkg.longName)
		pkg.editor().longName.l4.append().l = 'EN'           # materialise the wrapper node
		_edit._set_MixedBase(pkg.longName, None, '<L-4 L="EN">One</L-4><L-4 L="DE">Zwei</L-4>')
		langs = {str(c.l): c._node().tostring().decode('utf-8') for c in pkg.longName.l4}
		self.assertEqual(langs.get('en'), '<L-4 L="EN">One</L-4>')
		self.assertEqual(langs.get('de'), '<L-4 L="DE">Zwei</L-4>')


class EmptyElementSaveSuite(unittest.TestCase):
	"""Feature: empty elements are written with an explicit open/close tag (<BR></BR>), not the
	self-closing form (<BR/>). AUTOSAR tooling expects the explicit form for empty nodes; the
	model save path sets pugixml's format_no_empty_element_tags flag."""

	def setUp(self):
		import tempfile, shutil
		fd, self.path = tempfile.mkstemp(suffix='.arxml')
		os.close(fd)
		shutil.copyfile(DATA, self.path)
		LoadFile(self.path)

	def tearDown(self):
		unloadallfiles()
		os.unlink(self.path)

	def test_empty_element_saved_as_open_close(self):
		"""A BR (empty element) written into mixed content is saved as <BR></BR>, never <BR/>."""
		from AutoMAT import _edit
		_edit._set_MixedBase(autosar.BasicSuite.desc.l2[0], None, 'line1<BR/>line2')
		autosar.editor().save()
		with open(self.path, encoding='utf-8') as f:
			saved = f.read()
		self.assertIn('<BR></BR>', saved)
		self.assertNotIn('<BR/>', saved)


class InParentDeleteLeafSuite(unittest.TestCase):
	"""Reproducer for the user-dataset AttributeError where the
	`_delete` path on a leaf container inside an inParent variant
	tried to look up the binding on the variant. The runtime parser
	now parents walk-up children to the props (the variant's owner),
	matching the historic API; the `getattr(parent, binding._name)`
	calls in `_name_parts` / `_del_ContainerBase` land on the props
	naturally without any branching helper.
	"""

	def setUp(self):
		LoadFile(DATA)

	def tearDown(self):
		unloadallfiles()

	def test_delete_leaf_inside_inparent_variant(self):
		"""Deleting a walk-up TREF leaf must not raise. The leaf's
		`_parent` is the props (historic contract), not the variant."""
		props = autosar.BasicSuite.Alpha.mySignal.swDataDefProps
		variant = props.swDataDefPropsVariant[0]
		leaf = variant._inParent_baseType()
		self.assertIs(leaf._parent, props,
			f'walk-up leaf parent should be SwDataDefProps, got '
			f'{type(leaf._parent).__name__}')
		# Direct call — same code path as the splittable-mismatch
		# delete invoked from ContainerBase._appendxml.
		leaf._delete(None)
		# After delete, the variant's storage for baseType should be
		# cleared (no longer reachable).
		self.assertIs(variant._inParent_baseType(), ModelNone)


class InParentEditSuite(unittest.TestCase):
	"""Write-side counterpart to BasicSuite's inParent read tests.

	Verifies that the inParent pattern routes editor writes correctly:
	- editing through the parent (Props) walks to the variant's storage,
	- writing directly through the variant's internal `_set_<name>` works,
	- and that the variant itself does NOT expose the public property —
	  attempting `editor(variant).displayFormat = X` must reject.

	Per-test load/unload because each test mutates the model.
	"""

	def setUp(self):
		LoadFile(DATA)
		# Convenience handles re-resolved each test (fresh model).
		self.props = autosar.BasicSuite.Alpha.mySignal.swDataDefProps
		self.variant = self.props.swDataDefPropsVariant[0]

	def tearDown(self):
		unloadallfiles()

	def test_set_inherited_property_on_parent(self):
		"""Writing `displayFormat` on Props (the inParent owner) via the
		editor must reach the variant's storage and be visible on the
		read side."""
		autosar.editor().BasicSuite.Alpha.mySignal.swDataDefProps.displayFormat = '%5.2f'
		# Re-resolve (editor may have reshuffled XML).
		self.assertEqual(
			autosar.BasicSuite.Alpha.mySignal.swDataDefProps.displayFormat.val(),
			'%5.2f',
		)

	def test_set_inparent_property_visible_via_variant(self):
		"""Round-trip: write via the parent's `displayFormat` setter,
		read back via the variant's `_inParent_displayFormat()` accessor.
		The parent's property is the public write/read path; the variant
		exposes the storage only via its internal `_inParent_<name>()`."""
		autosar.editor().BasicSuite.Alpha.mySignal.swDataDefProps.displayFormat = '%6.3f'
		variant = autosar.BasicSuite.Alpha.mySignal.swDataDefProps.swDataDefPropsVariant[0]
		self.assertEqual(variant._inParent_displayFormat().val(), '%6.3f')

	# The variant's editor accepts this write (known gap); an unexpected success means AutoMAT refuses it
	@unittest.expectedFailure
	def test_set_inparent_property_via_variant_rejected(self):
		"""The variant does NOT expose a public `displayFormat` setter,
		so writing through the variant's editor must reject. Walk-up
		bindings are owned by the parent — public read/write goes
		through the parent only."""
		variant_ed = autosar.editor().BasicSuite.Alpha.mySignal.swDataDefProps.swDataDefPropsVariant[0]
		with self.assertRaises(AttributeError):
			variant_ed.displayFormat = '%9.4f'


class DictElementsMax1ContractSuite(unittest.TestCase):
	"""Contract: DictElements at maxOccurs=1 (the `is_dict_max1` generator
	branch) must expose an ElementList to user code, NEVER the single
	subcontainer directly. Reaching the subcontainer is `obj.<name>[0]`.

	Why DictElements at max=1 returns an ElementList: the XSD wraps the
	element in `<xs:choice>` of subtypes (e.g. INIT-VALUE → choice of
	value-spec types). The parser needs a dict of `{xmlname: subtype}`
	and treats the storage as a list so the choice subtype can be
	selected at parse time. Two cells of the matrix:

	  | inParent           | example binding                |
	  | non-walk-up        | VariableDataPrototype.initValue |
	  | walk-up            | SwDataDefProps.invalidValue    |

	Both must obey the same `<name>` returns ElementList contract.
	"""

	@classmethod
	def setUpClass(cls):
		LoadFile(DATA)
		from AutoMAT import complexbase, autosar_r4p0
		cls.complexbase   = complexbase
		cls.autosar_r4p0  = autosar_r4p0
		# Non-walk-up case — VariableDataPrototype.initValue.
		cls.vdp = autosar.BasicSuite.Alpha.SrIf.dataElement['elem']
		# Walk-up case — SwDataDefProps.invalidValue.
		cls.sdp = autosar.BasicSuite.Alpha.mySignal.swDataDefProps

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	# ---- non-walk-up: VariableDataPrototype.initValue ------------------

	def test_nonwalkup_dictelements_max1_returns_elementlist(self):
		"""`vdp.initValue` is an ElementList, not the
		NumericalValueSpecification child."""
		iv = self.vdp.initValue
		self.assertIsInstance(iv, self.complexbase.ElementList)
		self.assertNotIsInstance(iv,
			self.autosar_r4p0.NumericalValueSpecification)

	def test_nonwalkup_dictelements_max1_length_is_one(self):
		"""Maxoccurs=1 means at most one entry — present here."""
		self.assertEqual(len(self.vdp.initValue), 1)

	def test_nonwalkup_dictelements_max1_subcontainer_via_index(self):
		"""The single subcontainer is reached via `[0]`, NOT directly."""
		spec = self.vdp.initValue[0]
		self.assertIsInstance(spec,
			self.autosar_r4p0.NumericalValueSpecification)
		self.assertEqual(spec.shortLabel.val(), 'elemInit')
		self.assertEqual(spec.value.val(), 42)

	# ---- walk-up: SwDataDefProps.invalidValue --------------------------

	def test_walkup_dictelements_max1_returns_elementlist(self):
		"""`sdp.invalidValue` is an ElementList, not the chosen
		subtype child. The walk-up routing must not collapse the
		ElementList into the subcontainer."""
		iv = self.sdp.invalidValue
		self.assertIsInstance(iv, self.complexbase.ElementList)
		self.assertNotIsInstance(iv,
			self.autosar_r4p0.NumericalValueSpecification)

	def test_walkup_dictelements_max1_length_is_one(self):
		"""Maxoccurs=1 means at most one entry — present in the fixture."""
		self.assertEqual(len(self.sdp.invalidValue), 1)

	def test_walkup_dictelements_max1_subcontainer_via_index(self):
		"""The single subcontainer is reached via `[0]`. Reading
		`.invalidValue` directly must yield the wrapper, not the
		choice-typed child."""
		spec = self.sdp.invalidValue[0]
		self.assertIsInstance(spec,
			self.autosar_r4p0.NumericalValueSpecification)
		self.assertEqual(spec.shortLabel.val(), 'mySignalInvalid')
		self.assertEqual(spec.value.val(), 255)

	def test_walkup_dictelements_max1_child_parent_is_props(self):
		"""Per the restored historic contract (rev 1225), the chosen
		subtype's `parent()` is the props (SwDataDefProps), not the
		conditional variant."""
		spec = self.sdp.invalidValue[0]
		self.assertIs(spec.parent(), self.sdp,
			f'invalidValue[0].parent() is {type(spec.parent()).__name__}, '
			f'expected SwDataDefProps')


class DictElementsAppendSubtypeContractSuite(unittest.TestCase):
	"""Contract: DictElements editor write semantics differ by how many
	subtypes the choice contains.

	* **Single subtype** (e.g. `arPackage` — choice has only `ARPackage`):
	  `editor.<name>.append()` works WITHOUT naming a subtype. The
	  desttype dict has exactly one entry, so the editor picks it
	  unambiguously.

	* **Multiple subtypes** (e.g. `element` — choice over SwBaseType,
	  ApplicationPrimitiveDataType, SenderReceiverInterface, …):
	  `editor.<name>.append()` would be ambiguous; the user MUST select
	  the subtype via `editor.<name>.<TypeName>[…]` or
	  `editor.<name>.<TypeName>.append(…)`. Reading
	  `editor.<name>.append()` raises rather than guessing.

	Both cells must keep working — single-subtype must NOT require an
	explicit subtype filter, multi-subtype MUST allow per-type creation.
	"""

	def setUp(self):
		LoadFile(DATA)
		from AutoMAT import autosar_r4p0
		self.autosar_r4p0 = autosar_r4p0

	def tearDown(self):
		unloadallfiles()

	# ---- single-subtype: arPackage (AR-PACKAGES on AR-PACKAGE) ---------
	# `ARPackage.arPackage` has exactly one xmlname → desttype mapping
	# (AR-PACKAGE → ARPackage). Append must succeed without a subtype.

	def test_single_subtype_append_no_arg(self):
		"""`editor.arPackage.append('Name')` on a single-subtype
		DictElements must create the (only) ARPackage child without
		needing the caller to spell out the subtype."""
		before = autosar.BasicSuite.arPackage.shortName.val()

		autosar.editor().BasicSuite.arPackage.append('NewSubPkg')

		after = autosar.BasicSuite.arPackage.shortName.val()
		self.assertEqual(set(after) - set(before), {'NewSubPkg'})
		self.assertIsInstance(
			autosar.BasicSuite.arPackage['NewSubPkg'],
			self.autosar_r4p0.ARPackage)

	def test_single_subtype_append_empty_auto_names(self):
		"""`editor.arPackage.append()` — no args at all — auto-names
		the new ARPackage. Validates that single-subtype DictElements
		don't need either a subtype filter or an explicit name."""
		before = set(autosar.BasicSuite.arPackage.shortName.val())

		autosar.editor().BasicSuite.arPackage.append()

		after = set(autosar.BasicSuite.arPackage.shortName.val())
		new = after - before
		self.assertEqual(len(new), 1,
			f'expected exactly one new package, got {new}')
		# Created entry is an ARPackage (the sole subtype).
		new_name = next(iter(new))
		self.assertIsInstance(
			autosar.BasicSuite.arPackage[new_name],
			self.autosar_r4p0.ARPackage)

	# ---- multi-subtype: element (ELEMENTS on AR-PACKAGE) ---------------
	# `ARPackage.element` is a choice over many CollectableElement
	# subtypes. Editor write requires a subtype filter — the chain
	# `.element.<TypeName>[…]` picks which subtype to create.

	def test_multi_subtype_create_swbasetype(self):
		"""`editor.element.SwBaseType['Name']` creates a SwBaseType."""
		autosar.editor().BasicSuite.Alpha.element.SwBaseType['uint32']
		created = autosar.BasicSuite.Alpha.element['uint32']
		self.assertIsInstance(created, self.autosar_r4p0.SwBaseType)

	def test_multi_subtype_create_application_primitive(self):
		"""Same chain with a different subtype selector picks
		ApplicationPrimitiveDataType — proving the subtype filter
		is what selects the kind, not the binding name alone."""
		autosar.editor().BasicSuite.Alpha.element.ApplicationPrimitiveDataType['altSignal']
		created = autosar.BasicSuite.Alpha.element['altSignal']
		self.assertIsInstance(created,
			self.autosar_r4p0.ApplicationPrimitiveDataType)

	def test_multi_subtype_two_kinds_coexist(self):
		"""Two different subtypes created on the same DictElements list
		coexist. The element list is heterogeneous post-create."""
		ed = autosar.editor().BasicSuite.Alpha
		ed.element.SwBaseType['newBase']
		ed.element.ApplicationPrimitiveDataType['newSig']

		base = autosar.BasicSuite.Alpha.element['newBase']
		sig  = autosar.BasicSuite.Alpha.element['newSig']
		self.assertIsInstance(base, self.autosar_r4p0.SwBaseType)
		self.assertIsInstance(sig,  self.autosar_r4p0.ApplicationPrimitiveDataType)


if __name__ == '__main__':
	unittest.main()
