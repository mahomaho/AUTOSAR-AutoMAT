"""Splitable suite: two ARXML files contribute to the same SplitPkg.

Verifies that AutoMAT merges the two file contributions on load — packages
sharing a shortName combine their `<ELEMENTS>` and nested `<AR-PACKAGES>`,
each child traces back to the file it came from, and the parent's `file()`
lists every contributor. Default access pattern is the named attribute
form (`autosar.SplitPkg.SignalOne` etc.); `arPackage[name]` /
`element[name]` is used only where the test specifically targets that API.
"""
import os
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles
from AutoMAT.support import ModelNone

DATA1 = os.path.join(os.path.dirname(__file__), 'data1.xml')
DATA2 = os.path.join(os.path.dirname(__file__), 'data2.xml')


def _basename(path):
	return os.path.basename(str(path))


class SplitableSuite(unittest.TestCase):
	"""Feature: cross-file merge on load -- packages sharing a shortName combine their <ELEMENTS>/<AR-PACKAGES>, each child traces to its source file, `file()` lists every contributor, singular/ordered/non-splittable/mixed children merge per their rules, and cross-file refs resolve."""

	@classmethod
	def setUpClass(cls):
		LoadFile(DATA1)
		LoadFile(DATA2)
		cls.pkg = autosar.SplitPkg

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	def test_package_merged(self):
		"""The SplitPkg with the same shortName in both files appears as one
		merged container, not as two siblings."""
		self.assertIsNot(self.pkg, ModelNone)
		self.assertEqual(self.pkg.shortName.val(), 'SplitPkg')
		# Only one top-level package — the two AR-PACKAGE contributions
		# collapsed into a single model object.
		self.assertEqual(len(autosar.arPackage), 1)

	def test_elements_merged(self):
		"""ELEMENTS from both files are reachable through the merged package.
		The list of shortNames is read by attribute-forwarding on the
		ElementList itself: `pkg.element.shortName.val()`."""
		names = autosar.SplitPkg.element.shortName.val()
		self.assertIn('SignalOne', names)     # from data1.xml only
		self.assertIn('SignalTwo', names)     # from data2.xml only
		self.assertIn('uint8', names)         # from data1.xml only
		self.assertIn('MergedSignal', names)  # contributed by both files
		self.assertEqual(len(autosar.SplitPkg.element), 4)

	def test_subpackages_merged(self):
		"""Nested AR-PACKAGES contributions also merge."""
		sub_names = autosar.SplitPkg.arPackage.shortName.val()
		self.assertIn('SubPkgFromFile1', sub_names)
		self.assertIn('SubPkgFromFile2', sub_names)
		self.assertEqual(len(autosar.SplitPkg.arPackage), 2)

	def test_named_access_to_merged_children(self):
		"""Children from both files are reachable by the shortName-attribute
		shortcut, regardless of which file they came from."""
		self.assertEqual(autosar.SplitPkg.SignalOne.shortName.val(), 'SignalOne')
		self.assertEqual(autosar.SplitPkg.SignalTwo.shortName.val(), 'SignalTwo')
		self.assertEqual(autosar.SplitPkg.uint8.shortName.val(),     'uint8')

	def test_signal_files_distinct(self):
		"""Each signal records the file it was actually contributed by."""
		signal1_files = [_basename(f) for f in autosar.SplitPkg.SignalOne.file()]
		signal2_files = [_basename(f) for f in autosar.SplitPkg.SignalTwo.file()]
		self.assertEqual(signal1_files, ['data1.xml'])
		self.assertEqual(signal2_files, ['data2.xml'])

	def test_split_package_lists_both_contributors(self):
		"""The merged SplitPkg's file() reports both contributing files."""
		pkg_files = sorted(_basename(f) for f in autosar.SplitPkg.file())
		self.assertEqual(pkg_files, ['data1.xml', 'data2.xml'])

	def test_subpackage_files_distinct(self):
		"""Sub-packages contributed in different files trace back correctly."""
		sub1_files = [_basename(f) for f in autosar.SplitPkg.SubPkgFromFile1.file()]
		sub2_files = [_basename(f) for f in autosar.SplitPkg.SubPkgFromFile2.file()]
		self.assertEqual(sub1_files, ['data1.xml'])
		self.assertEqual(sub2_files, ['data2.xml'])

	# ---- merging of identical singular contributions --------------------
	# ADMIN-DATA appears in both files with the same content, exercising
	# the singular-Element merge path (val exists → val._appendxml).

	def test_singular_admindata_merged(self):
		"""ADMIN-DATA exists in both files; the second contribution is
		merged into the first rather than appearing twice."""
		admin = autosar.SplitPkg.adminData
		self.assertIsNot(admin, ModelNone)
		# Same three DOC-REVISIONS in both files → still three entries.
		self.assertEqual(len(admin.docRevision), 3)
		# ADMIN-DATA itself is reachable from both source files.
		admin_files = sorted(_basename(f) for f in admin.file())
		self.assertEqual(admin_files, ['data1.xml', 'data2.xml'])

	# ---- merge patterns by binding kind ---------------------------------
	# AUTOSAR's plural bindings split or merge differently based on three
	# orthogonal flags on the binding (carried by each file's parser):
	#
	#   * splittable + has splitkey  — different content per file merges by
	#       splitkey (typical of `<ELEMENTS>`, `<AR-PACKAGES>`).
	#   * non-splittable + ordered   — content must match exactly across
	#       contributors; sequence is preserved (typical of
	#       `<DOC-REVISIONS>`).
	#   * non-splittable + unordered — content must match exactly; merged
	#       into a single list (typical of `<ANNOTATIONS>`).
	#
	# These tests cover one example of each across the merge boundary.

	def test_splittable_elements_merge_by_splitkey(self):
		"""ARPackage.element is splittable on SHORT-NAME: distinct
		shortNames in each file land side-by-side after the merge, while
		shortNames common to both files (`MergedSignal`) collapse to one."""
		elems = autosar.SplitPkg.element
		# Per-element file traceability proves how the splitkey grouped them.
		def files_of(name):
			return sorted(_basename(f) for f in elems[name].file())
		self.assertEqual(files_of('SignalOne'),    ['data1.xml'])
		self.assertEqual(files_of('SignalTwo'),    ['data2.xml'])
		self.assertEqual(files_of('uint8'),        ['data1.xml'])
		self.assertEqual(files_of('MergedSignal'), ['data1.xml', 'data2.xml'])

	def test_ordered_nonsplittable_docrevisions_merge(self):
		"""ADMIN-DATA / DOC-REVISIONS is ordered + non-splittable. Content
		must match across contributors; the sequence is preserved and each
		entry traces back to *both* files."""
		admin = autosar.SplitPkg.adminData
		# Sequence: declaration order preserved, not sorted.
		self.assertEqual(
			admin.docRevision.revisionLabel.val(),
			['1.0.0', '1.1.0', '2.0.0'],
		)
		self.assertEqual(
			admin.docRevision.issuedBy.val(),
			['initial', 'second', 'final'],
		)
		# Each entry merged from both files.
		for rev in admin.docRevision:
			rev_files = sorted(_basename(f) for f in rev.file())
			self.assertEqual(rev_files, ['data1.xml', 'data2.xml'])

	def test_nonsplittable_annotations_merge(self):
		"""ANNOTATIONS is non-splittable + non-ordered. The two identical
		ANNOTATION contributions collapse into a single entry whose
		`file()` reports both files."""
		ann = autosar.SplitPkg.annotation
		self.assertEqual(len(ann), 1)
		self.assertEqual(ann[0].annotationOrigin.val(), 'shared-origin')
		ann_files = sorted(_basename(f) for f in ann[0].file())
		self.assertEqual(ann_files, ['data1.xml', 'data2.xml'])

	# ---- mixed-content multi-language properties ------------------------

	def test_mixed_content_desc_and_longname(self):
		"""DESC (L-2) and LONG-NAME (L-4) are reachable on the merged
		package even though they were declared in only one file."""
		self.assertIn('SplitPkg description', autosar.SplitPkg.desc.l2[0].val())
		self.assertIn('Splitable Test Package', autosar.SplitPkg.longName.l4[0].val())

	# ---- cross-file reference resolution --------------------------------
	# SignalTwo (in data2.xml) carries a BASE-TYPE-REF pointing at uint8
	# (defined in data1.xml). Verifying the resolution exercises ref()
	# across the merge boundary.

	def test_cross_file_ref_resolves(self):
		"""BASE-TYPE-REF in data2 resolves to the SwBaseType in data1."""
		sdp = autosar.SplitPkg.SignalTwo.swDataDefProps
		self.assertEqual(sdp.baseType.val(), '/SplitPkg/uint8')
		target = sdp.baseType.ref()
		self.assertIs(target, autosar.SplitPkg.uint8)
		# Confirm the target really lives in the other file.
		target_files = [_basename(f) for f in target.file()]
		self.assertEqual(target_files, ['data1.xml'])

	# ---- merge of containers carrying walk-up (inParent) leaves ---------
	# `MergedSignal` is declared with identical content in both files. Its
	# swDataDefProps's leaves (swCalibrationAccess, displayFormat,
	# swImplPolicy) are emitted under <SW-DATA-DEF-PROPS-CONDITIONAL> in
	# the XML but bind to the swDataDefProps via the schema's atpVariation
	# walk-up. After the cross-file merge the leaf reads still produce the
	# right values, and `file()` on every level of the merged subtree
	# reports both source files.

	def test_merged_signal_files(self):
		"""The merged data type itself reports both contributing files."""
		merged = autosar.SplitPkg.MergedSignal
		files = sorted(_basename(f) for f in merged.file())
		self.assertEqual(files, ['data1.xml', 'data2.xml'])

	def test_merged_swdatadefprops_files(self):
		"""The swDataDefProps under the merged type also reports both
		files — the singular Element merged across contributors."""
		sdp = autosar.SplitPkg.MergedSignal.swDataDefProps
		files = sorted(_basename(f) for f in sdp.file())
		self.assertEqual(files, ['data1.xml', 'data2.xml'])

	def test_merged_walkup_leaf_calibration_access(self):
		"""A walk-up leaf (swCalibrationAccess) reads the same value after
		the cross-file merge."""
		sdp = autosar.SplitPkg.MergedSignal.swDataDefProps
		self.assertEqual(sdp.swCalibrationAccess.val().value, 'READ-ONLY')

	def test_merged_walkup_leaf_display_format(self):
		"""displayFormat — a walk-up leaf — reads back unchanged."""
		sdp = autosar.SplitPkg.MergedSignal.swDataDefProps
		self.assertEqual(sdp.displayFormat.val(), '%12.0f')

	def test_merged_walkup_leaf_impl_policy(self):
		"""swImplPolicy — a walk-up leaf — reads back unchanged."""
		sdp = autosar.SplitPkg.MergedSignal.swDataDefProps
		self.assertEqual(sdp.swImplPolicy.val().value, 'STANDARD')

	def test_merged_variant_list_deduplicated(self):
		"""Identical SwDataDefPropsConditional contributions from both
		files merge into a single entry, not two."""
		sdp = autosar.SplitPkg.MergedSignal.swDataDefProps
		self.assertEqual(len(sdp.swDataDefPropsVariant), 1)


if __name__ == '__main__':
	unittest.main()
