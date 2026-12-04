"""ECUC values without DEFINITION-REF, complemented by a second file.

A generated ECUC values file may carry module configuration values and
container values WITHOUT their DEFINITION-REF; a second file with the same
shortName skeleton supplies the definitions and split-merges into the same
model. Three contracts:

  1. Loading the def-less file first and the defs file second yields a
     complete model: the parameter values from the first file are present
     and reachable through the definition-driven API.
  2. Same result when the files are loaded in the opposite order.
  3. The merge complements the missing DEFINITION-REFs into the def-less
     file's XML (marking it modified), so saving that file persists them --
     a later load of that file alone is complete.
"""
import os
import shutil
import tempfile
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT import files as fileH
from AutoMAT.files import unloadallfiles

DATA_NODEFS = os.path.join(os.path.dirname(__file__), 'data_values_nodefs.tarxml')
DATA_DEFS = os.path.join(os.path.dirname(__file__), 'data_defs.tarxml')


class EcucMissingDefinitionSuite(unittest.TestCase):

	def tearDown(self):
		unloadallfiles()

	def _assert_model_complete(self, nodefs_name='data_values_nodefs.tarxml'):
		"""The merged model: one EcucCfg spanning both files, definition
		resolved, and the parameter value from the def-less file loaded and
		reachable through the definition-driven aggregation API."""
		cfg = autosar.EcucPkg.EcucCfg
		self.assertEqual(sorted(os.path.basename(str(f)) for f in cfg.file()),
				sorted([nodefs_name, 'data_defs.tarxml']))
		self.assertIs(cfg.definition.ref(), autosar.EcucPkg.EcucDef)
		cont = cfg.MyCont
		self.assertIs(cont.definition.ref(), autosar.EcucPkg.EcucDef.MyCont)
		# The child parameter value from the def-less file is loaded ...
		self.assertEqual([int(pv.value.val()) for pv in cont.parameterValue], [5])
		# ... and reachable via its definition (aggregation access).
		self.assertEqual(int(cont.Count.val()), 5)

	def test_nodefs_first_merges(self):
		LoadFile(DATA_NODEFS)
		LoadFile(DATA_DEFS)
		self._assert_model_complete()

	def test_defs_first_merges(self):
		LoadFile(DATA_DEFS)
		LoadFile(DATA_NODEFS)
		self._assert_model_complete()

	def test_save_adds_missing_definitions(self):
		# Work on a temp copy -- the save must not rewrite the checked-in data.
		tmpdir = tempfile.mkdtemp()
		self.addCleanup(shutil.rmtree, tmpdir, ignore_errors=True)
		nodefs = os.path.join(tmpdir, 'nodefs.arxml')
		shutil.copyfile(DATA_NODEFS, nodefs)

		LoadFile(nodefs)
		LoadFile(DATA_DEFS)
		self._assert_model_complete(nodefs_name='nodefs.arxml')
		# The merge complemented the DEFINITION-REFs into the def-less file's
		# tree, so that file is now modified and a save persists them.
		self.assertTrue(fileH.get(nodefs).modified(),
				'merging the definitions must mark the def-less file modified')
		autosar.editor().save()
		content = open(nodefs, encoding='utf-8').read()
		self.assertIn('<DEFINITION-REF DEST="ECUC-MODULE-DEF">/EcucPkg/EcucDef</DEFINITION-REF>',
				content, 'module DEFINITION-REF was not added to the saved file')
		self.assertIn('<DEFINITION-REF DEST="ECUC-PARAM-CONF-CONTAINER-DEF">/EcucPkg/EcucDef/MyCont</DEFINITION-REF>',
				content, 'container DEFINITION-REF was not added to the saved file')
		self.assertIn('<VALUE>5</VALUE>', content)

		# The saved file is now self-contained: a fresh load of it alone
		# carries the definition refs.
		unloadallfiles()
		LoadFile(nodefs)
		self.assertEqual(autosar.EcucPkg.EcucCfg.definition.val(), '/EcucPkg/EcucDef')
		self.assertEqual(autosar.EcucPkg.EcucCfg.container['MyCont'].definition.val(),
				'/EcucPkg/EcucDef/MyCont')


if __name__ == '__main__':
	unittest.main()
