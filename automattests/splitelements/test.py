"""Splitable-Elements suite: a plural `Elements` binding that carries a
`_splitkey` (as opposed to the more common `DictElements`).

`SwComponentDocumentation.chapter` is one of the few bindings modelled as a
plain `Elements` (CHAPTER elements are direct siblings, no wrapper group)
*and* split-keyed on `chapter.shortName`. The two data files each contribute
chapters to the same `Comp` component; on load AutoMAT must:

* sort the chapters of a single file by splitkey (`Elements._setxmls`), and
* merge the two files by splitkey — a shared shortName collapses to one
  child with two contributors, the rest insert in sorted order
  (`Elements._appendxmls`) — independent of file load order.

data1: chapters Zeta, Alpha     data2: chapters Mike, Alpha
merged, sorted: Alpha, Mike, Zeta   (Alpha contributed by both files)
"""
import os
import unittest

import lxml.etree as ET

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

DATA1 = os.path.join(os.path.dirname(__file__), 'data1.xml')
DATA2 = os.path.join(os.path.dirname(__file__), 'data2.xml')
SDXF1 = os.path.join(os.path.dirname(__file__), 'sdxf1.xml')
SDXF2 = os.path.join(os.path.dirname(__file__), 'sdxf2.xml')

_AR = '{http://autosar.org/schema/r4.0}'


def _chapter_names():
	return [c.shortName.val() for c in autosar.SplitElemPkg.Comp.swComponentDocumentation.chapter]


def _raw_chapter_names(path):
	"""CHAPTER shortNames in *document* order as they sit on disk — used to
	confirm AutoMAT's sort is model-side only and never rewrites the file."""
	root = ET.parse(path).getroot()
	return [ch.findtext(f'{_AR}SHORT-NAME')
			for ch in root.iter(f'{_AR}CHAPTER')]


class SplitElementsSuite(unittest.TestCase):
	"""Feature: a plural `Elements` binding that carries a split key (not the usual DictElements) -- `SwComponentDocumentation.chapter`, split-keyed on shortName. Single-file sort by split key and order-independent cross-file merge/dedup, without reordering the file on disk."""

	def tearDown(self):
		unloadallfiles()

	def test_single_file_sorted_by_splitkey(self):
		"""`Elements._setxmls` sorts a single file's chapters by shortName,
		regardless of their document order (Zeta before Alpha in the file)."""
		LoadFile(DATA1)
		self.assertEqual(_chapter_names(), ['Alpha', 'Zeta'])

	def test_load_does_not_sort_file_on_disk(self):
		"""Sorting is model-side only: after load the model is sorted, but
		the source file keeps its original (unsorted) document order and is
		not rewritten — guards against load mutating ARXML on disk."""
		before = open(DATA1, 'rb').read()
		# Precondition: the file is genuinely NOT in sorted order, otherwise
		# the model-sort assertion below would be vacuous.
		self.assertEqual(_raw_chapter_names(DATA1), ['Zeta', 'Alpha'])
		LoadFile(DATA1)
		self.assertEqual(_chapter_names(), ['Alpha', 'Zeta'])      # model sorted
		self.assertEqual(_raw_chapter_names(DATA1), ['Zeta', 'Alpha'])  # disk unchanged
		self.assertEqual(open(DATA1, 'rb').read(), before)          # byte-identical

	def test_merge_sorts_and_dedups_by_splitkey(self):
		"""`Elements._appendxmls` merges the second file by splitkey: the
		shared 'Alpha' stays a single child, 'Mike' inserts in order.
		Neither file is in sorted order on disk, so the sorted+merged model
		is produced by AutoMAT, not by pre-sorted inputs."""
		self.assertEqual(_raw_chapter_names(DATA1), ['Zeta', 'Alpha'])
		self.assertEqual(_raw_chapter_names(DATA2), ['Mike', 'Alpha'])
		LoadFile(DATA1)
		LoadFile(DATA2)
		self.assertEqual(_chapter_names(), ['Alpha', 'Mike', 'Zeta'])
		# Disk order untouched by the merge load.
		self.assertEqual(_raw_chapter_names(DATA1), ['Zeta', 'Alpha'])
		self.assertEqual(_raw_chapter_names(DATA2), ['Mike', 'Alpha'])

	def test_shared_chapter_traces_to_both_files(self):
		"""The merged 'Alpha' chapter reports both files as contributors,
		proving it is one model node, not two siblings."""
		LoadFile(DATA1)
		LoadFile(DATA2)
		alpha = next(c for c in autosar.SplitElemPkg.Comp.swComponentDocumentation.chapter
				if c.shortName.val() == 'Alpha')
		files = sorted(os.path.basename(str(f)) for f in alpha.file())
		self.assertEqual(files, ['data1.xml', 'data2.xml'])

	def test_merge_order_independent(self):
		"""Loading the files in the reverse order yields an identical,
		splitkey-sorted result."""
		LoadFile(DATA2)
		LoadFile(DATA1)
		self.assertEqual(_chapter_names(), ['Alpha', 'Mike', 'Zeta'])


def _sdxf_keyed():
	"""Whether the schema splits SDXF entries by key: R26-11 no longer does."""
	from AutoMAT.autosar_r4p0 import Group
	return any(getattr(getattr(Group, name, None), '_mixedkey_sdxf', None) for name in ('Sdg', 'SdgContents'))


@unittest.skipUnless(_sdxf_keyed(), 'the schema does not split SDXF entries by key (from R26-11 on)')
class SdxfSplitkeySuite(unittest.TestCase):
	"""The other Elements+splitkey binding: `Sdg.sdxf` (SDXF elements are
	direct children of SDG, type ReferrableRefConditional). Unlike
	`chapter` (keyed on a SHORT-NAME), sdxf is keyed on its `REFERRABLE-REF`
	text — exercising a different splitkey resolution. The captionless SDGs
	in the two files merge (empty SDG splitkey), so their sdxf lists merge."""

	def tearDown(self):
		unloadallfiles()

	def _refs(self):
		sdg = autosar.SdgPkg.adminData.sdg[0]
		return [x.Referrable.val() for x in sdg.sdxf]

	def test_single_file_sorted_by_referrable_ref(self):
		"""One file's SDXF entries sort by REFERRABLE-REF text
		(/refZeta, /refAlpha, /refMike written → sorted on read)."""
		LoadFile(SDXF1)
		self.assertEqual(self._refs(), ['/refAlpha', '/refMike', '/refZeta'])

	def test_merge_sorts_and_dedups_by_referrable_ref(self):
		"""Two files' SDGs merge into one; their SDXF lists merge by ref
		text — shared /refMike collapses to one entry, all sorted."""
		LoadFile(SDXF1)
		LoadFile(SDXF2)
		self.assertEqual(len(autosar.SdgPkg.adminData.sdg), 1)
		self.assertEqual(self._refs(),
				['/refAlpha', '/refBeta', '/refMike', '/refMikeX', '/refZeta'])
		shared = next(x for x in autosar.SdgPkg.adminData.sdg[0].sdxf
				if x.Referrable.val() == '/refMike')
		files = sorted(os.path.basename(str(f)) for f in shared.file())
		self.assertEqual(files, ['sdxf1.xml', 'sdxf2.xml'])


if __name__ == '__main__':
	unittest.main()
