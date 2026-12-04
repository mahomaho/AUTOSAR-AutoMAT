"""Mixed content suite: atpMixed / atpMixedString containers keep their children as one sequence in file order.

`children()` lists that sequence and indexes like a list, while indexing the container itself keeps the
single-container behaviour of every other container. A mixed container that several files contribute merges
when the files hold the same content and is rejected when they differ. `move` reorders a child inside its
mixed container, in every file that holds it.
"""
import os
import re
import shutil
import tempfile
import unittest

from AutoMAT import autosar, LoadFile, complexbase
from AutoMAT.files import unloadallfiles
from AutoMAT.support import ModelNone

HERE = os.path.dirname(__file__)
DATA1 = os.path.join(HERE, 'data1.xml')
DATA2 = os.path.join(HERE, 'data2.xml')
DATA3 = os.path.join(HERE, 'data3.xml')
TEXT = os.path.join(HERE, 'text.xml')
INVALID = os.path.join(HERE, 'invalid.xml')
SPACE = os.path.join(HERE, 'space.xml')
GROUPS = os.path.join(HERE, 'groups.xml')
UNEVEN = os.path.join(HERE, 'uneven.xml')
KEYS1 = os.path.join(HERE, 'keys1.xml')
KEYS2 = os.path.join(HERE, 'keys2.xml')
PLACE1 = os.path.join(HERE, 'place1.xml')
PLACE2 = os.path.join(HERE, 'place2.xml')


def _names(lst):
	return [c.shortName.val() for c in lst]


def _basenames(files):
	return sorted(os.path.basename(str(f)) for f in files)


def _xml_names(container):
	"""Short names of the element children of each xml copy of `container`, per file."""
	return {os.path.basename(n.base): [c.findtext_local('SHORT-NAME') for c in n.iterchildren()] for n in container._nodes()}


class FileOrderSuite(unittest.TestCase):
	"""Feature: the children of a mixed container are read in file order, by position or by name."""

	@classmethod
	def setUpClass(cls):
		unloadallfiles()
		LoadFile(DATA1)
		LoadFile(TEXT)
		cls.content = autosar.Hw.Ecu.G1.hwPinGroupContent

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	def test_children_are_in_file_order(self):
		"""HW-PIN and HW-PIN-GROUP children interleave in the order of the file."""
		self.assertEqual([(type(c).__name__, c.shortName.val()) for c in self.content.children()],
			[('HwPin', 'P1'), ('HwPinGroup', 'Sub'), ('HwPin', 'P2')])

	def test_children_index_by_position_and_name(self):
		"""The child list indexes by position (also from the end), by slice and by short name."""
		kids = self.content.children()
		self.assertEqual(len(kids), 3)
		self.assertEqual(kids[0].shortName.val(), 'P1')
		self.assertEqual(kids[-1].shortName.val(), 'P2')
		self.assertEqual(_names(kids[1:]), ['Sub', 'P2'])
		self.assertEqual(kids['Sub'].shortName.val(), 'Sub')

	def test_role_list_keeps_file_order(self):
		"""The list of one role holds that role's children in file order."""
		self.assertEqual(_names(self.content.hwPin), ['P1', 'P2'])

	def test_child_properties_read_through_the_children(self):
		"""Looping over the children and over a role list reads each child's own properties."""
		self.assertEqual([(type(c).__name__, c.shortName.val()) for c in self.content.children()],
			[('HwPin', 'P1'), ('HwPinGroup', 'Sub'), ('HwPin', 'P2')])
		self.assertEqual([p.pinNumber.val() for p in self.content.hwPin], [1, 2])
		self.assertEqual(self.content.children()[-1].pinNumber.val(), 2)

	def test_value_array_entries_read_one_by_one(self):
		"""Each entry of a value array reads its own value, in file order."""
		sv = autosar.Txt.C.valueSpec[0].swValueCont.swValuesPhys
		self.assertEqual([c.val() for c in sv.children()], [3, 1, 2])

	def test_container_itself_still_indexes_as_single(self):
		"""Indexing, len and iteration of the mixed container itself treat it as a single container, as for any container."""
		self.assertIs(self.content[0], self.content)
		self.assertEqual(len(self.content), 1)
		self.assertEqual(list(self.content), [self.content])

	def test_mixed_text_children_in_file_order(self):
		"""The inline elements of a mixed text are its children in file order, between the text pieces."""
		l2 = autosar.Txt.C.desc.l2[0]
		self.assertEqual([type(c).__name__ for c in l2.children()], ['Br', 'Superscript'])
		ms = list(l2.mixedstring())
		self.assertEqual([ms[0], ms[2], ms[4]], ['a', 'b', 'c'])

	def test_unnamed_child_path_indexes_within_its_role(self):
		"""An unnamed child of mixed content has a path indexed within its role, and that repr evaluates back to the child."""
		l2 = autosar.Txt.C.desc.l2[0]
		sup = l2.children()[1]
		self.assertEqual(repr(sup), 'autosar.Txt.C.desc.l2[0].sup[0]')
		self.assertIs(eval(repr(sup), {'autosar': autosar}), sup)

	def test_value_array_children_in_file_order(self):
		"""V and VF entries of a value array are children in file order, and val() follows that order."""
		sv = autosar.Txt.C.valueSpec[0].swValueCont.swValuesPhys
		self.assertEqual([type(c).__name__ for c in sv.children()], ['Numerical', 'NumericalValueVariationPoint', 'Numerical'])
		self.assertEqual(sv.val(), (3, 1, 2))


class MergeSuite(unittest.TestCase):
	"""Feature: a mixed container that two files contribute with the same content is one container held by both files."""

	@classmethod
	def setUpClass(cls):
		unloadallfiles()
		del complexbase._load_issues[:]
		LoadFile(DATA1)
		LoadFile(DATA2)
		cls.content = autosar.Hw.Ecu.G1.hwPinGroupContent

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	def test_same_content_merges_without_issue(self):
		"""Both files hold G1's content, it loads without any issue and both files' other groups are there."""
		self.assertEqual(complexbase.getLoadIssues(), [])
		self.assertEqual(_names(autosar.Hw.Ecu.hwPinGroup), ['G1', 'G3'])

	def test_children_appear_once(self):
		"""The children shared by both files appear once each, in file order."""
		self.assertEqual(_names(self.content.children()), ['P1', 'Sub', 'P2'])

	def test_container_and_children_list_both_files(self):
		"""The container and each child are held by both files."""
		self.assertEqual(_basenames(self.content.file()), ['data1.xml', 'data2.xml'])
		for child in self.content.children():
			self.assertEqual(_basenames(child.file()), ['data1.xml', 'data2.xml'], child.shortName.val())


class DifferentContentSuite(unittest.TestCase):
	"""Feature: mixed content that two files hold differently merges by the keys of its children, else child by child."""

	def setUp(self):
		unloadallfiles()
		del complexbase._load_issues[:]
		self.tmp = tempfile.mkdtemp()

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.tmp, ignore_errors=True)

	def test_named_children_merge_by_name(self):
		"""P1 Sub P2 and P1 Sub P3: the pins and groups are named, so the content merges to P1 Sub P2 P3 without issue."""
		LoadFile(DATA1)
		LoadFile(DATA3)
		self.assertEqual(complexbase.getLoadIssues(), [])
		self.assertEqual(_names(autosar.Hw.Ecu.G1.hwPinGroupContent.children()), ['P1', 'Sub', 'P2', 'P3'])

	def second(self, old, new):
		"""Load text.xml and a copy of it with the regular expression `old` replaced by `new`; returns the values and the load issues."""
		other = os.path.join(self.tmp, 'text2.xml')
		with open(TEXT, encoding='utf-8') as f:
			content, n = re.subn(old, new, f.read())
		assert n, old
		with open(other, 'w', encoding='utf-8') as f:
			f.write(content)
		LoadFile(TEXT)
		LoadFile(other)
		values = autosar.Txt.C.valueSpec[0].swValueCont.swValuesPhys
		return values, [(i.kind, os.path.basename(i.file), str(i.path)) for i in complexbase.getLoadIssues()]

	def test_layout_differs(self):
		"""Values have no key: the same values laid out on one line in the second file merge child by child, without issue, each listing both files."""
		values, issues = self.second(r'(?<=<SW-VALUES-PHYS>)\s+|(?<=</V>)\s+|(?<=</VF>)\s+', '')
		self.assertEqual(issues, [])
		self.assertEqual([child.val() for child in values.children()], [3, 1, 2])
		self.assertEqual([_basenames(child.file()) for child in values.children()], [['text.xml', 'text2.xml']] * 3)

	def test_different_value_is_reported(self):
		"""A value the second file holds otherwise is reported alone, as split_different_content naming that file, and the other values merge."""
		values, issues = self.second('<V>2</V>', '<V>9</V>')
		self.assertEqual(issues, [('split_different_content', 'text2.xml', '/Txt/C/valueSpec[0]/swValueCont/swValuesPhys/v[1]')])
		self.assertEqual([child.val() for child in values.children()], [3, 1])

	def test_other_children_are_reported(self):
		"""A second file holding another value as well is reported once, as split_different_content of the whole content, which is then left out."""
		values, issues = self.second('<V>2</V>', '<V>2</V><V>4</V>')
		self.assertEqual(list(values.children()), [])
		self.assertEqual(issues, [('split_different_content', 'text2.xml', '/Txt/C/valueSpec[0]/swValueCont/swValuesPhys')])


class PlaceMergeSuite(unittest.TestCase):
	"""Feature: mixed content without keys that two files hold differently merges child by child, each child as containers
	merge: a paragraph one file gives a variation point keeps its text and gets the variation point."""

	def setUp(self):
		unloadallfiles()
		del complexbase._load_issues[:]
		self.tmp = tempfile.mkdtemp()
		self.files = [os.path.join(self.tmp, name) for name in ('place1.xml', 'place2.xml')]
		for f, src in zip(self.files, (PLACE1, PLACE2)):
			shutil.copy(src, f)
			LoadFile(f)

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.tmp, ignore_errors=True)

	def test_children_merge(self):
		"""The introduction merges without issue: its paragraph and list are in both files, the variation point in the second only."""
		self.assertEqual(complexbase.getLoadIssues(), [])
		intro = autosar.Doc.introduction
		paragraph = intro.p[0]
		self.assertEqual([text.val() for text in paragraph.l1], ['Hello'])
		self.assertEqual(paragraph.variationPoint.shortLabel.val(), 'Vp')
		self.assertEqual(_basenames(paragraph.file()), ['place1.xml', 'place2.xml'])
		self.assertEqual(_basenames(intro.list[0].file()), ['place1.xml', 'place2.xml'])
		self.assertEqual(_basenames(paragraph.variationPoint.file()), ['place2.xml'])

	def test_merge_survives_save_and_reload(self):
		"""After an edit of the paragraph and a save both files load again to the same merged content."""
		autosar.Doc.introduction.p[0].l1[0].editor().set('Changed')
		autosar.editor().save()
		unloadallfiles()
		for f in self.files:
			LoadFile(f)
		self.assertEqual(complexbase.getLoadIssues(), [])
		paragraph = autosar.Doc.introduction.p[0]
		self.assertEqual([text.val() for text in paragraph.l1], ['Changed'])
		self.assertEqual(paragraph.variationPoint.shortLabel.val(), 'Vp')


class KeyMergeSuite(unittest.TestCase):
	"""Feature: mixed content merges by the keys of its children keeping the order of both files: a child only the
	second file holds goes, in key order, between the children both files hold that surround it there."""

	def setUp(self):
		unloadallfiles()
		del complexbase._load_issues[:]
		self.tmp = tempfile.mkdtemp()
		self.files = [os.path.join(self.tmp, name) for name in ('keys1.xml', 'keys2.xml')]
		for f, src in zip(self.files, (KEYS1, KEYS2)):
			shutil.copy(src, f)
			LoadFile(f)
		self.content = autosar.Keys.Ecu.G1.hwPinGroupContent

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.tmp, ignore_errors=True)

	def test_merge_keeps_both_orders(self):
		"""A C E G I and A X G H I merge to A C E X G H I, without issue."""
		self.assertEqual(complexbase.getLoadIssues(), [])
		self.assertEqual(_names(self.content.children()), ['A', 'C', 'E', 'X', 'G', 'H', 'I'])

	def test_each_file_keeps_its_children(self):
		"""Each file holds what it held, in its order, and a child shared by both lists both files."""
		self.assertEqual(_xml_names(self.content), {'keys1.xml': ['A', 'C', 'E', 'G', 'I'], 'keys2.xml': ['A', 'X', 'G', 'H', 'I']})
		self.assertEqual(_basenames(self.content.children()['G'].file()), ['keys1.xml', 'keys2.xml'])
		self.assertEqual(_basenames(self.content.children()['X'].file()), ['keys2.xml'])

	def test_move_reaches_the_files_holding_the_child(self):
		"""X moved first moves first in the file holding it; the other file stays as it was."""
		self.content.children()['X'].editor().move(self.content, 0)
		self.assertEqual(_names(self.content.children()), ['X', 'A', 'C', 'E', 'G', 'H', 'I'])
		self.assertEqual(_xml_names(self.content), {'keys1.xml': ['A', 'C', 'E', 'G', 'I'], 'keys2.xml': ['X', 'A', 'G', 'H', 'I']})

	def test_merge_survives_save_and_reload(self):
		"""After an edit and a save both files load again to the same merged order."""
		self.content.children()['E'].editor().move(self.content, 0)
		autosar.editor().save()
		unloadallfiles()
		for f in self.files:
			LoadFile(f)
		self.assertEqual(complexbase.getLoadIssues(), [])
		self.assertEqual(_names(autosar.Keys.Ecu.G1.hwPinGroupContent.children()), ['E', 'A', 'C', 'X', 'G', 'H', 'I'])


class MoveSuite(unittest.TestCase):
	"""Feature: move reorders a child inside its mixed container, in the model and in every file holding it."""

	def setUp(self):
		unloadallfiles()
		del complexbase._load_issues[:]
		self.tmp = tempfile.mkdtemp()
		for name in ('data1.xml', 'data2.xml', 'text.xml'):
			shutil.copy(os.path.join(HERE, name), self.tmp)
		self.f1 = os.path.join(self.tmp, 'data1.xml')
		self.f2 = os.path.join(self.tmp, 'data2.xml')

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.tmp, ignore_errors=True)

	def _reload(self, *files):
		unloadallfiles()
		for f in files:
			LoadFile(f)
		return autosar.Hw.Ecu.G1.hwPinGroupContent

	def test_move_to_front(self):
		"""Moving P2 to position 0 reorders the children, the role list and the xml."""
		LoadFile(self.f1)
		content = autosar.Hw.Ecu.G1.hwPinGroupContent
		self.assertEqual(_names(content.children()), ['P1', 'Sub', 'P2'])
		content.children()['P2'].editor().move(content, 0)
		self.assertEqual(_names(content.children()), ['P2', 'P1', 'Sub'])
		self.assertEqual(_names(content.hwPin), ['P2', 'P1'])
		self.assertEqual(_xml_names(content), {'data1.xml': ['P2', 'P1', 'Sub']})

	def test_move_to_end_without_index(self):
		"""Moving without an index puts the child last."""
		LoadFile(self.f1)
		content = autosar.Hw.Ecu.G1.hwPinGroupContent
		self.assertEqual(_names(content.children())[-1], 'P2')
		content.children()['P1'].editor().move(content)
		self.assertEqual(_names(content.children()), ['Sub', 'P2', 'P1'])

	def test_move_survives_save_and_reload(self):
		"""The new order is the file order after a save and a reload."""
		LoadFile(self.f1)
		content = autosar.Hw.Ecu.G1.hwPinGroupContent
		content.children()['Sub'].editor().move(content, 0)
		autosar.editor().save()
		content = self._reload(self.f1)
		self.assertEqual(_names(content.children()), ['Sub', 'P1', 'P2'])

	def test_move_in_merged_container_reorders_every_file(self):
		"""In a container held by two files the move reorders both, so they still merge after a reload."""
		LoadFile(self.f1)
		LoadFile(self.f2)
		content = autosar.Hw.Ecu.G1.hwPinGroupContent
		self.assertEqual(_basenames(content.file()), ['data1.xml', 'data2.xml'])
		content.children()['P2'].editor().move(content, 1)
		self.assertEqual(_xml_names(content), {'data1.xml': ['P1', 'P2', 'Sub'], 'data2.xml': ['P1', 'P2', 'Sub']})
		autosar.editor().save()
		content = self._reload(self.f1, self.f2)
		self.assertEqual(complexbase.getLoadIssues(), [])
		self.assertEqual(_names(content.children()), ['P1', 'P2', 'Sub'])

	def test_move_pinned_to_one_file_of_merged_container_is_refused(self):
		"""A move pinned to one of the files holding the container is refused and changes nothing."""
		LoadFile(self.f1)
		LoadFile(self.f2)
		content = autosar.Hw.Ecu.G1.hwPinGroupContent
		with self.assertRaises(AssertionError):
			content.children()['P2'].editor(file=self.f1).move(content, 0)
		self.assertEqual(_names(content.children()), ['P1', 'Sub', 'P2'])

	def test_move_to_another_parent_is_refused(self):
		"""Moving a child out of its mixed container is not supported and changes nothing."""
		LoadFile(self.f1)
		content = autosar.Hw.Ecu.G1.hwPinGroupContent
		with self.assertRaises(AssertionError):
			content.children()['P2'].editor().move(autosar.Hw.Ecu, 0)
		self.assertEqual(_names(content.children()), ['P1', 'Sub', 'P2'])

	def test_append_then_move_inserts_at_position(self):
		"""A child appended to a merged container lands in both files and can then be moved to a position."""
		LoadFile(self.f1)
		LoadFile(self.f2)
		content = autosar.Hw.Ecu.G1.hwPinGroupContent
		new = content.editor().hwPin.append()
		self.assertEqual(_basenames(new.model().file()), ['data1.xml', 'data2.xml'])
		new.shortName = 'P9'
		new.move(content, 1)
		self.assertEqual(_names(content.children()), ['P1', 'P9', 'Sub', 'P2'])
		autosar.editor().save()
		content = self._reload(self.f1, self.f2)
		self.assertEqual(complexbase.getLoadIssues(), [])
		self.assertEqual(_names(content.children()), ['P1', 'P9', 'Sub', 'P2'])

	def test_move_with_negative_index_counts_from_the_end(self):
		"""A negative index places the child like list.insert does: -1 is before the last child."""
		LoadFile(self.f1)
		content = autosar.Hw.Ecu.G1.hwPinGroupContent
		self.assertEqual(_names(content.children()), ['P1', 'Sub', 'P2'])
		content.children()['P1'].editor().move(content, -1)
		self.assertEqual(_names(content.children()), ['Sub', 'P1', 'P2'])
		self.assertEqual(_xml_names(content), {'data1.xml': ['Sub', 'P1', 'P2']})

	def test_move_in_mixed_text_keeps_the_text_after_the_element(self):
		"""Moving an inline element of a mixed text takes the text after it along."""
		LoadFile(os.path.join(self.tmp, 'text.xml'))
		l2 = autosar.Txt.C.desc.l2[0]
		self.assertEqual(l2._node().tostring(), b'<L-2 L="EN">a<BR/>b<SUP>2</SUP>c</L-2>')
		l2.children()[1].editor().move(l2, 0)
		self.assertEqual(l2._node().tostring(), b'<L-2 L="EN">a<SUP>2</SUP>c<BR/>b</L-2>')
		self.assertEqual([type(c).__name__ for c in l2.children()], ['Superscript', 'Br'])


class EditSuite(unittest.TestCase):
	"""Feature: editing, appending and deleting children of a mixed container held by two files changes both files alike."""

	def setUp(self):
		unloadallfiles()
		del complexbase._load_issues[:]
		self.tmp = tempfile.mkdtemp()
		for name in ('data1.xml', 'data2.xml'):
			shutil.copy(os.path.join(HERE, name), self.tmp)
		self.files = [os.path.join(self.tmp, name) for name in ('data1.xml', 'data2.xml')]
		for f in self.files:
			LoadFile(f)
		self.content = autosar.Hw.Ecu.G1.hwPinGroupContent

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.tmp, ignore_errors=True)

	def _reload(self):
		autosar.editor().save()
		unloadallfiles()
		del complexbase._load_issues[:]
		for f in self.files:
			LoadFile(f)
		self.assertEqual(complexbase.getLoadIssues(), [])
		return autosar.Hw.Ecu.G1.hwPinGroupContent

	def _pin_numbers(self, pin):
		return {os.path.basename(n.base): n.findtext_local('PIN-NUMBER') for n in pin._nodes()}

	def test_edit_of_a_child_reaches_every_file(self):
		"""Setting P1's pin number writes it into both files, which still merge after a reload."""
		p1 = self.content.children()['P1']
		self.assertEqual(self._pin_numbers(p1), {'data1.xml': '1', 'data2.xml': '1'})
		p1.editor().pinNumber = 9
		self.assertEqual(self._pin_numbers(p1), {'data1.xml': '9', 'data2.xml': '9'})
		content = self._reload()
		self.assertEqual(content.children()['P1'].pinNumber.val(), 9)

	def test_append_lands_last_in_every_file(self):
		"""An appended child is the last child of the model and of both files, and stays last after a reload."""
		self.assertEqual(_names(self.content.children()), ['P1', 'Sub', 'P2'])
		new = self.content.editor().hwPin.append()
		new.shortName = 'P4'
		self.assertEqual(_names(self.content.children()), ['P1', 'Sub', 'P2', 'P4'])
		self.assertEqual(_xml_names(self.content), {'data1.xml': ['P1', 'Sub', 'P2', 'P4'], 'data2.xml': ['P1', 'Sub', 'P2', 'P4']})
		self.assertEqual(_names(self._reload().children()), ['P1', 'Sub', 'P2', 'P4'])

	def test_delete_removes_the_child_from_every_file(self):
		"""Deleting Sub removes it from the model and from both files; the other children keep their order."""
		self.assertEqual(_basenames(self.content.children()['Sub'].file()), ['data1.xml', 'data2.xml'])
		self.content.children()['Sub'].editor().delete()
		self.assertEqual(_names(self.content.children()), ['P1', 'P2'])
		self.assertEqual(_xml_names(self.content), {'data1.xml': ['P1', 'P2'], 'data2.xml': ['P1', 'P2']})
		self.assertEqual(_names(self._reload().children()), ['P1', 'P2'])


class ValueArrayEditSuite(unittest.TestCase):
	"""Feature: entries of a value array are appended, edited and deleted in file order."""

	def setUp(self):
		unloadallfiles()
		self.tmp = tempfile.mkdtemp()
		shutil.copy(TEXT, self.tmp)
		self.file = os.path.join(self.tmp, 'text.xml')
		LoadFile(self.file)
		self.sv = autosar.Txt.C.valueSpec[0].swValueCont.swValuesPhys

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.tmp, ignore_errors=True)

	def _reloaded_values(self):
		autosar.editor().save()
		unloadallfiles()
		LoadFile(self.file)
		return autosar.Txt.C.valueSpec[0].swValueCont.swValuesPhys.val()

	def test_append_value_lands_last(self):
		"""An appended V with a value is the last entry, in the model and in the xml."""
		self.assertEqual(self.sv.val(), (3, 1, 2))
		self.sv.editor().v.append(5)
		self.assertEqual(self.sv.val(), (3, 1, 2, 5))
		self.assertEqual([c.tag.split('}')[1] for c in self.sv._node().iterchildren()], ['V', 'VF', 'V', 'V'])
		self.assertEqual(self._reloaded_values(), (3, 1, 2, 5))

	def test_edit_entry_keeps_its_place(self):
		"""Setting the second entry changes only that entry."""
		self.assertEqual(self.sv.children()[1].val(), 1)
		self.sv.children()[1].editor().set(8)
		self.assertEqual(self.sv.val(), (3, 8, 2))
		self.assertEqual(self._reloaded_values(), (3, 8, 2))

	def test_delete_entry_keeps_the_others_in_order(self):
		"""Deleting the first entry leaves the others in their order."""
		self.assertEqual(len(self.sv.children()), 3)
		self.sv.children()[0].editor().delete()
		self.assertEqual(self.sv.val(), (1, 2))
		self.assertEqual(self._reloaded_values(), (1, 2))


class InvalidChildSuite(unittest.TestCase):
	"""Feature: a child of mixed content that is dropped as invalid leaves the model as well as the xml."""

	def setUp(self):
		unloadallfiles()
		del complexbase._load_issues[:]

	def tearDown(self):
		unloadallfiles()

	def test_invalid_value_in_a_file_is_dropped_from_the_children(self):
		"""Of V 1, V abc, V 2 the invalid one is reported and gone from children(), xml and val(); the others keep their order."""
		LoadFile(INVALID)
		sv = autosar.Bad.C.valueSpec[0].swValueCont.swValuesPhys
		self.assertEqual([i.kind for i in complexbase.getLoadIssues()], ['invalid_value'])
		self.assertEqual([c._text() for c in sv.children()], ['1', '2'])
		self.assertEqual([c.text for c in sv._node().iterchildren()], ['1', '2'])
		self.assertEqual(sv.val(), (1, 2))

	def test_entry_created_without_a_valid_value_leaves_no_child(self):
		"""A V appended without a value is refused, as it cannot be empty: it leaves neither a child nor xml behind."""
		LoadFile(TEXT)
		sv = autosar.Txt.C.valueSpec[0].swValueCont.swValuesPhys
		self.assertEqual(len(sv.children()), 3)
		with self.assertRaises(ValueError):
			sv.editor().v.append()
		self.assertEqual(complexbase.getLoadIssues(), [])
		self.assertEqual(len(sv.children()), 3)
		self.assertEqual(len(list(sv._node().iterchildren())), 3)
		self.assertEqual(sv.val(), (3, 1, 2))



class TextSetSuite(unittest.TestCase):
	"""Feature: mixed text set as a whole is set in every file that holds it, and plain text replaces its markup."""

	def setUp(self):
		unloadallfiles()
		del complexbase._load_issues[:]
		self.tmp = tempfile.mkdtemp()
		# The same constant in two files: its description merges, as both hold the same text
		self.files = [os.path.join(self.tmp, name) for name in ('text1.xml', 'text2.xml')]
		for f in self.files:
			shutil.copy(TEXT, f)
			LoadFile(f)
		self.assertEqual(complexbase.getLoadIssues(), [])
		self.text = autosar.Txt.C.desc.l2[0]

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.tmp, ignore_errors=True)

	def _xml(self):
		return {os.path.basename(n.base): n.tostring().decode('utf-8') for n in self.text._nodes()}

	def _reload(self):
		autosar.editor().save()
		unloadallfiles()
		for f in self.files:
			LoadFile(f)
		self.assertEqual(complexbase.getLoadIssues(), [])
		return autosar.Txt.C.desc.l2[0]

	def test_markup_set_in_merged_text_reaches_every_file(self):
		"""New markup set without a file is written into both files, which still merge after a reload."""
		self.assertEqual(len(self._xml()), 2)
		self.text.editor().set('x<SUP>3</SUP>y')
		xml = self._xml()
		self.assertEqual(xml['text1.xml'], xml['text2.xml'])
		self.assertIn('x<SUP>3</SUP>y', xml['text1.xml'])
		self.assertEqual([type(c).__name__ for c in self._reload().children()], ['Superscript'])

	def test_plain_text_replaces_the_markup(self):
		"""Plain text set over text with markup leaves only that text, in both files."""
		self.assertEqual(len(self.text.children()), 2)
		self.text.editor().set('plain & simple')
		self.assertEqual(len(self.text.children()), 0)
		for xml in self._xml().values():
			self.assertIn('>plain &amp; simple</', xml)
			self.assertNotIn('SUP', xml)
		self.assertEqual(self._reload()._text(), 'plain & simple')

	def test_text_set_in_one_file_of_merged_text_is_refused(self):
		"""Setting the text in one of the two files would make them differ: it is refused and both keep the text."""
		before = self._xml()
		with self.assertRaises(AssertionError):
			self.text.editor(file=self.files[0]).set('x')
		self.assertEqual(self._xml(), before)


class XmlSpaceSuite(unittest.TestCase):
	"""Feature: the xml:space attribute of a text reads and writes as xml:space."""

	def setUp(self):
		unloadallfiles()
		self.tmp = tempfile.mkdtemp()
		self.file = os.path.join(self.tmp, 'space.xml')
		shutil.copy(SPACE, self.file)
		LoadFile(self.file)
		self.text = autosar.Sp.adminData.usedLanguages.l10[0]

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.tmp, ignore_errors=True)

	def test_xml_space_is_read(self):
		"""The attribute in the file is the text's xmlSpace, one of the schema's XmlSpaceEnum."""
		self.assertEqual(self.text.xmlSpace.name, 'default')

	def test_other_xml_space_refused(self):
		"""A value the schema does not list is refused and the attribute stays."""
		with self.assertRaises(Exception):
			self.text.editor().xmlSpace = 'text'
		self.assertEqual(self.text.xmlSpace.name, 'default')

	def test_xml_space_is_written_qualified(self):
		"""Setting xmlSpace replaces the xml:space attribute and adds no unqualified space attribute."""
		self.text.editor().xmlSpace = 'preserve'
		xml = self.text._node().tostring().decode('utf-8')
		self.assertIn('xml:space="preserve"', xml)
		self.assertNotIn(' space=', xml)



class ValueGroupSuite(unittest.TestCase):
	"""Feature: a value group is ordered mixed content too: its label first, then its values in file order."""

	def setUp(self):
		unloadallfiles()
		del complexbase._load_issues[:]
		self.tmp = tempfile.mkdtemp()
		self.file = os.path.join(self.tmp, 'groups.xml')
		shutil.copy(GROUPS, self.file)
		LoadFile(self.file)
		self.values = autosar.Grp.C.valueSpec[0].swValueCont.swValuesPhys

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.tmp, ignore_errors=True)

	def _roles(self, mixed):
		return [c.binding().name() for c in mixed.children()]

	def test_group_children_in_file_order(self):
		"""A group lists its label and values as one sequence in file order, and its label reads as the label."""
		group = self.values.vg[0]
		self.assertEqual(self._roles(group), ['label', 'v', 'vtf'])
		self.assertEqual(group.label.l4[0]._text(), 'row 1')

	def test_values_read_through_groups_and_vtf(self):
		"""The array reads its groups as rows and a VTF as its own VF: nothing is reported or dropped."""
		self.assertEqual(complexbase.getLoadIssues(), [])
		self.assertEqual(self.values.val(), ((1, 2), (3, 4)))

	def test_label_created_goes_first(self):
		"""A label added to a group that has values goes before them, in the model and in the file."""
		group = self.values.editor().vg.append()
		group.v.append(7)
		group.label.l4.append()
		group = self.values.vg[2]
		self.assertEqual(self._roles(group), ['label', 'v'])
		self.assertEqual([n.tag.split('}')[1] for n in group._node().iterchildren()], ['LABEL', 'V'])
		self.assertIsNot(group.label, ModelNone)

	def test_nothing_moves_before_the_label(self):
		"""A value moved before the label is refused, and the order stays."""
		group = self.values.vg[0]
		with self.assertRaises(AssertionError):
			group.children()[2].editor().move(group, 0)
		self.assertEqual(self._roles(group), ['label', 'v', 'vtf'])

	def test_label_deleted_from_both(self):
		"""A deleted label is gone from the sequence and as the label."""
		group = self.values.vg[0]
		group.label.editor().delete()
		self.assertEqual(self._roles(group), ['v', 'vtf'])
		self.assertIs(group.label, ModelNone)


class UnevenValuesSuite(unittest.TestCase):
	"""Feature: values the schema allows but that are not one array, as a group among single values, are kept."""

	def setUp(self):
		unloadallfiles()
		del complexbase._load_issues[:]

	def tearDown(self):
		unloadallfiles()

	def test_uneven_values_are_kept_and_reported(self):
		"""V, VG of two V, V: kept in file order with a warning, where they were dropped before."""
		LoadFile(UNEVEN)
		values = autosar.Uneven.C.valueSpec[0].swValueCont.swValuesPhys
		self.assertEqual([i.kind for i in complexbase.getLoadIssues()], ['unreadable_values'])
		self.assertEqual([c.binding().name() for c in values.children()], ['v', 'vg', 'v'])
		self.assertEqual([n.tag.split('}')[1] for n in values._node().iterchildren()], ['V', 'VG', 'V'])

	def test_vtf_with_both_values_is_kept(self):
		"""A VTF holding a VF and a VT, which the schema allows, keeps its array, with a warning, where the whole array was dropped."""
		tmp = tempfile.mkdtemp()
		try:
			path = os.path.join(tmp, 'vtf.xml')
			text = re.sub(r'<VG>.*</VG>', '<VTF><VF>2</VF><VT>x</VT></VTF>', open(UNEVEN, encoding='utf-8').read(), flags=re.S)
			self.assertIn('<VTF>', text)
			open(path, 'w', encoding='utf-8').write(text)
			LoadFile(path)
			values = autosar.Uneven.C.valueSpec[0].swValueCont.swValuesPhys
			self.assertEqual([i.kind for i in complexbase.getLoadIssues()], ['unreadable_values'])
			self.assertEqual([c.binding().name() for c in values.children()], ['v', 'vtf', 'v'])
		finally:
			unloadallfiles()
			shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
	unittest.main()
