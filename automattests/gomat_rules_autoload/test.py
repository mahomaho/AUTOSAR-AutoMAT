"""Auto-loading BSW rules files for loaded module configurations.

GoMAT (standalone) defaults to loading, after the arxml set, every RULE:
file referenced by the loaded module configurations' implementations:

  for root in autosar_r4p0.EcucModuleConfigurationValues.instances():
      _load_rules(root)

`_load_rules` (GoMAT's own copy of the operation, replicated below) follows
moduleDescription -> BswImplementation and reads its USED-CODE-GENERATOR
string for comma-separated `RULE:<file>` entries, resolved relative to the
implementation's own arxml. Each rules file is imported once (module-level
registrations run; a `main` is called), and a second configuration
referencing the same implementation must not load it again.

Started as a program, GoMAT runs its startup code while the file is still
being read, so that code can only call what stands above it: checked on the
live GoMAT.py (ast).
"""
import ast
import os
import shutil
import sys
import tempfile
import unittest

from AutoMAT import autosar, autosar_r4p0, LoadFile
from AutoMAT.files import unloadallfiles

_HDR = ('<?xml version="1.0" encoding="utf-8"?>\n'
        '<AUTOSAR xmlns="http://autosar.org/schema/r4.0">\n')

_GOMAT = os.path.join(os.path.dirname(__file__), '..', '..', 'GoMAT.py')

_RULES_PY = '''\
import os
_marker = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'loaded.marker')
with open(_marker, 'a', encoding='utf-8') as f:
	f.write('import\\n')

def main(argv):
	with open(_marker, 'a', encoding='utf-8') as f:
		f.write('main\\n')
'''


def _make_load_rules():
	"""Replica of GoMAT's copied `_load_rules` (see GoMAT.py __main__): the
	rules-file discovery + once-only import GoMAT performs on startup."""
	_rulefiles = []
	def _load_rules(root):
		if root.moduleDescription.ref().usedCodeGenerator:
			path = os.path.dirname(root.moduleDescription.ref().usedCodeGenerator.file()[0])
			rules = [e.strip()[5:].strip() for e in root.moduleDescription.ref().usedCodeGenerator.val().split(',') if e.strip().startswith('RULE:')]
			from importlib.machinery import EXTENSION_SUFFIXES, ExtensionFileLoader, SourceFileLoader
			for rulefile in rules:
				rulefile = os.path.join(path, rulefile)
				basepath = os.path.splitext(rulefile)[0]
				scriptname = os.path.basename(basepath)
				for suffix in EXTENSION_SUFFIXES:
					if os.path.exists(basepath + suffix):
						rulefile = basepath + suffix
						fileLoader = ExtensionFileLoader
						break
				else:
					fileLoader = SourceFileLoader
				if rulefile in _rulefiles:
					continue
				ruledir = os.path.dirname(rulefile)
				ruledir_in_path = ruledir in sys.path
				if not ruledir_in_path:
					sys.path.append(ruledir)
				from importlib.util import module_from_spec, spec_from_loader
				scriptspec = spec_from_loader(scriptname, fileLoader(scriptname, rulefile))
				rulemodule = module_from_spec(scriptspec)
				sys.modules[scriptname] = rulemodule
				scriptspec.loader.exec_module(rulemodule)
				if hasattr(rulemodule, 'main'):
					rulemodule.main('')
				del sys.modules[scriptname]
				if not ruledir_in_path:
					sys.path.remove(ruledir)
				_rulefiles.append(rulefile)
	return _load_rules


class RulesAutoloadSuite(unittest.TestCase):

	def setUp(self):
		self.dir = tempfile.mkdtemp()
		self.marker = os.path.join(self.dir, 'loaded.marker')
		with open(os.path.join(self.dir, 'my_rules.py'), 'w', encoding='utf-8') as f:
			f.write(_RULES_PY)
		self.path = os.path.join(self.dir, 'model.arxml')
		with open(self.path, 'w', encoding='utf-8') as f:
			f.write(_HDR +
				'<AR-PACKAGES><AR-PACKAGE><SHORT-NAME>P</SHORT-NAME><ELEMENTS>'
				'<BSW-IMPLEMENTATION><SHORT-NAME>Impl</SHORT-NAME>'
				'<USED-CODE-GENERATOR>somegen, RULE: my_rules.py</USED-CODE-GENERATOR>'
				'</BSW-IMPLEMENTATION>'
				'<ECUC-MODULE-DEF><SHORT-NAME>Def</SHORT-NAME></ECUC-MODULE-DEF>'
				'<ECUC-MODULE-CONFIGURATION-VALUES><SHORT-NAME>Cfg</SHORT-NAME>'
				'<DEFINITION-REF DEST="ECUC-MODULE-DEF">/P/Def</DEFINITION-REF>'
				'<MODULE-DESCRIPTION-REF DEST="BSW-IMPLEMENTATION">/P/Impl</MODULE-DESCRIPTION-REF>'
				'</ECUC-MODULE-CONFIGURATION-VALUES>'
				'<ECUC-MODULE-CONFIGURATION-VALUES><SHORT-NAME>Cfg2</SHORT-NAME>'
				'<DEFINITION-REF DEST="ECUC-MODULE-DEF">/P/Def</DEFINITION-REF>'
				'<MODULE-DESCRIPTION-REF DEST="BSW-IMPLEMENTATION">/P/Impl</MODULE-DESCRIPTION-REF>'
				'</ECUC-MODULE-CONFIGURATION-VALUES>'
				'<ECUC-MODULE-CONFIGURATION-VALUES><SHORT-NAME>Cfg3</SHORT-NAME>'
				'<DEFINITION-REF DEST="ECUC-MODULE-DEF">/P/Def</DEFINITION-REF>'
				'</ECUC-MODULE-CONFIGURATION-VALUES>'
				'</ELEMENTS></AR-PACKAGE></AR-PACKAGES>\n</AUTOSAR>\n')
		LoadFile(self.path)

	def tearDown(self):
		unloadallfiles()
		shutil.rmtree(self.dir, ignore_errors=True)

	def test_rules_loaded_for_all_module_configurations(self):
		# Cfg3 has no moduleDescription at all -- the sweep must skip it
		# gracefully (guardless chained read yields ModelNone) while loading
		# the RULE: file for Cfg/Cfg2.
		load_rules = _make_load_rules()
		for root in autosar_r4p0.EcucModuleConfigurationValues.instances():
			load_rules(root)
		self.assertTrue(os.path.exists(self.marker),
				'the RULE: file of the loaded module configuration was not loaded')
		with open(self.marker, encoding='utf-8') as f:
			lines = f.read().splitlines()
		# Module level executed and main() called -- and only ONCE, although
		# two configurations reference the same implementation.
		self.assertEqual(lines, ['import', 'main'])


def _isStartupCode(node):
	"""True for an `if __name__ == '__main__':` statement."""
	if not (isinstance(node, ast.If) and isinstance(node.test, ast.Compare) and len(node.test.comparators) == 1):
		return False
	left, right = node.test.left, node.test.comparators[0]
	return isinstance(left, ast.Name) and left.id == '__name__' and isinstance(right, ast.Constant) and right.value == '__main__'


class _NamesReadAtOnce(ast.NodeVisitor):
	"""The names a statement reads when it runs, with the line of the first read. The body of a function or
	lambda it defines is left out: that runs when it is called, which may be after the whole file is read."""

	def __init__(self):
		self.names = {}

	def visit_FunctionDef(self, node):
		for part in (*node.decorator_list, *node.args.defaults, *node.args.kw_defaults):
			if part is not None:
				self.visit(part)

	def visit_Lambda(self, node):
		pass

	def visit_Name(self, node):
		if isinstance(node.ctx, ast.Load):
			self.names.setdefault(node.id, node.lineno)


class StandaloneStartSuite(unittest.TestCase):
	"""Feature: GoMAT started as a program gets through its startup code, the loading of the rules files included."""

	def test_startup_code_uses_no_function_or_class_defined_below_it(self):
		with open(_GOMAT, encoding='utf-8') as source:
			tree = ast.parse(source.read())
		defined = {}
		for node in tree.body:
			if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
				defined.setdefault(node.name, node.lineno)
		too_early = []
		for node in tree.body:
			if _isStartupCode(node):
				reader = _NamesReadAtOnce()
				reader.visit(node)
				too_early += [f'{name} is used on line {line} and defined on line {defined[name]}'
					for name, line in reader.names.items() if defined.get(name, 0) > line]
		self.assertEqual(too_early, [])


if __name__ == '__main__':
	unittest.main()
