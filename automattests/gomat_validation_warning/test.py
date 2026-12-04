"""GoMAT shows a validation finding as what it is: an Error, a Warning or an Info.

The code under test is extracted LIVE from GoMAT.py (ast), so this suite pins the shipped code without
building GoMAT's window: the status helpers, the status() of the two tree models with the _rowStatus() they
share, and what the validation run and the validation list do with what validate() returns. Qt and the icons
are stand-ins.
"""
import ast
import contextlib
import io
import os
import types
import unittest

from AutoMAT import autosar, autosar_r4p0, complexbase, support, LoadFile
from AutoMAT.files import unloadallfiles
from AutoMAT.support import validator, aggregation_validator, Error, Warning, Info

_GOMAT = os.path.join(os.path.dirname(__file__), '..', '..', 'GoMAT.py')
DATA = os.path.join(os.path.dirname(__file__), 'data.xml')
_FUNCTIONS = ('_statusIcon', '_statusLine', '_rowStatus')
_METHODS = {'Model': 'status', 'EcucModel': 'status', 'ValidationWorker': '_validate_one', 'ValidationErrorModel': 'data'}


def _extract():
	"""The code of the functions and methods under test, a method as a function named <class>_<method>."""
	with open(_GOMAT, encoding='utf-8') as source:
		tree = ast.parse(source.read())
	nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in _FUNCTIONS]
	for cls in tree.body:
		if isinstance(cls, ast.ClassDef) and cls.name in _METHODS:
			method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == _METHODS[cls.name])
			method.name = f'{cls.name}_{method.name}'
			nodes.append(method)
	return compile(ast.Module(body=nodes, type_ignores=[]), _GOMAT, 'exec')


def _clear(definition, attr_name):
	"""Remove the rules a test registered for an ecuc definition."""
	try:
		setattr(definition, attr_name, None)
	except (AttributeError, TypeError):
		pass


class ValidationFindingStatusSuite(unittest.TestCase):
	"""Feature: the tree, its tooltip, the validation run and the validation list take what validate() returns and show it as the Error, Warning or Info it is."""

	@classmethod
	def setUpClass(cls):
		cls.code = _extract()
		LoadFile(DATA)
		cls.countDef = autosar.StatusPkg.Def.container['Cont'].parameter['Count']
		cls.count = autosar.StatusPkg.Cfg.ContCfg.ecucAggregations().Count

	@classmethod
	def tearDownClass(cls):
		unloadallfiles()

	def setUp(self):
		self.reported = []
		self.ns = {
			'complexbase': complexbase, 'autosar_r4p0': autosar_r4p0, 'Warning': Warning, 'Info': Info, '_worse': support._worse,
			'ErrorIcon': 'error-icon', 'WarnIcon': 'warn-icon', 'InfoIcon': 'info-icon',
			'Qt': types.SimpleNamespace(DisplayRole=0, DecorationRole=1, ToolTipRole=3, AutoMATRole=256),
			'_validation_in_progress': False,
			'vprint': lambda *args: self.reported.append(args),
		}
		exec(self.code, self.ns)

	def _valueRule(self, rule):
		"""Register `rule` for the value of Count until the test ends."""
		validator(self.countDef)(rule)
		self.addCleanup(_clear, self.countDef, '_validationConds')

	def _aggregationRule(self, rule):
		"""Register `rule` for the Count aggregation until the test ends."""
		aggregation_validator(self.countDef)(rule)
		self.addCleanup(_clear, self.countDef, '_validationCondGrouped')

	def _statuses(self):
		"""The status() of the AUTOSAR tree model and of the BSW tree model."""
		return (self.ns['Model_status'], self.ns['EcucModel_status'])

	# ---- icon and text of a finding --------------------------------------

	def test_error_gets_the_error_icon_and_prefix(self):
		status = Error('Referred model (/X) not loaded')
		self.assertEqual(self.ns['_statusIcon'](status), 'error-icon')
		self.assertEqual(self.ns['_statusLine'](status), 'Error: Referred model (/X) not loaded')

	def test_warning_gets_the_warning_icon_and_prefix(self):
		status = Warning('Wrong kind of item: X')
		self.assertEqual(self.ns['_statusIcon'](status), 'warn-icon')
		self.assertEqual(self.ns['_statusLine'](status), 'Warning: Wrong kind of item: X')

	def test_info_gets_the_info_icon_and_prefix(self):
		status = Info('Count is at its default')
		self.assertEqual(self.ns['_statusIcon'](status), 'info-icon')
		self.assertEqual(self.ns['_statusLine'](status), 'Info: Count is at its default')

	def test_requirements_of_a_finding_are_shown_with_its_description(self):
		status = Warning('Count is odd', 'req_1', 'req_2')
		self.assertEqual(self.ns['_statusLine'](status), 'Warning: [req_1] [req_2] Count is odd')

	# ---- status() of a tree row ------------------------------------------

	def test_row_that_holds_has_no_status(self):
		for status in self._statuses():
			self.assertIsNone(status(None, self.count))
			self.assertIsNone(status(None, self.count[0]))

	def test_row_of_a_value_shows_its_finding(self):
		finding = Info('Count is even')
		self._valueRule(lambda value: finding)
		for status in self._statuses():
			self.assertIs(status(None, self.count[0]), finding)

	def test_row_of_an_aggregation_shows_the_finding_of_its_single_value(self):
		finding = Warning('Count is even')
		self._valueRule(lambda value: finding)
		for status in self._statuses():
			self.assertIs(status(None, self.count), finding)

	def test_error_of_the_value_is_shown_before_a_warning_of_its_aggregation(self):
		error = Error('Count is even')
		self._aggregationRule(lambda aggr: Warning('one Count only'))
		self._valueRule(lambda value: error)
		for status in self._statuses():
			self.assertIs(status(None, self.count), error)

	def test_error_of_the_aggregation_is_shown_before_a_warning_of_its_value(self):
		error = Error('one Count only')
		self._aggregationRule(lambda aggr: error)
		self._valueRule(lambda value: Warning('Count is even'))
		for status in self._statuses():
			self.assertIs(status(None, self.count), error)

	def test_row_has_no_status_while_a_validation_run_is_on(self):
		self._valueRule(lambda value: Error('Count is even'))
		self.ns['_validation_in_progress'] = True
		for status in self._statuses():
			self.assertIsNone(status(None, self.count))

	def test_rule_that_raises_gives_an_error_status_naming_it(self):
		"""A rule that raises is an Error of the row naming the rule's exception; AutoMAT prints the report, GoMAT adds none."""
		def rule(value):
			raise ValueError('bug in the rule')
		self._valueRule(rule)
		for status in self._statuses():
			self.reported.clear()
			with contextlib.redirect_stderr(io.StringIO()) as err:
				finding = status(None, self.count[0])
			self.assertIsInstance(finding, Error)
			self.assertIn('raised ValueError', str(finding))
			self.assertIn('bug in the rule', str(finding))
			self.assertIn('bug in the rule', err.getvalue())
			self.assertEqual(self.reported, [])

	def test_finding_of_an_aggregation_stays_when_a_rule_of_its_value_raises(self):
		"""The aggregation's own Error is shown; the value's raising rule, an Error just as severe, does not replace it."""
		error = Error('one Count only')
		def rule(value):
			raise ValueError('bug in the rule')
		self._aggregationRule(lambda aggr: error)
		self._valueRule(rule)
		for status in self._statuses():
			with contextlib.redirect_stderr(io.StringIO()) as err:
				self.assertIs(status(None, self.count), error)
			self.assertIn('bug in the rule', err.getvalue())

	# ---- validation run ---------------------------------------------------

	def test_validation_run_lists_what_has_a_finding_of_any_kind(self):
		current = []
		self._valueRule(lambda value: current[0])
		for finding in (Error('e'), Warning('w'), Info('i')):
			current[:] = [finding]
			worker = types.SimpleNamespace(count=0, batch=[])
			self.ns['ValidationWorker__validate_one'](worker, self.count[0])
			self.assertEqual(worker.batch, [self.count[0]])

	def test_validation_run_does_not_list_what_holds(self):
		worker = types.SimpleNamespace(count=0, batch=[])
		self.ns['ValidationWorker__validate_one'](worker, self.count[0])
		self.ns['ValidationWorker__validate_one'](worker, self.count)
		self.assertEqual(worker.batch, [])

	def test_validation_run_lists_a_rule_that_raises_and_goes_on(self):
		"""The run lists the element whose rule raised, since that is an Error, and returns normally to validate the rest."""
		def rule(value):
			raise ValueError('bug in the rule')
		self._valueRule(rule)
		worker = types.SimpleNamespace(count=0, batch=[])
		with contextlib.redirect_stderr(io.StringIO()) as err:
			self.ns['ValidationWorker__validate_one'](worker, self.count[0])
		self.assertEqual(worker.batch, [self.count[0]])
		self.assertIn('bug in the rule', err.getvalue())

	# ---- validation list --------------------------------------------------

	def _listData(self, target, column, role):
		"""What ValidationErrorModel.data() gives for a list with `target` as its only row, and the calls it deferred."""
		deferred = []
		self.ns['_evalRepr'] = lambda key: target
		self.ns['QTimer'] = types.SimpleNamespace(singleShot=lambda msec, call: deferred.append(call))
		model = types.SimpleNamespace(_errors=['row'], _msgcache={})
		index = types.SimpleNamespace(isValid=lambda: True, row=lambda: 0, column=lambda: column)
		return self.ns['ValidationErrorModel_data'](model, index, role), deferred

	def test_validation_list_shows_a_finding_with_its_icon_and_its_text(self):
		Qt = self.ns['Qt']
		self._valueRule(lambda value: Warning('Count is even', 'req_1'))
		self.assertEqual(self._listData(self.count[0], 0, Qt.DecorationRole)[0], 'warn-icon')
		text = self._listData(self.count[0], 1, Qt.DisplayRole)[0]
		self.assertIs(type(text), str)
		self.assertEqual(text, '[req_1] Count is even')

	def test_validation_list_drops_the_row_of_what_holds_again(self):
		shown, deferred = self._listData(self.count[0], 1, self.ns['Qt'].DisplayRole)
		self.assertIsNone(shown)
		self.assertEqual(len(deferred), 1)
