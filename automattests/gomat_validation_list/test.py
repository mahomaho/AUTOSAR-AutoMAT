"""GoMAT's validation list finds the target of each of its rows again.

The list keeps a row as a text and evaluates the text every time the row is used, so that a reload or a
delete leaves no dead object behind. The text has to lead back to the very thing the validation run
reported: for an aggregation that is the aggregation, not the value it holds, whatever the aggregation is
called and also after a reload that changed what stands beside it in its definition.

The code under test is extracted LIVE from GoMAT.py (ast), so this suite pins the shipped code without
building GoMAT's window; the Qt side of the list is a stand-in.
"""
import ast
import bisect
import os
import re
import shutil
import tempfile
import unittest

from AutoMAT import autosar, autosar_r4p0, complexbase, LoadFile
from AutoMAT.files import unloadallfiles

_GOMAT = os.path.join(os.path.dirname(__file__), '..', '..', 'GoMAT.py')
DATA = os.path.join(os.path.dirname(__file__), 'data.xml')
_FUNCTIONS = ('_evalRepr', '_reprOf')
_METHODS = ('__init__', 'addErrors', 'target', 'rowCount', 'dropUnder', '_dropTarget')


class _RowsStandIn:
	"""What ValidationErrorModel uses of its Qt base class to keep its rows."""

	def __init__(self, parent=None):
		pass

	def beginInsertRows(self, parent, first, last):
		pass

	def endInsertRows(self):
		pass

	def beginRemoveRows(self, parent, first, last):
		pass

	def endRemoveRows(self):
		pass


def _extract():
	"""The code of the functions under test and of ValidationErrorModel, cut down to the methods that keep its rows."""
	with open(_GOMAT, encoding='utf-8') as source:
		tree = ast.parse(source.read())
	nodes = []
	for node in tree.body:
		if isinstance(node, ast.FunctionDef) and node.name in _FUNCTIONS:
			nodes.append(node)
		elif isinstance(node, ast.ClassDef) and node.name == 'ValidationErrorModel':
			node.bases = [ast.Name(id='_RowsStandIn', ctx=ast.Load())]
			node.body = [n for n in node.body if isinstance(n, ast.FunctionDef) and n.name in _METHODS]
			nodes.append(node)
	return compile(ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[])), _GOMAT, 'exec')


class _ListCase(unittest.TestCase):
	"""A validation list of its own for every test, as `rows`."""

	@classmethod
	def setUpClass(cls):
		cls.code = _extract()

	def setUp(self):
		self.ns = {'autosar': autosar, 'complexbase': complexbase, 'bisect': bisect, 'QModelIndex': lambda: None, '_RowsStandIn': _RowsStandIn}
		exec(self.code, self.ns)
		self.rows = self.ns['ValidationErrorModel']()

	def assertSameAggregation(self, found, aggregation):
		"""Aggregations are made anew on every access, so the same one is the same kind of aggregation, of the same parent, by the same name."""
		self.assertIs(type(found), type(aggregation))
		self.assertIs(found.parent(), aggregation.parent())
		self.assertEqual(found.name(), aggregation.name())


class ValidationListTargetSuite(_ListCase):
	"""Feature: every row of the validation list leads back to what the validation run reported, also when that is an aggregation of at most one value."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		LoadFile(DATA)
		cls.general = autosar.ListPkg.Cfg.General
		cls.uint8 = autosar.ListPkg.uint8

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	def _listed(self, target):
		"""What a list with `target` as its only row gives back for that row."""
		rows = self.ns['ValidationErrorModel']()
		rows.addErrors([target])
		return rows.target(0)

	@staticmethod
	def _named(aggregations, name):
		"""The aggregation called `name`, looked up the way that works for any name."""
		return next(aggregation for aggregation in aggregations if aggregation.name() == name)

	def _aggregations(self, cont, seen):
		"""Every aggregation of `cont` and of all it holds, the BSW ones of a configuration included."""
		if id(cont) in seen:
			return
		seen.add(id(cont))
		lists = [cont.aggregations()]
		if isinstance(cont, (autosar_r4p0.EcucModuleConfigurationValues, autosar_r4p0.Group.EcucContainerValue)):
			lists.append(cont.ecucAggregations())
		for aggregations in lists:
			for aggregation in aggregations:
				yield aggregation
				for child in aggregation:
					if isinstance(child, complexbase.ContainerBase):
						yield from self._aggregations(child, seen)

	# ---- an aggregation of at most one value -----------------------------

	def test_empty_parameter_aggregation_is_found_again(self):
		"""Needed is mandatory and not configured: this is the row of its 'multiplicity low'."""
		needed = self.general.ecucAggregations().Needed
		self.assertEqual(len(needed), 0)
		self.assertSameAggregation(self._listed(needed), needed)

	def test_empty_schema_aggregation_is_found_again(self):
		"""The annotation has no ANNOTATION-TEXT."""
		annotationText = self.uint8.annotation[0].aggregations().annotationText
		self.assertEqual(len(annotationText), 0)
		self.assertSameAggregation(self._listed(annotationText), annotationText)

	def test_aggregation_that_holds_a_value_is_found_again_and_not_its_value(self):
		count = self.general.ecucAggregations().Count
		self.assertEqual(len(count), 1)
		self.assertSameAggregation(self._listed(count), count)

	def test_aggregation_and_its_value_get_a_row_each(self):
		count = self.general.ecucAggregations().Count
		self.rows.addErrors([count, count[0]])
		self.assertEqual(self.rows.rowCount(), 2)
		found = [self.rows.target(row) for row in range(2)]
		self.assertEqual(sum(1 for target in found if target is count[0]), 1)
		self.assertEqual(sum(1 for target in found if isinstance(target, complexbase.Aggregation)), 1)

	def test_aggregation_named_as_a_method_of_the_list_of_aggregations_is_found_again(self):
		"""`aggregations().index` and `ecucAggregations().index` are methods of those lists, not the aggregations called index."""
		count = self.general.ecucAggregations().Count
		for aggregations in (count[0].aggregations(), self.general.ecucAggregations()):
			self.assertNotIsInstance(aggregations.index, complexbase.Aggregation)
			index = self._named(aggregations, 'index')
			self.assertSameAggregation(self._listed(index), index)

	def test_every_aggregation_in_the_model_is_found_again(self):
		checked = 0
		for aggregation in self._aggregations(autosar, set()):
			with self.subTest(aggregation=repr(aggregation)):
				self.assertSameAggregation(self._listed(aggregation), aggregation)
			checked += 1
		self.assertGreater(checked, 100)

	# ---- what was found again before -------------------------------------

	def test_list_aggregations_are_found_again(self):
		items = self.general.ecucAggregations().Items
		annotations = self.uint8.aggregations().annotation
		self.assertSameAggregation(self._listed(items), items)
		self.assertSameAggregation(self._listed(annotations), annotations)

	def test_containers_and_values_are_found_again(self):
		count = self.general.ecucAggregations().Count
		for target in (self.general, count[0], self.uint8, self.uint8.annotation[0]):
			self.assertIs(self._listed(target), target)

	def test_target_already_listed_gets_no_second_row(self):
		needed = self.general.ecucAggregations().Needed
		self.rows.addErrors([needed])
		self.rows.addErrors([self.general.ecucAggregations().Needed])
		self.assertEqual(self.rows.rowCount(), 1)

	# ---- rows that go away -------------------------------------------------

	def test_rows_of_the_aggregations_of_a_deleted_container_are_dropped_with_it(self):
		count = self.general.ecucAggregations().Count
		kept = self.uint8.annotation[0].aggregations().annotationText
		self.rows.addErrors([self.general, count, count[0], self.general.ecucAggregations().Needed, kept])
		self.rows.dropUnder(self.general)
		self.assertEqual(self.rows.rowCount(), 1)
		self.assertSameAggregation(self.rows.target(0), kept)

	def test_deleted_list_aggregation_takes_its_own_row_and_those_of_what_it_holds(self):
		annotations = self.uint8.aggregations().annotation
		annotation = self.uint8.annotation[0]
		kept = self.general.ecucAggregations().Needed
		self.rows.addErrors([annotations, annotation, annotation.aggregations().annotationText, kept])
		self.rows._msgcache.update(dict.fromkeys(self.rows._errors, 'shown'))
		self.rows.dropUnder(annotations)
		self.assertEqual(self.rows.rowCount(), 1)
		self.assertSameAggregation(self.rows.target(0), kept)
		self.assertEqual(list(self.rows._msgcache), list(self.rows._errors))

	def test_deleted_aggregation_of_one_value_takes_its_own_row_and_that_of_its_value(self):
		count = self.general.ecucAggregations().Count
		kept = self.general.ecucAggregations().Needed
		self.rows.addErrors([count, count[0], kept])
		self.rows.dropUnder(count)
		self.assertEqual(self.rows.rowCount(), 1)
		self.assertSameAggregation(self.rows.target(0), kept)

	def test_aggregation_of_what_is_no_longer_there_gives_no_target(self):
		needed = self.general.ecucAggregations().Needed
		self.rows.addErrors([needed])
		self.rows._errors[0] = self.rows._errors[0].replace('.General.', '.Gone.')
		self.assertIsNone(self.rows.target(0))


class ValidationListReloadSuite(_ListCase):
	"""Feature: a row of the validation list leads back to its aggregation also after the model was loaded again with a changed definition."""

	def setUp(self):
		super().setUp()
		self.dir = tempfile.mkdtemp()
		self.path = os.path.join(self.dir, 'data.xml')
		with open(DATA, encoding='utf-8') as source:
			self.arxml = source.read()

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.dir, ignore_errors=True)

	def _load(self, arxml):
		"""Load `arxml` in place of what is loaded, as the reload of a changed file does."""
		unloadallfiles()
		with open(self.path, 'w', encoding='utf-8') as target:
			target.write(arxml)
		LoadFile(self.path)

	@staticmethod
	def _withoutParameter(arxml, name):
		"""`arxml` without the definition of the parameter `name` and without the value configured for it."""
		arxml, definitions = re.subn(rf'<ECUC-INTEGER-PARAM-DEF>\s*<SHORT-NAME>{name}</SHORT-NAME>.*?</ECUC-INTEGER-PARAM-DEF>', '', arxml, flags=re.S)
		assert definitions == 1, name
		return re.sub(rf'<ECUC-NUMERICAL-PARAM-VALUE>\s*<DEFINITION-REF [^>]*>[^<]*/{name}</DEFINITION-REF>.*?</ECUC-NUMERICAL-PARAM-VALUE>', '', arxml, flags=re.S)

	@staticmethod
	def _places():
		"""The names of the aggregations of General, in the order its definition gives them."""
		return [aggregation.name() for aggregation in autosar.ListPkg.Cfg.General.ecucAggregations()]

	def test_aggregation_is_found_again_after_its_definition_lost_a_sibling(self):
		"""Needed keeps its 'multiplicity low', and so its row, when Count, which stands before it, leaves the definition."""
		self._load(self.arxml)
		place = self._places().index('Needed')
		self.rows.addErrors([autosar.ListPkg.Cfg.General.ecucAggregations().Needed])
		self._load(self._withoutParameter(self.arxml, 'Count'))
		self.assertNotEqual(self._places().index('Needed'), place)
		found = self.rows.target(0)
		self.assertSameAggregation(found, autosar.ListPkg.Cfg.General.ecucAggregations().Needed)
		self.assertEqual(str(found.validate()), 'multiplicity low')

	def test_aggregation_whose_definition_is_gone_gives_no_target(self):
		self._load(self.arxml)
		self.rows.addErrors([autosar.ListPkg.Cfg.General.ecucAggregations().Needed])
		self._load(self._withoutParameter(self.arxml, 'Needed'))
		self.assertNotIn('Needed', self._places())
		self.assertIsNone(self.rows.target(0))
