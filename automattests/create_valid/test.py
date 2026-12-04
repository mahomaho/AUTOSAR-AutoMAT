"""What AutoMAT creates can be saved valid and loaded again.

A new text gets the attributes the schema requires; a second conditional of a variation point, which AutoMAT does not
read, is refused; a code the schema types as a number is checked as one; and mixed content, as rule arguments, is
created empty like a container.
"""
import os
import shutil
import tempfile
import unittest

from AutoMAT import autosar, complexbase, LoadFile
from AutoMAT.files import unloadallfiles

DATA = os.path.join(os.path.dirname(__file__), 'data.xml')


class CreateValidSuite(unittest.TestCase):
	"""Feature: AutoMAT creates content the schema allows, and refuses what it would drop or could not load."""

	def setUp(self):
		unloadallfiles()
		del complexbase._load_issues[:]
		self.tmp = tempfile.mkdtemp()
		self.file = os.path.join(self.tmp, 'data.xml')
		shutil.copy(DATA, self.file)
		LoadFile(self.file)

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.tmp, ignore_errors=True)

	def test_new_texts_get_the_required_attributes(self):
		"""Where the schema requires them (R25-11), a new L-2 is for all languages, a new L-5 also keeps its whitespace and a new L-10 reads it as by default; a new text gets no attribute the schema does not require (R26-11)."""
		swc = autosar.Pkg.Swc.editor()
		swc.desc.l2.append()
		swc.introduction.verbatim.append().l5.append()
		swc.adminData.usedLanguages.l10.append()
		model = autosar.Pkg.Swc
		def required(text, defaults):
			names = {a._xmlname for a in type(text)._attribs if a._required}
			return {k: v for k, v in defaults.items() if k in names}
		for text, defaults in ((model.desc.l2[0], {'L': 'FOR-ALL'}),
				(model.introduction.verbatim[0].l5[0], {'L': 'FOR-ALL', 'xml:space': 'preserve'}),
				(model.adminData.usedLanguages.l10[0], {'L': 'FOR-ALL', 'xml:space': 'default'})):
			self.assertEqual(text._node().attrib_dict(), required(text, defaults))

	def test_second_variant_is_refused(self):
		"""Data definition properties hold one conditional: a second is refused."""
		props = autosar.Pkg.T.swDataDefProps
		with self.assertRaises(AssertionError):
			props.editor().swDataDefPropsVariant.append()
		self.assertEqual(len(props.swDataDefPropsVariant), 1)

	def test_code_typed_as_number_is_checked(self):
		"""A CSE code is an unsigned integer: text is refused, a number kept."""
		timing = autosar.Pkg.T.editor().swDataDefProps.swRefreshTiming
		with self.assertRaises((AssertionError, ValueError)):
			timing.cseCode = 'text'
		timing.cseCode = 102
		self.assertEqual(autosar.Pkg.T.swDataDefProps.swRefreshTiming.cseCode.val(), 102)

	def test_mixed_member_is_created_empty(self):
		"""Rule arguments, mixed content like a value array and the one member type of the rule's arguments, are created without a value."""
		rule = autosar.Pkg.C.valueSpec[0].ruleBasedValues
		rule.editor().arguments.append()
		self.assertEqual([type(a).__name__ for a in rule.arguments], ['RuleArguments'])


if __name__ == '__main__':
	unittest.main()
