"""Sorting suite: verifies that AutoMAT's load orders splitable collections
case-insensitively by their splitkey, both within a single file and across
the merged contributions of multiple files.

`AR-PACKAGE` is splitable on `SHORT-NAME`, so packages declared in any
order in the XML appear sorted (case-folded) on the model side; the same
holds for `<ELEMENTS>` inside a package, which is also splitkey-sorted.

Two files contribute. data1 declares `Zulu`, `SortPkg` (with elements
`zeta`, `alpha`, `MIKE`), and `alpha`. data2 declares `BRAVO`, another
`SortPkg` contribution (with elements `bravo`, `Charlie`), and `mike`.
After load + merge the expected sorted order is:

	autosar.arPackage  → [alpha, BRAVO, mike, SortPkg, Zulu]
	autosar.SortPkg.element → [alpha, bravo, Charlie, MIKE, zeta]

Tests verify the order via integer indexing (e.g. `arPackage[3]`).
"""
import os
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

DATA1 = os.path.join(os.path.dirname(__file__), 'data1.xml')
DATA2 = os.path.join(os.path.dirname(__file__), 'data2.xml')


class SortingSuite(unittest.TestCase):
	"""Feature: load orders splitable collections case-insensitively by split key, both within a single file and across the merged contributions of multiple files (top-level AR-PACKAGEs and nested <ELEMENTS>)."""

	@classmethod
	def setUpClass(cls):
		LoadFile(DATA1)
		LoadFile(DATA2)

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	# ---- top-level packages: sorted across both files -------------------

	def test_top_level_count(self):
		"""Five distinct top-level packages after merging the two files."""
		self.assertEqual(len(autosar.arPackage), 5)

	def test_top_level_order_via_indexing(self):
		"""Indexed reads return the case-insensitively-sorted package
		shortNames in order: alpha, BRAVO, mike, SortPkg, Zulu."""
		self.assertEqual(autosar.arPackage[0].shortName.val(), 'alpha')
		self.assertEqual(autosar.arPackage[1].shortName.val(), 'BRAVO')
		self.assertEqual(autosar.arPackage[2].shortName.val(), 'mike')
		self.assertEqual(autosar.arPackage[3].shortName.val(), 'SortPkg')
		self.assertEqual(autosar.arPackage[4].shortName.val(), 'Zulu')

	def test_top_level_order_broadcast(self):
		"""The short-form attribute broadcast yields the same sorted list."""
		self.assertEqual(
			autosar.arPackage.shortName.val(),
			['alpha', 'BRAVO', 'mike', 'SortPkg', 'Zulu'],
		)

	def test_top_level_case_insensitive_sort(self):
		"""Sort is case-insensitive: lower-case `alpha` precedes upper-case
		`BRAVO` precedes lower-case `mike` etc."""
		names = autosar.arPackage.shortName.val()
		# Adjacent comparisons confirm the case-insensitive ordering.
		for a, b in zip(names, names[1:]):
			self.assertLess(a.lower(), b.lower(),
					f'{a!r} should sort before {b!r} case-insensitively')

	def test_arPackage_index_3_is_sortpkg(self):
		"""arPackage[3] is `SortPkg` (the merged package), not whichever
		file's package happened to be parsed first."""
		self.assertEqual(autosar.arPackage[3].shortName.val(), 'SortPkg')
		self.assertIs(autosar.arPackage[3], autosar.SortPkg)

	# ---- elements inside the merged SortPkg -----------------------------

	def test_merged_element_count(self):
		"""SortPkg's <ELEMENTS> from both files merge into 5 children."""
		self.assertEqual(len(autosar.SortPkg.element), 5)

	def test_merged_element_order_via_indexing(self):
		"""Element shortNames sorted case-insensitively after the cross-
		file merge: alpha (data1), bravo (data2), Charlie (data2),
		MIKE (data1), zeta (data1)."""
		self.assertEqual(autosar.SortPkg.element[0].shortName.val(), 'alpha')
		self.assertEqual(autosar.SortPkg.element[1].shortName.val(), 'bravo')
		self.assertEqual(autosar.SortPkg.element[2].shortName.val(), 'Charlie')
		self.assertEqual(autosar.SortPkg.element[3].shortName.val(), 'MIKE')
		self.assertEqual(autosar.SortPkg.element[4].shortName.val(), 'zeta')

	def test_merged_element_order_broadcast(self):
		"""The same sorted order via the short-form broadcast."""
		self.assertEqual(
			autosar.SortPkg.element.shortName.val(),
			['alpha', 'bravo', 'Charlie', 'MIKE', 'zeta'],
		)

	def test_merged_element_case_insensitive(self):
		"""Sort is case-insensitive across the merged element list."""
		names = autosar.SortPkg.element.shortName.val()
		for a, b in zip(names, names[1:]):
			self.assertLess(a.lower(), b.lower(),
					f'{a!r} should sort before {b!r} case-insensitively')


class SingleFileSortingSuite(unittest.TestCase):
	"""Same case-insensitive sort applies even before any merge — load
	just data1 and confirm its three packages come out alphabetically."""

	@classmethod
	def setUpClass(cls):
		LoadFile(DATA1)

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	def test_single_file_top_level_sorted(self):
		"""data1 alone declares Zulu, SortPkg, alpha — they appear sorted
		as alpha, SortPkg, Zulu (case-insensitive)."""
		self.assertEqual(
			autosar.arPackage.shortName.val(),
			['alpha', 'SortPkg', 'Zulu'],
		)

	def test_single_file_sortpkg_index(self):
		"""arPackage[1] is SortPkg in declaration-vs-sorted-order check."""
		self.assertEqual(autosar.arPackage[1].shortName.val(), 'SortPkg')

	def test_single_file_element_sorted(self):
		"""SortPkg's elements sorted case-insensitively before any merge:
		zeta, alpha, MIKE in XML → alpha, MIKE, zeta in the model."""
		self.assertEqual(
			autosar.SortPkg.element.shortName.val(),
			['alpha', 'MIKE', 'zeta'],
		)


class IncrementalSortingSuite(unittest.TestCase):
	"""Sort order is maintained as additional files are loaded — every
	`LoadFile` re-merges its contributions into the existing model and
	new entries land at their case-insensitive sort positions, not at
	the end of the list.

	The sequence below loads `data1` first, asserts the sort, then loads
	`data2` and asserts that the new entries (`BRAVO`, `mike`, `bravo`,
	`Charlie`) were inserted in the correct slots — not appended."""

	@classmethod
	def tearDown(cls):
		unloadallfiles()

	def test_incremental_top_level_sort(self):
		LoadFile(DATA1)
		# Initial state after data1.
		self.assertEqual(
			autosar.arPackage.shortName.val(),
			['alpha', 'SortPkg', 'Zulu'],
		)
		LoadFile(DATA2)
		# After data2 is loaded the new entries (BRAVO, mike) are
		# inserted at their sorted positions, not appended.
		self.assertEqual(
			autosar.arPackage.shortName.val(),
			['alpha', 'BRAVO', 'mike', 'SortPkg', 'Zulu'],
		)
		# Concrete index checks — BRAVO took position 1 (between alpha
		# and mike), pushing SortPkg from index 1 to index 3.
		self.assertEqual(autosar.arPackage[1].shortName.val(), 'BRAVO')
		self.assertEqual(autosar.arPackage[2].shortName.val(), 'mike')
		self.assertEqual(autosar.arPackage[3].shortName.val(), 'SortPkg')

	def test_incremental_element_sort(self):
		LoadFile(DATA1)
		# data1's SortPkg.element after the first load.
		self.assertEqual(
			autosar.SortPkg.element.shortName.val(),
			['alpha', 'MIKE', 'zeta'],
		)
		LoadFile(DATA2)
		# data2 contributes `bravo` and `Charlie`. Both slot in case-
		# insensitively between the existing entries: alpha < bravo <
		# Charlie < MIKE < zeta.
		self.assertEqual(
			autosar.SortPkg.element.shortName.val(),
			['alpha', 'bravo', 'Charlie', 'MIKE', 'zeta'],
		)
		# Confirm `bravo` (newly inserted) landed at position 1, before
		# `Charlie` at 2; the existing MIKE/zeta shifted right.
		self.assertEqual(autosar.SortPkg.element[1].shortName.val(), 'bravo')
		self.assertEqual(autosar.SortPkg.element[2].shortName.val(), 'Charlie')
		self.assertEqual(autosar.SortPkg.element[3].shortName.val(), 'MIKE')
		self.assertEqual(autosar.SortPkg.element[4].shortName.val(), 'zeta')

	def test_load_order_does_not_affect_final_sort(self):
		"""Loading data2 first then data1 produces the same final order —
		the sort is on the merged content, independent of which file
		contributed first."""
		LoadFile(DATA2)
		LoadFile(DATA1)
		self.assertEqual(
			autosar.arPackage.shortName.val(),
			['alpha', 'BRAVO', 'mike', 'SortPkg', 'Zulu'],
		)
		self.assertEqual(
			autosar.SortPkg.element.shortName.val(),
			['alpha', 'bravo', 'Charlie', 'MIKE', 'zeta'],
		)


class SplitkeyCacheEditSuite(unittest.TestCase):
	"""Edit-time behaviour of the cached splitkey.

	A child of a splittable + unordered ElementList carries its
	splitkey string (comma-joined parts) in `_splitkey_cache`. When
	a splitkey-contributor
	field is edited (set), the cache is refreshed and the child is
	repositioned to its new lex-sorted slot. Same for delete of a
	contributor binding and for create of a new child (bisect insert
	+ cache stamp).
	"""

	def setUp(self):
		LoadFile(DATA1)
		LoadFile(DATA2)

	def tearDown(self):
		unloadallfiles()

	def test_load_populates_cache_lower_cased(self):
		"""Every child of a splittable+unordered list has its key
		stashed on `_splitkey_cache` post-load (lowercased, tail
		element = classname)."""
		alpha = autosar.arPackage['alpha']
		self.assertEqual(alpha._splitkey_cache, 'alpha,,arpackage')
		zulu = autosar.arPackage['Zulu']
		self.assertEqual(zulu._splitkey_cache, 'zulu,,arpackage')

	def test_rename_repositions_via_cache(self):
		"""Renaming a package's shortName (a splitkey contributor)
		updates the cache and moves the entry to its new lex slot."""
		before = autosar.arPackage.shortName.val()
		self.assertEqual(before, ['alpha', 'BRAVO', 'mike', 'SortPkg', 'Zulu'])

		# Rename 'Zulu' -> 'aaaa' (sorts to position 0).
		autosar.editor().Zulu.shortName = 'aaaa'

		after = autosar.arPackage.shortName.val()
		self.assertEqual(after, ['aaaa', 'alpha', 'BRAVO', 'mike', 'SortPkg'])
		# Cache reflects the new key.
		self.assertEqual(autosar.arPackage[0]._splitkey_cache, 'aaaa,,arpackage')

	def test_create_stamps_cache_at_sorted_slot(self):
		"""A new child inserted via the editor lands at its lex-sorted
		position and gets its `_splitkey_cache` stamped."""
		autosar.editor().arPackage['NewMid']
		# NewMid (case-insensitive sort) lands between mike and SortPkg.
		names = autosar.arPackage.shortName.val()
		self.assertEqual(names,
			['alpha', 'BRAVO', 'mike', 'NewMid', 'SortPkg', 'Zulu'])
		new = autosar.arPackage['NewMid']
		self.assertEqual(new._splitkey_cache, 'newmid,,arpackage')


if __name__ == '__main__':
	unittest.main()
