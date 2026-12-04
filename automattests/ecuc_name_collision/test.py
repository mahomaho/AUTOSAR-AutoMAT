"""Creating an ECUC child whose shortName is taken by a sibling of a
DIFFERENT definition is refused with a message naming both definitions
-- e.g. a swapped gateway mapping asking for a PduRSrcPdu under a name
the import already gave a PduRDestPdu."""
import os
import shutil
import tempfile
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

_ARXML = ('<?xml version="1.0" encoding="utf-8"?>\n'
	'<AUTOSAR xmlns="http://autosar.org/schema/r4.0">'
	'<AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME><ELEMENTS>'
	'<ECUC-MODULE-DEF><SHORT-NAME>Def</SHORT-NAME><CONTAINERS>'
	'<ECUC-PARAM-CONF-CONTAINER-DEF><SHORT-NAME>SrcPdu</SHORT-NAME>'
	'<UPPER-MULTIPLICITY-INFINITE>true</UPPER-MULTIPLICITY-INFINITE>'
	'</ECUC-PARAM-CONF-CONTAINER-DEF>'
	'<ECUC-PARAM-CONF-CONTAINER-DEF><SHORT-NAME>DestPdu</SHORT-NAME>'
	'<UPPER-MULTIPLICITY-INFINITE>true</UPPER-MULTIPLICITY-INFINITE>'
	'</ECUC-PARAM-CONF-CONTAINER-DEF>'
	'</CONTAINERS></ECUC-MODULE-DEF>'
	'<ECUC-MODULE-DEF><SHORT-NAME>Def2</SHORT-NAME><CONTAINERS>'
	'<ECUC-PARAM-CONF-CONTAINER-DEF><SHORT-NAME>RoutingPaths</SHORT-NAME>'
	'<SUB-CONTAINERS>'
	'<ECUC-PARAM-CONF-CONTAINER-DEF><SHORT-NAME>SrcPdu</SHORT-NAME>'
	'<UPPER-MULTIPLICITY-INFINITE>true</UPPER-MULTIPLICITY-INFINITE>'
	'</ECUC-PARAM-CONF-CONTAINER-DEF>'
	'<ECUC-PARAM-CONF-CONTAINER-DEF><SHORT-NAME>DestPdu</SHORT-NAME>'
	'<UPPER-MULTIPLICITY-INFINITE>true</UPPER-MULTIPLICITY-INFINITE>'
	'</ECUC-PARAM-CONF-CONTAINER-DEF>'
	'</SUB-CONTAINERS>'
	'</ECUC-PARAM-CONF-CONTAINER-DEF>'
	'</CONTAINERS></ECUC-MODULE-DEF>'
	'<ECUC-MODULE-CONFIGURATION-VALUES><SHORT-NAME>Cfg</SHORT-NAME>'
	'<DEFINITION-REF DEST="ECUC-MODULE-DEF">/P/Def</DEFINITION-REF><CONTAINERS>'
	'<ECUC-CONTAINER-VALUE><SHORT-NAME>trigger_tx</SHORT-NAME>'
	'<DEFINITION-REF DEST="ECUC-PARAM-CONF-CONTAINER-DEF">/P/Def/DestPdu</DEFINITION-REF>'
	'</ECUC-CONTAINER-VALUE>'
	'</CONTAINERS></ECUC-MODULE-CONFIGURATION-VALUES>'
	'<ECUC-MODULE-CONFIGURATION-VALUES><SHORT-NAME>Cfg2</SHORT-NAME>'
	'<DEFINITION-REF DEST="ECUC-MODULE-DEF">/P/Def2</DEFINITION-REF><CONTAINERS>'
	'<ECUC-CONTAINER-VALUE><SHORT-NAME>RoutingPaths_0</SHORT-NAME>'
	'<DEFINITION-REF DEST="ECUC-PARAM-CONF-CONTAINER-DEF">/P/Def2/RoutingPaths</DEFINITION-REF>'
	'<SUB-CONTAINERS>'
	'<ECUC-CONTAINER-VALUE><SHORT-NAME>trigger_tx</SHORT-NAME>'
	'<DEFINITION-REF DEST="ECUC-PARAM-CONF-CONTAINER-DEF">/P/Def2/RoutingPaths/DestPdu</DEFINITION-REF>'
	'</ECUC-CONTAINER-VALUE>'
	'</SUB-CONTAINERS></ECUC-CONTAINER-VALUE>'
	'</CONTAINERS></ECUC-MODULE-CONFIGURATION-VALUES>'
	'</ELEMENTS></AR-PACKAGE></AR-PACKAGES></AUTOSAR>\n')


class EcucNameCollisionSuite(unittest.TestCase):

	def setUp(self):
		self.dir = tempfile.mkdtemp()
		path = os.path.join(self.dir, 'a.arxml')
		with open(path, 'w', encoding='utf-8') as f:
			f.write(_ARXML)
		LoadFile(path)

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.dir, ignore_errors=True)

	def test_module_level_collision_names_both_definitions(self):
		cfg = autosar.P.Cfg
		with self.assertRaisesRegex(AssertionError,
				r"already has a child named 'trigger_tx' with definition /P/Def/DestPdu; "
				r"cannot create a /P/Def/SrcPdu child"):
			cfg.editor().SrcPdu['trigger_tx']

	def test_subcontainer_collision_names_both_definitions(self):
		paths = autosar.P.Cfg2.RoutingPaths_0
		with self.assertRaisesRegex(AssertionError,
				r"already has a child named 'trigger_tx' with definition /P/Def2/RoutingPaths/DestPdu; "
				r"cannot create a /P/Def2/RoutingPaths/SrcPdu child"):
			paths.editor().SrcPdu['trigger_tx']

	def test_find_or_create_still_finds_same_definition(self):
		cfg = autosar.P.Cfg
		found = cfg.editor().DestPdu['trigger_tx']
		self.assertEqual(str(found.model()), '/P/Cfg/trigger_tx')
		created = cfg.editor().SrcPdu['trigger_rx']
		self.assertEqual(str(created.model()), '/P/Cfg/trigger_rx')


if __name__ == '__main__':
	unittest.main()
