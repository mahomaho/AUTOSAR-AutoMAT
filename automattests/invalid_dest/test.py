"""Invalid DEST suite: a reference whose DEST names no AUTOSAR class it may point to, or that points to a kind of item it may not.

Tools write such values (DiagImport's DIAGNOSTIC-CUSTOM-SERVICE-INSTANCE-CLASS). AutoMAT keeps the reference and
its DEST as written, reports an `invalid_dest` load issue, and reads the DEST as ModelNone instead of raising.
`kindProblem()` says what is wrong with such a reference, and `validate()` returns it as a Warning.
"""
import os
import unittest

from AutoMAT import autosar, LoadFile, complexbase, Error, Warning
from AutoMAT.files import unloadallfiles
from AutoMAT.support import ModelNone

DATA = os.path.join(os.path.dirname(__file__), 'data.xml')


class InvalidDestSuite(unittest.TestCase):
	"""Feature: an unknown DEST is reported on load and reads as absent; the reference itself still works."""

	@classmethod
	def setUpClass(cls):
		del complexbase._load_issues[:]
		LoadFile(DATA)
		cls.bad = autosar.DestPkg.If.Bad.type
		cls.good = autosar.DestPkg.If.Good.type

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	def test_unknown_dest_reads_as_absent(self):
		"""Reading DEST, directly or through getattr with a default, gives ModelNone and raises nothing."""
		self.assertIs(self.bad.DEST, ModelNone)
		self.assertIs(getattr(self.bad, 'DEST', None), ModelNone)

	def test_valid_dest_is_unchanged(self):
		"""A known DEST still reads as its enum literal."""
		self.assertEqual(str(self.good.DEST), 'IMPLEMENTATION_DATA_TYPE')

	def test_reference_still_resolves(self):
		"""The path is kept, so the reference resolves to its target despite the DEST."""
		self.assertIs(self.bad.ref(), autosar.DestPkg.T)

	def test_dest_is_kept_as_written(self):
		"""The XML keeps the DEST, so a save writes the file unchanged."""
		self.assertEqual(self.bad._node().attr_get('DEST'), 'NOT-AN-AUTOSAR-CLASS')

	def test_invalid_dest_is_reported(self):
		"""Only the bad reference is reported, as an invalid_dest issue naming its file and line."""
		issues = [i for i in complexbase._load_issues if i.kind == 'invalid_dest']
		self.assertEqual([(i.path, os.path.basename(i.file), i.line) for i in issues], [('/DestPkg/If/Bad/type', 'data.xml', 12)])


class ReferenceKindSuite(unittest.TestCase):
	"""Feature: a resolved reference to a kind of item it may not point to is a validation warning naming target and allowed kinds."""

	@classmethod
	def setUpClass(cls):
		del complexbase._load_issues[:]
		LoadFile(DATA)
		cls.refs = {name: getattr(autosar.DestPkg.If, name).type for name in ('Bad', 'Good', 'ToInterface', 'OtherDest')}

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	def test_target_of_a_disallowed_kind(self):
		"""The target's kind and the allowed kinds are named."""
		problem = self.refs['ToInterface'].kindProblem()
		self.assertTrue(problem.startswith('Wrong kind of item: If is a SenderReceiverInterface; this reference may only point to one of '), problem)
		self.assertIn('ImplementationDataType', problem)

	def test_invalid_dest_on_an_allowed_target(self):
		self.assertEqual(self.refs['Bad'].kindProblem(),
			'Invalid DEST: NOT-AN-AUTOSAR-CLASS is not a kind this reference may point to; T is an ImplementationDataType.')

	def test_dest_naming_another_kind_than_the_target(self):
		self.assertEqual(self.refs['OtherDest'].kindProblem(),
			'Wrong DEST: it names an ApplicationPrimitiveDataType, but T is an ImplementationDataType.')

	def test_matching_reference_has_no_problem_and_validates(self):
		self.assertIsNone(self.refs['Good'].kindProblem())
		self.assertIsNone(self.refs['Good'].validate())

	def test_validate_returns_the_problem_as_a_warning(self):
		finding = self.refs['ToInterface'].validate()
		self.assertIsInstance(finding, Warning)
		self.assertEqual(str(finding), self.refs['ToInterface'].kindProblem())

	def test_dangling_reference_stays_an_error(self):
		"""A target that is not loaded has no kind problem; validate() returns an Error, not a warning."""
		ref = autosar.DestPkg.If.Dangling.type
		self.assertIsNone(ref.kindProblem())
		finding = ref.validate()
		self.assertIsInstance(finding, Error)
		self.assertEqual(str(finding), 'Referred model (/DestPkg/Missing) not loaded')
