"""Edit-split suite: edits to a model contributed across multiple files.

Validates that the editor's `file=` selector controls where new
sub-containers and property values land, while the existing multi-file
merge state is preserved.

Two parallel cases are exercised:

* **Splittable child binding** (parent has `_splitkey`, e.g. AR-PACKAGE
  under AR-PACKAGES): the new child is allowed to live in a single
  file. With `editor(file=X)` it lands only in X; with bare `editor()`
  it is mirrored across every file the parent contributes to.
* **Non-splittable singular Element binding** (no splitkey, e.g.
  Identifiable.category): logically the value must match in every
  contributing file, so bare `editor()` mirrors the new property across
  all parent files. Pinning to a specific file with `editor(file=X)` is
  still mechanically possible — the test asserts the resulting file()
  set so the runtime behaviour is locked in.

`SplitEditPkg` is contributed identically by data1.xml and data2.xml so
its xml is split across both files at load time. Each file additionally
contributes a unique sub-package and a unique element so the per-file
distribution can be observed before and after each edit.
"""
import os
import tempfile
import unittest

from AutoMAT import autosar, LoadFile, _xmlbridge as xmlbridge
from AutoMAT.files import unloadallfiles

DATA1 = os.path.join(os.path.dirname(__file__), 'data1.xml')
DATA2 = os.path.join(os.path.dirname(__file__), 'data2.xml')


def _basename(p):
	return os.path.basename(str(p))


def _files_of(obj):
	"""Sorted list of basenames the model object's xml lives in."""
	return sorted(_basename(f) for f in obj.file())


class EditSplitSuite(unittest.TestCase):
	"""Each test reloads both files so mutations don't leak between tests."""

	def setUp(self):
		LoadFile(DATA1)
		LoadFile(DATA2)

	def tearDown(self):
		unloadallfiles()

	# ---- precondition sanity ------------------------------------------
	# The split parent and its per-file children land where expected at
	# load time; the rest of the tests rely on this baseline.

	def test_precondition_split_parent_in_both_files(self):
		"""SplitEditPkg itself is contributed by both files."""
		self.assertEqual(_files_of(autosar.SplitEditPkg), ['data1.xml', 'data2.xml'])

	def test_precondition_file_distinct_sub_packages(self):
		"""SubInFile1 / SubInFile2 each trace back to one file only."""
		self.assertEqual(_files_of(autosar.SplitEditPkg.SubInFile1), ['data1.xml'])
		self.assertEqual(_files_of(autosar.SplitEditPkg.SubInFile2), ['data2.xml'])

	# ---- create splittable child, pinned to a specific file -----------
	# AR-PACKAGE under AR-PACKAGES is splittable (its DictElements binding
	# carries a non-empty _splitkey), so a new sub-pkg may live in a
	# single file of the multi-file parent.

	def test_create_splittable_subpkg_pinned_to_file1(self):
		"""editor(file=data1).…arPackage['NewInF1'] lands only in data1."""
		autosar.editor(file=DATA1).SplitEditPkg.arPackage['NewInF1']
		self.assertEqual(_files_of(autosar.SplitEditPkg.NewInF1), ['data1.xml'])

	def test_create_splittable_subpkg_pinned_to_file2(self):
		"""editor(file=data2).…arPackage['NewInF2'] lands only in data2."""
		autosar.editor(file=DATA2).SplitEditPkg.arPackage['NewInF2']
		self.assertEqual(_files_of(autosar.SplitEditPkg.NewInF2), ['data2.xml'])

	def test_create_splittable_subpkg_no_file_mirrored_to_all(self):
		"""Bare editor() on a multi-file parent: the new sub-pkg's xml is
		mirrored into every contributing file of the parent."""
		autosar.editor().SplitEditPkg.arPackage['EveryWhere']
		self.assertEqual(_files_of(autosar.SplitEditPkg.EveryWhere), ['data1.xml', 'data2.xml'])

	def test_existing_subpkgs_unchanged_after_pinned_create(self):
		"""Adding a sub-pkg to one file must not move the existing
		file-distinct sub-pkgs."""
		autosar.editor(file=DATA1).SplitEditPkg.arPackage['NewInF1']
		self.assertEqual(_files_of(autosar.SplitEditPkg.SubInFile1), ['data1.xml'])
		self.assertEqual(_files_of(autosar.SplitEditPkg.SubInFile2), ['data2.xml'])

	def test_create_splittable_merged_pkg_lists_both_files(self):
		"""Adding the same shortName via editor() (no file) merges the new
		contribution across both files — the resulting sub-pkg lists both
		as contributors."""
		autosar.editor().SplitEditPkg.arPackage['Shared']
		self.assertEqual(_files_of(autosar.SplitEditPkg.Shared), ['data1.xml', 'data2.xml'])

	# ---- create non-splittable property, pinned to a specific file ----
	# Identifiable.category is a singular Element with property semantics
	# and no splitkey. The editor's `__setattr__` routes through
	# _createchild; the file= selector still controls placement.

	def test_create_non_splittable_property_pinned_to_file1(self):
		"""CATEGORY (non-splittable property) set with file=data1 lives
		only in data1, even though the parent spans both files."""
		autosar.editor(file=DATA1).SplitEditPkg.category = 'PINNED1'
		self.assertEqual(_files_of(autosar.SplitEditPkg.category), ['data1.xml'])
		self.assertEqual(autosar.SplitEditPkg.category.val(), 'PINNED1')

	def test_create_non_splittable_property_pinned_to_file2(self):
		autosar.editor(file=DATA2).SplitEditPkg.category = 'PINNED2'
		self.assertEqual(_files_of(autosar.SplitEditPkg.category), ['data2.xml'])
		self.assertEqual(autosar.SplitEditPkg.category.val(), 'PINNED2')

	def test_create_non_splittable_property_no_file_creates_in_all(self):
		"""Bare editor() on a split parent creates the SAME value in every
		contributor file -- the contributions stay equal, so they merge back
		into one property on the next load."""
		autosar.editor().SplitEditPkg.category = 'EXAMPLE'
		self.assertEqual(_files_of(autosar.SplitEditPkg.category),
				['data1.xml', 'data2.xml'])
		self.assertEqual(autosar.SplitEditPkg.category.val(), 'EXAMPLE')
		for node in autosar.SplitEditPkg._nodes():
			self.assertIsNotNone(node.find_local('CATEGORY'),
					'the value must be written to ' + node.base)

	# ---- DictElements at maxOccurs=1 (`initValue`) on a splittable VDP -
	# `dataElement` (VARIABLE-DATA-PROTOTYPE) is splittable on shortName,
	# so `elem` is the same model object even though it's contributed by
	# both files. Its `initValue` is DictElements max=1 (non-splittable,
	# identical-content merge). The editor on the merged VDP must be
	# able to create the choice-typed subcontainer and route it
	# correctly across the contributing files.

	def test_create_dictelements_max1_on_split_vdp_pinned_to_file1(self):
		"""Creating a NumericalValueSpecification under the split VDP's
		initValue with file=data1 pins it to that file only."""
		autosar.editor(file=DATA1).SplitEditPkg.SrIf.dataElement['elem'].initValue.NumericalValueSpecification
		elem = autosar.SplitEditPkg.SrIf.dataElement['elem']
		self.assertEqual(len(elem.initValue), 1)
		self.assertEqual(_files_of(elem.initValue[0]), ['data1.xml'])

	def test_create_dictelements_max1_on_split_vdp_pinned_to_file2(self):
		autosar.editor(file=DATA2).SplitEditPkg.SrIf.dataElement['elem'].initValue.NumericalValueSpecification
		elem = autosar.SplitEditPkg.SrIf.dataElement['elem']
		self.assertEqual(len(elem.initValue), 1)
		self.assertEqual(_files_of(elem.initValue[0]), ['data2.xml'])

	def test_create_dictelements_max1_on_split_vdp_no_file_creates_in_all(self):
		"""Bare editor() creates the non-splittable subcontainer on a VDP
		contributed by several files as EQUAL content in every contributor
		file (identical-content merge on the next load)."""
		autosar.editor().SplitEditPkg.SrIf.dataElement['elem'].initValue.NumericalValueSpecification
		elem = autosar.SplitEditPkg.SrIf.dataElement['elem']
		self.assertEqual(len(elem.initValue), 1)
		self.assertEqual(_files_of(elem.initValue[0]), ['data1.xml', 'data2.xml'])

	def test_delete_dictelements_max1_on_split_vdp(self):
		"""Round-trip: create (pinned) then delete the initValue
		subcontainer. After delete the ElementList is empty again and
		the binding's storage on every contributing file is cleared."""
		autosar.editor(file=DATA1).SplitEditPkg.SrIf.dataElement['elem'].initValue.NumericalValueSpecification
		elem = autosar.SplitEditPkg.SrIf.dataElement['elem']
		self.assertEqual(len(elem.initValue), 1)
		elem.initValue[0]._delete(None)
		elem = autosar.SplitEditPkg.SrIf.dataElement['elem']
		self.assertEqual(len(elem.initValue), 0)


class CrossFilePropertySetSuite(unittest.TestCase):
	"""Cross-file behaviour of `editor(file=…).<container>.<prop> = value`
	on a container that is split across multiple files.

	Scenario (4 steps, run as one sequence so each step depends on the
	state the previous left behind):

	1. `editor(F1).Pkg.category = 'CONSTANT'` — first set; value lands in
	   F1 only. `category.file()` → [F1].
	2. `editor(F2).Pkg.category = 'CONSTANT'` — set the SAME value with
	   the other file pinned. Must succeed and propagate the property to
	   F2 so it now resides in both files. `category.file()` → [F1, F2].
	3. `editor(F2).Pkg.category = 'STRUCTURE'` — try to set a DIFFERENT
	   value with one file pinned. Must FAIL with an exception whose
	   message explains the cross-file split conflict. Value and files
	   must remain unchanged from step 2.
	4. `editor().Pkg.category = 'STRUCTURE'` — set the new value with NO
	   file pin. Must succeed (writes everywhere). Value reflects
	   'STRUCTURE'; `category.file()` still spans both files.
	"""

	def setUp(self):
		LoadFile(DATA1)
		LoadFile(DATA2)

	def tearDown(self):
		unloadallfiles()

	def test_property_cross_file_set_sequence(self):
		# Precondition: SplitEditPkg has no CATEGORY in either file.
		from AutoMAT.support import ModelNone
		self.assertIs(autosar.SplitEditPkg.category, ModelNone)

		# --- Step 1: first set, pinned to F1 -----------------------------
		autosar.editor(DATA1).SplitEditPkg.category = 'CONSTANT'
		self.assertEqual(autosar.SplitEditPkg.category.val(), 'CONSTANT')
		self.assertEqual(_files_of(autosar.SplitEditPkg.category), ['data1.xml'])

		# --- Step 2: same value, pinned to F2 -----------------------------
		# Must succeed and ALSO land in F2 (the property is now shared).
		autosar.editor(DATA2).SplitEditPkg.category = 'CONSTANT'
		self.assertEqual(autosar.SplitEditPkg.category.val(), 'CONSTANT')
		self.assertEqual(_files_of(autosar.SplitEditPkg.category),
				['data1.xml', 'data2.xml'])

		# --- Step 3: different value, pinned to one file → must fail -----
		# The exception's str() must explain why (cross-file split).
		with self.assertRaises(Exception) as cm:
			autosar.editor(DATA2).SplitEditPkg.category = 'STRUCTURE'
		msg = str(cm.exception)
		self.assertTrue(msg, 'exception must carry a non-empty message')
		# Loose check on the message — should hint at the file-split issue.
		self.assertTrue(
			any(k in msg.lower() for k in ('split', 'multiple', 'all parent', 'allowed')),
			f'exception message should explain the cross-file conflict, got: {msg!r}')
		# Value and files unchanged.
		self.assertEqual(autosar.SplitEditPkg.category.val(), 'CONSTANT')
		self.assertEqual(_files_of(autosar.SplitEditPkg.category),
				['data1.xml', 'data2.xml'])

		# --- Step 4: different value, NO file pin → succeeds -------------
		autosar.editor().SplitEditPkg.category = 'STRUCTURE'
		self.assertEqual(autosar.SplitEditPkg.category.val(), 'STRUCTURE')
		# Files unchanged — the property still lives in both files.
		self.assertEqual(_files_of(autosar.SplitEditPkg.category),
				['data1.xml', 'data2.xml'])


class CrossFileRefSetSuite(unittest.TestCase):
	"""Same 4-step scenario as `CrossFilePropertySetSuite`, but the
	property being set is a NON-EcuC reference (`VariableDataPrototype.type`,
	the isOfType data-type ref). Verifies `.ref()` resolves to the
	expected target after every step.

	Fixture targets in the existing editsplit data files:
	  * `SplitEditPkg.uint8`     — SwBaseType, declared in data1
	  * `SplitEditPkg.SignalB`   — ApplicationPrimitiveDataType, in data2

	`SrIf.dataElement['elem']` is split across both files (SrIf is in
	both, splittable on shortName), so its `type` ref is the same
	logical property contributed from both contributions.
	"""

	SIGNALA_PATH = '/SplitEditPkg/SignalA'
	SIGNALB_PATH = '/SplitEditPkg/SignalB'

	def setUp(self):
		LoadFile(DATA1)
		LoadFile(DATA2)

	def tearDown(self):
		unloadallfiles()

	def _elem_type(self):
		return autosar.SplitEditPkg.SrIf.dataElement['elem'].type

	def test_ref_cross_file_set_sequence(self):
		from AutoMAT.support import ModelNone
		# Precondition: VDP `elem` has no type ref in either file.
		self.assertIs(self._elem_type(), ModelNone)

		# --- Step 1: first set, pinned to F1 -----------------------------
		autosar.editor(DATA1).SplitEditPkg.SrIf.dataElement['elem'].type = self.SIGNALA_PATH
		self.assertEqual(self._elem_type().val(), self.SIGNALA_PATH)
		self.assertIs(self._elem_type().ref(), autosar.SplitEditPkg.SignalA)
		self.assertEqual(_files_of(self._elem_type()), ['data1.xml'])

		# --- Step 2: same ref value, pinned to F2 ------------------------
		autosar.editor(DATA2).SplitEditPkg.SrIf.dataElement['elem'].type = self.SIGNALA_PATH
		self.assertEqual(self._elem_type().val(), self.SIGNALA_PATH)
		self.assertIs(self._elem_type().ref(), autosar.SplitEditPkg.SignalA)
		self.assertEqual(_files_of(self._elem_type()),
				['data1.xml', 'data2.xml'])

		# --- Step 3: different ref value, pinned to one file → must fail ---
		with self.assertRaises(Exception) as cm:
			autosar.editor(DATA2).SplitEditPkg.SrIf.dataElement['elem'].type = self.SIGNALB_PATH
		msg = str(cm.exception)
		self.assertTrue(msg)
		self.assertTrue(
			any(k in msg.lower() for k in ('split', 'multiple', 'all parent', 'allowed')),
			f'exception message should explain the cross-file conflict, got: {msg!r}')
		# Value/ref/files unchanged from step 2.
		self.assertEqual(self._elem_type().val(), self.SIGNALA_PATH)
		self.assertIs(self._elem_type().ref(), autosar.SplitEditPkg.SignalA)
		self.assertEqual(_files_of(self._elem_type()),
				['data1.xml', 'data2.xml'])

		# --- Step 4: different ref value, NO file pin → succeeds ---------
		autosar.editor().SplitEditPkg.SrIf.dataElement['elem'].type = self.SIGNALB_PATH
		self.assertEqual(self._elem_type().val(), self.SIGNALB_PATH)
		self.assertIs(self._elem_type().ref(), autosar.SplitEditPkg.SignalB)
		self.assertEqual(_files_of(self._elem_type()),
				['data1.xml', 'data2.xml'])


class EditorCreatesNewFileSuite(unittest.TestCase):
	"""`editor(file=NEW_PATH)` where NEW_PATH was never `LoadFile`'d
	exercises the `AUTOSAR._complement` `contxml is None` branch — the
	editor walks up to the AUTOSAR root and synthesizes a fresh
	`<AUTOSAR>` element in the new file, registering it on the file
	handler. Without this branch the editor would have nowhere to put
	the new XML and the edit would fail.
	"""

	def setUp(self):
		LoadFile(DATA1)
		self._tmpdir = tempfile.TemporaryDirectory()
		# `xml.base` is whatever lxml stamps onto the parsed tree;
		# `_complement` matches via `==` against str(file). Use forward
		# slashes consistently so Windows backslash paths don't fail
		# the equality check.
		# AutoMAT names a file by its real path: the temp folder can be a link (macOS) or a short name (Windows)
		self.new_file = os.path.join(os.path.realpath(self._tmpdir.name), 'new.arxml').replace('\\', '/')

	def tearDown(self):
		unloadallfiles()
		self._tmpdir.cleanup()

	def test_editor_with_new_file_creates_autosar_root(self):
		"""editor(file=new_path) triggers AUTOSAR._complement which
		creates a fresh root + registers the new file on the autosar
		tree's xml set. The edit lands in the new file only."""
		# Precondition: NEW_PATH is not yet part of the autosar xml set.
		before = {str(f) for f in autosar.files()}
		self.assertNotIn(self.new_file, before)

		# Edit via the new file. The complement chain walks all the way
		# up to AUTOSAR._complement(new_file), which synthesizes the
		# root because `contxml is None`.
		autosar.editor(file=self.new_file).SplitEditPkg.category = 'NEW'

		# AUTOSAR root now spans both files.
		after = {str(f) for f in autosar.files()}
		self.assertEqual(after - before, {self.new_file})
		# The category lives only in the new file (editor was pinned).
		self.assertEqual(
			sorted(_basename(f) for f in autosar.SplitEditPkg.category.file()),
			['new.arxml'])
		self.assertEqual(autosar.SplitEditPkg.category.val(), 'NEW')


if __name__ == '__main__':
	unittest.main()
