"""Dot-key suite: split-keyed collections whose key is the element's own
text (`splitkey == ('.',)`), exercising the `xml.text` branch of
`Elements._key_gen` that the shortName/label-keyed suites never touch.

These are AUTOSAR *reference lists* — a `<X-REFS>` wrapper holding
`<X-REF>` children whose identity IS the reference text. They are all
`DictElements` (the wrapper group makes them so). `SoftwareCluster`
(SOFTWARE-CLUSTER, splitable on shortName) carries `containedARElement`
(CONTAINED-AR-ELEMENT-REFS), keyed on `'.'`.

data1: refs /elemZeta, /elemAlpha, /elemMike
data2: refs /elemBeta, /elemMike, /elemMikeX
merged, sorted by ref text: /elemAlpha, /elemBeta, /elemMike, /elemMikeX,
/elemZeta  (/elemMike shared by both files).
"""
import os
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

DATA1 = os.path.join(os.path.dirname(__file__), 'data1.xml')
DATA2 = os.path.join(os.path.dirname(__file__), 'data2.xml')


def _refs():
	return [r.val() for r in autosar.SwClPkg.Cluster1.containedARElement]


class DotKeySuite(unittest.TestCase):
	"""Feature: split-keyed reference lists whose key is the element's own text (`splitkey == ('.',)`), exercising the `xml.text` branch of `Elements._key_gen` -- single-file sort by ref text and order-independent cross-file merge/dedup by ref text."""

	def tearDown(self):
		unloadallfiles()

	def test_single_file_sorted_by_ref_text(self):
		"""One file's CONTAINED-AR-ELEMENT-REFs sort by their own ref text
		(the '.' key), written non-alphabetically."""
		LoadFile(DATA1)
		self.assertEqual(_refs(), ['/elemAlpha', '/elemMike', '/elemZeta'])

	def test_merge_sorts_and_dedups_by_ref_text(self):
		"""Cluster1 is split across both files; the contained-element ref
		list merges by ref text — shared /elemMike collapses to one entry,
		all sorted."""
		LoadFile(DATA1)
		LoadFile(DATA2)
		self.assertEqual(_refs(),
				['/elemAlpha', '/elemBeta', '/elemMike', '/elemMikeX', '/elemZeta'])
		shared = next(r for r in autosar.SwClPkg.Cluster1.containedARElement
				if r.val() == '/elemMike')
		files = sorted(os.path.basename(str(f)) for f in shared.file())
		self.assertEqual(files, ['data1.xml', 'data2.xml'])

	def test_merge_order_independent(self):
		"""Reverse load order yields the same sorted/merged ref list."""
		LoadFile(DATA2)
		LoadFile(DATA1)
		self.assertEqual(_refs(),
				['/elemAlpha', '/elemBeta', '/elemMike', '/elemMikeX', '/elemZeta'])


if __name__ == '__main__':
	unittest.main()
