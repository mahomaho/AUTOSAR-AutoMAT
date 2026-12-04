"""CanPhysicalChannel follows the AUTOSAR meta-model, like swDataDefProps.

In the meta-model, CommunicationCluster aggregates PhysicalChannel directly
(mmt.qualifiedName="CommunicationCluster.physicalChannel"); the
CAN-CLUSTER-VARIANTS/CAN-CLUSTER-CONDITIONAL nesting in the XML is schema
plumbing injected for atpVariation. AutoMAT presents the meta-model view --
the same walk-up treatment the swDataDefProps parameters get:

  - channels read directly below the cluster (`cluster.physicalChannel`),
  - channels are created through a CanCluster editor (materialising the
    VARIANTS/CONDITIONAL plumbing in the XML on demand),
  - `channel.parent()` is the CanCluster, not the conditional.

These contracts are backwards compatible: they hold on pre-refactor AutoMAT
(which flattened the wrapper entirely).
"""
import os
import tempfile
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

_HDR = ('<?xml version="1.0" encoding="utf-8"?>\n'
        '<AUTOSAR xmlns="http://autosar.org/schema/r4.0">\n')


def _write(text):
	fd, path = tempfile.mkstemp(suffix='.arxml')
	os.close(fd)
	with open(path, 'w', encoding='utf-8') as f:
		f.write(text)
	return path


class CanPhysicalChannelMetaModelSuite(unittest.TestCase):

	def setUp(self):
		self.path = _write(_HDR +
			'<AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME><ELEMENTS>'
			'<CAN-CLUSTER><SHORT-NAME>Cluster</SHORT-NAME>'
			'<CAN-CLUSTER-VARIANTS><CAN-CLUSTER-CONDITIONAL>'
			'<BAUDRATE>500000</BAUDRATE>'
			'<PHYSICAL-CHANNELS>'
			'<CAN-PHYSICAL-CHANNEL><SHORT-NAME>Chnl</SHORT-NAME></CAN-PHYSICAL-CHANNEL>'
			'</PHYSICAL-CHANNELS>'
			'</CAN-CLUSTER-CONDITIONAL></CAN-CLUSTER-VARIANTS>'
			'</CAN-CLUSTER>'
			'</ELEMENTS></AR-PACKAGE></AR-PACKAGES>\n</AUTOSAR>\n')
		LoadFile(self.path)
		self.cluster = autosar.P.Cluster

	def tearDown(self):
		unloadallfiles()
		os.unlink(self.path)

	def test_channels_located_below_cluster(self):
		# Meta-model view: the channels read directly off the cluster.
		self.assertEqual([c.shortName.val() for c in self.cluster.physicalChannel],
				['Chnl'])
		# Named access and path also address the channel below the cluster.
		chnl = self.cluster.physicalChannel['Chnl']
		self.assertEqual(str(chnl), '/P/Cluster/Chnl')

	def test_add_channel_with_cluster_editor(self):
		# physicalChannel is a union of the channel subtypes -- appends are
		# type-selected, same as on pre-refactor AutoMAT.
		self.cluster.editor().physicalChannel.CanPhysicalChannel.append('Chnl2')
		self.assertEqual(sorted(c.shortName.val() for c in self.cluster.physicalChannel),
				['Chnl', 'Chnl2'])
		self.assertEqual(str(self.cluster.physicalChannel['Chnl2']), '/P/Cluster/Chnl2')

	def test_parent_of_channel_is_cluster(self):
		chnl = self.cluster.physicalChannel['Chnl']
		self.assertIs(chnl.parent(), self.cluster)
		# Also for an editor-created channel.
		self.cluster.editor().physicalChannel.CanPhysicalChannel.append('Chnl2')
		self.assertIs(self.cluster.physicalChannel['Chnl2'].parent(), self.cluster)

	def test_editor_created_channel_lands_in_conditional_xml(self):
		# The meta-model API must still produce schema-correct XML: a channel
		# created on a FRESH cluster (no variants yet) materialises the
		# CAN-CLUSTER-VARIANTS/CAN-CLUSTER-CONDITIONAL plumbing around it.
		# (Pins the new implementation; the pre-refactor editor is not
		# guaranteed to have nested this correctly.)
		pkg = autosar.editor().arPackage['P']
		c2 = pkg.element.CanCluster['Cluster2']
		c2.physicalChannel.CanPhysicalChannel.append('Ch')
		xml = autosar.P.Cluster2._node().tostring()
		self.assertIn(b'<CAN-CLUSTER-VARIANTS>', xml)
		self.assertIn(b'<CAN-CLUSTER-CONDITIONAL>', xml)
		self.assertIn(b'<CAN-PHYSICAL-CHANNEL>', xml)
		self.assertEqual(str(autosar.P.Cluster2.physicalChannel['Ch']), '/P/Cluster2/Ch')


if __name__ == '__main__':
	unittest.main()
