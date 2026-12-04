"""A caption is added to and removed from a special data group of the file info comment.

The caption has a short name, a key field of its group, so adding or removing it re-keys the nearest keyed container
above. Looking for that container went past the file's root, which has no binding, and raised: GoMAT reported
"'NoneType' object has no attribute '_splitkey'" while the caption had already been written to the file.
"""
import os
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

DATA = os.path.join(os.path.dirname(__file__), 'data.arxml')


class FileInfoSdgCaptionSuite(unittest.TestCase):
	"""Feature: the caption of a special data group of the file info comment is added and removed without error."""

	def setUp(self):
		LoadFile(DATA)
		self.sdg = autosar.fileInfoComment.sdg[0]

	def tearDown(self):
		unloadallfiles()

	def test_caption_added(self):
		"""The caption is created with a short name of its own, in the model and the file."""
		caption = self.sdg.editor().sdgCaption
		self.assertEqual(caption.model().shortName.val(), 'SdgCaption_0')
		self.assertIs(self.sdg.sdgCaption, caption.model())
		self.assertEqual(self.sdg._node().tostring(), b'<SDG GID="G"><SDG-CAPTION><SHORT-NAME>SdgCaption_0</SHORT-NAME></SDG-CAPTION></SDG>')

	def test_caption_removed(self):
		"""A caption the file holds is removed, from the model and the file."""
		sdg = autosar.fileInfoComment.sdg[1]
		self.assertEqual(sdg.sdgCaption.shortName.val(), 'Cap')
		del sdg.editor().sdgCaption
		self.assertFalse(sdg.sdgCaption)
		self.assertEqual(sdg._node().tostring(), b'<SDG GID="H"/>')


if __name__ == '__main__':
	unittest.main()
