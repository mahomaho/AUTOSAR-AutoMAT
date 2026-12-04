"""Complementing a walked-up variant child into another file.

A CanPhysicalChannel reads directly below its CanCluster (the meta-model
view, see `cluster_metamodel`), but in the XML it is stored under the
CAN-CLUSTER-VARIANTS/CAN-CLUSTER-CONDITIONAL plumbing. When content below such
a channel is written into a file that does not hold the channel yet, the
channel's shell has to be complemented into that file through the same
plumbing. It used to be appended straight under CAN-CLUSTER: schema-invalid,
so `_sortxml` dropped the whole subtree on save and the new content was lost
without a word.

The second half covers a PduTriggering's I-PDU-PORT-REFS. Without a split key
(R25-11) the loader requires every contributing file to hold the same members,
so appending through a file that does not already hold the list cannot produce
a loadable result and is refused, like an ordered list. From R26-11 on the list
is split by its references, so such an append adds the reference to that file.

`cluster.xml` holds the cluster, one channel with one frame and one PDU
triggering; `other.xml` holds an unrelated package so a second loaded file
exists to write into.
"""
import os
import shutil
import tempfile
import unittest

from AutoMAT import autosar, LoadFile, complexbase
from AutoMAT.files import unloadallfiles

HERE = os.path.dirname(__file__)


def _basename(p):
	return os.path.basename(str(p))


def _files_of(obj):
	return sorted(_basename(f) for f in obj.file())


def _ancestors(node):
	"""Local tag names from `node` up to the document root."""
	out = []
	while node is not None:
		out.append(node.local_name)
		node = node.getparent()
	return out


class ComplementVariantSuite(unittest.TestCase):
	"""Both files are copied to a temp dir per test so saves can be inspected."""

	def setUp(self):
		self.tmp = tempfile.mkdtemp()
		self.cluster = os.path.join(self.tmp, 'cluster.xml').replace(os.sep, '/')
		self.other = os.path.join(self.tmp, 'other.xml').replace(os.sep, '/')
		shutil.copy(os.path.join(HERE, 'cluster.xml'), self.cluster)
		shutil.copy(os.path.join(HERE, 'other.xml'), self.other)
		complexbase.clearLoadIssues()
		LoadFile(self.cluster)
		LoadFile(self.other)
		self.assertEqual(complexbase.getLoadIssues(), [])

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.tmp, ignore_errors=True)

	def _reload(self):
		autosar.editor().save()
		unloadallfiles()
		complexbase.clearLoadIssues()
		LoadFile(self.cluster)
		LoadFile(self.other)
		self.assertEqual(complexbase.getLoadIssues(), [])

	def _channel(self):
		return autosar.Comm.Net.physicalChannel['Ch']

	# ---- child of a walked-up channel, pinned to the other file --------

	def test_pinned_pdu_triggering_is_stored_under_the_conditional(self):
		"""The channel shell in the other file sits below VARIANTS/CONDITIONAL."""
		autosar.editor(file=self.other).Comm.Net.physicalChannel['Ch'].pduTriggering['PT_New']
		new = self._channel().pduTriggering['PT_New']
		self.assertEqual(_files_of(new), ['other.xml'])
		node = next(n for n in new._nodes() if _basename(n.base) == 'other.xml')
		self.assertEqual(
			_ancestors(node),
			['PDU-TRIGGERING', 'PDU-TRIGGERINGS', 'CAN-PHYSICAL-CHANNEL', 'PHYSICAL-CHANNELS',
			 'CAN-CLUSTER-CONDITIONAL', 'CAN-CLUSTER-VARIANTS', 'CAN-CLUSTER', 'ELEMENTS',
			 'AR-PACKAGE', 'AR-PACKAGES', 'AUTOSAR'])

	def test_pinned_pdu_triggering_survives_save_and_reload(self):
		autosar.editor(file=self.other).Comm.Net.physicalChannel['Ch'].pduTriggering['PT_New']
		with open(self.cluster, encoding='utf-8') as f:
			before = f.read()
		self._reload()
		self.assertEqual(complexbase.getLoadIssues(), [])
		self.assertTrue(self._channel().pduTriggering['PT_New'])
		self.assertEqual(_files_of(self._channel().pduTriggering['PT_New']), ['other.xml'])
		with open(self.cluster, encoding='utf-8') as f:
			self.assertEqual(f.read(), before, 'the source file is not touched')

	def test_the_complemented_shell_copies_nothing_from_the_source_file(self):
		"""The conditional and the channel are splittable: the other file gets
		empty shells, not a copy of the frame triggering held in cluster.xml."""
		autosar.editor(file=self.other).Comm.Net.physicalChannel['Ch'].pduTriggering['PT_New']
		self.assertEqual(_files_of(self._channel().frameTriggering['FT_Msg']), ['cluster.xml'])
		self.assertEqual(_files_of(self._channel().pduTriggering['PT_Msg']), ['cluster.xml'])
		channel_node = next(n for n in self._channel()._nodes() if _basename(n.base) == 'other.xml')
		self.assertIsNone(channel_node.find_local('FRAME-TRIGGERINGS'))

	def test_a_same_value_copy_into_another_file_marks_that_file_modified(self):
		"""Setting the value a property already has, pinned to a file that lacks it, adds a copy there;
		the file has new content and must be flagged, or save() skips it as clean."""
		from AutoMAT import files as fileH

		autosar.editor(file=self.other).Comm.Net.baudrate = 500000
		fileH.clearmodified(fileH.get(self.other))
		self.assertFalse(fileH.get(self.other).modified())
		autosar.editor(file=self.cluster).Comm.Net.baudrate = 500000
		self.assertEqual(_files_of(autosar.Comm.Net.baudrate), ['cluster.xml', 'other.xml'])
		self.assertTrue(fileH.get(self.cluster).modified(), 'the copy is new content in cluster.xml')

	def test_pinned_hoisted_property_still_lands_under_the_conditional(self):
		"""The `_createchild` route (a new BAUDRATE) keeps working."""
		autosar.editor(file=self.other).Comm.Net.baudrate = 500000
		self.assertEqual(_files_of(autosar.Comm.Net.baudrate), ['other.xml'])
		node = next(iter(autosar.Comm.Net.baudrate._nodes()))
		self.assertEqual(_ancestors(node)[:3], ['BAUDRATE', 'CAN-CLUSTER-CONDITIONAL', 'CAN-CLUSTER-VARIANTS'])

	# ---- the conditional shells are one variant across files -----------

	def test_a_pinned_hoisted_property_is_still_read_after_save_and_reload(self):
		"""other.xml gets a conditional holding only BAUDRATE, cluster.xml's holds the channel.
		On reload they are fragments of the one variant, not two variants told apart by their values."""
		autosar.editor(file=self.other).Comm.Net.baudrate = 500000
		self._reload()
		self.assertEqual(complexbase.getLoadIssues(), [])
		self.assertEqual(len(autosar.Comm.Net.canClusterVariant), 1)
		self.assertEqual(autosar.Comm.Net.baudrate.val(), 500000)
		self.assertEqual(_files_of(autosar.Comm.Net.baudrate), ['other.xml'])
		self.assertEqual(_files_of(self._channel()), ['cluster.xml'])

	def test_a_same_value_copy_is_one_property_in_both_files_after_reload(self):
		autosar.editor(file=self.other).Comm.Net.baudrate = 500000
		autosar.editor(file=self.cluster).Comm.Net.baudrate = 500000
		self._reload()
		self.assertEqual(complexbase.getLoadIssues(), [])
		self.assertEqual(len(autosar.Comm.Net.canClusterVariant), 1)
		self.assertEqual(_files_of(autosar.Comm.Net.baudrate), ['cluster.xml', 'other.xml'])

	def test_shells_that_disagree_on_a_value_report_the_conflict(self):
		"""Two files whose conditionals hold different BAUDRATEs are one variant with
		conflicting content: the standard split rule reports it instead of keeping a second variant."""
		autosar.editor(file=self.cluster).Comm.Net.baudrate = 500000
		autosar.editor().save()
		unloadallfiles()
		complexbase.clearLoadIssues()
		conflict = os.path.join(self.tmp, 'conflict.xml').replace(os.sep, '/')
		shutil.copy(os.path.join(HERE, 'conflict.xml'), conflict)
		LoadFile(self.cluster)
		LoadFile(conflict)
		self.assertEqual(len(autosar.Comm.Net.canClusterVariant), 1)
		self.assertIn('split_different_content', [i.kind for i in complexbase.getLoadIssues()])

	# ---- collection without a split key, held in one file ---------------

	def test_pinned_append_to_a_collection_held_elsewhere(self):
		"""Refused for a list without a split key; a split list gets the reference in the pinned file."""
		pt = self._channel().pduTriggering['PT_Msg']
		if not pt.iPduPort._element._splitkey:
			with self.assertRaises(AssertionError) as ctx:
				autosar.editor(file=self.other).Comm.Net.physicalChannel['Ch'].pduTriggering['PT_Msg'].iPduPort.append(
					autosar.Sys.ECU.Conn.PP_B)
			self.assertIn('cannot be split across files', str(ctx.exception))
			self.assertEqual(len(pt.iPduPort), 1)
			self.assertEqual(_files_of(pt.iPduPort[0]), ['cluster.xml'])
			return
		autosar.editor(file=self.other).Comm.Net.physicalChannel['Ch'].pduTriggering['PT_Msg'].iPduPort.append(autosar.Sys.ECU.Conn.PP_B)
		pt = self._channel().pduTriggering['PT_Msg']
		self.assertEqual({str(r.ref()): _files_of(r) for r in pt.iPduPort}, {'/Sys/ECU/Conn/PP_A': ['cluster.xml'], '/Sys/ECU/Conn/PP_B': ['other.xml']})
		self._reload()
		self.assertEqual(complexbase.getLoadIssues(), [])
		pt = self._channel().pduTriggering['PT_Msg']
		self.assertEqual(sorted(str(r.ref()) for r in pt.iPduPort), ['/Sys/ECU/Conn/PP_A', '/Sys/ECU/Conn/PP_B'])

	def test_append_from_the_file_holding_the_collection_is_allowed(self):
		autosar.editor(file=self.cluster).Comm.Net.physicalChannel['Ch'].pduTriggering['PT_Msg'].iPduPort.append(
			autosar.Sys.ECU.Conn.PP_B)
		pt = self._channel().pduTriggering['PT_Msg']
		self.assertEqual([str(r.ref()) for r in pt.iPduPort], ['/Sys/ECU/Conn/PP_A', '/Sys/ECU/Conn/PP_B'])
		self._reload()
		self.assertEqual(complexbase.getLoadIssues(), [])
		pt = self._channel().pduTriggering['PT_Msg']
		self.assertEqual([str(r.ref()) for r in pt.iPduPort], ['/Sys/ECU/Conn/PP_A', '/Sys/ECU/Conn/PP_B'])

	def test_unpinned_append_writes_where_the_collection_lives(self):
		autosar.editor().Comm.Net.physicalChannel['Ch'].pduTriggering['PT_Msg'].iPduPort.append(autosar.Sys.ECU.Conn.PP_B)
		pt = self._channel().pduTriggering['PT_Msg']
		self.assertEqual(len(pt.iPduPort), 2)
		self.assertEqual(_files_of(pt.iPduPort[1]), ['cluster.xml'])


class MirroredCollectionSuite(unittest.TestCase):
	"""`mirror.xml` repeats PT_Msg and its I-PDU-PORT-REFS exactly, so the list is
	held identically by two files. Growing it through one of them would leave
	the copies with different lengths; growing it unpinned keeps them equal."""

	def setUp(self):
		self.tmp = tempfile.mkdtemp()
		self.cluster = os.path.join(self.tmp, 'cluster.xml').replace(os.sep, '/')
		self.mirror = os.path.join(self.tmp, 'mirror.xml').replace(os.sep, '/')
		shutil.copy(os.path.join(HERE, 'cluster.xml'), self.cluster)
		shutil.copy(os.path.join(HERE, 'mirror.xml'), self.mirror)
		complexbase.clearLoadIssues()
		LoadFile(self.cluster)
		LoadFile(self.mirror)
		self.assertEqual(complexbase.getLoadIssues(), [])

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.tmp, ignore_errors=True)

	def _pt(self):
		return autosar.Comm.Net.physicalChannel['Ch'].pduTriggering['PT_Msg']

	def test_precondition_the_list_is_held_by_both_files(self):
		self.assertEqual(_files_of(self._pt().iPduPort[0]), ['cluster.xml', 'mirror.xml'])

	def test_pinned_append_to_a_mirrored_collection(self):
		"""Without a split key, pinned to one of the two files the copies would end up with different lengths, so it is refused; a split list takes the reference in that file only."""
		if self._pt().iPduPort._element._splitkey:
			autosar.editor(file=self.cluster).Comm.Net.physicalChannel['Ch'].pduTriggering['PT_Msg'].iPduPort.append(autosar.Sys.ECU.Conn.PP_B)
			self.assertEqual({str(r.ref()): _files_of(r) for r in self._pt().iPduPort}, {'/Sys/ECU/Conn/PP_A': ['cluster.xml', 'mirror.xml'], '/Sys/ECU/Conn/PP_B': ['cluster.xml']})
			return
		with self.assertRaises(AssertionError):
			autosar.editor(file=self.cluster).Comm.Net.physicalChannel['Ch'].pduTriggering['PT_Msg'].iPduPort.append(
				autosar.Sys.ECU.Conn.PP_B)
		self.assertEqual(len(self._pt().iPduPort), 1)
		self.assertEqual(_files_of(self._pt().iPduPort[0]), ['cluster.xml', 'mirror.xml'])
