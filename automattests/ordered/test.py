"""Ordered-collection suite: document order must survive load and merge.

An ordered collection is never split over files (constr_2547), so it has no
split key, even where the schema gives one. Two flavours are exercised:

* **named members** — `ImplementationDataType.subElement` (DictElements,
  isOrdered). The element order defines the struct layout, so it must be
  preserved exactly as written, never sorted by name.
* **unnamed members** — `AdminData.docRevision` (DictElements, isOrdered).
  Same: document order is the model order.
* (Elements + splitkey, which *is* sorted on read, lives in the
  `splitelements` suite.)

The members are deliberately written in non-alphabetical order so a test
failure distinguishes "kept document order" from "sorted by key".

Both `OrdPkg` (split key) and its splitable `adminData` / `Struct1` mean the
identical files data1/data2 merge into one model: a file may repeat an ordered
collection when it holds the same members in the same order (TPS_GST_00447).
data_reorder lists the same subElements in a different order and must be
rejected on merge.
"""
import os
import io
import contextlib
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

_HERE = os.path.dirname(__file__)
DATA1 = os.path.join(_HERE, 'data1.xml')
DATA2 = os.path.join(_HERE, 'data2.xml')
DATA_REORDER = os.path.join(_HERE, 'data_reorder.xml')
DATA_SPLIT1 = os.path.join(_HERE, 'data_split1.xml')  # SplitOrd/Struct1 WITH subElements
DATA_SPLIT2 = os.path.join(_HERE, 'data_split2.xml')  # SplitOrd/Struct1 shell, no subElements


def _sub_names():
	return [e.shortName.val() for e in autosar.OrdPkg.Struct1.subElement]


def _rev_labels():
	return [r.revisionLabel.val() for r in autosar.OrdPkg.adminData.docRevision]


class OrderedReadSuite(unittest.TestCase):
	"""Single-file load preserves document order for ordered collections."""

	def setUp(self):
		LoadFile(DATA1)

	def tearDown(self):
		unloadallfiles()

	def test_ordered_named_preserves_document_order(self):
		# fieldZ, fieldA, fieldM as written — NOT sorted to fieldA, fieldM, fieldZ.
		self.assertEqual(_sub_names(), ['fieldZ', 'fieldA', 'fieldM'])

	def test_ordered_unnamed_preserves_document_order(self):
		# 3.0.0, 1.0.0, 2.0.0 as written — NOT sorted to 1.0.0, 2.0.0, 3.0.0.
		self.assertEqual(_rev_labels(), ['3.0.0', '1.0.0', '2.0.0'])


class OrderedMergeSuite(unittest.TestCase):
	"""Two identical files contributing to the same split OrdPkg merge into
	one model, with ordered collections keeping their document order."""

	def tearDown(self):
		unloadallfiles()

	def test_ordered_named_merge_preserves_order(self):
		LoadFile(DATA1)
		LoadFile(DATA2)
		self.assertEqual(_sub_names(), ['fieldZ', 'fieldA', 'fieldM'])
		# Each subElement is one merged node carrying both file contributions.
		first = autosar.OrdPkg.Struct1.subElement[0]
		files = {os.path.basename(str(f)) for f in first.file()}
		self.assertEqual(files, {'data1.xml', 'data2.xml'})

	def test_ordered_unnamed_merge_preserves_order(self):
		LoadFile(DATA1)
		LoadFile(DATA2)
		self.assertEqual(_rev_labels(), ['3.0.0', '1.0.0', '2.0.0'])

	def test_ordered_merge_rejects_divergent_order(self):
		# data_reorder lists the same subElements in a different order; an
		# ordered collection can't be reconciled across files, so the second
		# contribution is rejected whole, naming each file's members, and the
		# first file's order and names are kept.
		LoadFile(DATA1)
		buf = io.StringIO()
		with contextlib.redirect_stdout(buf):
			LoadFile(DATA_REORDER)
		self.assertIn('different members or order', buf.getvalue())
		self.assertIn('data1.xml', buf.getvalue())
		self.assertRegex(buf.getvalue(), r'fieldZ, fieldA, fieldM \(3\); .*data_reorder\.xml:\d+: \w+, \w+, \w+ \(3\)')
		self.assertNotIn('shortName with different content', buf.getvalue())
		self.assertEqual(_sub_names(), ['fieldZ', 'fieldA', 'fieldM'])


class OrderedEditSuite(unittest.TestCase):
	"""Editor appends respect the ordered/non-ordered distinction."""

	def setUp(self):
		LoadFile(DATA1)

	def tearDown(self):
		unloadallfiles()

	def test_append_ordered_collection_goes_last(self):
		"""Appending to an ordered collection (subElement) puts the new
		member at the END — not sorted into key position. Existing order is
		fieldZ, fieldA, fieldM; 'fieldB' must land last despite sorting
		between fieldA and fieldM alphabetically."""
		autosar.editor().OrdPkg.Struct1.subElement.append('fieldB')
		self.assertEqual(_sub_names(), ['fieldZ', 'fieldA', 'fieldM', 'fieldB'])

	def test_append_non_ordered_collection_is_sorted(self):
		"""Appending to a non-ordered split-keyed collection (arPackage,
		keyed on shortName) inserts in sorted position regardless of append
		order."""
		autosar.editor().OrdPkg.arPackage.append('Mango')
		autosar.editor().OrdPkg.arPackage.append('Apple')
		self.assertEqual([p.shortName.val() for p in autosar.OrdPkg.arPackage],
				['Apple', 'Mango'])


class OrderedSplitEditSuite(unittest.TestCase):
	"""SplitOrd/Struct1 is split across two files; the ordered subElement
	list lives only in data_split1. An ordered collection can't be split
	across files, so appending via the file that doesn't hold it is refused."""

	def setUp(self):
		LoadFile(DATA_SPLIT1)
		LoadFile(DATA_SPLIT2)

	def tearDown(self):
		unloadallfiles()

	def _sub(self):
		return autosar.SplitOrd.Struct1.subElement

	def _files_of(self, obj):
		return sorted(os.path.basename(str(f)) for f in obj.file())

	def test_precondition_list_only_in_file1(self):
		"""Struct1 spans both files, but every subElement lives only in
		data_split1."""
		self.assertEqual(self._files_of(autosar.SplitOrd.Struct1),
				['data_split1.xml', 'data_split2.xml'])
		for e in self._sub():
			self.assertEqual(self._files_of(e), ['data_split1.xml'])

	def test_append_via_file_without_list_is_rejected(self):
		"""Pinning the append to data_split2 (which holds no part of the
		ordered list) is refused — the list would otherwise be split across
		files. The model is left untouched."""
		with self.assertRaises(AssertionError):
			autosar.editor(file=DATA_SPLIT2).SplitOrd.Struct1.subElement.append('fieldB')
		self.assertEqual([e.shortName.val() for e in self._sub()],
				['fieldZ', 'fieldA', 'fieldM'])

	def test_append_via_owning_file_goes_last(self):
		"""Appending via the file that owns the list (data_split1) is
		allowed and lands last, staying in that file."""
		autosar.editor(file=DATA_SPLIT1).SplitOrd.Struct1.subElement.append('fieldB')
		self.assertEqual([e.shortName.val() for e in self._sub()],
				['fieldZ', 'fieldA', 'fieldM', 'fieldB'])
		self.assertEqual(self._files_of(self._sub()[-1]), ['data_split1.xml'])

	def test_edit_member_in_other_file_materializes_whole_list(self):
		"""Editing a single member pinned to the file that does NOT hold the
		ordered list (data_split2) must complement the ENTIRE list into that
		file, not just the edited member — an ordered collection can't be
		split across files. Regression: previously only the edited member
		landed in data_split2, leaving the list split and unmergeable.
		Mirrors `rec.element['x'].editor(newfile).category = ...`."""
		# precondition: the whole list lives only in data_split1
		for e in self._sub():
			self.assertEqual(self._files_of(e), ['data_split1.xml'])
		autosar.SplitOrd.Struct1.subElement['fieldA'].editor(DATA_SPLIT2).category = 'aa'
		# every member now also contributes to data_split2, order preserved
		for e in self._sub():
			self.assertIn('data_split2.xml', self._files_of(e))
		self.assertEqual([e.shortName.val() for e in self._sub()],
				['fieldZ', 'fieldA', 'fieldM'])
		self.assertEqual(
				autosar.SplitOrd.Struct1.subElement['fieldA'].category.val(), 'aa')


if __name__ == '__main__':
	unittest.main()
