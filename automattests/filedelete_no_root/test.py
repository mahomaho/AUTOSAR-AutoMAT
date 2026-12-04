"""Regression: `File.delete()` used to do `del self._root` unconditionally,
crashing with `AttributeError: 'File' object has no attribute '_root'`
when a `File` was in `_loaded` without ever having had `_root` assigned.

`File.loaded()` already documents that a File may be in `_loaded` with
no `_root` — it returns True for "has `_root` OR is `_modified`". A
phantom entry arises whenever something calls `files.modified(path)` or
`files.get(path)` for a path that no LoadFile ever populated; that
happens inside `ContainerBase._delete` (via `files.modified(xml.base)`)
when an `xml.base` doesn't normalise to any actually-loaded file path.

The user's seen-in-the-wild trigger was a multi-file load whose merge
detected text mismatch on a value-leaf with `_parent` falsy, which
routed `_delete(None)` through `files.deleteallfiles()` — and one of
the loaded entries was a phantom (`_root`-less) File created earlier
in the cascade. Reproducing the upstream topology requires the user's
exact ECUC-shaped data; the direct reproduction below pins down the
final hop instead — `deleteallfiles()` with a phantom entry."""
import unittest

from AutoMAT import files
from AutoMAT.files import unloadallfiles


class FileDeleteWithoutRootSuite(unittest.TestCase):
	"""Feature (regression): `deleteallfiles()` does not crash on a phantom `File` that is in `_loaded` but never had `_root` assigned -- `File.delete()` must not `del self._root` unconditionally."""
	def tearDown(self):
		unloadallfiles()

	def test_deleteallfiles_with_phantom_root_less_file_does_not_crash(self):
		# files.modified(path) calls get(path) which constructs a File and
		# inserts it into _loaded without ever assigning _root.
		files.modified('phantom-never-loaded.xml')
		# Before the fix: AttributeError: 'File' object has no attribute '_root'.
		files.deleteallfiles()


if __name__ == '__main__':
	unittest.main()
