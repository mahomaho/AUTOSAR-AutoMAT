"""Scripts written for AutoMAT before 1.0 keep working with its names of references.

AutoMAT before 1.0 named the reference of a ...RefConditional after its target type, as in
`implementedEntry.append().BswModuleEntry = entry`, which generator helpers still write. The reference is now named in
lower camel case (`bswModuleEntry`); the old name reads, writes and deletes the same reference.
"""
import os
import shutil
import tempfile
import unittest

from AutoMAT import autosar, LoadFile
from AutoMAT.files import unloadallfiles

_ARXML = '''<?xml version="1.0" encoding="utf-8"?>
<AUTOSAR xmlns="http://autosar.org/schema/r4.0">
  <AR-PACKAGES>
    <AR-PACKAGE>
      <SHORT-NAME>P</SHORT-NAME>
      <ELEMENTS>
        <BSW-MODULE-ENTRY><SHORT-NAME>E1</SHORT-NAME></BSW-MODULE-ENTRY>
        <BSW-MODULE-ENTRY><SHORT-NAME>E2</SHORT-NAME></BSW-MODULE-ENTRY>
        <BSW-MODULE-DESCRIPTION>
          <SHORT-NAME>Desc</SHORT-NAME>
          <IMPLEMENTED-ENTRYS>
            <BSW-MODULE-ENTRY-REF-CONDITIONAL>
              <BSW-MODULE-ENTRY-REF DEST="BSW-MODULE-ENTRY">/P/E1</BSW-MODULE-ENTRY-REF>
            </BSW-MODULE-ENTRY-REF-CONDITIONAL>
          </IMPLEMENTED-ENTRYS>
        </BSW-MODULE-DESCRIPTION>
      </ELEMENTS>
    </AR-PACKAGE>
  </AR-PACKAGES>
</AUTOSAR>
'''


class OldReferenceNameSuite(unittest.TestCase):
	"""Feature: the reference of a ...RefConditional answers to the name of its target type too."""

	def setUp(self):
		self.dir = tempfile.mkdtemp()
		self.path = os.path.join(self.dir, 'desc.arxml')
		with open(self.path, 'w', encoding='utf-8') as f:
			f.write(_ARXML)
		LoadFile(self.path)

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.dir, ignore_errors=True)

	def test_old_name_reads_the_reference(self):
		entry = autosar.P.Desc.implementedEntry[0]
		self.assertIs(entry.BswModuleEntry.ref(), autosar.P.E1)
		self.assertIs(entry.BswModuleEntry.ref(), entry.bswModuleEntry.ref())

	def test_old_name_writes_the_reference(self):
		"""The way generator helpers add an implemented entry."""
		autosar.editor().P.Desc.implementedEntry.append().BswModuleEntry = autosar.P.E2
		self.assertEqual([e.bswModuleEntry.ref() for e in autosar.P.Desc.implementedEntry], [autosar.P.E1, autosar.P.E2])

	def test_old_name_deletes_the_reference(self):
		del autosar.editor().P.Desc.implementedEntry[0].BswModuleEntry
		self.assertFalse(autosar.P.Desc.implementedEntry[0].bswModuleEntry)

	def test_unknown_name_still_fails(self):
		with self.assertRaises(AttributeError):
			autosar.P.Desc.implementedEntry[0].NoSuchEntry


if __name__ == '__main__':
	unittest.main()
