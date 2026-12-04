"""Rename suite — documents what happens to refs when a Referrable on
their path is renamed.

Fixture (`data.xml`):
  /a (package)
    /a/b (sub-package)
      /a/b/c       — SwBaseType (the ref target)
      /a/b/signal  — has SwDataDefProps with BASE-TYPE-REF=/a/b/c

The ref's stored text is NOT rewritten by a rename of an ancestor.
Instead, the ref dangles (`.ref()` → ModelNone) until the original
path is restored (e.g. by renaming back). On the restore, the
ref re-resolves to the same target object.

This is the current contract: the stored ref string is stable across
rename of any ancestor, and `.ref()` follows whatever Referrable
currently inhabits that path.
"""
import os
import unittest

from AutoMAT import autosar, complexbase, LoadFile
from AutoMAT.files import unloadallfiles
from AutoMAT.support import ModelNone


DATA = os.path.join(os.path.dirname(__file__), 'data.xml')
NESTED = os.path.join(os.path.dirname(__file__), 'nested.xml')


class RenameDoesNotPropagateToReferencesSuite(unittest.TestCase):
	"""Feature: renaming a Referrable on a reference's path does NOT rewrite the ref text -- the ref dangles (`.ref()` -> ModelNone) until the original path is restored. Documents the current non-propagating contract."""

	def setUp(self):
		LoadFile(DATA)

	def tearDown(self):
		unloadallfiles()

	def _baseType(self):
		return autosar.a.b.signal.swDataDefProps.baseType if hasattr(autosar, 'a') \
			else autosar.x.b.signal.swDataDefProps.baseType

	def test_rename_does_not_rewrite_ref_text(self):
		# Precondition: ref reads /a/b/c and resolves to the SwBaseType
		# at that path.
		self.assertEqual(self._baseType().val(), '/a/b/c')
		target = autosar.a.b.c
		self.assertIs(self._baseType().ref(), target)

		# Rename /a -> /x via the editor.
		autosar.editor().a.shortName = 'x'

		# /a no longer exists; /x is the renamed package. The
		# SwBaseType is now reachable at /x/b/c (same object).
		self.assertIs(autosar.x.b.c, target)

		# The ref's stored text is UNCHANGED — still '/a/b/c'.
		# `.ref()` returns ModelNone because the path no longer
		# resolves to anything in the loaded model.
		baseType = self._baseType()
		self.assertEqual(baseType.val(), '/a/b/c')
		self.assertIs(baseType.ref(), ModelNone)

		# Rename back: /x -> /a. The original path is restored.
		autosar.editor().x.shortName = 'a'

		# ref text is (still) '/a/b/c' and `.ref()` now resolves
		# back to the same SwBaseType object as before.
		baseType = self._baseType()
		self.assertEqual(baseType.val(), '/a/b/c')
		self.assertIs(baseType.ref(), target)



class RenameAboveNestedReferrableSuite(unittest.TestCase):
	"""Feature: a Referrable with containers between it and its named parent, as an SDG caption below a package's admin
	data, keeps its path through renames of itself and of the package, and unloads afterwards."""

	def setUp(self):
		LoadFile(NESTED)
		self.caption = autosar.n.cap

	def tearDown(self):
		unloadallfiles()

	def test_rename_of_the_package_moves_the_caption_path(self):
		"""Renaming the package n to m puts the caption at /m/cap, by name and by path."""
		self.assertEqual(str(self.caption), '/n/cap')
		autosar.editor().n.shortName = 'm'
		self.assertIs(autosar.m.cap, self.caption)
		self.assertEqual(str(self.caption), '/m/cap')
		self.assertIs(complexbase._byPath['/m/cap'], self.caption)
		self.assertNotIn('/n/cap', complexbase._byPath)

	def test_rename_of_the_caption_after_the_package(self):
		"""The caption renamed after its package is found by its new name, and the model then unloads."""
		autosar.editor().n.shortName = 'm'
		self.caption.editor().shortName = 'cap2'
		self.assertIs(autosar.m.cap2, self.caption)
		self.assertIs(complexbase._byPath['/m/cap2'], self.caption)
		unloadallfiles()
		self.assertNotIn('/m/cap2', complexbase._byPath)


if __name__ == '__main__':
	unittest.main()
