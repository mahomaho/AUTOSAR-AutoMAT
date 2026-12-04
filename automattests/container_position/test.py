"""Container position suite: the character offset pugixml records for a container in one of its files, read and re-pointed.

`SrIf` is contributed by both data files at different offsets, `OnlyInFile1` and `Second` only by data1.xml,
both as APPLICATION-PRIMITIVE-DATA-TYPE. The expected offsets are found in the file text itself: pugixml
records an element at its tag name, one character after the opening `<`.
"""
import os
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

DATA1 = os.path.join(os.path.dirname(__file__), 'data1.xml')
DATA2 = os.path.join(os.path.dirname(__file__), 'data2.xml')
NO_POSITION = -1
APDT = 'APPLICATION-PRIMITIVE-DATA-TYPE'
SRIF = 'SENDER-RECEIVER-INTERFACE'


def _tag_offsets(path, tag):
	"""Offsets of the tag name of every `<tag>` start tag in the file, in file order."""
	with open(path, 'rb') as f:
		content = f.read()
	start_tag = f'<{tag}>'.encode()
	offsets = []
	index = content.find(start_tag)
	while index >= 0:
		offsets.append(index + 1)
		index = content.find(start_tag, index + 1)
	return offsets


def _file_size(path):
	return os.path.getsize(path)


class ContainerPositionSuite(unittest.TestCase):
	"""Each test reloads both files so position changes do not leak between tests."""

	def setUp(self):
		LoadFile(DATA1)
		LoadFile(DATA2)

	def tearDown(self):
		unloadallfiles()

	def test_split_container_reports_its_offset_in_each_file(self):
		container = autosar.PosPkg.SrIf
		expected1 = _tag_offsets(DATA1, SRIF)[0]
		expected2 = _tag_offsets(DATA2, SRIF)[0]
		# The two files place the interface at different offsets, so a wrong file pick cannot pass
		self.assertNotEqual(expected1, expected2)
		self.assertEqual(container._get_position(DATA1), expected1)
		self.assertEqual(container._get_position(DATA2), expected2)

	def test_container_absent_from_file_has_no_position(self):
		container = autosar.PosPkg.OnlyInFile1
		self.assertEqual(container._get_position(DATA1), _tag_offsets(DATA1, APDT)[0])
		self.assertEqual(container._get_position(DATA2), NO_POSITION)

	def test_container_created_after_load_has_no_position(self):
		self.assertNotIn('Created', autosar.PosPkg.element.shortName.val())
		created = autosar.PosPkg.editor(file=DATA1).element.ApplicationPrimitiveDataType.append()
		created.shortName = 'Created'
		self.assertIn('Created', autosar.PosPkg.element.shortName.val())
		self.assertEqual(created.model()._get_position(DATA1), NO_POSITION)

	def test_set_position_moves_the_offset_to_the_same_tag_name(self):
		first_offset, second_offset = _tag_offsets(DATA1, APDT)
		first, second = autosar.PosPkg.OnlyInFile1, autosar.PosPkg.Second
		self.assertEqual(first._get_position(DATA1), first_offset)
		self.assertEqual(second._get_position(DATA1), second_offset)
		# Swap the two same-tag siblings, so no offset is left on two nodes
		first._set_position(second_offset, DATA1)
		second._set_position(first_offset, DATA1)
		self.assertEqual(first._get_position(DATA1), second_offset)
		self.assertEqual(second._get_position(DATA1), first_offset)
		# The name is read from the new offset, so the containers keep their tag and short-name
		self.assertEqual(first._node().local_name, APDT)
		self.assertEqual(second._node().local_name, APDT)
		self.assertEqual(autosar.PosPkg.OnlyInFile1.shortName.val(), 'OnlyInFile1')
		self.assertEqual(autosar.PosPkg.Second.shortName.val(), 'Second')

	def test_set_position_refuses_an_offset_holding_another_tag_name(self):
		container = autosar.PosPkg.SrIf
		own_offset = _tag_offsets(DATA1, SRIF)[0]
		with self.assertRaises(ValueError):
			container._set_position(_tag_offsets(DATA1, APDT)[0], DATA1)
		self.assertEqual(container._get_position(DATA1), own_offset)
		self.assertEqual(container._node().local_name, SRIF)

	def test_set_position_refuses_an_offset_outside_the_file(self):
		container = autosar.PosPkg.SrIf
		own_offset = _tag_offsets(DATA1, SRIF)[0]
		with self.assertRaises(ValueError):
			container._set_position(-1, DATA1)
		with self.assertRaises(ValueError):
			container._set_position(_file_size(DATA1), DATA1)
		self.assertEqual(container._get_position(DATA1), own_offset)

	def test_set_position_refuses_a_file_without_the_container(self):
		container = autosar.PosPkg.OnlyInFile1
		with self.assertRaises(ValueError):
			container._set_position(_tag_offsets(DATA2, SRIF)[0], DATA2)
		self.assertEqual(container._get_position(DATA2), NO_POSITION)


if __name__ == '__main__':
	unittest.main()
