"""Cross-file merge of atpVariation conditionals.

Variation wrappers (canClusterVariant and friends) are keyed by identity
(VARIATION-POINT/SHORT-LABEL), not by their content fields: two files
that contribute complementary content to the same UNLABELED variant --
one carries the baudrate, the other only the channels -- must merge into
ONE conditional. Distinctly LABELED conditionals stay separate variants.
"""
import os
import shutil
import tempfile
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

_HDR = ('<?xml version="1.0" encoding="utf-8"?>\n'
	'<AUTOSAR xmlns="http://autosar.org/schema/r4.0">'
	'<AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME><ELEMENTS>')
_FTR = '</ELEMENTS></AR-PACKAGE></AR-PACKAGES></AUTOSAR>\n'

def _cluster(*conditionals):
	return (_HDR + '<CAN-CLUSTER><SHORT-NAME>Network_a</SHORT-NAME>'
		'<CAN-CLUSTER-VARIANTS>' + ''.join(conditionals) +
		'</CAN-CLUSTER-VARIANTS></CAN-CLUSTER>' + _FTR)

def _conditional(channel, baudrate=None, label=None):
	return ('<CAN-CLUSTER-CONDITIONAL>'
		+ (f'<BAUDRATE>{baudrate}</BAUDRATE>' if baudrate else '')
		+ '<PHYSICAL-CHANNELS><CAN-PHYSICAL-CHANNEL>'
		+ f'<SHORT-NAME>{channel}</SHORT-NAME>'
		+ '</CAN-PHYSICAL-CHANNEL></PHYSICAL-CHANNELS>'
		+ (f'<VARIATION-POINT><SHORT-LABEL>{label}</SHORT-LABEL></VARIATION-POINT>' if label else '')
		+ '</CAN-CLUSTER-CONDITIONAL>')


class VariantMergeSuite(unittest.TestCase):

	def setUp(self):
		self.dir = tempfile.mkdtemp()

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.dir, ignore_errors=True)

	def _write(self, name, content):
		path = os.path.join(self.dir, name)
		with open(path, 'w', encoding='utf-8') as f:
			f.write(content)
		return path

	def test_complementary_files_merge_to_one_variant(self):
		# network.arxml carries the full conditional, gw.arxml only its
		# channel view of the same (unlabeled) variant.
		self._write('network.arxml', _cluster(_conditional('Ch_net', baudrate=500000)))
		gw = self._write('gw.arxml', _cluster(_conditional('Ch_gw')))
		LoadFile(os.path.join(self.dir, 'network.arxml'))
		LoadFile(gw)
		cluster = autosar.P.Network_a
		self.assertEqual(len(cluster.canClusterVariant), 1,
			'complementary conditionals must merge into one variant')
		self.assertEqual(sorted(os.path.basename(str(f)) for f in cluster.canClusterVariant[0].file()),
			['gw.arxml', 'network.arxml'])
		# Walk-up access through the single variant, content united.
		self.assertEqual(int(cluster.baudrate.val()), 500000)
		self.assertEqual(sorted(ch.shortName.val() for ch in cluster.physicalChannel),
			['Ch_gw', 'Ch_net'])

	def test_labeled_conditionals_stay_separate(self):
		# Content in a second variant asserts at mount (walk-up bindings
		# support one variant), so the labeled conditionals carry only
		# their variation points -- the keying is what this test pins.
		def bare(label):
			return ('<CAN-CLUSTER-CONDITIONAL><VARIATION-POINT>'
				f'<SHORT-LABEL>{label}</SHORT-LABEL>'
				'</VARIATION-POINT></CAN-CLUSTER-CONDITIONAL>')
		self._write('a.arxml', _cluster(bare('VariantA')))
		self._write('b.arxml', _cluster(bare('VariantB')))
		LoadFile(os.path.join(self.dir, 'a.arxml'))
		LoadFile(os.path.join(self.dir, 'b.arxml'))
		self.assertEqual(len(autosar.P.Network_a.canClusterVariant), 2,
			'distinct variation-point labels are distinct variants')

	def test_merged_variant_edit_and_save_round_trip(self):
		self._write('network.arxml', _cluster(_conditional('Ch_net', baudrate=500000)))
		gw = self._write('gw.arxml', _cluster(_conditional('Ch_gw')))
		LoadFile(os.path.join(self.dir, 'network.arxml'))
		LoadFile(gw)
		autosar.P.Network_a.editor().baudrate = 250000
		autosar.editor().save()
		unloadallfiles()
		LoadFile(os.path.join(self.dir, 'network.arxml'))
		LoadFile(gw)
		cluster = autosar.P.Network_a
		self.assertEqual(len(cluster.canClusterVariant), 1,
			'the merged variant must still merge after an edit + save')
		self.assertEqual(int(cluster.baudrate.val()), 250000)


if __name__ == '__main__':
	unittest.main()
