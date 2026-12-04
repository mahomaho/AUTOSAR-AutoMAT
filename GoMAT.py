# This file is part the GoMAT AUTOSAR viewer which is part of the
# AutoMAT product suite (https://github.com/mahomaho/AUTOSAR-AutoMAT).
# Copyright (c) 2021 Mattias Holmqvist.
# 
# AutoMAT is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
# 
# AutoMAT is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
# 
# You should have received a copy of the GNU General Public License
# along with AutoMAT.  If not, see <https://www.gnu.org/licenses/>.


from collections import defaultdict
from typing import *
import ctypes
import os
import sys
import platform
import re
import bisect
import contextlib
import copy
import difflib
import itertools
import weakref
from html import escape as _html_escape
from urllib.parse import parse_qsl, quote, unquote, urlencode

from PySide6.QtCore import (
	QAbstractItemModel, QAbstractProxyModel, QAbstractTableModel, QByteArray, QEvent,
	QItemSelection, QItemSelectionModel, QLocale, QMimeData, QModelIndex,
	QPersistentModelIndex,
	QEventLoop, QObject, QPoint, QRect, QRegularExpression, QSettings, QSize, QSortFilterProxyModel, QTimer, Qt, QThread, Signal, Slot
)
from PySide6.QtGui import (
	QAbstractTextDocumentLayout, QAction, QColor, QDoubleValidator, QFont, QIcon,
	QIntValidator, QKeyEvent, QPalette,
	QRegularExpressionValidator, QScreen, QTextCharFormat, QTextCursor, QTextDocument, QTextDocumentFragment, QTextOption, QValidator,
)
from PySide6.QtWidgets import (
	QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog,
	QDialogButtonBox, QDockWidget, QFileDialog, QHBoxLayout, QHeaderView,
	QLabel, QLineEdit, QMainWindow, QMenu, QProxyStyle, QPushButton, QStyledItemDelegate,
	QStyle, QStyleOption, QTabBar, QTabWidget, QTableView, QTextBrowser, QTextEdit, QToolBar,
	QToolButton, QTreeView, QVBoxLayout, QWidget, QWidgetAction,
)
import PySide6
import shiboken6

gomatpath=os.path.dirname(os.path.abspath(__file__))
# The icons are package data of AutoMAT, which lies next to GoMAT.py both in the repository and when installed
iconpath=os.path.join(gomatpath,'AutoMAT','icons')
myappid = 'GoMAT' # arbitrary string

# Importing GoMAT creates nothing: a program that imports it to show its components (ExtractEditor does)
# builds its own QApplication whenever it likes, before or after the import. GoMAT builds its own, named
# and with its icon, only when started as a program (the __main__ blocks below).
app = None

def _makeApplication():
	application = QApplication.instance()
	if application is None:
		application = QApplication([])
		QApplication.setOrganizationName('AutoMAT')
		QApplication.setApplicationName(myappid)
		if platform.system() == "Windows":
			ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid) # must tell windows that it should use my app icon and not python icon
		application.setWindowIcon(QIcon(os.path.join(iconpath,'automat.svg')))
		applyTheme(application)
		hints = application.styleHints()
		if hasattr(hints, 'colorSchemeChanged'):
			hints.colorSchemeChanged.connect(lambda scheme: applyTheme(application, scheme == Qt.ColorScheme.Dark))
	return application


# The accent is also the text colour of rows in the target file (HostContext.targetFileColor), so it must read on `base` as well as behind `accentText`.
_THEME_COLOURS = {
	'light': dict(window='#f3f3f3', base='#ffffff', alt='#f6f7f9', text='#1f1f1f', dim='#5c5c5c', disabled='#9b9b9b',
		line='#d9d9d9', lineSoft='#ebebeb', button='#fdfdfd', hover='#e5e5e5', pressed='#d6d6d6',
		accent='#1a6fd8', accentText='#ffffff', inactiveSel='#dce6f4', scroll='#c4c4c4', scrollHover='#9e9e9e', tip='#ffffff'),
	'dark': dict(window='#202020', base='#191919', alt='#1e1e1e', text='#e3e3e3', dim='#a3a3a3', disabled='#6e6e6e',
		line='#363636', lineSoft='#2a2a2a', button='#2c2c2c', hover='#333333', pressed='#3d3d3d',
		accent='#3b7fd9', accentText='#ffffff', inactiveSel='#343a44', scroll='#4a4a4a', scrollHover='#666666', tip='#2c2c2c'),
}

# Colours come from the palette wherever the style can take them; the sheet only shapes chrome. No rule sets `color` on view items: that would override the rows' ForegroundRole (greyed non-existing rows, target-file rows).
_THEME_SHEET = '''
QToolBar { background: %(window)s; border: none; border-bottom: 1px solid %(line)s; padding: 3px 6px; spacing: 3px; icon-size: 16px; }
QToolBar::separator { background: %(line)s; width: 1px; margin: 4px 4px; }
QToolButton { background: transparent; border: 1px solid transparent; border-radius: 4px; }
QToolBar QToolButton { padding: 3px; }
QTabBar QToolButton { border: none; padding: 0px; }
QToolButton:hover { background: %(hover)s; }
QToolButton:pressed { background: %(pressed)s; }
QToolButton:checked { background: %(pressed)s; border-color: %(line)s; }
QPushButton { background: %(button)s; border: 1px solid %(line)s; border-radius: 4px; padding: 4px 12px; }
QPushButton:hover { background: %(hover)s; }
QPushButton:pressed, QPushButton:checked { background: %(pressed)s; }
QPushButton:default { border-color: %(accent)s; }
QPushButton:disabled { color: %(disabled)s; }
QDialogButtonBox QPushButton { min-width: 64px; }
QMainWindow::separator { background: %(window)s; width: 5px; height: 5px; }
QMainWindow::separator:hover { background: %(accent)s; }
QDockWidget::title { background: %(window)s; padding: 5px 6px; text-align: left; }
QTabBar::tab { background: transparent; color: %(dim)s; border: none; border-bottom: 2px solid transparent; padding: 5px 10px 4px 10px; }
QTabBar::tab:selected { color: %(text)s; border-bottom-color: %(accent)s; }
QTabBar::tab:hover:!selected { background: %(hover)s; }
QAbstractItemView { background: %(base)s; alternate-background-color: %(alt)s; border: 1px solid %(line)s; }
QDockWidget QAbstractItemView, QDockWidget QTextBrowser { border: none; }
QTreeView, QDockWidget QTableView { qproperty-alternatingRowColors: true; }
QTreeView::item { padding: 2px 0px; }
QHeaderView { background: %(base)s; border: none; }
QHeaderView::section { background: %(base)s; color: %(dim)s; border: none; border-bottom: 1px solid %(line)s; border-right: 1px solid %(lineSoft)s; padding: 4px 6px; }
QScrollBar:vertical { background: transparent; width: 12px; margin: 0px; }
QScrollBar:horizontal { background: transparent; height: 12px; margin: 0px; }
QScrollBar::handle { background: %(scroll)s; border-radius: 3px; }
QScrollBar::handle:hover { background: %(scrollHover)s; }
QScrollBar::handle:vertical { min-height: 32px; margin: 2px 3px; }
QScrollBar::handle:horizontal { min-width: 32px; margin: 3px 2px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0px; height: 0px; border: none; background: none; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
QAbstractScrollArea::corner { background: transparent; }
QMenu { background: %(base)s; border: 1px solid %(line)s; padding: 4px; }
QMenu::item { padding: 5px 24px 5px 12px; border-radius: 4px; }
QMenu::item:selected { background: %(accent)s; color: %(accentText)s; }
QMenu::separator { height: 1px; background: %(line)s; margin: 4px 8px; }
QToolTip { background: %(tip)s; color: %(text)s; border: 1px solid %(line)s; padding: 2px 3px; }
'''


class _ThemeStyle(QProxyStyle):
	"""Fusion with tree expand arrows at full size: Fusion shrinks them to the width of the branch column, which GoMAT's trees keep a few pixels narrow."""

	def __init__(self):
		super().__init__('Fusion')

	def drawPrimitive(self, element, option, painter, widget=None):
		if element == QStyle.PrimitiveElement.PE_IndicatorBranch and option.state & QStyle.StateFlag.State_Children:
			arrow = QStyleOption(option)
			# 9 px leaves room for Fusion's largest arrow (8 px), centred on the branch column and reaching past it
			arrow.rect = QRect(0, 0, 9, 9)
			arrow.rect.moveCenter(option.rect.center())
			if option.state & QStyle.StateFlag.State_Open:
				element = QStyle.PrimitiveElement.PE_IndicatorArrowDown
			elif option.direction == Qt.RightToLeft:
				element = QStyle.PrimitiveElement.PE_IndicatorArrowLeft
			else:
				element = QStyle.PrimitiveElement.PE_IndicatorArrowRight
			option = arrow
		super().drawPrimitive(element, option, painter, widget)


def applyTheme(application, dark=None):
	"""Give `application` GoMAT's look: the Fusion style, a light or dark palette and the style sheet above. `dark` None follows the system colour scheme (QStyleHints.colorScheme, Qt 6.5 and later), light where Qt reports none."""
	if dark is None:
		hints = application.styleHints()
		dark = hasattr(hints, 'colorScheme') and hints.colorScheme() == Qt.ColorScheme.Dark
	c = _THEME_COLOURS['dark' if dark else 'light']
	application.setStyle(_ThemeStyle())
	palette = QPalette(QColor(c['button']), QColor(c['window']))
	for role, colour in ((QPalette.Window, 'window'), (QPalette.WindowText, 'text'), (QPalette.Base, 'base'), (QPalette.AlternateBase, 'alt'),
			(QPalette.Text, 'text'), (QPalette.Button, 'button'), (QPalette.ButtonText, 'text'), (QPalette.Highlight, 'accent'),
			(QPalette.HighlightedText, 'accentText'), (QPalette.ToolTipBase, 'tip'), (QPalette.ToolTipText, 'text'), (QPalette.Link, 'accent'),
			(QPalette.LinkVisited, 'accent'), (QPalette.PlaceholderText, 'disabled'), (QPalette.BrightText, 'accentText')):
		palette.setColor(role, QColor(c[colour]))
	for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
		palette.setColor(QPalette.Disabled, role, QColor(c['disabled']))
	# Selections in a view without focus stay visible but quiet
	palette.setColor(QPalette.Inactive, QPalette.Highlight, QColor(c['inactiveSel']))
	palette.setColor(QPalette.Inactive, QPalette.HighlightedText, QColor(c['text']))
	application.setPalette(palette)
	application.setStyleSheet(_THEME_SHEET % c)


def _keepSectionSizes(header):
	"""Make `header` keep its section sizes when restyled: Qt 6.6 resets them to the default otherwise, and a style sheet restyles a view each time it is reparented (into a dock, for one)."""
	header.setDefaultSectionSize(header.defaultSectionSize())

# The loading of rule files stands above the startup code because that calls it while the rest of this file
# is not read yet. A program that imports GoMAT calls it too, so it uses nothing the startup code brings in.

# Rule files loaded so far, by resolved path: a rule file named by several configurations loads once.
_rulefiles = []


def loadBswRules(roots=None):
	"""Load the RULE: files each BSW module configuration's implementation names (the same operation
	as `validator.py -L -N`), so validation has the vendor rules. `roots` are the
	EcucModuleConfigurationValues to load for, every loaded one when None. Returns the (root,
	error) pairs of the configurations whose rules failed to load. Copied from validator.load_rules
	(not imported) so GoMAT stays runnable without the validator.py script alongside."""
	from AutoMAT import autosar_r4p0 as _ar4
	if roots is None:
		roots = _ar4.EcucModuleConfigurationValues.instances()
	failed = []
	for root in roots:
		try:
			_loadRulesOf(root)
		except Exception as e:
			failed.append((root, e))
	return failed


def _loadRulesOf(root):
	if root.moduleDescription.ref().usedCodeGenerator:
		path = os.path.dirname(root.moduleDescription.ref().usedCodeGenerator.file()[0])
		rules = [e.strip()[5:].strip() for e in root.moduleDescription.ref().usedCodeGenerator.val().split(',') if e.strip().startswith('RULE:')]
		from importlib.machinery import EXTENSION_SUFFIXES, ExtensionFileLoader, SourceFileLoader
		for rulefile in rules:
			# Resolve to the actual file BEFORE the dedup check (a raw
			# RULE: entry never matches the resolved paths kept below).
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

if __name__ == '__main__':
	app = _makeApplication()

if __name__ == '__main__':
	import argparse
	class MyArgumentParser(argparse.ArgumentParser):
		# split arguments in the file
		def convert_arg_line_to_args(self, arg_line):
			return shlex.split(arg_line)
	parser = MyArgumentParser(description='GoMAT autosar model viewer', fromfile_prefix_chars='@')
	parser.add_argument('arxml', nargs='*',
		help='arxml files / globs to load (** is recursive). E.g. '
		     '`python GoMAT.py "**/*.arxml" c:/bla/some.arxml`')
	# Auto-discover schemas from AutoMAT/*.xsd next to GoMAT.py (exclude
	# the generic xml.xsd helper). Sorted for stable --help output.
	import glob as _glob
	_xsd_choices = sorted(
		os.path.basename(p)
		for p in _glob.glob(os.path.join(gomatpath, 'AutoMAT', '*.xsd'))
		if os.path.basename(p) != 'xml.xsd')
	parser.add_argument('-R', '--autosar_release', choices=_xsd_choices, help='AUTOSAR schema version')
	parser.add_argument('--no-rules', dest='no_rules', action='store_true', default=False,
		help='do not auto-load the RULE: files referenced by the loaded module '
		     'configurations\' implementations (loaded by default, like validator.py -L)')

	args = parser.parse_args()
	from AutoMAT import LoadFile, files
	import glob
	class SearchWorker(QThread):
		# Signals to communicate with the UI
		filelist = {}
		file_found = Signal(set, set, list)
		first_search = Signal(set)
		first_done = False
	
		def __init__(self, pattern):
			super().__init__()
			self.pattern = pattern
			# Set by the MAIN thread when it has finished handling an emitted
			# scan result (loads, replace/keep dialogs, the load-messages
			# popup). The scan waits for it, so the 10s timer is re-armed only
			# AFTER everything the scan triggered is done.
			import threading
			self.proceed = threading.Event()
			# normalized path -> mtime right after GoMAT itself saved the
			# file. _scan consumes an entry to absorb the self-inflicted
			# mtime change instead of reporting the file as externally
			# changed (which would reload what was just saved).
			self.selfsaved = {}

		def _scan(self):
			try:
				newfilelist = {}
				for a in self.pattern:
					# On Windows, glob treats '\\' as an escape char, so backslash
					# paths from the command line are silently rejected. Normalize
					# to '/'. On POSIX, '\\' is a legal filename character - leave it.
					if os.sep == '\\':
						a = a.replace('\\', '/')
					for file in glob.glob(a, recursive=True):
						try:
							newfilelist[file] = os.path.getmtime(file)
						except OSError:
							# Vanished between glob and stat -- not present this
							# round; a later scan sees it again.
							continue
				if not self.first_done:
					self.proceed.clear()
					self.first_search.emit(newfilelist)
					self.first_done = True
					self.proceed.wait()
				elif self.filelist != newfilelist:
					def selfsave(f):
						# One-shot: an absorbed entry must not mask a LATER
						# external change, so pop rather than get. A recorded
						# mtime that no longer matches means the file changed
						# again after our save -- a real external change.
						return self.selfsaved.pop(
							os.path.normcase(os.path.abspath(f)), None) == newfilelist[f]
					newfiles = set(newfilelist)
					oldfiles = set(self.filelist)
					addedFiles = {f for f in newfiles - oldfiles if not selfsave(f)}
					removedFiles = oldfiles - newfiles
					changedFiles = [f for f, time in newfilelist.items()
						if f in self.filelist and self.filelist[f] != time and not selfsave(f)]
					if addedFiles or removedFiles or changedFiles:
						self.proceed.clear()
						self.file_found.emit(addedFiles, removedFiles, changedFiles)
						self.proceed.wait()
				self.filelist = newfilelist
			finally:
				# Re-arm the single-shot timer -- unconditionally, so a failed
				# scan can never stop the watcher. The next scan starts 10s
				# after this one (and everything it triggered on the main
				# thread) finished.
				self.timer.start(10000)

		def run(self):
			# QTimer + event loop instead of a polling while-loop. The timer is
			# created here so it lives in this thread, and quit() from the main
			# thread cleanly unblocks exec().
			self.timer = QTimer()
			self.timer.setSingleShot(True)
			# Direct connection: the timer lives in THIS thread, but the
			# receiver object (the QThread) lives in the main thread, so an
			# auto connection would run _scan there -- where re-arming a
			# worker-thread timer is silently ignored and the watcher dies
			# after its first cycle.
			self.timer.timeout.connect(self._scan, Qt.ConnectionType.DirectConnection)
			self._scan()
			self.exec()
	
	
	from AutoMAT import autosar
	import sys as _sys
	import contextlib
	import io

	worker = SearchWorker(args.arxml)
	loop = QEventLoop()
	# Load printouts (split conflicts, unexpected elements, parse errors)
	# are captured here and shown in a popup once the load has completed --
	# in a console they scroll by unnoticed.
	load_log = io.StringIO()
	@Slot(set)
	def on_first_search(fileset):
		# Path-sorted for a deterministic merge order. LoadFile reports and
		# skips unreadable files itself (they stay retryable).
		with contextlib.redirect_stdout(load_log), contextlib.redirect_stderr(load_log):
			for file in sorted(fileset):
				LoadFile(file)
		loop.quit()
	worker.first_search.connect(on_first_search)
	worker.start()
	loop.exec()
	if not args.no_rules:
		with contextlib.redirect_stdout(load_log), contextlib.redirect_stderr(load_log):
			for _root, _e in loadBswRules():
				print(f'Warning: failed to load rules for {_root}: {_e}', file=_sys.stderr)
	load_text = load_log.getvalue()
	def _show_load_messages(text):
		# Echo to the console (the capture swallowed it), then show the
		# messages in a popup now that the load has completed.
		print(text, end='')
		from PySide6.QtWidgets import (QDialog, QDialogButtonBox,
			QPlainTextEdit, QVBoxLayout)
		load_dlg = QDialog()
		load_dlg.setWindowTitle('Load messages')
		load_lay = QVBoxLayout(load_dlg)
		load_txt = QPlainTextEdit(text)
		load_txt.setReadOnly(True)
		load_txt.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
		load_lay.addWidget(load_txt)
		load_btn = QDialogButtonBox(QDialogButtonBox.Ok)
		load_btn.accepted.connect(load_dlg.accept)
		load_lay.addWidget(load_btn)
		load_dlg.resize(900, 400)
		load_dlg.exec()
	if load_text:
		_show_load_messages(load_text)
	# Startup handling is complete (files loaded, rules loaded, load
	# messages acknowledged): let the watcher arm its first 10s timer.
	worker.proceed.set()
	# Stop the file-watcher thread cleanly when Qt is about to quit.
	# Unblock a scan waiting for the main thread first (or quit() would
	# deadlock on a worker stuck in proceed.wait()); quit() then exits the
	# worker's event loop and wait() joins the thread.
	def _stopWorker():
		worker.proceed.set()
		worker.quit()
		worker.wait()
	app.aboutToQuit.connect(_stopWorker)

	def changes_found(addedFiles, removedFiles, changedFiles):
		# The worker is blocked in proceed.wait() until this handler is
		# done, so the next 10s countdown starts only after the dialogs,
		# the reloads and the load-messages popup are all finished.
		try:
			reload_log = io.StringIO()
			suspended = mainWindow.suspendViews({str(files.get(f)) for f in (*removedFiles, *changedFiles)})
			with contextlib.redirect_stdout(reload_log), contextlib.redirect_stderr(reload_log):
				for file in removedFiles:
					fileH = files.get(file)
					if fileH.modified():
						from PySide6.QtWidgets import QMessageBox
						msg = QMessageBox(QMessageBox.Icon.Question, 'File removed',
							f'File was removed from disk but has unsaved changes:\n{file}\n\nWhat do you want to do?')
						msg.addButton('discard', QMessageBox.ButtonRole.AcceptRole)
						keepBtn = msg.addButton('keep', QMessageBox.ButtonRole.RejectRole)
						msg.exec()
						if msg.clickedButton() == keepBtn:
							continue
					fileH.unload()
				for file in addedFiles:
					fileH = files.get(file)
					if fileH.loaded():
						from PySide6.QtWidgets import QMessageBox
						msg = QMessageBox(QMessageBox.Icon.Question, 'File conflict',
							f'New file detected on disk with same name as file already loaded:\n{file}\n\nWhat do you want to do?')
						replaceBtn = msg.addButton('replace', QMessageBox.ButtonRole.AcceptRole)
						msg.addButton('keep', QMessageBox.ButtonRole.RejectRole)
						msg.exec()
						if msg.clickedButton() != replaceBtn:
							continue
					LoadFile(file)
				for file in changedFiles:
					fileH = files.get(file)
					if fileH.modified():
						from PySide6.QtWidgets import QMessageBox
						msg = QMessageBox(QMessageBox.Icon.Question, 'File changed',
							f'File was changed on disk but has unsaved local changes:\n{file}\n\nWhat do you want to do?')
						msg.addButton('replace', QMessageBox.ButtonRole.AcceptRole)
						keepBtn = msg.addButton('keep', QMessageBox.ButtonRole.RejectRole)
						msg.exec()
						if msg.clickedButton() == keepBtn:
							continue
					fileH.unload()
					LoadFile(file)
			mainWindow.resumeViews(suspended, {str(files.get(f)) for f in addedFiles})
			text = reload_log.getvalue()
			if text:
				_show_load_messages(text)
		finally:
			# Always release the watcher, even if a reload raised.
			worker.proceed.set()
	worker.file_found.connect(changes_found)


from AutoMAT import *
from AutoMAT import _edit as _automat_edit
from AutoMAT import _vprint as vprint
# Warning by name, so that it reads here as the validation finding it is and not as the builtin of that name.
from AutoMAT import complexbase, simplebase, Warning
from AutoMAT._edit import Editor
from AutoMAT.support import _worse

def _save_model(file=None):
	"""Save through the editor and record the written files' new mtimes on
	the standalone file watcher (when one exists), so its next scan absorbs
	GoMAT's own save instead of reporting the files as externally changed
	and reloading them. Every GoMAT save goes through here."""
	from AutoMAT import files as _files
	# _loaded maps several keys (path synonyms) to the same handle, and File
	# defines __eq__ without __hash__ (unhashable) -- dedupe by identity.
	handles = {id(h): h for h in _files._loaded.values()}.values()
	candidates = [str(h) for h in handles if h.loaded() and h.modified()]
	autosar.editor(file=file or None).save()
	watcher = globals().get('worker')
	if watcher is None:
		return
	for f in candidates:
		if _files.get(f).modified():
			continue  # not written by this save (readonly, or another file pinned)
		try:
			watcher.selfsaved[os.path.normcase(os.path.abspath(f))] = os.path.getmtime(f)
		except OSError:
			pass

"""
import timeit
# Code to setup data
a=autosar.AATD_pkg.AATD_dt
b=autosar.AATD_pkg.AATD_dt.COMPU_COTMte_e_Validity
autosar_r4p0.Group.CompuMethod._unit_child=3

# Operation A
op_a = "a.COMPU_COTMte_e_Validity"
# Operation B
op_b = "b.unit"

#op_c = "b._unit_child"

op_d = "super(b.__class__, b).unit"
op_e = "b._unit_child = 4"
op_f = "object.__setattr__(b,'_unit_child',4)"

# Run each 10,000 times
time_a = timeit.timeit(stmt=op_a, globals=globals(), number=10000)
time_b = timeit.timeit(stmt=op_b, globals=globals(), number=10000)
#time_c = timeit.timeit(stmt=op_c, globals=globals(), number=10000)
time_d = timeit.timeit(stmt=op_d, globals=globals(), number=10000)
time_e = timeit.timeit(stmt=op_e, globals=globals(), number=10000)
time_f = timeit.timeit(stmt=op_f, globals=globals(), number=10000)

print(f"Operation A: {time_a:.5f} seconds")
print(f"Operation B: {time_b:.5f} seconds")
#print(f"Operation C: {time_c:.5f} seconds")
print(f"Operation D: {time_d:.5f} seconds")
print(f"Operation E: {time_e:.5f} seconds")
print(f"Operation F: {time_f:.5f} seconds")"""


import xml.etree.ElementTree as _ET
from html.parser import HTMLParser as _HTMLParser

_XML_SPACE = '{http://www.w3.org/XML/1998/namespace}space'


def _xml_parse(text, keep_blank=True):
	"""Parse ARXML text, comments kept; without `keep_blank` whitespace-only text goes as _drop_blank_text drops it."""
	elem = _ET.fromstring(text, parser=_ET.XMLParser(target=_ET.TreeBuilder(insert_comments=True)))
	if not keep_blank:
		_drop_blank_text(elem)
	return elem

def _drop_blank_text(elem, preserve=False):
	"""Drop whitespace-only text the way libxml2 ignores it: it stays as an element's only content, under
	xml:space="preserve" and in an element whose content starts with text, so tooltips render as they always did."""
	space = elem.get(_XML_SPACE)
	preserve = space == 'preserve' if space is not None else preserve
	if not preserve and len(elem):
		if elem.text is not None and not elem.text.strip(' \t\n\r'):
			elem.text = None
		if not elem.text:
			for child in elem:
				if child.tail is not None and not child.tail.strip(' \t\n\r'):
					child.tail = None
	for child in elem:
		if isinstance(child.tag, str):
			_drop_blank_text(child, preserve)

def _xml_children(elem):
	"""The element children of `elem`, its comments left out."""
	return [child for child in elem if isinstance(child.tag, str)]

def _xml_parents(root):
	"""Each element of the tree `root` mapped to its parent: ElementTree keeps no link from a child to its parent."""
	return {child: parent for parent in root.iter() for child in parent}

def _xml_indent(elem, level=0):
	"""Indent element-only content two spaces a level; content holding any text keeps its exact layout."""
	if not len(elem) or elem.text or any(child.tail for child in elem):
		return
	for child in elem:
		child.tail = '\n' + '  ' * (level + 1)
		_xml_indent(child, level + 1)
	elem.text = '\n' + '  ' * (level + 1)
	elem[-1].tail = '\n' + '  ' * level

def _xml_text(elem, pretty=False, expand_empty=False):
	"""`elem` and its tail as ARXML text: an empty element as <X/>, or as <X></X> with `expand_empty`; `pretty` indents."""
	if pretty:
		elem = copy.deepcopy(elem)
		_xml_indent(elem)
	text = _ET.tostring(elem, encoding='unicode', short_empty_elements=not expand_empty)
	# ElementTree writes <X />; markup in text and attributes is escaped, so ' />' only ends an empty element
	text = text.replace(' />', '/>')
	return text + '\n' if pretty else text


class _HtmlTree(_HTMLParser):
	"""An HTML document, as QTextEdit writes it, as an ElementTree tree: lower-case tags under an html root, no comments."""
	_VOID = frozenset(('area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'))

	def __init__(self):
		super().__init__(convert_charrefs=True)
		self.root = _ET.Element('html')
		self.open = [self.root]

	def handle_starttag(self, tag, attrs):
		attrib = {name: value or '' for name, value in attrs}
		if tag == 'html' and len(self.open) == 1 and not len(self.root):
			self.root.attrib.update(attrib)
			return
		elem = _ET.SubElement(self.open[-1], tag, attrib)
		if tag not in self._VOID:
			self.open.append(elem)

	def handle_startendtag(self, tag, attrs):
		_ET.SubElement(self.open[-1], tag, {name: value or '' for name, value in attrs})

	def handle_endtag(self, tag):
		for i in range(len(self.open) - 1, 0, -1):
			if self.open[i].tag == tag:
				del self.open[i:]
				return

	def handle_data(self, data):
		parent = self.open[-1]
		if len(parent):
			parent[-1].tail = (parent[-1].tail or '') + data
		else:
			parent.text = (parent.text or '') + data

def _html_document(text):
	"""The html element of the HTML document `text`."""
	builder = _HtmlTree()
	builder.feed(text)
	builder.close()
	return builder.root


# AUTOSAR XML tag to HTML mapping for mixed-string tooltip rendering
_AR_NS = '{http://autosar.org/schema/r4.0}'
_ARXML_TO_HTML = {
	'E': 'em', 'SUP': 'sup', 'SUB': 'sub', 'B': 'b', 'I': 'i',
	'TT': 'tt', 'XREF': 'a', 'BR': 'br', 'P': 'p',
	'LIST': 'ul', 'ITEM': 'li', 'VERBATIM': 'pre',
	'TABLE': 'table', 'TGROUP': 'table', 'THEAD': 'thead',
	'TBODY': 'tbody', 'ROW': 'tr', 'ENTRY': 'td',
}
def _container_to_plaintext(cont, depth=0):
	"""Extract plain text from a documentation container."""
	html = _container_to_html(cont, depth)
	if not html:
		return ''
	import re
	# Strip HTML tags
	return re.sub(r'<[^>]+>', ' ', html).strip()

def _ecuc_doc(binding):
	"""Documentation shown for an ecuc value: the parameter definition's `desc` and
	`introduction` as plain text, joined by a blank line (whichever of the two exists).
	Falls back to the descriptor docstring for a non-ecuc binding."""
	definition = getattr(binding, '_definition', None)
	# Truthiness, not `is None`: a plain Aggregation inherits ModelList's
	# attribute projection, so the unknown `_definition` reads as ModelNone
	# (never None) -- the identity test sent EVERY non-ecuc property down the
	# ecuc path, which found no desc/introduction and returned '' : all
	# property tooltips went blank. ModelNone (and an unresolved ecuc def)
	# must fall back to the descriptor docstring.
	if not definition:
		try:
			return binding.__doc__ or ''
		except Exception:
			return ''
	parts = []
	for attr in ('desc', 'introduction'):
		cont = getattr(definition, attr, None)
		if cont:
			txt = _container_to_plaintext(cont)
			if txt and txt.strip():
				parts.append(txt.strip())
	return '\n\n'.join(parts)

# Container types that should be rendered as HTML tooltips. MixedBase is
# NOT included — those carry inline ARXML markup and are displayed as
# plain text via .itertext() (see column-1 elif). MixedStringBase isn't
# either: string-typed mixed bindings are property-shaped and handled by
# the earlier property branch.
def _is_html_tooltip_type(obj):
	"""Check if obj is a type whose tooltip should be HTML-rendered."""
	return isinstance(obj, (
		autosar_r4p0.MultiLanguageOverviewParagraph,
		autosar_r4p0.MultiLanguageParagraph, autosar_r4p0.List, autosar_r4p0.Item))

def _is_multilang_type(obj):
	"""Multi-language wrappers used outside mixed-content contexts.

	The generator marks descriptors targeting these three types as
	property-shaped, but the Python classes don't define val() — so the
	column-1 property branch must detect them and render via
	_container_to_plaintext instead. MultiLanguageParagraph and
	MultiLanguageVerbatim are intentionally excluded: they only appear
	inside mixed parents (DocumentationBlock, Chapter, …) which already
	collapse them via their own MixedBase rendering."""
	return isinstance(obj, (
		autosar_r4p0.MultiLanguageOverviewParagraph,
		autosar_r4p0.MultiLanguagePlainText,
		autosar_r4p0.MultilanguageLongName))

def _xml_element(cont):
	"""Materialise a transient ElementTree element for `cont`'s first-file
	xmlNode by serialising the bridge node and re-parsing it.

	AutoMAT's xml engine and the element GoMAT renders are separate; we
	deliberately cross that boundary with a *string* (`node().tostring()`),
	never a shared node pointer. The materialised element is short-lived;
	GoMAT only uses it as a rendering interop boundary."""
	if cont is None:
		return None
	node = cont._node()
	if node is None:
		return None
	return _xml_parse(node.tostring(), keep_blank=False)


# Per-language aggregation roles on the multi-language wrapper meta-classes:
# MULTI-LANGUAGE-PARAGRAPH -> l1, -OVERVIEW-PARAGRAPH -> l2, LONG-NAME -> l4,
# -VERBATIM -> l5, -PLAIN-TEXT -> l10. Each holds the per-language L-* content
# children, so on such a wrapper the first level selects the language.
_LANG_WRAPPER_AGGS = ('l1', 'l2', 'l4', 'l5', 'l10')

# The per-language content elements those aggregations hold (L-1 = LParagraph inside a P,
# L-2 inside an overview paragraph, L-4 inside a LONG-NAME, ...). When they appear nested
# inside a documentation block (e.g. P -> L-1), the HTML shows the English one inlined.
_LANG_CONTENT_TAGS = frozenset(('L-1', 'L-2', 'L-4', 'L-5', 'L-10'))

def _lang_content_children(cont):
	"""Return the per-language content ElementList of a multi-language wrapper, or None."""
	for attr in _LANG_WRAPPER_AGGS:
		agg = getattr(cont, attr, None)
		if isinstance(agg, complexbase.ElementList):
			return agg
	return None

def _english_content_child(cont):
	"""For a multi-language wrapper, return the one per-language content child to edit
	as rich text: prefer L='EN', then 'FOR-ALL', else the first child. Rich-text editing
	operates on this single MixedStringBase child so the arxml<->html round-trip stays
	lossless; the other languages are left untouched. Returns None for a container that
	is not a language wrapper (its first level does not select language)."""
	agg = _lang_content_children(cont)
	if agg is None:
		return None
	children = list(agg)
	if not children:
		return None
	by_lang = {}
	for ch in children:
		code = str(getattr(ch.l, 'value', '') or '').upper()
		by_lang.setdefault(code, ch)
	return by_lang.get('EN') or by_lang.get('FOR-ALL') or children[0]

def _strip_namespaces(elem):
	"""Rename every element in the tree to its local tag and drop namespace
	declarations, giving a pure no-namespace tree. `_xml_element` produces a
	no-namespace tree (pugixml's tostring omits xmlns), so keeping the wrapper
	edit in that same space lets fragments graft in without ElementTree writing `ns0:`
	prefixes (which pugixml would later save as a literal element name)."""
	for e in elem.iter():
		if isinstance(e.tag, str) and '}' in e.tag:
			e.tag = e.tag.split('}', 1)[-1]
	return elem

def _html_editable_types():
	"""Container types edited through the rich-text dialog: mixed-content blocks
	(DocumentationBlock etc.), the multi-language wrappers, and List / Item."""
	return (complexbase.MixedBase,
		autosar_r4p0.MultiLanguageOverviewParagraph, autosar_r4p0.MultiLanguageParagraph,
		autosar_r4p0.MultiLanguagePlainText, autosar_r4p0.MultilanguageLongName,
		autosar_r4p0.List, autosar_r4p0.Item)

def _is_html_editable(obj):
	"""True if obj is an existing container editable via the rich-text dialog."""
	if not isinstance(obj, _html_editable_types()) or _isOrderedMixed(obj):
		return False
	# A list or item is written through the documentation block holding it
	return not isinstance(obj, (autosar_r4p0.List, autosar_r4p0.Item)) or _rt_mixed_ancestor(obj) is not None

def _html_editable_binding(binding):
	"""True if `binding` is an aggregation of at most one container whose type is HTML-editable
	(used to offer the editor for a not-yet-created child)."""
	dtc_fn = getattr(binding, '_get_desttype_class', None)
	dtc = dtc_fn() if dtc_fn else None
	return (binding.upperMultiplicity() == 1 and isinstance(dtc, type) and issubclass(dtc, _html_editable_types())
		and not issubclass(dtc, (autosar_r4p0.List, autosar_r4p0.Item))
		and not (issubclass(dtc, complexbase.MixedBase) and not issubclass(dtc, _PROSE_MIXED)))

def _container_to_html(cont, depth=0):
	"""Render a container and its children to HTML."""
	if not cont or depth > 5:
		return ''
	if isinstance(cont, complexbase.MixedBase):
		# Source is MixedBase.val() (inner ARXML); wrap, parse, and convert to HTML.
		content = cont.val()
		if not content:
			return ''
		try:
			parsed = _xml_parse(content.encode('utf-8'), keep_blank=False)
			return _arxml_to_html(parsed, base=cont._node().base or '')
		except _ET.ParseError:
			import html as _html_mod
			return _html_mod.escape(content)
	lang_child = _english_content_child(cont)
	if lang_child is not None:
		# Multi-language wrapper: the first level selects language. Render only the
		# English (or first) L-* content child so the HTML maps to a single language
		# and round-trips losslessly; the other languages stay untouched in the model.
		return _container_to_html(lang_child, depth + 1)
	if isinstance(cont, complexbase.MixedStringBase):
		node = cont._node()
		return _arxml_to_html(_xml_element(cont), base=(node.base if node is not None else '') or '')
	if isinstance(cont, autosar_r4p0.List):
		list_type = getattr(cont, 'TYPE', None)
		tag = 'ol' if list_type and list_type.value == 'NUMBER' else 'ul'
		items = []
		for item in cont.item:
			item_html = _container_to_html(item, depth + 1)
			if item_html:
				items.append(f'<li>{item_html}</li>')
		return f'<{tag}>{"".join(items)}</{tag}>' if items else ''
	if isinstance(cont, autosar_r4p0.Graphic):
		try:
			href = cont.shortLabel.val()
			if href:
				base = cont._node().base or ''
				imgpath = os.path.join(os.path.dirname(base), href) if base else href
				import base64
				with open(imgpath, 'rb') as imgf:
					b64 = base64.b64encode(imgf.read()).decode()
				ext = os.path.splitext(imgpath)[1].lstrip('.')
				if ext == 'svg':
					ext = 'svg+xml'
				return f'<img src="data:image/{ext};base64,{b64}"/>'
		except:
			return f'[image: {getattr(cont, "shortLabel", "")}]'
	# Collect all children with their XML source line for document ordering
	children_with_order = []
	for agg in cont.aggregations():
		if agg.upperMultiplicity() == 1:
			if agg:
				child = agg[0]
				# child is a model container; read its node's sourceline.
				line = child._node().sourceline if child else 0
				children_with_order.append((line or 0, child))
		else:
			for child in agg:
				line = child._node().sourceline if child else 0
				children_with_order.append((line or 0, child))
	children_with_order.sort(key=lambda x: x[0])
	parts = []
	for _, child in children_with_order:
		html = _container_to_html(child, depth + 1)
		if html:
			parts.append(html)
	return '<br/>'.join(parts) if parts else ''

def _collapse_ws(s):
	"""Collapse every run of whitespace (spaces, tabs, newlines) in a mixed-content text
	run to a single space. Inter-word / inter-element spacing survives, but the ARXML's
	own indentation and line wrapping do not leak into the content: line breaks come from
	arxml nodes (BR and the block elements), never from text whitespace."""
	return re.sub(r'\s+', ' ', s)

def _graphic_img(graphic, base):
	"""Render a GRAPHIC element to an <img> (data URI) using its SHORT-LABEL, or the
	`[image: name]` placeholder when the referenced file cannot be loaded."""
	href = ''
	for sub in graphic:
		if (sub.tag.replace(_AR_NS, '') if isinstance(sub.tag, str) else '') == 'SHORT-LABEL' and sub.text:
			href = sub.text
			break
	if not href:
		return ''
	imgpath = os.path.join(os.path.dirname(base), href) if base else href
	try:
		import base64
		with open(imgpath, 'rb') as imgf:
			b64 = base64.b64encode(imgf.read()).decode()
		ext = os.path.splitext(imgpath)[1].lstrip('.')
		if ext == 'svg':
			ext = 'svg+xml'
		return f'<img src="data:image/{ext};base64,{b64}"/>'
	except Exception:
		return f'[image: {href}]'

def _figure_graphic(fig):
	"""The GRAPHIC of a FIGURE, preferring the English L-GRAPHIC (skipping SHORT-NAME etc.)."""
	first = en = None
	for lg in _xml_children(fig):
		lgtag = lg.tag.replace(_AR_NS, '') if isinstance(lg.tag, str) else ''
		g = None
		if lgtag == 'L-GRAPHIC':
			for gg in _xml_children(lg):
				if (gg.tag.replace(_AR_NS, '') if isinstance(gg.tag, str) else '') == 'GRAPHIC':
					g = gg
					break
			if g is not None and (lg.get('L') or '').upper() == 'EN':
				en = g
		elif lgtag == 'GRAPHIC':
			g = lg
		if g is not None and first is None:
			first = g
	return en if en is not None else first

def _arxml_to_html(xml, top=True, base=''):
	"""Convert AUTOSAR mixed-content XML element to HTML string. Whitespace runs collapse
	to single spaces; the whole result's leading/trailing whitespace is stripped (`top`),
	while nested calls keep their boundary spaces so words stay separated across elements.
	`base` is the file the element comes from, which relative image references are relative to."""
	if xml is None:
		return ''
	parts = []
	text = xml.text
	if text:
		parts.append(_collapse_ws(text))
	lang_done = set()
	for child in _xml_children(xml):
		tag = child.tag.replace(_AR_NS, '') if isinstance(child.tag, str) else ''
		if tag in _LANG_CONTENT_TAGS:
			# A per-language content child (e.g. the L-1 inside a P). Render only the English
			# (or first) sibling of this tag, inlined -- the L-* wrapper is implicit in the
			# parent element (P, VERBATIM, ...) and is rebuilt on write-back. Other languages
			# are not shown here (this flattened HTML edits the English content).
			if tag not in lang_done:
				lang_done.add(tag)
				chosen = first = None
				for sib in _xml_children(xml):
					stag = sib.tag.replace(_AR_NS, '') if isinstance(sib.tag, str) else ''
					if stag != tag:
						continue
					if first is None:
						first = sib
					if (sib.get('L') or '').upper() == 'EN':
						chosen = sib
						break
				parts.append(_arxml_to_html(chosen if chosen is not None else first, top=False, base=base))
				tail = child.tail
				if tail:
					parts.append(_collapse_ws(tail))
			continue
		if tag == 'FIGURE':
			# A figure is a block image: render its (English) GRAPHIC directly, without the
			# FIGURE / L-GRAPHIC wrappers (which would otherwise become stray <span>s) and
			# without the SHORT-NAME. The <img> round-trips back to a FIGURE on write.
			g = _figure_graphic(child)
			if g is not None:
				parts.append(_graphic_img(g, base))
		elif tag == 'GRAPHIC':
			parts.append(_graphic_img(child, base))
		elif tag == 'BR':
			parts.append('<br/>')
		elif tag == 'LIST':
			html_tag = 'ol' if child.get('TYPE') == 'NUMBER' else 'ul'
			parts.append(f'<{html_tag}>')
			parts.append(_arxml_to_html(child, top=False, base=base))
			parts.append(f'</{html_tag}>')
		else:
			html_tag = _ARXML_TO_HTML.get(tag, 'span')
			parts.append(f'<{html_tag}>')
			parts.append(_arxml_to_html(child, top=False, base=base))
			parts.append(f'</{html_tag}>')
		tail = child.tail
		if tail:
			parts.append(_collapse_ws(tail))
	result = ''.join(parts)
	return result.strip() if top else result

# Rich-text editor: documentation content <-> QTextEdit HTML, one language at a time. What Qt has no formatting for rides in anchor hrefs (whole elements) and in font-family names that match no font (attributes).
_RT_MARK = 'arxml-'
_RT_HREF = 'arxml:'
_RT_VERBATIM = _RT_MARK + 'VERBATIM'
_RT_TT_FAMILY = 'Courier New'
_RT_XML_SPACE = _XML_SPACE
_RT_LEAF_AGGS = {'L-1': 'l1', 'L-2': 'l2', 'L-4': 'l4', 'L-5': 'l5', 'L-10': 'l10'}
# The (italic, bold) look of an E per TYPE; an E without TYPE looks italic like the editor's E button makes it
_RT_E_LOOK = {None: (True, False), 'ITALIC': (True, False), 'BOLD': (False, True), 'BOLDITALIC': (True, True), 'PLAIN': (False, False)}
# The attributes an E gets back from a look; any other E carries its attributes in a font-family entry
_RT_E_FROM_LOOK = {(True, False): (), (False, True): (('TYPE', 'BOLD'),), (True, True): (('TYPE', 'BOLDITALIC'),)}
# Inline elements in running text; any other element child of a text is a block, which _rt_text separates by a space
_RT_INLINE_TAGS = frozenset(('E', 'TT', 'SUP', 'SUB', 'IE', 'FT', 'XREF', 'XREF-TARGET', 'TRACE-REF', 'STD', 'XDOC', 'XFILE'))
# Children whose text names a file or a variant rather than being prose
_RT_NO_TEXT_TAGS = frozenset(('GRAPHIC', 'MAP', 'VARIATION-POINT'))
_RT_BLOCK_TAGS = frozenset(tag.rsplit('}', 1)[-1] for tag in autosar_r4p0.TopicContent._xmlchildren)
_RT_EMPTY = '-qt-paragraph-type:empty'
_RT_ZWSP = '\u200b'
_rt_group_ids = itertools.count(1)


def _rt_local(tag):
	"""Local name of an element's tag, '' for a comment."""
	return tag.rsplit('}', 1)[-1] if isinstance(tag, str) else ''

def _rt_child_class(cls, tag):
	"""The AutoMAT class of child element `tag` of an element of class `cls`, None when `cls` allows no such child."""
	entry = (getattr(cls, '_xmlchildren', None) or {}).get(_AR_NS + tag)
	dest = entry[0]._desttype if entry else None
	return dest if isinstance(dest, type) else None

def _rt_allows(cls, tag):
	return _AR_NS + tag in (getattr(cls, '_xmlchildren', None) or {})

def _rt_text_allowed(cls):
	"""Whether an element of class `cls` may hold text: simple content and mixed text yes, element-only content (atpMixed included) no."""
	if not hasattr(cls, '_xmlchildren'):
		return True
	return issubclass(cls, complexbase.ValueTypeBase) and not issubclass(cls, complexbase.MixedBase)

def _rt_leaf_tag(cls):
	"""The per-language child (L-1, L-2, ...) of a multi-language wrapper class, None for any other class."""
	return next((tag for tag in _RT_LEAF_AGGS if _rt_allows(cls, tag)), None)

def _rt_state(cont):
	"""The ARXML of `cont` as a namespace-free element, which the editor works on."""
	return _strip_namespaces(_xml_parse(cont._node().tostring()))

def _rt_inner(elem):
	"""The content of `elem` as ARXML text: its text and its children with their tails."""
	return _html_escape(elem.text or '', quote=False) + ''.join(_xml_text(c) for c in elem)

def _rt_has_content(elem):
	return elem is not None and (bool((elem.text or '').strip()) or len(elem) > 0)

def _rt_lang(elem):
	return (elem.get('L') or '').upper()

def _rt_languages(state):
	"""The languages used anywhere in `state`, in order of appearance."""
	langs = []
	for elem in state.iter():
		if not isinstance(elem.tag, str):
			continue
		lang = _rt_lang(elem)
		if lang and lang not in langs:
			langs.append(lang)
	return langs

def _rt_default_lang(langs):
	return next((lang for lang in ('EN', 'FOR-ALL') if lang in langs), langs[0] if langs else 'EN')

def _rt_pick(elems, lang):
	"""The one of the language variants `elems` to show for `lang`: that language, else English, else the first."""
	by_lang = {}
	for elem in elems:
		by_lang.setdefault(_rt_lang(elem), elem)
	return next((by_lang[l] for l in (lang, 'EN', 'FOR-ALL') if l in by_lang), elems[0] if elems else None)

def _rt_leaf(parent, tag, lang):
	"""The `tag` child of `parent` in exactly language `lang`, None when that language is missing."""
	return next((c for c in parent if _rt_local(c.tag) == tag and _rt_lang(c) == lang), None)

def _rt_text(elem, lang):
	"""The plain text of `elem` in language `lang` (else its first language), whitespace collapsed."""
	if not isinstance(elem.tag, str):
		return ''
	if _rt_local(elem.tag) == 'XREF':
		label = next((c for c in elem if _rt_local(c.tag) == 'LABEL-1'), None)
		if label is not None and ''.join(label.itertext()).strip():
			elem = label
	parts = []
	def walk(e):
		parts.append(e.text or '')
		chosen = {}
		for c in e:
			if isinstance(c.tag, str):
				if c.get('L') is not None:
					if c.tag not in chosen:
						chosen[c.tag] = _rt_pick([s for s in e if s.tag == c.tag], lang)
					if chosen[c.tag] is not c:
						parts.append(c.tail or '')
						continue
				tag = _rt_local(c.tag)
				if tag in _RT_NO_TEXT_TAGS:
					parts.append(c.tail or '')
					continue
				spaced = tag not in _RT_INLINE_TAGS
				parts.append(' ' if spaced else '')
				walk(c)
				parts.append(' ' if spaced else '')
			parts.append(c.tail or '')
	walk(elem)
	return _collapse_ws(''.join(parts)).strip()

def _rt_figure(fig, lang, base):
	"""(data URI or None, text shown instead) for the graphic of FIGURE `fig` in language `lang`."""
	graphic = None
	lgs = [c for c in fig if _rt_local(c.tag) == 'L-GRAPHIC']
	lg = _rt_pick(lgs, lang)
	if lg is not None:
		graphic = next((c for c in lg if _rt_local(c.tag) == 'GRAPHIC'), None)
	href = next((c.text for c in graphic if _rt_local(c.tag) == 'SHORT-LABEL'), None) if graphic is not None else None
	if not href:
		return None, _rt_label(fig, lang)
	path = os.path.join(os.path.dirname(base), href) if base else href
	if not os.path.isfile(path):
		return None, f'[image: {href}]'
	import base64
	with open(path, 'rb') as imgf:
		data = base64.b64encode(imgf.read()).decode()
	ext = os.path.splitext(path)[1].lstrip('.').lower()
	return f'data:image/{"svg+xml" if ext == "svg" else ext};base64,{data}', ''

def _rt_label(elem, lang):
	"""The text the editor shows for an element it keeps whole: its own text, marked with its tag when it is a block."""
	if not isinstance(elem.tag, str):
		return '[comment]'
	tag = _rt_local(elem.tag)
	text = _rt_text(elem, lang)
	if tag in _RT_BLOCK_TAGS:
		return f'[{tag}] {text}' if text else f'[{tag}]'
	return text or f'[{tag}]'

def _rt_shown(elem, lang, base):
	"""The text an anchor around a kept element shows; '' when it shows an image."""
	if isinstance(elem.tag, str) and _rt_local(elem.tag) == 'FIGURE':
		return _rt_figure(elem, lang, base)[1]
	return _rt_label(elem, lang)

def _rt_pack(elem):
	tail, elem.tail = elem.tail, None
	try:
		return _RT_HREF + quote(_xml_text(elem), safe='')
	finally:
		elem.tail = tail

def _rt_unpack(href):
	"""The element an anchor carries, None when its href holds none (a link pasted from elsewhere)."""
	try:
		holder = _xml_parse(f'<x>{unquote(href[len(_RT_HREF):])}</x>')
	except _ET.ParseError:
		return None
	if len(holder) != 1:
		return None
	elem = holder[0]
	elem.tail = None
	return elem

def _rt_mark(tag, attrs):
	return _RT_MARK + tag + ('?' + urlencode(attrs, quote_via=quote) if attrs else '')

def _rt_unmark(family):
	tag, _, query = family[len(_RT_MARK):].partition('?')
	return tag, tuple(parse_qsl(query, keep_blank_values=True))


# --- ARXML -> HTML ---

def _rt_runs(leaf, preserve, chain=()):
	"""The content of a text element as runs (kind, value, chain): 't' text, 'br' line break, 'o' an element shown
	whole; `chain` is the (tag, attributes) of the E/TT/SUP/SUB elements around a text, outermost first."""
	runs = []
	def text(t):
		if t:
			runs.append(('t', t if preserve else _collapse_ws(t), chain))
	text(leaf.text)
	for child in leaf:
		tag = _rt_local(child.tag)
		if tag == 'BR':
			runs.append(('br', None, chain))
		elif tag in ('E', 'TT', 'SUP', 'SUB'):
			runs.extend(_rt_runs(child, preserve, chain + ((tag, tuple(child.attrib.items())),)))
		else:
			runs.append(('o', child, chain))
		text(child.tail)
	return runs

def _rt_trim(runs):
	"""`runs` without the whitespace at their start and end (whitespace is not content in non-preserving text)."""
	runs = list(runs)
	for idx, step in ((0, str.lstrip), (-1, str.rstrip)):
		while runs and runs[idx][0] == 't':
			kind, value, chain = runs[idx]
			value = step(value)
			if value:
				runs[idx] = (kind, value, chain)
				break
			runs.pop(idx)
	return runs

def _rt_lines(runs):
	"""`runs` split at their newlines, for text whose newlines are content (verbatim, xml:space preserve)."""
	lines = [[]]
	for kind, value, chain in runs:
		if kind != 't':
			lines[-1].append((kind, value, chain))
			continue
		for n, part in enumerate(value.split('\n')):
			if n:
				lines.append([])
			if part:
				lines[-1].append((kind, part, chain))
	return lines

def _rt_key(runs, lang):
	"""The text of a paragraph that tells it apart, compared to find each paragraph again after an edit."""
	parts = [value if kind == 't' else _rt_label(value, lang) if kind == 'o' else ' ' for kind, value, chain in runs]
	return _collapse_ws(''.join(parts)).strip()

def _rt_style(chain, family, verbatim):
	"""The CSS of a text inside the elements `chain`, in a verbatim line when `verbatim` is its mark."""
	italic = bold = False
	color = valign = None
	mono = False
	marks = [verbatim] if verbatim else []
	for tag, attrs in chain:
		values = dict(attrs)
		if tag == 'E':
			italic, bold = _RT_E_LOOK.get(values.get('TYPE'), (True, False))
			rgb = values.get('COLOR') or ''
			color = '#' + rgb.lstrip('#') if re.fullmatch(r'#?[0-9A-Fa-f]{6}', rgb) else None
			natural = attrs == _RT_E_FROM_LOOK.get((italic, bold))
		else:
			mono = mono or tag == 'TT'
			if tag in ('SUP', 'SUB'):
				valign = 'super' if tag == 'SUP' else 'sub'
			natural = not attrs
		if not natural:
			marks.append(_rt_mark(tag, attrs))
	families = marks + ([_RT_TT_FAMILY] if mono else ['monospace'] if verbatim else [family] if marks and family else [])
	css = []
	if families:
		css.append('font-family:' + ','.join(f"'{f}'" for f in families))
	if italic:
		css.append('font-style:italic')
	if bold:
		css.append('font-weight:700')
	if valign:
		css.append('vertical-align:' + valign)
	if color:
		css.append('color:' + color)
	return '; '.join(css)

def _rt_block(tag, inner, style=''):
	"""A paragraph-like block; an empty one is marked as such, else Qt drops it on import."""
	if inner:
		return f'<{tag} style="{_html_escape(style, quote=False)}">{inner}</{tag}>' if style else f'<{tag}>{inner}</{tag}>'
	return f'<{tag} style="{_html_escape(_RT_EMPTY + "; " + style, quote=False)}"><br/></{tag}>'


class _RtRender:
	"""ARXML -> editor HTML in one language. Remembers which element each paragraph and verbatim came from (`units`,
	in document order), so that _RtBuild gives them back what the editor does not show: their other languages and attributes."""

	def __init__(self, lang, base, family=''):
		self.lang, self.base, self.family = lang, base, family
		self.units = []
		self.verbatims = {}

	def html(self, state, cls):
		leaf_tag = _rt_leaf_tag(cls)
		if leaf_tag:
			return self.wrapper(state, leaf_tag)
		if issubclass(cls, autosar_r4p0.List):
			return self.list(state)
		return self.blocks(state)

	def wrapper(self, state, leaf_tag):
		leaf = _rt_leaf(state, leaf_tag, self.lang)
		if leaf is None:
			return _rt_block('p', '')
		if leaf_tag != 'L-5' and leaf.get(_RT_XML_SPACE) != 'preserve':
			return _rt_block('p', self.inline(_rt_trim(_rt_runs(leaf, False))))
		return ''.join(_rt_block('p', self.inline(line), 'white-space:pre-wrap') for line in _rt_lines(_rt_runs(leaf, True)))

	def inline(self, runs, verbatim=None):
		out = []
		for kind, value, chain in runs:
			if kind == 't':
				style = _rt_style(chain, self.family, verbatim)
				text = _html_escape(value, quote=False)
				out.append(f'<span style="{_html_escape(style, quote=False)}">{text}</span>' if style else text)
			elif kind == 'br':
				out.append('<br/>')
			else:
				out.append(self.anchor(value))
		return ''.join(out)

	def anchor(self, elem):
		if isinstance(elem.tag, str) and _rt_local(elem.tag) == 'FIGURE':
			src, text = _rt_figure(elem, self.lang, self.base)
			inner = f'<img src="{_html_escape(src)}"/>' if src else _html_escape(text, quote=False)
		else:
			inner = _html_escape(_rt_label(elem, self.lang), quote=False)
		return f'<a href="{_html_escape(_rt_pack(elem))}">{inner}</a>'

	def blocks(self, parent):
		return ''.join(self.block(child) for child in parent if _rt_local(child.tag) != 'VARIATION-POINT')

	def block(self, elem):
		tag = _rt_local(elem.tag)
		if tag == 'P':
			return _rt_block('p', self.para(elem))
		if tag == 'VERBATIM':
			return self.verbatim(elem)
		if tag == 'LIST':
			return self.list(elem)
		return _rt_block('p', self.anchor(elem))

	def para(self, p):
		leaf = _rt_leaf(p, 'L-1', self.lang)
		runs = _rt_trim(_rt_runs(leaf, False)) if leaf is not None else []
		self.units.append(('P', _rt_key(runs, self.lang), p))
		return self.inline(runs)

	def verbatim(self, verbatim):
		group = next(_rt_group_ids)
		self.verbatims[group] = verbatim
		self.units.append(('VERBATIM', group, verbatim))
		mark = f'{_RT_VERBATIM}?g={group}'
		leaf = _rt_leaf(verbatim, 'L-5', self.lang)
		lines = _rt_lines(_rt_runs(leaf, True)) if leaf is not None else [[]]
		style = f"font-family:'{mark}','monospace'"
		return ''.join(_rt_block('pre', self.inline(line, mark), style) for line in lines)

	def list(self, lst):
		tag = 'ol' if lst.get('TYPE') == 'NUMBER' else 'ul'
		out = [f'<{tag}>']
		for item in lst:
			if _rt_local(item.tag) != 'ITEM':
				continue
			content = [c for c in item if _rt_local(c.tag) != 'VARIATION-POINT']
			if content and _rt_local(content[0].tag) == 'P':
				head = self.para(content.pop(0))
			else:
				# The editor shows a paragraph in every item: one that stands for no P keeps the others in step
				head = ''
				self.units.append(('P', '', None))
			nested = []
			while content and _rt_local(content[0].tag) == 'LIST':
				nested.append(self.list(content.pop(0)))
			# Qt merges the list nested in an empty item into the outer list, so an empty item holds a zero-width space
			out.append(f'<li>{head or _RT_ZWSP}' + ''.join(nested) + '</li>')
			# Qt keeps an item's further blocks as indented paragraphs after its <li>; _rt_parse_list puts them back
			out.extend(self.block(c) for c in content)
		out.append(f'</{tag}>')
		return ''.join(out)


# --- editor HTML -> ARXML ---

class _RtPara:
	"""A paragraph of the editor: its runs (kind, value, format), whether it is a verbatim line and of which verbatim."""
	__slots__ = ('runs', 'verbatim', 'group', 'indent')

class _RtList:
	__slots__ = ('ordered', 'items')

	def __init__(self, ordered):
		self.ordered, self.items = ordered, []

_RT_CONTAINER_HTML = frozenset(('html', 'body', 'div', 'table', 'thead', 'tbody', 'tfoot', 'tr', 'td', 'th', 'blockquote', 'center', 'dl', 'dt', 'dd'))
_RT_BLOCK_HTML = frozenset(('p', 'pre', 'li', 'ul', 'ol', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'hr')) | _RT_CONTAINER_HTML

def _rt_css(style):
	props = {}
	for decl in (style or '').split(';'):
		name, sep, value = decl.partition(':')
		if sep:
			props[name.strip().lower()] = value.strip()
	return props

def _rt_families(value):
	return [a or b or c.strip() for a, b, c in re.findall(r"'([^']*)'|\"([^\"]*)\"|([^,]+)", value) if (a or b or c.strip())]

def _rt_format(fmt, elem):
	"""The text format inside HTML element `elem` within format `fmt`."""
	fmt = dict(fmt)
	tag = elem.tag.lower() if isinstance(elem.tag, str) else ''
	if tag in ('i', 'em'):
		fmt['italic'] = True
	elif tag in ('b', 'strong'):
		fmt['bold'] = True
	elif tag in ('tt', 'code', 'kbd', 'samp'):
		fmt['families'] = ['monospace']
	elif tag in ('sup', 'sub'):
		fmt['valign'] = tag.upper()
	elif tag == 'a' and elem.get('href'):
		fmt['href'] = elem.get('href')
	css = _rt_css(elem.get('style'))
	if 'font-style' in css:
		fmt['italic'] = css['font-style'] in ('italic', 'oblique')
	if 'font-weight' in css:
		weight = css['font-weight']
		fmt['bold'] = weight == 'bold' or (weight.isdigit() and int(weight) >= 600)
	if 'font-family' in css:
		fmt['families'] = _rt_families(css['font-family'])
	if 'vertical-align' in css:
		fmt['valign'] = {'super': 'SUP', 'sub': 'SUB'}.get(css['vertical-align'])
	return fmt

def _rt_chain(fmt, verbatim):
	"""The E/TT/SUP/SUB elements around a text of format `fmt`: from the marks in its font families, else from its look."""
	families = fmt.get('families') or []
	marks = [_rt_unmark(f) for f in families if f.startswith(_RT_MARK) and not f.startswith(_RT_VERBATIM)]
	plain = [f.lower() for f in families if not f.startswith(_RT_MARK)]
	by_tag = dict(marks)
	chain = []
	if 'E' in by_tag:
		chain.append(('E', by_tag['E']))
	elif (bool(fmt.get('italic')), bool(fmt.get('bold'))) in _RT_E_FROM_LOOK:
		chain.append(('E', _RT_E_FROM_LOOK[(bool(fmt.get('italic')), bool(fmt.get('bold')))]))
	# A verbatim line is monospace throughout, so there only the editor's own TT font marks a TT
	mono = _RT_TT_FAMILY.lower() in plain if verbatim else any(m in f for f in plain for m in ('mono', 'courier', 'consolas'))
	if 'TT' in by_tag:
		chain.append(('TT', by_tag['TT']))
	elif mono:
		chain.append(('TT', ()))
	valign = next((t for t in ('SUP', 'SUB') if t in by_tag), None)
	if valign:
		chain.append((valign, by_tag[valign]))
	elif fmt.get('valign'):
		chain.append((fmt['valign'], ()))
	return tuple(chain)

def _rt_collect(elem, fmt, runs):
	"""Append the runs of HTML element `elem`. A newline in Qt's HTML only lays out the HTML: a document's line breaks are <br/> and its paragraphs blocks."""
	if elem.text and elem.text.replace('\n', ''):
		runs.append(('t', elem.text.replace('\n', ''), fmt))
	for child in elem:
		if isinstance(child.tag, str):
			tag = child.tag.lower()
			if tag == 'br':
				runs.append(('br', None, fmt))
			elif tag == 'img':
				runs.append(('img', child.get('src') or '', _rt_format(fmt, child)))
			elif tag not in ('ul', 'ol', 'style', 'script', 'head'):
				_rt_collect(child, _rt_format(fmt, child), runs)
		if child.tail and child.tail.replace('\n', ''):
			runs.append(('t', child.tail.replace('\n', ''), fmt))

def _rt_parse_para(elem, fmt):
	fmt = _rt_format(fmt, elem)
	css = _rt_css(elem.get('style'))
	para = _RtPara()
	para.runs = []
	# The line break in an empty paragraph only keeps it open
	if css.get('-qt-paragraph-type') != 'empty':
		_rt_collect(elem, fmt, para.runs)
	if elem.tag.lower() == 'li':
		para.runs = [(k, v.replace(_RT_ZWSP, '') if k == 't' else v, f) for k, v, f in para.runs]
	try:
		para.indent = int(css.get('-qt-block-indent', '0'))
	except ValueError:
		para.indent = 0
	texts = [f for kind, value, f in para.runs if kind == 't' and value.strip('\n')]
	marks = [next((m for m in (f.get('families') or []) if m.startswith(_RT_VERBATIM)), None) for f in (texts or [fmt])]
	para.verbatim = elem.tag.lower() == 'pre' or (bool(marks) and all(marks))
	group = parse_qsl(marks[0].partition('?')[2]) if marks and marks[0] else ()
	para.group = dict(group).get('g')
	para.group = int(para.group) if para.group and para.group.isdigit() else None
	return para

def _rt_list_tail(lst, depth):
	"""The blocks of the last item `depth` list levels down from `lst`, where an indented paragraph after a list belongs."""
	while True:
		if not lst.items:
			lst.items.append([])
		item = lst.items[-1]
		nested = next((b for b in reversed(item) if isinstance(b, _RtList)), None)
		depth -= 1
		if depth <= 0 or nested is None:
			return item
		lst = nested

def _rt_parse_blocks(elems, fmt, text=None):
	"""The blocks (_RtPara, _RtList) of the HTML elements `elems`; `text` is loose text before them."""
	blocks = []
	last_list = None
	def loose(t):
		if t and t.strip():
			para = _RtPara()
			para.runs, para.verbatim, para.group, para.indent = [('t', t, fmt)], False, None, 0
			blocks.append(para)
	loose(text)
	for elem in elems:
		if not isinstance(elem.tag, str):
			loose(elem.tail)
			continue
		tag = elem.tag.lower()
		if tag in ('ul', 'ol'):
			last_list = _rt_parse_list(elem, fmt)
			blocks.append(last_list)
		elif tag in _RT_CONTAINER_HTML and any(isinstance(c.tag, str) and c.tag.lower() in _RT_BLOCK_HTML for c in elem):
			blocks.extend(_rt_parse_blocks(elem, _rt_format(fmt, elem), elem.text))
			last_list = None
		elif tag not in ('head', 'style', 'script', 'meta', 'title', 'hr'):
			para = _rt_parse_para(elem, fmt)
			if para.indent > 0 and last_list is not None:
				_rt_list_tail(last_list, para.indent).append(para)
			else:
				blocks.append(para)
				last_list = None
		loose(elem.tail)
	return blocks

def _rt_parse_list(elem, fmt):
	lst = _RtList(elem.tag.lower() == 'ol')
	for child in elem:
		if not isinstance(child.tag, str):
			continue
		tag = child.tag.lower()
		if tag == 'li':
			item = [_rt_parse_para(child, fmt)]
			item.extend(_rt_parse_list(c, fmt) for c in child if isinstance(c.tag, str) and c.tag.lower() in ('ul', 'ol'))
			lst.items.append(item)
		else:
			_rt_list_tail(lst, 1).extend(_rt_parse_blocks([child], fmt))
	return lst

def _rt_parse(qt_html):
	"""The blocks of the editor's HTML document."""
	if not (qt_html or '').strip():
		return []
	doc = _html_document(qt_html)
	body = doc.find('body')
	return _rt_parse_blocks(body if body is not None else doc, {}, (body if body is not None else doc).text)

def _rt_flat_paras(blocks):
	"""All paragraphs of `blocks` in reading order, those of list items included but an empty item's own line."""
	for block in blocks:
		if isinstance(block, _RtList):
			for item in block.items:
				head = item[0] if item and isinstance(item[0], _RtPara) else None
				empty = head is not None and len(item) > 1 and not any(k != 't' or v.strip() for k, v, f in head.runs)
				yield from _rt_flat_paras(item[1:] if empty else item)
		else:
			yield block

def _rt_resolve(runs, lang, base, verbatim):
	"""Parsed runs (kind, value, format) -> runs (kind, value, chain); an anchor around a kept element becomes that
	element ('o'), with text typed into the anchor around it kept, and the element dropped only when its own text was edited."""
	out = []
	i = 0
	while i < len(runs):
		kind, value, fmt = runs[i]
		href = fmt.get('href') or ''
		if not href.startswith(_RT_HREF):
			out.append((kind, value, _rt_chain(fmt, verbatim) if kind == 't' else ()))
			i += 1
			continue
		j = i + 1
		while j < len(runs) and (runs[j][2].get('href') or '') == href:
			j += 1
		group, i = runs[i:j], j
		elem = _rt_unpack(href)
		# One entry per character typed into the anchor, a line break as a newline, so typed text keeps its own format
		chars = [(k, ch, f) for k, v, f in group if k in ('t', 'br') for ch in (v if k == 't' else '\n')]
		text = ''.join(ch for k, ch, f in chars)
		shown = _rt_shown(elem, lang, base) if elem is not None else None
		if elem is not None and (text == shown or any(k == 'img' for k, v, f in group)):
			out.append(('o', elem, ()))
			continue
		if elem is not None and shown and shown in text:
			at = text.index(shown)
			parts = [chars[:at], None, chars[at + len(shown):]]
		else:
			parts = [chars]
		for part in parts:
			if part is None:
				out.append(('o', elem, ()))
				continue
			for (k, f), same in itertools.groupby(part, key=lambda c: (c[0], id(c[2]))):
				same = list(same)
				out.extend([('br', None, ())] * len(same) if k == 'br' else [('t', ''.join(ch for k, ch, f in same), _rt_chain(same[0][2], verbatim))])
	return out

def _rt_add_text(parent, text):
	if not text:
		return
	if len(parent):
		parent[-1].tail = (parent[-1].tail or '') + text
	else:
		parent.text = (parent.text or '') + text

def _rt_inline(parent, runs, cls, lang, preserve, depth=0):
	"""Append resolved `runs`, their line breaks already in the form `cls` holds them, as the content of `parent`, an
	element of class `cls`. Markup `cls` does not allow is reduced to what it allows: an element to its content, a kept element to its text."""
	i = 0
	while i < len(runs):
		kind, value, chain = runs[i]
		if kind == 't' and len(chain) > depth:
			head = chain[depth]
			j = i + 1
			while j < len(runs) and runs[j][0] == 't' and len(runs[j][2]) > depth and runs[j][2][depth] == head:
				j += 1
			sub = _rt_child_class(cls, head[0])
			if sub is None:
				_rt_inline(parent, runs[i:j], cls, lang, preserve, depth + 1)
			else:
				child = _ET.SubElement(parent, head[0])
				for name, val in head[1]:
					child.set(name, val)
				_rt_inline(child, runs[i:j], sub, lang, preserve, depth + 1)
			i = j
			continue
		if kind == 't':
			_rt_add_text(parent, value if preserve else _collapse_ws(value))
		elif kind in ('br', 'nl'):
			_ET.SubElement(parent, 'BR')
		elif kind == 'o':
			if not isinstance(value.tag, str) or _rt_allows(cls, _rt_local(value.tag)):
				parent.append(copy.deepcopy(value))
			else:
				_rt_add_text(parent, _rt_text(value, lang))
		i += 1

def _rt_fill(leaf, runs, cls, lang, preserve):
	"""Make `runs` the content of text element `leaf`; outside preserving text the whitespace at its ends is not content."""
	runs = list(runs if preserve else _rt_trim(runs))
	breaks = [(kind == 'nl' and preserve) or (kind in ('br', 'nl') and not _rt_allows(cls, 'BR')) for kind, value, chain in runs]
	for n, (kind, value, chain) in enumerate(runs):
		if breaks[n]:
			# A break the text holds as no BR becomes a space or newline, in a neighbouring element's text rather than alone between two: AutoMAT drops whitespace-only text
			before = next((r for r, b in zip(runs[n - 1::-1] if n else [], breaks[n - 1::-1] if n else []) if not b), None)
			after = next((r for r, b in zip(runs[n + 1:], breaks[n + 1:]) if not b), None)
			around = [r for r in (before, after) if r is not None and r[0] == 't']
			chain = () if not around or any(not r[2] for r in around) else around[0][2]
			runs[n] = ('t', '\n' if preserve else ' ', chain)
	_rt_inline(leaf, runs, cls, lang, preserve)
	if not preserve:
		leaf.text = (leaf.text or '').lstrip() or None
		if len(leaf):
			leaf[-1].tail = (leaf[-1].tail or '').rstrip() or None
		elif leaf.text:
			leaf.text = leaf.text.rstrip() or None
	return leaf

def _rt_put_leaf(parent, tag, new, lang, attrs=()):
	"""Make `new` the language `lang` child `tag` of `parent`. An emptied language goes when others remain."""
	old = _rt_leaf(parent, tag, lang)
	if old is not None:
		others = [c for c in parent if _rt_local(c.tag) == tag and c is not old]
		if others and _rt_has_content(old) and not _rt_has_content(new):
			parent.remove(old)
			return
		old.text = new.text
		for child in list(old):
			old.remove(child)
		old.extend(list(new))
		return
	if not _rt_has_content(new):
		return
	new.set('L', lang)
	for name, val in attrs:
		new.set(name, val)
	leaves = [c for c in parent if _rt_local(c.tag) == tag]
	if leaves:
		parent.insert(list(parent).index(leaves[-1]) + 1, new)
	else:
		parent.insert(0, new)

def _rt_pair(old, new):
	"""Index in `old` of each paragraph key in `new` that is the same paragraph, edited or not."""
	pairs = {}
	matcher = difflib.SequenceMatcher(None, old, new, autojunk=False)
	for op, i1, i2, j1, j2 in matcher.get_opcodes():
		if op == 'equal' or (op == 'replace' and i2 - i1 == j2 - j1):
			pairs.update(zip(range(j1, j2), range(i1, i2)))
		elif op == 'replace':
			# Paragraphs split or merged: the most similar ones pair first, keeping their order
			scores = sorted(((difflib.SequenceMatcher(None, old[i], new[j], autojunk=False).ratio(), i, j) for i in range(i1, i2) for j in range(j1, j2)), reverse=True)
			chosen = []
			for score, i, j in scores:
				if score > 0.5 and all(i != ci and j != cj and (i < ci) == (j < cj) for ci, cj in chosen):
					chosen.append((i, j))
			pairs.update((j, i) for i, j in chosen)
	return pairs


class _RtBuild:
	"""Editor blocks -> ARXML in one language; the paragraphs and verbatims _RtRender showed get back their other
	languages and attributes, paragraphs found again by their text, verbatims by the mark on their lines."""

	def __init__(self, lang, base, images, render):
		self.lang, self.base, self.images, self.render = lang, base, images, render
		self.paras = []
		self.placed = {}

	def blocks(self, parent, blocks, cls):
		i = 0
		while i < len(blocks):
			block = blocks[i]
			if isinstance(block, _RtList):
				if _rt_allows(cls, 'LIST'):
					self.list(parent, block, cls)
				else:
					self.blocks(parent, [b for item in block.items for b in item], cls)
				i += 1
			elif block.verbatim:
				j = i + 1
				while j < len(blocks) and isinstance(blocks[j], _RtPara) and blocks[j].verbatim and blocks[j].group in (None, block.group):
					j += 1
				if _rt_allows(cls, 'VERBATIM'):
					self.verbatim(parent, blocks[i:j], cls)
				else:
					for line in blocks[i:j]:
						self.para(parent, line, cls)
				i = j
			else:
				self.para(parent, block, cls)
				i += 1

	def list(self, parent, lst, cls):
		list_cls = _rt_child_class(cls, 'LIST')
		item_cls = _rt_child_class(list_cls, 'ITEM')
		elem = _ET.SubElement(parent, 'LIST', TYPE='NUMBER' if lst.ordered else 'UNNUMBER')
		for item in lst.items:
			self.blocks(_ET.SubElement(elem, 'ITEM'), item, item_cls)

	def para(self, parent, para, cls):
		runs = _rt_resolve(para.runs, self.lang, self.base, para.verbatim)
		if len(runs) == 1 and runs[0][0] == 'o' and not isinstance(runs[0][1].tag, str):
			parent.append(copy.deepcopy(runs[0][1]))
			return
		segment, split = [], False
		for run in runs:
			kind, value = run[0], run[1]
			if kind == 'img' or (kind == 'o' and _rt_local(value.tag) in _RT_BLOCK_TAGS):
				if _rt_trim(segment):
					self.p(parent, segment, cls)
				segment, split = [], True
				if kind == 'img':
					figure = self.figure(value)
					if figure is not None and _rt_allows(cls, 'FIGURE'):
						parent.append(figure)
				elif _rt_allows(cls, _rt_local(value.tag)):
					parent.append(copy.deepcopy(value))
				else:
					segment.append(('t', _rt_text(value, self.lang), ()))
			else:
				segment.append(run)
		if _rt_trim(segment) or not split:
			self.p(parent, segment, cls)

	def p(self, parent, runs, cls):
		p_cls = _rt_child_class(cls, 'P')
		p = _ET.SubElement(parent, 'P')
		_rt_fill(_ET.SubElement(p, 'L-1', L=self.lang), runs, _rt_child_class(p_cls, 'L-1'), self.lang, False)
		self.paras.append((_rt_key(_rt_trim(runs), self.lang), p))

	def verbatim(self, parent, lines, cls):
		leaf_cls = _rt_child_class(_rt_child_class(cls, 'VERBATIM'), 'L-5')
		leaf = _ET.Element('L-5', L=self.lang)
		leaf.set(_RT_XML_SPACE, 'preserve')
		runs = []
		for n, line in enumerate(lines):
			if n:
				runs.append(('nl', None, ()))
			runs.extend(_rt_resolve(line.runs, self.lang, self.base, True))
		_rt_fill(leaf, runs, leaf_cls, self.lang, True)
		old = self.render.verbatims.get(lines[0].group)
		if old is not None and id(old) not in self.placed:
			elem = copy.deepcopy(old)
			elem.tail = None
			_rt_put_leaf(elem, 'L-5', leaf, self.lang)
			self.placed[id(old)] = elem
		elif _rt_has_content(leaf):
			elem = _ET.Element('VERBATIM')
			elem.append(leaf)
		else:
			return
		parent.append(elem)

	def figure(self, src):
		"""A FIGURE for an image inserted in the editor, None for an image whose file is not known."""
		path = self.images.get(src)
		if path:
			href = os.path.basename(path)
		elif src and not src.startswith('data:'):
			href = os.path.basename(src)
		else:
			return None
		figure = _ET.Element('FIGURE')
		graphic = _ET.SubElement(_ET.SubElement(figure, 'L-GRAPHIC', L=self.lang), 'GRAPHIC')
		_ET.SubElement(graphic, 'SHORT-LABEL').text = href
		_ET.SubElement(graphic, 'CATEGORY').text = 'IMG'
		return figure

	def finish(self, root, state):
		"""Give the paragraphs found again their other languages, attributes and variation points, drop empty new ones,
		and keep what other languages hold of paragraphs and verbatims removed in this one. `state` is the content
		the editor showed, which the paragraphs found again come from."""
		old = [(key, p) for kind, key, p in self.render.units if kind == 'P']
		pairs = _rt_pair([key for key, p in old], [key for key, p in self.paras])
		shelled = set()
		self.parents, old_parents = _xml_parents(root), _xml_parents(state)
		for j, (key, new) in enumerate(self.paras):
			parent = self.parents[new]
			old_p = old[pairs[j]][1] if j in pairs else None
			if old_p is None:
				if not _rt_has_content(new[0]):
					parent.remove(new)
				continue
			shell = copy.deepcopy(old_p)
			shell.tail = None
			_rt_put_leaf(shell, 'L-1', new[0], self.lang)
			parent[list(parent).index(new)] = shell
			self.parents[shell] = parent
			self.placed[id(old_p)] = shell
			# An item and its list take the attributes and variation point of those the paragraph came from
			new_up, old_up = parent, old_parents.get(old_p)
			for tag in ('ITEM', 'LIST'):
				if new_up is None or old_up is None or _rt_local(new_up.tag) != tag or _rt_local(old_up.tag) != tag or new_up in shelled:
					break
				shelled.add(new_up)
				kind = new_up.get('TYPE')
				for name, val in old_up.attrib.items():
					new_up.set(name, val)
				if tag == 'LIST' and kind is not None and (kind != 'UNNUMBER' or old_up.get('TYPE') is not None):
					new_up.set('TYPE', kind)
				elif tag == 'LIST' and kind == 'UNNUMBER' and old_up.get('TYPE') is None:
					del new_up.attrib['TYPE']
				new_up.extend(copy.deepcopy(c) for c in old_up if _rt_local(c.tag) == 'VARIATION-POINT')
				new_up, old_up = self.parents.get(new_up), old_parents.get(old_up)
		self.keep_other_languages(root)
		for tag in ('ITEM', 'LIST'):
			for elem in list(root.iter(tag)):
				if elem is not root and not any(_rt_local(c.tag) not in ('VARIATION-POINT', '') for c in elem if isinstance(c.tag, str)):
					self.parents[elem].remove(elem)
		return root

	def keep_other_languages(self, root):
		"""An edit in one language never removes another: a removed paragraph or verbatim that holds other languages
		stays with those, after what now stands for the paragraph or verbatim before it."""
		after, front = None, []
		for kind, key, old in self.render.units:
			if old is None:
				continue
			placed = self.placed.get(id(old))
			if placed is not None:
				after = placed
				continue
			leaf_tag = 'L-1' if kind == 'P' else 'L-5'
			rest = copy.deepcopy(old)
			rest.tail = None
			for leaf in [c for c in rest if _rt_local(c.tag) == leaf_tag and _rt_lang(c) == self.lang]:
				rest.remove(leaf)
			if not any(_rt_has_content(c) for c in rest if _rt_local(c.tag) == leaf_tag):
				continue
			if after is not None:
				parent = self.parents[after]
				parent.insert(list(parent).index(after) + 1, rest)
				self.parents[rest] = parent
				after = rest
			else:
				front.append(rest)
		first = next((self.placed[id(old)] for kind, key, old in self.render.units if old is not None and id(old) in self.placed), None)
		for rest in front:
			if first is not None:
				parent = self.parents[first]
				parent.insert(list(parent).index(first), rest)
				self.parents[rest] = parent
			elif _rt_local(root.tag) == 'LIST':
				_ET.SubElement(root, 'ITEM').append(rest)
			else:
				root.append(rest)


def _rt_merge(state, cls, qt_html, lang, base, images, render):
	"""`state` with its language `lang` content replaced by the editor's HTML `qt_html`, which `render` made from it."""
	blocks = _rt_parse(qt_html)
	leaf_tag = _rt_leaf_tag(cls)
	if leaf_tag:
		old = _rt_leaf(state, leaf_tag, lang)
		preserve = leaf_tag == 'L-5' or (old is not None and old.get(_RT_XML_SPACE) == 'preserve')
		leaf_cls = _rt_child_class(cls, leaf_tag)
		parts = []
		for para in _rt_flat_paras(blocks):
			resolved = _rt_resolve(para.runs, lang, base, para.verbatim)
			# What the text cannot hold becomes its text; a paragraph of nothing else (an image, say) adds no empty line
			part = [('t', _rt_text(v, lang), c) if k == 'o' and isinstance(v.tag, str) and not _rt_allows(leaf_cls, _rt_local(v.tag)) else (k, v, c)
				for k, v, c in resolved if k != 'img']
			part = part if preserve else _rt_trim(part)
			if resolved and not any(k != 't' or v for k, v, c in part):
				continue
			parts.append(part)
		if not preserve:
			while parts and not parts[0]:
				parts.pop(0)
			while parts and not parts[-1]:
				parts.pop()
		runs = []
		for n, part in enumerate(parts):
			if n:
				runs.append(('nl', None, ()))
			runs.extend(part)
		leaf = _rt_fill(_ET.Element(leaf_tag), runs, leaf_cls, lang, preserve)
		root = copy.deepcopy(state)
		space = {'L-5': 'preserve', 'L-10': 'default'}.get(leaf_tag)
		_rt_put_leaf(root, leaf_tag, leaf, lang, ((_RT_XML_SPACE, space),) if space else ())
		return root
	build = _RtBuild(lang, base, images, render)
	keep = [copy.deepcopy(c) for c in state if _rt_local(c.tag) == 'VARIATION-POINT']
	root = _ET.Element(state.tag, dict(state.attrib))
	if issubclass(cls, autosar_r4p0.List):
		# A list holds items only: its own items come as they are, any other block becomes an item of its own
		holder = _ET.Element('ITEM')
		build.blocks(holder, blocks, autosar_r4p0.Item)
		lists = [b for b in blocks if isinstance(b, _RtList)]
		if lists and lists[0].ordered != (state.get('TYPE') == 'NUMBER'):
			root.set('TYPE', 'NUMBER' if lists[0].ordered else 'UNNUMBER')
		for child in list(holder):
			if _rt_local(child.tag) == 'LIST':
				root.extend(c for c in list(child) if _rt_local(c.tag) == 'ITEM')
			else:
				_ET.SubElement(root, 'ITEM').append(child)
	else:
		build.blocks(root, blocks, cls)
	root.extend(keep)
	return build.finish(root, state)

def _rt_problem(elem, cls, path=None):
	"""Where `elem`, an element of class `cls`, breaks its schema (a child or text it may not hold), None when it does not."""
	path = path or _rt_local(elem.tag)
	if not hasattr(cls, '_xmlchildren'):
		return f'{path}: no elements allowed here' if len(elem) and any(isinstance(c.tag, str) for c in elem) else None
	if not _rt_text_allowed(cls) and any(t and t.strip() for t in [elem.text] + [c.tail for c in elem]):
		return f'{path}: text is not allowed here'
	for child in elem:
		if not isinstance(child.tag, str):
			continue
		tag = _rt_local(child.tag)
		if not _rt_allows(cls, tag):
			return f'{path}: {tag} is not allowed here'
		sub = _rt_child_class(cls, tag)
		problem = _rt_problem(child, sub, f'{path}/{tag}') if sub is not None else None
		if problem:
			return problem
	return None

def _rt_caps(cls):
	"""The markup the editor offers for content of class `cls`: the inline elements of its text, and FIGURE where images fit."""
	leaf_tag = _rt_leaf_tag(cls)
	if leaf_tag:
		text_cls, block_cls = _rt_child_class(cls, leaf_tag), None
	else:
		block_cls = autosar_r4p0.Item if issubclass(cls, autosar_r4p0.List) else cls
		text_cls = _rt_child_class(_rt_child_class(block_cls, 'P'), 'L-1')
	caps = {tag for tag in ('E', 'TT', 'SUP', 'SUB') if _rt_allows(text_cls, tag)}
	if block_cls is not None and _rt_allows(block_cls, 'FIGURE'):
		caps.add('FIGURE')
	return caps

class HostContext:
	"""What GoMAT's view components ask of the program showing them.

	The models, views, delegates and dialogs below know nothing about a main
	window: everything they need from their surroundings they ask of
	`context`, the module-level instance of this class. GoMAT's own
	MainWindow installs a WindowContext that answers from its toolbar and
	docks; a program that shows the components inside its own windows
	(ExtractEditor) installs its own. The defaults here make the components
	usable with no host at all (tests, scripts)."""

	def targetFile(self):
		"""The file edits go into, '' for "no file chosen" (the editor then picks)."""
		return ''

	def targetFileColor(self):
		"""The text colour of a row stored in the target file (a host paints it in its own colour)."""
		return QApplication.palette().color(QPalette.Highlight)

	def fileChoices(self):
		"""The files a user may be asked to choose between."""
		from AutoMAT import autosar
		return sorted(autosar.file())

	def scrollTo(self, target):
		"""Show `target` in the tree it belongs to. Returns (model, index) or (None, None)."""
		return None, None

	def hex(self):
		"""Integers shown as hex."""
		return False

	def showNonExisting(self):
		"""BSW trees list the sub-containers a configuration could have but does not."""
		return True

	def validationModel(self):
		"""The error list validation fills, or None when the host shows none."""
		return None

	def dialogParent(self):
		"""The widget dialogs and message boxes are parented to."""
		return None

	def raisePropertyView(self):
		"""The property view got new content: bring it forward if it is hidden behind a tab."""

	def extendContextMenu(self, menu, view, index):
		"""Add the host's own entries to the right-click `menu` of `view` at `index`, any column.

		Called before the menu opens; for a column GoMAT has no menu for, the
		menu opens only when the host added something. Returns the signal
		connections made, which GoMAT disconnects when the menu closes."""
		return []


context = HostContext()


class _RtTextEdit(QTextEdit):
	"""The text field of RichTextEditDialog."""
	def insertFromMimeData(self, source):
		html = source.html() if source.hasHtml() else ''
		if 'qrichtext' not in html:
			super().insertFromMimeData(source)
			return
		# Qt imports a copied selection that begins in a list item without its list; HTML Qt wrote holds the selection only
		html = html.replace('<!--StartFragment-->', '').replace('<!--EndFragment-->', '')
		self.textCursor().insertFragment(QTextDocumentFragment.fromHtml(html, self.document()))
		self.ensureCursorVisible()

class RichTextEditDialog(QDialog):
	"""Edits the documentation content `state` (namespace-free ARXML of a container of class `cls`) as rich text,
	one language at a time; 'Show ARXML' shows and edits the whole content, every language, as ARXML text."""
	def __init__(self, parent, title, state, cls, base=''):
		super().__init__(parent)
		self.setWindowTitle(title)
		self.resize(600, 400)
		self._state = state
		self._cls = cls
		self._base = base
		self._image_files = {}
		self._showingXml = False
		self._render = None
		langs = _rt_languages(state)
		self._lang = _rt_default_lang(langs)
		layout = QVBoxLayout(self)
		# Toolbar -- only offer the formatting the target content model actually allows.
		toolbar = QToolBar(self)
		caps = _rt_caps(cls)
		if 'E' in caps:
			self._addFormatAction(toolbar, 'E (emphasis)', 'Ctrl+E', self._toggleEmphasis)
		if 'TT' in caps:
			self._addFormatAction(toolbar, 'TT (code)', 'Ctrl+T', self._toggleCode)
		if 'SUP' in caps:
			self._addFormatAction(toolbar, 'SUP', 'Ctrl+Shift+Up', self._toggleSuperscript)
		if 'SUB' in caps:
			self._addFormatAction(toolbar, 'SUB', 'Ctrl+Shift+Down', self._toggleSubscript)
		if 'FIGURE' in caps:
			toolbar.addSeparator()
			insertImgAction = toolbar.addAction('Insert Image')
			insertImgAction.triggered.connect(self._insertImage)
		layout.addWidget(toolbar)
		btnRow = QHBoxLayout()
		self._xmlBtn = QPushButton('Show ARXML', self)
		self._xmlBtn.setCheckable(True)
		self._xmlBtn.clicked.connect(self._toggleXmlView)
		btnRow.addWidget(self._xmlBtn)
		btnRow.addStretch()
		btnRow.addWidget(QLabel('Language', self))
		self._langBox = QComboBox(self)
		self._langBox.addItems(langs + [m.value for m in autosar_r4p0.SimpleTypes.LEnum if m.value not in langs])
		self._langBox.setCurrentText(self._lang)
		self._langBox.currentTextChanged.connect(self._switchLanguage)
		btnRow.addWidget(self._langBox)
		layout.addLayout(btnRow)
		self.editor = _RtTextEdit(self)
		layout.addWidget(self.editor)
		buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, self)
		buttons.accepted.connect(self.accept)
		buttons.rejected.connect(self.reject)
		layout.addWidget(buttons)
		self._show()
	def _show(self):
		"""Show the content's current language as rich text."""
		self._render = _RtRender(self._lang, self._base, self.editor.document().defaultFont().family())
		self.editor.setHtml(self._render.html(self._state, self._cls))
	def _take(self):
		"""Fold what the editor shows into the content. Raises ValueError for ARXML text that does not parse."""
		if not self._showingXml:
			self._state = _rt_merge(self._state, self._cls, self.editor.toHtml(), self._lang, self._base, self._image_files, self._render)
			return
		try:
			state = _strip_namespaces(_xml_parse(self.editor.toPlainText().encode('utf-8')))
		except _ET.ParseError as e:
			raise ValueError(f'The ARXML text does not parse: {e}')
		if state.tag != self._state.tag:
			raise ValueError(f'The ARXML text must be one {self._state.tag} element, not {state.tag}')
		self._state = state
	def content(self):
		"""The edited content, every language, as a namespace-free element; once accepted, the content OK checked."""
		if self.result() != QDialog.Accepted:
			self._take()
		return self._state
	def _warn(self, text):
		from PySide6.QtWidgets import QMessageBox
		QMessageBox.warning(self, 'Rich-text editor', text)
	def _switchLanguage(self, lang):
		try:
			self._take()
		except ValueError as e:
			self._warn(str(e))
			self._langBox.blockSignals(True)
			self._langBox.setCurrentText(self._lang)
			self._langBox.blockSignals(False)
			return
		self._lang = lang
		if not self._showingXml:
			self._show()
	def _toggleXmlView(self, checked):
		try:
			self._take()
		except ValueError as e:
			self._warn(str(e))
			self._xmlBtn.setChecked(not checked)
			return
		self._showingXml = checked
		if checked:
			# AUTOSAR writes an empty element as <X></X>, so the ARXML view shows it so too
			self.editor.setPlainText(_xml_text(self._state, pretty=True, expand_empty=True))
		else:
			self._show()
	def accept(self):
		"""Close only on content its schema allows: anything else would be dropped when written to the model."""
		try:
			self._take()
			problem = _rt_problem(self._state, self._cls)
		except ValueError as e:
			problem = str(e)
		if problem:
			self._warn(problem)
			return
		super().accept()
	def _addFormatAction(self, toolbar, text, shortcut, slot):
		from PySide6.QtGui import QKeySequence
		action = toolbar.addAction(text)
		action.setCheckable(True)
		action.setShortcut(QKeySequence(shortcut))
		action.toggled.connect(slot)
	def _format(self, change):
		"""Apply `change` to the character format of each part of the selection, or to the format typed next."""
		cursor = self.editor.textCursor()
		if not cursor.hasSelection():
			self.editor.setCurrentCharFormat(change(self.editor.currentCharFormat()))
			return
		start, end = cursor.selectionStart(), cursor.selectionEnd()
		part = QTextCursor(self.editor.document())
		pos = start
		while pos < end:
			part.setPosition(pos)
			part.movePosition(QTextCursor.NextCharacter, QTextCursor.KeepAnchor)
			fmt = part.charFormat()
			stop = pos + 1
			while stop < end:
				part.setPosition(stop)
				part.movePosition(QTextCursor.NextCharacter, QTextCursor.KeepAnchor)
				if part.charFormat() != fmt:
					break
				stop += 1
			part.setPosition(pos)
			part.setPosition(stop, QTextCursor.KeepAnchor)
			part.setCharFormat(change(fmt))
			pos = stop
	@staticmethod
	def _unmarked(fmt, *tags):
		"""`fmt` without the font-family marks of the elements `tags`, which would otherwise keep them alive."""
		families = [f for f in fmt.fontFamilies() or [] if not (f.startswith(_RT_MARK) and _rt_unmark(f)[0] in tags)]
		fmt.setFontFamilies(families)
		return fmt
	def _toggleEmphasis(self, checked):
		def change(fmt):
			fmt.setFontItalic(checked)
			if not checked:
				fmt.setFontWeight(QFont.Normal)
				self._unmarked(fmt, 'E')
			return fmt
		self._format(change)
	def _toggleCode(self, checked):
		def change(fmt):
			families = [f for f in self._unmarked(fmt, 'TT').fontFamilies() or [] if f.startswith(_RT_MARK)]
			verbatim = any(f.startswith(_RT_VERBATIM) for f in families)
			fmt.setFontFamilies(families + ([_RT_TT_FAMILY] if checked else ['monospace'] if verbatim else []))
			return fmt
		self._format(change)
	def _toggleSuperscript(self, checked):
		self._format(lambda fmt: self._valign(fmt, QTextCharFormat.VerticalAlignment.AlignSuperScript if checked else None))
	def _toggleSubscript(self, checked):
		self._format(lambda fmt: self._valign(fmt, QTextCharFormat.VerticalAlignment.AlignSubScript if checked else None))
	def _valign(self, fmt, align):
		fmt.setVerticalAlignment(align or QTextCharFormat.VerticalAlignment.AlignNormal)
		if align is None:
			self._unmarked(fmt, 'SUP', 'SUB')
		return fmt
	def _insertImage(self):
		filepath, _ = QFileDialog.getOpenFileName(self, 'Select Image', '', 'Images (*.png *.jpg *.svg *.gif *.bmp)')
		if not filepath:
			return
		try:
			import base64
			with open(filepath, 'rb') as f:
				b64 = base64.b64encode(f.read()).decode()
			ext = os.path.splitext(filepath)[1].lstrip('.')
			if ext == 'svg':
				ext = 'svg+xml'
			data_uri = f'data:image/{ext};base64,{b64}'
			# Track the image file for saving back
			self._image_files[data_uri] = filepath
			cursor = self.editor.textCursor()
			from PySide6.QtGui import QTextImageFormat
			from PySide6.QtGui import QImage
			img = QImage()
			img.loadFromData(base64.b64decode(b64))
			img_fmt = QTextImageFormat()
			img_fmt.setName(data_uri)
			# Scale to max 400px wide, keep aspect ratio
			w, h = img.width(), img.height()
			if w > 400:
				h = int(h * 400 / w)
				w = 400
			img_fmt.setWidth(w)
			img_fmt.setHeight(h)
			cursor.insertImage(img_fmt)
		except Exception as e:
			print(f'Error inserting image: {e}')
	def getImageFiles(self):
		"""Return mapping of data URIs to file paths for images in the editor."""
		return self._image_files
	def toHtml(self):
		return self.editor.toHtml()

def _find_mixed_targets(cont):
	"""Find all MixedStringBase children in a container."""
	if isinstance(cont, complexbase.MixedStringBase):
		return [cont]
	targets = []
	for agg in cont.aggregations():
		if agg.upperMultiplicity() == 1 and agg:
			targets.extend(_find_mixed_targets(agg[0]))
		else:
			for child in agg:
				targets.extend(_find_mixed_targets(child))
	return targets

def _rt_mixed_ancestor(cont):
	"""The nearest documentation block (DocumentationBlock, TopicContent) holding `cont`, None when there is none."""
	parent = cont.parent()
	while isinstance(parent, complexbase.ContainerBase):
		if isinstance(parent, _PROSE_MIXED):
			return parent
		parent = parent.parent()
	return None

def _rt_xml_path(ancestor, cont):
	"""(tag, n) steps from `ancestor` down to `cont`: at each level the n-th child element with that tag."""
	steps = []
	while cont is not ancestor:
		parent = cont.parent()
		tag = cont._node().local_name
		if isinstance(parent, complexbase.MixedStringBase):
			siblings = list(parent.children())
		else:
			siblings = [c for agg in parent.aggregations() for c in (agg if agg.upperMultiplicity() > 1 else [agg[0]] if agg else [])]
		same = [c for c in siblings if isinstance(c, complexbase.ContainerBase) and c._node() is not None and c._node().local_name == tag]
		steps.append((tag, next(n for n, c in enumerate(same) if c is cont)))
		cont = parent
	return steps[::-1]

def _rt_write_leaves(target, cls, state, file):
	"""Write the per-language children of multi-language wrapper `state` to `target`, a wrapper or the empty
	aggregation of one. Returns whether the model changed."""
	from AutoMAT import files as _files
	leaf_tag = _rt_leaf_tag(cls)
	agg = _RT_LEAF_AGGS[leaf_tag]
	wanted = [c for c in state if _rt_local(c.tag) == leaf_tag]
	if isinstance(target, complexbase.Aggregation):
		if not wanted:
			return False
		wrapper_ed, have = getattr(target.parent().editor(file), target.name()), []
	else:
		wrapper_ed, have = target.editor(file), list(getattr(target, agg))
	changed = False
	for want in wanted:
		lang = want.get('L')
		leaf = next((h for h in have if h._node().attr_get('L') == lang), None)
		if leaf is None:
			leaf_ed = getattr(wrapper_ed, agg).append()
			if lang:
				leaf_ed.l = lang
			leaf = leaf_ed.model()
			changed = True
		else:
			have.remove(leaf)
		node = leaf._node()
		for name, value in want.attrib.items():
			name = 'xml:space' if name == _RT_XML_SPACE else name
			if node.attr_get(name) != value:
				# Attribute set on the node: AutoMAT's xmlSpace attribute writes an unqualified 'space'
				node.attr_set(name, value)
				_files.modified(node.base)
				changed = True
		inner = _rt_inner(want)
		if _rt_inner(_rt_state(leaf)) != inner:
			# The mixed-content setter, not leaf._set: that one sets markup-free text as the leading text only and keeps the old markup after it
			complexbase.MixedStringBase._set(leaf, file, inner)
			changed = True
	for leaf in have:
		leaf.editor(file).delete()
		changed = True
	return changed

def _create_html_editable(binding, file):
	"""Create the not-yet-existing single child `binding` (a documentation block) in `file` and return it."""
	getattr(binding.parent().editor(file), binding.name()).model()
	return getattr(binding.parent(), binding.name())

def _rt_write(target, cls, state, file):
	"""Write edited content `state` to `target`: a container, or the empty aggregation of one to create.
	Returns whether the model changed."""
	if _rt_leaf_tag(cls):
		return _rt_write_leaves(target, cls, state, file)
	if isinstance(target, complexbase.Aggregation):
		if not len(state):
			return False
		target = _create_html_editable(target, file)
	elif _rt_inner(_rt_state(target)) == _rt_inner(state) and dict(state.attrib) == dict(_rt_state(target).attrib):
		return False
	if isinstance(target, _PROSE_MIXED):
		target._set(file, _rt_inner(state))
		return True
	# A list or item has no content setter: write it through the documentation block holding it
	ancestor = _rt_mixed_ancestor(target)
	whole = _rt_state(ancestor)
	parent, elem = None, whole
	for tag, n in _rt_xml_path(ancestor, target):
		parent, elem = elem, [c for c in elem if _rt_local(c.tag) == tag][n]
	if issubclass(cls, autosar_r4p0.List) and not any(_rt_local(c.tag) == 'ITEM' for c in state):
		parent.remove(elem)
	else:
		state.tail = elem.tail
		parent[list(parent).index(elem)] = state
	ancestor._set(file, _rt_inner(whole))
	return True

def _edit_mixed_content(parent_widget, cont, selectedFile=None):
	"""Edit the documentation content of `cont` in the rich-text dialog and write it back. `cont` is a container,
	or the empty single aggregation of one, which is then created in the chosen file on OK. Returns whether the model changed."""
	if isinstance(cont, complexbase.Aggregation):
		cls = cont._get_desttype_class()
		node = cont.parent()._node()
		if selectedFile is None:
			selectedFile = context.targetFile() or None
		state = _ET.Element(cont._element._xmlname)
	else:
		cls = type(cont)
		node = cont._node()
		state = _rt_state(cont)
	base = selectedFile or (node.base if node is not None else '')
	dlg = RichTextEditDialog(parent_widget, f'Edit {cont}', state, cls, base)
	accepted = dlg.exec() == QDialog.Accepted
	# Parented to the view, the dialog would stay until the view goes: one more per edit
	dlg.deleteLater()
	if not accepted:
		return False
	content = dlg.content()
	try:
		changed = _rt_write(cont, cls, content, selectedFile)
	except Exception as e:
		import traceback
		vprint(f'rich-text editor could not write {cont}:\n{traceback.format_exc()}')
		from PySide6.QtWidgets import QMessageBox
		QMessageBox.warning(parent_widget, 'Error', str(e))
		return False
	# A GRAPHIC names its file relative to the ARXML file: copy each image inserted in the editor next to it
	destdir = os.path.dirname(base) if base else ''
	arxml = _xml_text(content)
	if destdir:
		import shutil
		for srcpath in dlg.getImageFiles().values():
			name = os.path.basename(srcpath)
			if name and name in arxml:
				dest = os.path.join(destdir, name)
				try:
					if os.path.abspath(dest) != os.path.abspath(srcpath):
						shutil.copyfile(srcpath, dest)
				except OSError as copy_err:
					# The figure refers to the image by name: without the copy it shows nothing, which the user must know
					from PySide6.QtWidgets import QMessageBox
					QMessageBox.warning(parent_widget, 'Image not copied', f'Could not copy figure image {srcpath} to {dest}: {copy_err}')
	return changed

PadLockIcon=QIcon(os.path.join(iconpath,'padlock.svg'))
ErrorIcon=QIcon(os.path.join(iconpath,'error.svg'))
WarnIcon=QIcon(os.path.join(iconpath,'warning.svg'))
InfoIcon=QIcon(os.path.join(iconpath,'info.svg'))


def _statusIcon(status):
	"""The icon of a status(), the validation finding of a row: WarnIcon for a Warning, InfoIcon for an Info, ErrorIcon for anything else."""
	return WarnIcon if isinstance(status, Warning) else InfoIcon if isinstance(status, Info) else ErrorIcon

def _statusLine(status):
	"""A status() as a line of text: what kind of finding it is, then the requirements it rests on and its description."""
	return ('Warning: ' if isinstance(status, Warning) else 'Info: ' if isinstance(status, Info) else 'Error: ') + str(status)

def _rowStatus(automat):
	"""The validation finding to show on a tree row, None when there is none: for an aggregation of at most one value the more severe of its own and its value's.

	A rule that raises is an Error finding of validate(), which also prints where the rule raised. Anything else that raises leaves the row with what was found before it,
	and goes to vprint() only, so nothing shows it unless verbose printing is on."""
	finding = None
	if _validation_in_progress:
		return finding
	try:
		finding = automat.validate()
		if automat and isinstance(automat, complexbase.Aggregation) and automat.upperMultiplicity() == 1:
			finding = _worse(finding, automat[0].validate())
	except Exception as e:
		vprint(f'Unexpected exception in rule file {e.__traceback__.tb_next.tb_frame.f_code.co_filename}:{e.__traceback__.tb_next.tb_frame.f_lineno} for {automat}: {e}')
	return finding


# Module-level flag set True while the validation worker thread is running.
# Consulted by Model.status() / EcucModel.status() / ValidationErrorModel to skip
# per-paint validate() calls — otherwise the main thread spends all its GIL-holding
# time on Python validation work and UI events (mouse clicks!) never get processed.
class ValidationWorker(QObject):
	"""Walks the entire AUTOSAR model, validating each container and its aggregations.
	Emits errors_batch(list[(target, message)]) periodically and finished_signal() when done.
	Yields the GIL often so the UI thread stays responsive."""
	errors_batch = Signal(list)
	finished_signal = Signal()
	SKIP_AGGR = frozenset(('adminData', 'relatedTraceItem'))
	SKIP_TYPES = (autosar_r4p0.EcucModuleDef,)
	
	def _validate_one(self, target):
		"""Run validate() on a container or aggregation, returning the error message or '' if OK."""
		# Count EVERY validate call (containers and aggregations alike) and
		# yield to the event loop on elapsed time, not call count alone --
		# a few slow rules must not freeze the GUI for seconds between
		# yields.
		self.count += 1
		if self.count >= 50:
			self.count = 0
			now = self._monotonic()
			# Flush found errors at most every 5s so the dock isn't
			# constantly repainting.
			if now - self.last_emit >= 5.0 and self.batch:
				self.errors_batch.emit(self.batch)
				self.batch = []
				self.last_emit = now
			if now - self.last_yield >= 0.1:
				self.last_yield = now
				QApplication.processEvents()
		try:
			if target.validate():
				self.batch.append(target)
		except Exception as e:
			import traceback, sys
			# Print unconditionally — easier to diagnose stale cclass-attr
			# access bugs without needing -v.
			print(f"Exception while running rule checker on {target!r}: {e}",
			      file=sys.stderr)
			print(traceback.format_exc(), file=sys.stderr)
			# ignore non-validation exceptions (rule file bugs)


	def _validate(self, cont):
		if isinstance(cont, self.SKIP_TYPES):
			return
		self._validate_one(cont)
		if isinstance(cont, autosar_r4p0.EcucModuleConfigurationValues):
			# override validator
			self._validateAggregations = self._validateEcucAggregations
			self._validateAggregations(cont)
			# restore it
			del self._validateAggregations
		else:
			self._validateAggregations(cont)

	def _validateAggregations(self, cont):
		for aggr in cont.aggregations():
			if aggr.name() in self.SKIP_AGGR:
				continue
			self._validate_one(aggr)
			for child in aggr:
				if cont is autosar:
					try:
						if child.shortName.val() == 'AUTOSAR':
							continue
					except Exception:
						pass
				self._validate(child)
				
	def _validateEcucAggregations(self, cont):
		for aggr in cont.ecucAggregations():
			self._validate_one(aggr)
			for child in aggr:
				self._validate(child)
		
	def run(self, root=None):
		import time
		from AutoMAT import autosar as _autosar
		# Aggregation names to skip entirely (aggregation itself + its contents):
		#   adminData          — metadata-only subtree; validation noise, not user content
		#   relatedTraceItem   — cross-references frequently point outside the loaded model
		self.batch = []
		self._monotonic = time.monotonic
		self.last_emit = self.last_yield = time.monotonic()
		self.count = 0
		self._validate(root if root is not None else _autosar)
		if self.batch:
			self.errors_batch.emit(self.batch)
		self.finished_signal.emit()


class ValidationErrorModel(QAbstractTableModel):
	"""Two-column model: column 0 = error icon, column 1 = '<path>: <message>'.
	On every Qt.DecorationRole repaint of column 0, the container is re-validated.
	If the error has cleared, the row is removed."""
	def __init__(self, parent=None):
		super().__init__(parent)
		self._errors = []  # sorted repr strings of the targets, evaluated again on every use so a reload or delete never leaves a dead container behind
		self._errorset = set()
		self._msgcache = {}  # repr string -> last finding

	def headerData(self, section, orientation, role=Qt.DisplayRole):
		if role == Qt.DisplayRole and orientation == Qt.Horizontal:
			return ('Container', 'Error')[section] if section < 2 else ''
		return None

	def rowCount(self, parent=None):
		if parent is not None and parent.isValid():
			return 0
		return len(self._errors)

	def columnCount(self, parent=None):
		return 2

	def addErrors(self, batch):
		"""Insert the failing targets as the texts _reprOf() gives them, skipping the ones already listed."""
		batch = {_reprOf(target) for target in batch} - self._errorset
		self._errorset |= batch
		for key in batch:
			idx = bisect.bisect_right(self._errors, key)
			self.beginInsertRows(QModelIndex(), idx, idx)
			self._errors.insert(idx, key)
			self.endInsertRows()

	def target(self, row):
		"""The container or aggregation of a row, None once it is gone from the model."""
		return _evalRepr(self._errors[row])

	def clear(self):
		if not self._errors:
			return
		self.beginResetModel()
		self._errors = []
		self._errorset = set()
		self._msgcache = {}
		self.endResetModel()

	def data(self, index, role=Qt.DisplayRole):
		if not index.isValid():
			return None
		row = index.row()
		if row >= len(self._errors):
			return None
		key = self._errors[row]
		target = _evalRepr(key)
		if target is None:
			# The container is gone: the row must go away, but not from inside data() while the view iterates the model, so defer to the event loop
			QTimer.singleShot(0, lambda k=key: self._dropTarget(k))
			return None
		error = self._msgcache.get(key)
		if error is None or not _validation_in_progress:
			# Re-validate so a fixed error drops its row, but not during a validation run: its processEvents() slices repaint this table and re-running heavy rules per visible cell froze the GUI, so the first evaluation's cached message is shown
			error = target.validate()
			if not error:
				QTimer.singleShot(0, lambda k=key: self._dropTarget(k))
				return None
			self._msgcache[key] = error
		match role:
			case Qt.DecorationRole:
				if index.column() == 0:
					return _statusIcon(error)
				return
			case Qt.DisplayRole:
				if index.column() == 0:
					if isinstance(target, complexbase.Aggregation):
						return target.name()
					if isinstance(target, autosar_r4p0.Group.Referrable):
						return target.shortName.val()
					if isinstance(target, autosar_r4p0.Group.EcucIndexableValue):
						binding = target.ecucBinding()
					else:
						binding = target.binding()
					if binding.upperMultiplicity() == 1:
						return binding.name()
					return f'{binding.name()}[{binding.index(target)}]'
				if index.column() == 1:
					return str(error)
				return
			case Qt.ToolTipRole:
				return f'{target}\n{error}'
			case Qt.AutoMATRole:
				return target
			case _:
				return

	def dropUnder(self, cont):
		"""Drop the errors of a container or aggregation about to be deleted and of everything inside it."""
		# An aggregation is listed as the text _reprOf() gives it, and what it holds as paths that start with its repr.
		own = _reprOf(cont)
		prefix = repr(cont)
		for row in reversed(range(len(self._errors))):
			key = self._errors[row]
			if key == own or key == prefix or key.startswith(prefix + '.') or key.startswith(prefix + '['):
				self._dropTarget(key)

	def _dropTarget(self, key):
		"""Remove a row by its repr string; several deferred calls for one row make the later ones no-ops."""
		if key not in self._errorset:
			return
		row = self._errors.index(key)
		self.beginRemoveRows(QModelIndex(), row, row)
		self._errors.pop(row)
		self._errorset.discard(key)
		self._msgcache.pop(key, None)
		self.endRemoveRows()

def _reprOf(target):
	"""A text that _evalRepr() turns back into `target`. The repr of an aggregation names what it holds, a value or nothing, so an aggregation is named through the aggregations of its parent, by its name: that stays right when a reload changes what stands beside it in its definition.

	The lookup by name is called as such, since `aggregations().index` is a method of that list and not the aggregation called index."""
	if isinstance(target, complexbase.Aggregation):
		aggregations = 'ecucAggregations' if isinstance(target, complexbase.EcucAggregation) else 'aggregations'
		return f'{target.parent()!r}.{aggregations}().__getattr__({target.name()!r})'
	return repr(target)

def _evalRepr(text):
	"""The container or aggregation a repr string or a text from _reprOf() names, None when the model no longer holds it (a missing name or index, the repr of an empty aggregation)."""
	try:
		found = eval(text, {'autosar': autosar})
	except (AttributeError, IndexError, KeyError):
		return None
	if isinstance(found, complexbase.Aggregation):
		return found if found.parent()._xml_is_set() else None
	return found if isinstance(found, complexbase.ContainerBase) and found._xml_is_set() else None

def _deleteValidated(automat, file):
	"""Delete a container or aggregation through the editor, dropping its validation errors first."""
	validation = context.validationModel()
	if validation is not None:
		validation.dropUnder(automat)
	automat.editor(file=file).delete()

Qt.AddListRole=Qt.UserRole+1
Qt.CreateChildRole = Qt.AddListRole + 1
Qt.AutoMATRole = Qt.CreateChildRole + 1
Qt.DeleteRole = Qt.AutoMATRole + 1
Qt.OkToHideRole = Qt.DeleteRole + 1
Qt.ReadOnlyRole = Qt.OkToHideRole + 1
Qt.ScrollToRole = Qt.ReadOnlyRole + 1
Qt.ExpandedRole = Qt.ScrollToRole + 1
Qt.GetAllNamedContainers = Qt.ExpandedRole + 1

class SelectFileDialog(QDialog):
	file_selected = False
	def __init__(self, files):
		super().__init__(context.dialogParent())
	
		self.setWindowTitle("Select in which file to store property")
		
		layout = QHBoxLayout(self)
	
		self.combo_box = QComboBox(self)
		layout.addWidget(self.combo_box)
		#self.combo_box.setGeometry(50, 50, 200, 30)
	
		self.combo_box.addItems(list(files))
	
		button = QPushButton("Select File", self)
		layout.addWidget(button)
		#button.setGeometry(50, 100, 200, 30)
		button.clicked.connect(self._accepted)
		self.setLayout(layout)
	def _accepted(self):
		self.file_selected = True
		self.accept()
	
	def get_selected_file(self):
		return self.combo_box.currentText()

class FindPopup(QDialog):

	class RichTextDelegate(QStyledItemDelegate):
		"""Draws the match-highlighting html of a cell on ONE line. A name wider than its column is cut with an
		ellipsis like a plain cell would be (the html would otherwise wrap into the rows below)."""
		@staticmethod
		def _document(option, index):
			doc = QTextDocument()
			doc.setDefaultFont(option.font)
			text_option = doc.defaultTextOption()
			text_option.setWrapMode(QTextOption.WrapMode.NoWrap)
			doc.setDefaultTextOption(text_option)
			doc.setDocumentMargin(2)
			doc.setHtml(index.data())
			return doc

		def paint(self, painter, option, index):
			doc = self._document(option, index)
			selected = bool(option.state & QStyle.State_Selected)
			if selected:
				painter.fillRect(option.rect, option.palette.highlight())
			painter.save()
			painter.setClipRect(option.rect)
			if doc.idealWidth() > option.rect.width():
				# Too wide for the column: the plain text, elided; the highlight is lost on that cell only.
				painter.setFont(option.font)
				painter.setPen(option.palette.highlightedText().color() if selected else option.palette.text().color())
				elided = option.fontMetrics.elidedText(doc.toPlainText(), Qt.TextElideMode.ElideRight, option.rect.width() - 4)
				painter.drawText(option.rect.adjusted(2, 0, -2, 0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, elided)
			else:
				painter.translate(option.rect.topLeft())
				ctx = QAbstractTextDocumentLayout.PaintContext()
				if selected:
					ctx.palette.setColor(QPalette.Text, option.palette.highlightedText().color())
				doc.documentLayout().draw(painter, ctx)
			painter.restore()

		def sizeHint(self, option, index):
			doc = self._document(option, index)
			return QSize(int(doc.idealWidth()), int(doc.size().height()))

	class MyTableModel(QAbstractTableModel):
		_data = ()
		def columnCount(self, parent):
			return 2 if not parent.isValid() else 0
		def rowCount(self, parent):
			return len(self._data) if not parent.isValid() else 0
		def headerData(self, section, orientation, role):
			if role!=Qt.DisplayRole:
				return None
			if orientation!=Qt.Horizontal:
				return None
			if section == 0:
				return "shortName"
			return "path"
		def data(self, index, role):
			if not index.isValid():
				return None
			if role == Qt.DisplayRole:
				if index.column() == 0:
					return self._compiled.sub(lambda matchobj: f'<b>{matchobj.group(0)}</b>', self._data[index.row()][0], 1)					
				return str(self._data[index.row()][index.column()])
			if role == Qt.UserRole:
				return self._data[index.row()][index.column()]
			return None
		def new_table(self, data, compiled):
			self.beginResetModel()
			self._data = data
			self._compiled = compiled
			self.endResetModel()

	def __init__(self, parent_widget, model):
		super().__init__(parent_widget)
		self.setWindowTitle("Goto Label")
		
		self._model = model
		self.all_items = model.data(model.index(0, 0), Qt.GetAllNamedContainers)

		self.resize(600, 400)

		self.model = self.MyTableModel()

		self.update_timer = QTimer()
		self.update_timer.setSingleShot(True)
		self.update_timer.timeout.connect(self.update_list)

		self.init_ui()
		self.update_list()
		self.accepted.connect(self.goto)
		QTimer.singleShot(0, self.input_field.setFocus)
		self.show()
		self.exec_()

	def goto(self):
		index = self.table_view.currentIndex()
		if index:
			path = self.model.data(index.siblingAtColumn(1), Qt.UserRole)
			self._model.setData(self._model.index(0, 0), path, Qt.ScrollToRole)
	def init_ui(self):
		layout = QVBoxLayout(self)

		# Top input and options
		input_layout = QHBoxLayout()
		self.input_field = QLineEdit()
		self.input_field.setPlaceholderText("Enter search pattern...")
		self.input_field.textChanged.connect(lambda: self.update_timer.start(100))
		self.input_field.installEventFilter(self)

		self.regex_checkbox = QCheckBox("Regex")
		if hasattr(self.regex_checkbox, 'checkStateChanged'): # to make it work with older pyside6
			self.regex_checkbox.checkStateChanged.connect(lambda: self.update_timer.start(100))
		self.case_checkbox = QCheckBox("Case Sensitive")
		if hasattr(self.case_checkbox, 'checkStateChanged'): # to make it work with older pyside6
			self.case_checkbox.checkStateChanged.connect(lambda: self.update_timer.start(100))

		input_layout.addWidget(QLabel("Pattern:"))
		input_layout.addWidget(self.input_field)
		input_layout.addWidget(self.regex_checkbox)
		input_layout.addWidget(self.case_checkbox)

		layout.addLayout(input_layout)

		# Table View
		self.table_view = QTableView()
		self.table_view.setModel(self.model)
		self.table_view.setShowGrid(False)
		header = self.table_view.horizontalHeader()
		# The shortName column is fitted to each result set (see _fitShortNameColumn) until the user drags it.
		header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
		self.table_view.setSelectionBehavior(QAbstractItemView.SelectRows)
		self.table_view.setSelectionMode(QAbstractItemView.SingleSelection)
		self.table_view.setEditTriggers(QAbstractItemView.NoEditTriggers)
		self.table_view.verticalHeader().setVisible(False)
		self.table_view.horizontalHeader().setStretchLastSection(True)
		self.table_view.verticalHeader().setDefaultSectionSize(1)
		self.table_view.setItemDelegateForColumn(0, self.RichTextDelegate())
		layout.addWidget(self.table_view)
		# Connected after the reparent above: under a style sheet it restyles the table, and the resize of its stretched section is no drag
		self._shortname_width_dragged = False
		header.sectionResized.connect(lambda *_: setattr(self, '_shortname_width_dragged', True))

		# Dialog buttons
		button_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
		button_box.accepted.connect(self.accept)
		button_box.rejected.connect(self.reject)
		layout.addWidget(button_box)

	def eventFilter(self, source, event):
		if source == self.input_field and event.type() == QEvent.KeyPress:
			index = self.table_view.currentIndex().row()
			row_count = self.model.rowCount(QModelIndex())

			if event.key() == Qt.Key_Down and index < row_count - 1:
				self.table_view.selectRow(index + 1)
				return True
			elif event.key() == Qt.Key_Up and index > 0:
				self.table_view.selectRow(index - 1)
				return True
		return super().eventFilter(source, event)

	def update_list(self):
		pattern = self.input_field.text().strip()
		use_regex = self.regex_checkbox.isChecked()
		case_sensitive = self.case_checkbox.isChecked()
		flags = 0 if case_sensitive else re.IGNORECASE

		pattern_cmp = pattern

		exact_matches = []
		starts_matches = []
		contains_matches = []

		if not use_regex:
			def wildcard_to_regex(wildcard: str) -> str:
				# Escape all regex special characters except * and ?
				escaped = ""
				for char in wildcard:
					if char == "*":
						escaped += ".*"
					elif char == "?":
						escaped += "."
					elif char in ".^$+{}[]|()\\":
						escaped += "\\" + char
					else:
						escaped += char
				return escaped
			pattern = wildcard_to_regex(pattern)
		try:
			compiled = re.compile(pattern, flags)
		except re.error:
			self.model.new_table((), None)
			return
		for item, path in self.all_items:
			if compiled.fullmatch(item):
				exact_matches.append((item, path))
			elif match_ := compiled.search(item):
				if match_.start() == 0:
					starts_matches.append((item, path))
				else:
					contains_matches.append((item, path))

		# Sort and de-duplicate
		def sort_items(items):
			return sorted(set(items), key=lambda x: x[0].lower() if not case_sensitive else x[0])

		full_list = sort_items(exact_matches) + sort_items(starts_matches) + sort_items(contains_matches)

		# Populate the model
		self.model.new_table(full_list, compiled)
		self._fitShortNameColumn()

		# Select the first item
		if self.model.rowCount(QModelIndex()) > 0:
			self.table_view.selectRow(0)

	def _fitShortNameColumn(self):
		"""Size the shortName column to the result set, at most half the table; the path column takes the rest.
		Not once the user has dragged the column: that width is theirs."""
		if self._shortname_width_dragged:
			return
		header = self.table_view.horizontalHeader()
		header.blockSignals(True)
		self.table_view.resizeColumnToContents(0)
		self.table_view.setColumnWidth(0, max(60, min(self.table_view.columnWidth(0), self.table_view.viewport().width() // 2)))
		header.blockSignals(False)

	def get_selected_item(self):
		index = self.table_view.currentIndex()
		if index.isValid():
			return self.model.data(index.sibllingAtColumn(0))
		return None



# Prose mixed content stays with the rich-text editor; all other mixed content is shown as its children in file order
_PROSE_MIXED = (autosar_r4p0.DocumentationBlock, autosar_r4p0.TopicContent)

def _isOrderedMixed(obj):
	"""True for mixed content the tree shows as its children in file order: structural mixed content and value arrays."""
	return isinstance(obj, complexbase.MixedBase) and not isinstance(obj, _PROSE_MIXED)

def _isOrderedMixedBinding(binding):
	"""True for an aggregation that holds ordered mixed content, whether that content exists or not."""
	dest = binding._get_desttype_class() if hasattr(binding, '_get_desttype_class') else None
	return isinstance(dest, type) and issubclass(dest, complexbase.MixedBase) and not issubclass(dest, _PROSE_MIXED)

def _choiceTaken(cont, name):
	"""True when the aggregation `name` of `cont` is an alternative of a schema choice whose other alternative `cont` holds: the schema allows one."""
	present = {aggregation.name() for aggregation in cont.aggregations() if aggregation}
	for klass in type(cont).__mro__:
		for choice in vars(klass).get('_choices', ()):
			for alternative in choice:
				if name in alternative and any(other in present for others in choice if others is not alternative for other in others):
					return True
	return False

def _needsValue(t):
	"""True for a type created with a value only: a reference, set by choosing its target, or a value that cannot be empty, as a number."""
	if not isinstance(t, type):
		return False
	if issubclass(t, complexbase.ModelReference):
		return True
	return issubclass(t, complexbase.ValueTypeBase) and not issubclass(t, (complexbase.MixedBase, complexbase.EcucValueTypeBase)) and not _automat_edit._validEmpty(t)

def _mixedRoleCreatable(role):
	"""True for a role of mixed content a child can be added with: one created empty, or with the start value _mixedInitialValue gives."""
	return _mixedInitialValue(role) is not None or not _needsValue(role._get_desttype_class())

def _mixedSingles(mixed):
	"""How many children of ordered mixed content are of a single role, as the label of a value group: they come first."""
	return sum(1 for _ in itertools.takewhile(lambda child: child.binding().upperMultiplicity() == 1, mixed.children()))

def _isPropertyRow(binding):
	"""True when an aggregation shows as a value row of the property view rather than as a tree node. AutoMAT counts
	atpMixed content as property-shaped, but ordered mixed content is a container whose children are its rows; and a
	list of plain values, as of numbers, which AutoMAT does not count as property-shaped, is edited as values."""
	return (binding.isProperty() or _isValueList(binding)) and not _isOrderedMixedBinding(binding) and not _isStandaloneList(binding)

def _isStandaloneList(binding):
	"""True for a list, or its items, outside a documentation block, as in a chapter: the rich-text editor writes a list through its block, so these are tree nodes."""
	dest = binding._get_desttype_class() if hasattr(binding, '_get_desttype_class') else None
	if not (isinstance(dest, type) and issubclass(dest, (autosar_r4p0.List, autosar_r4p0.Item))):
		return False
	host = binding.parent()
	return isinstance(host, complexbase.ContainerBase) and not isinstance(host, _PROSE_MIXED) and _rt_mixed_ancestor(host) is None

def _isValueList(binding):
	"""True for a list whose every member type is a plain value, a number or a text, not a container holding one, as an ECUC parameter value does."""
	if binding.upperMultiplicity() <= 1:
		return False
	desttype = binding.desttype()
	return isinstance(desttype, list) and bool(desttype) and all(
		isinstance(t, type) and hasattr(t, '_valueType') and not issubclass(t, (complexbase.MixedBase, complexbase.EcucValueTypeBase)) for t in desttype)

def _isEcucAddInfo(binding):
	"""True for the ECUC binding of an add-info parameter, whose value is documentation rather than a simple value."""
	return isinstance(binding, complexbase.EcucAggregation) and isinstance(binding.definition(), autosar_r4p0.Group.EcucAddInfoParamDef)

def _editEcucAddInfo(parent_widget, automat):
	"""Edit the documentation of an ECUC add-info parameter in the rich-text dialog. `automat` is the parameter, or its
	aggregation when it is not there yet: it is then created for the dialog, and removed again when nothing was written."""
	created = None
	if isinstance(automat, complexbase.EcucAggregation):
		created = automat = automat._createchild(context.targetFile() or None, '')
	value = automat.value if automat.value else automat.aggregations().value
	changed = _edit_mixed_content(parent_widget, value, None)
	if created is not None and not changed:
		_deleteValidated(created, None)
	return changed

def _showsHex(valuetype):
	"""True for a value type shown in hex when hex is on: an integer, but not a boolean, which is an int to Python."""
	return isinstance(valuetype, type) and issubclass(valuetype, int) and not issubclass(valuetype, (bool, simplebase.SimpleBoolElement))

def _shownValue(cont):
	"""The value of a leaf as the views show and edit it: a formula, as an array size computed from system constants, has no value of its type and shows as its text."""
	if isinstance(cont, complexbase.MixedStringBase) and not isinstance(cont, complexbase.MixedBase) and any(True for _ in cont.children()):
		return cont._node().inner_text().strip()
	return cont.val()

def _hexText(value):
	"""A value of a type _showsHex accepts, as text: in hex when hex is on, unless it reads as text, as a formula does."""
	return hex(value) if context.hex() and isinstance(value, int) else str(value)

def _mixedInitialValue(role):
	"""What a new child of a role of mixed content is created with: a number for a numerical value, which the user then edits, since an empty one is invalid and dropped; nothing for the others."""
	if not _isPropertyRow(role):
		return None
	valuetype = getattr(role._get_desttype_class(), '_valueType', None)
	numeric = (simplebase.SimpleNumericalElement, simplebase.SimpleIntegerElement, simplebase.SimpleFloatElement, simplebase.SimpleUnlimitedFloatElement)
	return '0' if isinstance(valuetype, type) and issubclass(valuetype, numeric) else None

def _positionIn(lst, obj):
	return next(i for i, c in enumerate(lst) if c is obj)

def _inMergedMixed(obj):
	"""True when `obj` is or lies inside mixed content held by several files. Such content merges only while every
	file holds the same, so an edit of it must reach all of them, whatever file is selected."""
	cont = obj if isinstance(obj, complexbase.ContainerBase) else obj.parent()
	while isinstance(cont, complexbase.ContainerBase):
		if isinstance(cont, complexbase.MixedStringBase) and len(cont.file()) > 1:
			return True
		cont = cont.parent()
	return False

def _rowsOf(cont):
	"""Tree rows below a container: its children for ordered mixed content, else its aggregations."""
	return len(cont.children()) if _isOrderedMixed(cont) else len(cont.aggregations())

class _MixedRows:
	"""Tree owner of the rows below ordered mixed content: row r is its r-th child in file order."""
	__slots__ = ('mixed',)
	def __init__(self, mixed):
		self.mixed = mixed


class Model(QAbstractItemModel):

	def __init__(self, object):
		super().__init__(object)
		self.expanded=set()
		# One owner per mixed container, kept alive here since an index holds only a pointer to it
		self._mixedOwners = {}
		registerTreeModel(self)
	@staticmethod
	def _aggregationRow(parent, binding):
		"""The row of `binding` among the aggregations of `parent`, found by name: the list's own index()
		compares aggregations element-wise, so two empty ones, or two leaves holding the same value (a
		controller's receive and transmit buffer lengths, both 12), would both give the first."""
		name = binding.name()
		for row, aggregation in enumerate(parent.aggregations()):
			if aggregation.name() == name:
				return row
		raise ValueError(f'{binding} is no aggregation of {parent}')
	def _mixedRows(self, mixed):
		owner = self._mixedOwners.get(id(mixed))
		if owner is None or owner.mixed is not mixed:
			owner = self._mixedOwners[id(mixed)] = _MixedRows(mixed)
		return owner
	def _owner(self, index):
		"""The list or container a row belongs to, and the row's place in it. A child of ordered mixed content
		counts as a member of its role's list, so every list code path serves it unchanged."""
		owner = index.internalPointer()
		if isinstance(owner, _MixedRows):
			child = owner.mixed.children()[index.row()]
			role = child.binding()
			return role, _positionIn(role, child)
		return owner, index.row()
	def _nodeIndex(self, row, column, cont):
		"""Index of row `row` below container `cont`."""
		if _isOrderedMixed(cont):
			return self.createIndex(row, column, self._mixedRows(cont))
		return self.createIndex(row, column, cont)
	def automat2index(self, automat):
		if isinstance(automat, _MixedRows):
			automat = automat.mixed
		if not isinstance(automat, complexbase.ContainerBase):
			parent = automat.parent()
			if isinstance(parent, complexbase.ContainerBase) and _isOrderedMixed(parent):
				# A role of ordered mixed content has no row of its own: its children are rows of the content
				return self.automat2index(parent)
			if automat is autosar.binding():
				return QModelIndex()
			parent=automat.parent()
			return self.createIndex(self._aggregationRow(parent, automat), 0, parent)
		parent = automat.parent()
		if isinstance(parent, complexbase.ContainerBase) and _isOrderedMixed(parent):
			return self.createIndex(_positionIn(parent.children(), automat), 0, self._mixedRows(parent))
		binding=automat.binding()
		if binding.upperMultiplicity() == 1:
			if binding is autosar.binding():
				return self.createIndex(0, 0, binding)
			parent=automat.parent()
			return self.createIndex(self._aggregationRow(parent, binding), 0, parent)
		return self.createIndex(binding.index(automat), 0, binding)
	def parent(self,child):
		return self.automat2index(child.internalPointer())
	def index(self, row, column, parent):
		if not parent.isValid():
			return self.createIndex(row, column, autosar.binding())
		automat, prow = self._owner(parent)
		if not isinstance(automat, complexbase.ContainerBase):
			return self._nodeIndex(row, column, automat[prow])
		binding=automat.aggregations()[prow]
		if binding.upperMultiplicity()==1:
			return self._nodeIndex(row, column, binding[0])
		return self.createIndex(row, column, binding)
	def rowCount(self,parent):
		if not parent.isValid():
			return 1
		automat, prow = self._owner(parent)
		if not isinstance(automat, complexbase.ContainerBase):
			return _rowsOf(automat[prow])
		binding=automat.aggregations()[prow]
		if binding.upperMultiplicity() == 1:
			if not binding:
				return 0
			return _rowsOf(binding[0])
		return len(binding)
	def columnCount(self,parent):
		return 4

	def supportedDropActions(self):
		return Qt.CopyAction | Qt.MoveAction
	def supportedDragActions(self)->PySide6.QtCore.Qt.DropActions:
		return Qt.CopyAction | Qt.MoveAction
	def headerData(self,section, orientation,role):
		if role!=Qt.DisplayRole:
			return None
		if orientation!=Qt.Horizontal:
			return None
		if section==0:
			return 'Model element'
		if section==1:
			return 'value'
		if section==2:
			return 'type'
		if section==3:
			return 'file'

	def status(self, automat):
		return _rowStatus(automat)
	def data(self, index, role):
		# An exception escaping into Qt leaves the filter proxies above this model in a state that crashes, so it is reported and not raised
		try:
			return self._data(index, role)
		except Exception:
			sys.excepthook(*sys.exc_info())
			return None
	def _data(self,index, role):
		if not index.isValid() and role != Qt.GetAllNamedContainers:
			return
		automat, row = self._owner(index)
		match role:
			case Qt.AutoMATRole:
				if not isinstance(automat,complexbase.ContainerBase):
					automat=automat[row]
				else:
					automat=automat.aggregations()[row]
				return automat
			case Qt.WhatsThisRole | Qt.ToolTipRole:
				if not isinstance(automat,complexbase.ContainerBase):
					automat=automat[row]
				else:
					automat=automat.aggregations()[row]
				ret = ''
				if isinstance(automat, complexbase.Aggregation):
					if index.column() == 1 and automat.upperMultiplicity() == 1 and automat:
						obj = automat[0]
						if _is_html_tooltip_type(obj):
							ret = _container_to_html(obj)
						else:
							try:
								ret=str(obj.val())
							except:
								ret=_ecuc_doc(automat)
					elif index.column() <= 1:
						ret=_ecuc_doc(automat)
					elif index.column() == 2 and automat.upperMultiplicity() == 1 and automat:
						ret=automat[0].__doc__
					else:
						ret = ''
					status=self.status(automat)
				else:
					if index.column() == 1:
						if _is_html_tooltip_type(automat):
							ret = _container_to_html(automat)
						else:
							try:
								ret=str(automat.val())
							except:
								ret=automat.binding().__doc__
					elif index.column() == 0:
						ret=automat.binding().__doc__
					elif index.column() == 2:
						ret=_ecuc_doc(automat)
					else:
						ret = ''
					status=self.status(automat)
				if status:
					ret = (ret + '\n') if ret else ''
					ret += _statusLine(status)
				return ret
			case  Qt.DecorationRole:
				col = index.column()
				if col <= 1:
					if not isinstance(automat,complexbase.ContainerBase):
						automat=automat[row]
					else:
						automat=automat.aggregations()[row]
					# Property rows carry the indication on the value column
					# (this view shows the data); container rows have an
					# empty value cell and keep it on the name column.
					binding = automat.binding() if isinstance(automat, complexbase.ContainerBase) else automat
					if col == (1 if _isPropertyRow(binding) else 0):
						status = self.status(automat)
						if status:
							return _statusIcon(status)
						if (automat.editor().readonly() if isinstance(automat,complexbase.ContainerBase) else automat.parent().editor().readonly()):
							return PadLockIcon
				return None
			case Qt.ForegroundRole:
				if not isinstance(automat,complexbase.ContainerBase):
					automat=automat[row]
				else:
					automat=automat.aggregations()[row]
				if not automat:
					return QApplication.palette().color(QPalette.Disabled, QPalette.Text)
				file_name = context.targetFile()
				if file_name:
					if not isinstance(automat,complexbase.ContainerBase):
						if automat.upperMultiplicity() > 1:
							for child in automat:
								if file_name in child.file():
									return context.targetFileColor()
						else:
							if file_name in automat[0].file():
								return context.targetFileColor()
					else:
						if file_name in automat.file():
							return context.targetFileColor()
				return None
			case Qt.OkToHideRole:
				if isinstance(automat,complexbase.ContainerBase):
					binding = automat.aggregations()[row]
					# Keep empty aggregations visible if they have a validation error,
					# so the user can see & fix the problem instead of it being hidden.
					return not binding and not self.status(binding)
				return False
			case Qt.ReadOnlyRole:
				if not isinstance(automat,complexbase.ContainerBase):
					binding=automat
					automat=automat[row]
				else:
					automat=automat.aggregations()[row]
					binding=automat
				if not _isPropertyRow(binding):
					# only used for properties
					return True
				file = context.targetFile()
				if binding.upperMultiplicity() == 1:
					if not binding:
						return _choiceTaken(binding.parent(), binding.name())
					automat=binding[0]
				if not isinstance(automat,complexbase.ContainerBase):
					if file and automat.name() == 'shortName' and [file,] != automat.parent().file():
						return True
					if not file or file in binding[0].file():
						return False
					return not binding._element._splitkey
				if not file or file in automat.file():
					return False
				return not binding._element._splitkey
			case Qt.DisplayRole:
				if index.column() == 0:
					if isinstance(automat, complexbase.ContainerBase):
						binding = automat.aggregations()[row]
						name=binding.name()
						if binding.upperMultiplicity()>1:
							return name + ('s{' if name[-1] != 's' else 'es{') + str(len(binding)) + '}'
						return name
					else:
						cont=automat[row]
						if isinstance(index.internalPointer(), _MixedRows):
							label = f'{automat.name()}[{index.row()}]'
							return f'{label}: {cont.shortName.val()}' if isinstance(cont, autosar_r4p0.Group.Referrable) else label
						if automat.sortable():
							if isinstance(cont, autosar_r4p0.Group.Referrable):
								return f'[{row}]: {cont.shortName.val()}'
							else:
								return f'[{row}]'
						if isinstance(cont, autosar_r4p0.Group.Referrable):
							return cont.shortName.val()
						return automat.name()
				if index.column() == 1:
					if isinstance(automat,complexbase.ContainerBase):
						binding = automat.aggregations()[row]
						if _isOrderedMixedBinding(binding) or _isStandaloneList(binding):
							# A container row, which the tree shows: nothing in the value column
							return None
						if binding.isProperty():
							if binding and binding.upperMultiplicity() == 1:
								cont=binding[0]
								# Multi-language containers don't have val(); render
								# their first-language text instead.
								if _is_multilang_type(cont):
									return _container_to_plaintext(cont) or '-'
								# MixedBase (DocumentationBlock, ChapterContent, …)
								# is now property-shaped (atpMixed → _property=True)
								# but val() returns the raw inner XML — show clean
								# text via .itertext() instead.
								if isinstance(cont, complexbase.MixedBase):
									text = cont._node().inner_text().strip()
									return text if text else '-'
								if _showsHex(binding.valuetype()):
									return _hexText(_shownValue(cont))
								return str(_shownValue(cont))
							return '-'
						# MixedBase carries inline ARXML markup; show its text content
						# (or '-' if empty) rather than rendering the markup or the
						# tree view. Property-shaped MixedStringBase bindings are
						# handled above, so this only fires for true MixedBase.
						elif binding and isinstance(binding[0], complexbase.MixedBase):
							text = binding[0]._node().inner_text().strip()
							return text if text else '-'
						# Render an inline plaintext preview for the curated
						# multilang/doc-list types whose tree view isn't useful.
						# The previous upperMultiplicity == 1 gate also returned '-'
						# for empty non-property bindings, which made variationPoint
						# and other empty single-mult structurals leak into the
						# property view via the column-1 DisplayRole probe.
						elif binding and _is_html_tooltip_type(binding[0]):
							return _container_to_plaintext(binding[0])
					else:
						cont=automat[row]
						if _isPropertyRow(automat):
							# Multi-language containers don't define val();
							# render their first-language text instead.
							if _is_multilang_type(cont):
								return _container_to_plaintext(cont) or '-'
							# MixedBase: see Container branch above.
							if isinstance(cont, complexbase.MixedBase):
								text = cont._node().inner_text().strip()
								return text if text else '-'
							vt = automat.valuetype()
							if _showsHex(vt):
								return _hexText(_shownValue(cont))
							return str(_shownValue(cont))
						elif _is_html_tooltip_type(cont) and not _isStandaloneList(automat):
							return _container_to_plaintext(cont)
					return None
				if index.column()==2:
					if isinstance(automat,complexbase.ContainerBase):
						binding = automat.aggregations()[row]
						if binding and binding.upperMultiplicity() == 1:
							cont=binding[0]
						else:
							cont=None
					else:
						cont=automat[row]
						binding=automat
					desttype=binding.desttype()
					if isinstance(desttype, type):
						if issubclass(desttype, complexbase.ModelReference):
							dests = getattr(binding._element._desttype, '_dests', None)
							if dests is None:
								return 'ref:' + desttype.__name__
							refs = list(dests.values())
							if len(refs) == 1:
								return 'ref:'+ refs[0].__name__
							else:
								return 'ref:'+ str([a.__name__ for a in refs])
						return desttype.__name__
					if issubclass(desttype[0], complexbase.ModelReference):
						if cont:
							return 'ref:' + cont.ref().__class__.__name__
						refs = set()
						for d in desttype:
							dests = getattr(d, '_dests', None)
							if dests is not None:
								refs.update(dests.values())
							else:
								# iref / instance-ref types: no _dests mapping, fall back to the class itself
								refs.add(d)
						if len(refs) == 1:
							return 'ref:'+ list(refs)[0].__name__
						else:
							return 'ref:'+ str([a.__name__ for a in refs])
					if cont:
						return type(cont).__name__
					return str(list(t.__name__ for t in desttype))
				if index.column()==3:
					if isinstance(automat,complexbase.ContainerBase):
						binding = automat.aggregations()[row]
						if binding.upperMultiplicity() == 1:
							if not binding:
								return None
							cont=binding[0]
						else:
							return None
					else:
						cont=automat[row]
					files = cont.file_line()
					return str(files if len(files) > 1 else files[0])
			case Qt.AddListRole:
				file = context.targetFile() or None
				if isinstance(automat,complexbase.ContainerBase):
					binding=automat.aggregations()[row]
					if automat.editor().readonly() or _isPropertyRow(binding):
						return None
					if binding.upperMultiplicity() == 1:
						if binding:
							automat = binding[0]
						elif _choiceTaken(automat, binding.name()):
							return None
						else:
							# truw means "add" possible
							return True
					else:
						# this is a list root
						if binding and binding.name() in set((getattr(type(automat), '_walkup_variants', None) or {}).values()):
							# The conditionals of a variation point: AutoMAT reads one
							return None
						desttype=binding.desttype()
						if isinstance(desttype,list):
							desttype = [t for t in desttype if not _needsValue(t)]
							if not desttype:
								return None
							if len(desttype) > 1:
								return {t.__name__:None for t in desttype}
							else:
								# only one option is valid, no need to specify type
								return True
						#return {desttype.__name__:None}
						return True
				else:
					binding=automat
					automat=binding[row]
				if _isOrderedMixed(automat):
					# Every role of mixed content can be added, leaf values included, that is created empty or with a start value
					return {child.name(): None for child in automat.aggregations() if child.upperMultiplicity() > len(child) and _mixedRoleCreatable(child)}
				ret={}
				for child in automat.aggregations():
					if _isPropertyRow(child):
						continue
					if child.upperMultiplicity() <= len(child) or _choiceTaken(automat, child.name()):
						continue
					# The conditionals of a variation point: AutoMAT reads one
					if child and child.name() in set((getattr(type(automat), '_walkup_variants', None) or {}).values()):
						continue
					selectedFile = context.targetFile()
					if selectedFile:
						if child and selectedFile not in child[0].file() and (
							not child._element._splitkeyContributor or child._element._isOrdered):
							continue
					desttype = child.desttype()
					if isinstance(desttype,list):
						desttype = [t for t in desttype if not _needsValue(t)]
						if not desttype:
							continue
						if len(desttype)==1:
							desttype=desttype[0]
						else:
							ret[child.name()] = [t.__name__ for t in desttype]
							continue
					ret[child.name()] = None
				return ret
			case Qt.ScrollToRole:
				automat, row = self._owner(index)
				if not isinstance(automat,complexbase.ContainerBase):
					automat=automat[row]
					if isinstance(automat, complexbase.ModelReference) and automat.ref():
						return True
					elif isinstance(automat, autosar_r4p0.Group.Referrable):
						return automat.references()
				else:
					binding=automat.aggregations()[row]
					if binding and binding.upperMultiplicity() == 1:
						if isinstance(binding[0], complexbase.ModelReference) and binding[0].ref():
							return True
						elif isinstance(binding[0], autosar_r4p0.Group.Referrable):
							return binding[0].references()
				return False
			case Qt.GetAllNamedContainers:
				return list((x.shortName.val(), x) for x in autosar_r4p0.Group.Referrable.instances())
		return None
	def _mixedDropTarget(self, row, parent):
		"""(mixed content, row) a drop at `row` below `parent` lands on when it reorders ordered mixed content, else None.
		A drop onto a child lands before it, a drop onto the content itself lands last."""
		if not parent.isValid():
			return None
		if row < 0 and isinstance(parent.internalPointer(), _MixedRows):
			return parent.internalPointer().mixed, parent.row()
		node = self.data(parent, Qt.AutoMATRole)
		if isinstance(node, complexbase.Aggregation) and node.upperMultiplicity() == 1 and node:
			node = node[0]
		if isinstance(node, complexbase.ContainerBase) and _isOrderedMixed(node):
			return node, len(node.children()) if row < 0 else row
		return None
	def _draggedChildrenOf(self, data, mixed):
		"""The dragged rows when they all are children of `mixed` and the drag started in this model, else None."""
		dragged = getattr(self, '_dragged', None)
		if dragged is None or dragged[0] is not data or not dragged[1]:
			return None
		if not all(isinstance(c, complexbase.ContainerBase) and c.parent() is mixed for c in dragged[1]):
			return None
		return dragged[1]
	def canDropMimeData(self, data:PySide6.QtCore.QMimeData, action:PySide6.QtCore.Qt.DropAction, row:int, column:int, parent:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex])->bool:
		target = self._mixedDropTarget(row, parent)
		if target is not None:
			return self._draggedChildrenOf(data, target[0]) is not None
		automat, prow = self._owner(parent)
		if not isinstance(automat,complexbase.ContainerBase):
			binding = automat
			automat=automat[prow]
		else:
			automat=automat.aggregations()[prow]
			binding = automat			
		mime=data.data("AutoMAT/row/AUTOSAR").toStdString()
		data = []
		for substring in mime.split('\n'):
			try:
				d = eval(substring)
				if type(d) in binding.desttype():
					return True
			except:pass
		return False
	def dropMimeData(self, data:PySide6.QtCore.QMimeData, action:PySide6.QtCore.Qt.DropAction, row:int, column:int, parent:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex])->bool:
		target = self._mixedDropTarget(row, parent)
		if target is None:
			return False
		mixed, position = target
		children = self._draggedChildrenOf(data, mixed)
		if children is None:
			return False
		try:
			for child in children:
				old = _positionIn(mixed.children(), child)
				# `position` counts the dragged row itself while it still sits above the drop point
				dest = position - 1 if old < position else position
				child.editor().move(mixed, dest)
				position = dest + 1
		except Exception as e:
			from PySide6.QtWidgets import QMessageBox
			QMessageBox.critical(context.dialogParent(), 'Move failed', str(e))
		# Not reported as a move: the rows moved already, the view must not remove them as drag source
		return False
	def mimeData(self, indexes)->PySide6.QtCore.QMimeData:
		mimeData = QMimeData()
		data = []
		objects = []
		for idx in indexes:
			if idx.column() != 0:
				continue
			automat, irow = self._owner(idx)
			if isinstance(automat, complexbase.ContainerBase):
				binding=automat.aggregations()[irow]
				data.extend(repr(child) for child in binding)
			else:
				automat=automat[irow]
				data.append(repr(automat))
				objects.append(automat)
		data='\n'.join(data)
		mimeData.setData("AutoMAT/row/AUTOSAR", QByteArray(data));
		# The dragged objects themselves, for a drop back into this model
		self._dragged = (mimeData, objects)
		return mimeData;
	def mimeTypes(self)->List[str]:
		return ['AutoMAT/row/AUTOSAR',]
	def flags(self, index:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex])->PySide6.QtCore.Qt.ItemFlags:
		owner, row = self._owner(index)
		automat = owner.aggregations()[row] if isinstance(owner, complexbase.ContainerBase) else owner
		ret=Qt.ItemIsSelectable|Qt.ItemIsEnabled|Qt.ItemIsDragEnabled|Qt.ItemIsDropEnabled
		if index.column() == 1:
			if _isPropertyRow(automat):# or not container and (automat.isProperty() or automat.desttype().__class__ is list and len(automat.desttype()) > 1):
				ret |= Qt.ItemIsEditable
		return ret
	def setData(self, index:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex], value:Any, role:int=...)->bool:
		automat, row = self._owner(index)
		if not index.isValid():
			if role != Qt.ScrollToRole:
				raise AssertionError('bug')
		elif not isinstance(automat,complexbase.ContainerBase):
			binding = automat
			automat=automat[row]
		else:
			automat=automat.aggregations()[row]
			binding = automat
		match role:
			case Qt.EditRole:
				file = context.targetFile() or None
				mergedMixed = _inMergedMixed(automat if isinstance(automat, complexbase.ContainerBase) else binding)
				if mergedMixed:
					file = None
				if isinstance(automat, complexbase.ContainerBase):
					# value, upper mult > 1
					try:
						automat.editor(file=file).set(value)
					except Exception as e:
						import traceback as _traceback
						vprint(f'edit set failed on {automat}:\n{_traceback.format_exc()}')
						from PySide6.QtWidgets import QMessageBox
						QMessageBox.critical(context.dialogParent(), 'Edit failed', str(e))
						return False
					# A value of mixed content is a tree row too: edited among the values of its content, the tree is not sent to it
					roles = [] if isinstance(index.internalPointer(), _MixedRows) else [Qt.ScrollToRole]
					self.dataChanged.emit(index.siblingAtColumn(0), index.siblingAtColumn(3), roles)
					return True
				if binding.upperMultiplicity() > 1:
					# create child request
					try:
						child = getattr(binding.parent().editor(file=file), binding.name()).append(value).model()
					except Exception as e:
						import traceback as _traceback
						vprint(f'edit append failed on {binding}:\n{_traceback.format_exc()}')
						from PySide6.QtWidgets import QMessageBox
						QMessageBox.critical(context.dialogParent(), 'Edit failed', str(e))
						return False
					newidx=self.automat2index(child)
					self.dataChanged.emit(newidx, newidx.siblingAtColumn(3), [Qt.ScrollToRole])
					return True
				if binding.name() == 'shortName':
					refs = {binding.parent():[*binding.parent().references()]}
					oldName = binding.parent().__str__()
					def GetReferrable(parent):
						for child in parent.children():
							if isinstance(child, autosar_r4p0.Group.Referrable):
								refs[child]=[*child.references()]
							if isinstance(child,complexbase.ComplexTypeBase):
								GetReferrable(child)
					GetReferrable(binding.parent())
					try:
						setattr(binding.parent().editor(file=file),binding.name(),value)
					except Exception as e:
						import traceback as _traceback
						vprint(f'edit setattr (shortName) failed on {binding}:\n{_traceback.format_exc()}')
						from PySide6.QtWidgets import QMessageBox
						QMessageBox.critical(context.dialogParent(), 'Edit failed', str(e))
						return False
					reffile = context.targetFile() or None
					for cont,contrefs in refs.items():
						for ref in contrefs:
							if not reffile or len(ref.file()) == 1 and reffile == ref.file()[0]:
								ref.editor(file=reffile).set(cont)
					newidx=self.automat2index(binding.parent())
					self.dataChanged.emit(newidx, newidx, [Qt.ScrollToRole])
				else:
					# The property is not set yet (a set one takes the
					# ContainerBase .set() branch above): this is a create.
					try:
						setattr(binding.parent().editor(file=file),binding.name(),value)
					except Exception as e:
						import traceback as _traceback
						vprint(f'edit setattr failed on {binding}:\n{_traceback.format_exc()}')
						from PySide6.QtWidgets import QMessageBox
						QMessageBox.critical(context.dialogParent(), 'Edit failed', str(e))
						return False
				newidx=self.automat2index(binding)
				self.dataChanged.emit(newidx, newidx, [Qt.ScrollToRole])
				return True
			case Qt.CreateChildRole:
				if isinstance(value, tuple):
					if not isinstance(automat, complexbase.ContainerBase):
						assert automat.upperMultiplicity() == 1, 'GoMAT error'
						automat = automat[0]
					automat=getattr(automat.aggregations(),value[0])
					if value[1] is not None:
						automat=getattr(automat, value[1])
				elif value is not None:
					if not isinstance(automat, complexbase.ContainerBase):
						if automat.upperMultiplicity() == 1:
							automat = getattr(automat[0].aggregations(), value)
						else:
							automat=getattr(automat, value)
					else:
						automat = getattr(automat.aggregations(), value)
				file = context.targetFile() or None
				assert not isinstance(automat, complexbase.ContainerBase), 'GoMAT error'
				initial = None
				if _inMergedMixed(automat):
					file = None
				if isinstance(automat.parent(), complexbase.ContainerBase) and _isOrderedMixed(automat.parent()):
					initial = _mixedInitialValue(automat)
				try:
					child = automat._createchild(file, initial)
				except Exception as e:
					import traceback as _traceback
					vprint(f'createchild failed on {automat}:\n{_traceback.format_exc()}')
					from PySide6.QtWidgets import QMessageBox
					QMessageBox.critical(context.dialogParent(), 'Edit failed', str(e))
					return False
				newidx=self.automat2index(child)
				self.dataChanged.emit(newidx, newidx, [Qt.ScrollToRole])
				return True
			case Qt.DeleteRole:
				file = None if _inMergedMixed(automat) else context.targetFile() or None
				import traceback as _traceback
				if not isinstance(automat,complexbase.ContainerBase):
					if automat.upperMultiplicity() == 1:
						try:
							_deleteValidated(automat[0], file)
						except Exception as e:
							vprint(f'delete failed on {automat}:\n{_traceback.format_exc()}')
							from PySide6.QtWidgets import QMessageBox
							QMessageBox.critical(context.dialogParent(), 'Edit failed', str(e))
							return False
						return True
					parent=index.parent()
					rows=self.rowCount(parent)
					if rows:
						try:
							_deleteValidated(automat, file)
						except Exception as e:
							vprint(f'delete failed on {automat}:\n{_traceback.format_exc()}')
							from PySide6.QtWidgets import QMessageBox
							QMessageBox.critical(context.dialogParent(), 'Edit failed', str(e))
							return False
					return True
				try:
					_deleteValidated(automat, file)
				except Exception as e:
					vprint(f'delete failed on {automat}:\n{_traceback.format_exc()}')
					from PySide6.QtWidgets import QMessageBox
					QMessageBox.critical(context.dialogParent(), 'Edit failed', str(e))
					return False
				return True
			case Qt.ScrollToRole:
				if value is None:
					if not isinstance(automat,complexbase.ContainerBase):
						automat = automat[0]
					target = automat.ref()
				else:
					target = value
				# BSW property → switch to its BSW dock; otherwise → autosar
				# dock. The chosen dock is raised, the target scrolled into
				# view, and the property view (if visible) re-rooted and
				# scrolled to highlight the target.
				context.scrollTo(target)
				return False
			case Qt.ExpandedRole:
				if value:
					self.expanded.add(repr(automat))
				else:
					self.expanded.discard(repr(automat))
				#print(f'{repr(automat)} is {"expanded" if value else "collapsed"}')

		return False
	def hasChildren(self, parent):
		if not parent.isValid():
			return True
		automat, prow = self._owner(parent)
		if isinstance(automat, complexbase.ContainerBase):
			binding=automat.aggregations()[prow]
			if binding.upperMultiplicity() == 1:
				if binding and _isOrderedMixed(binding[0]):
					return bool(binding[0].children())
				return bool(binding) and not _isPropertyRow(binding)
			return True
		else:
			if _isOrderedMixed(automat[prow]):
				return bool(automat[prow].children())
			return not _isPropertyRow(automat)
	def mixedRoles(self, index):
		"""Roles a child can be inserted with next to the row at `index` when that row is a child of ordered mixed content, else None."""
		owner = index.internalPointer()
		if not isinstance(owner, _MixedRows) or index.row() < _mixedSingles(owner.mixed):
			# The label of a value group keeps its place before the values: nothing goes next to it
			return None
		return [role.name() for role in owner.mixed.aggregations() if role.upperMultiplicity() > 1 and _mixedRoleCreatable(role)]
	def mixedInsert(self, index, role, after):
		"""Insert a new `role` child before or after the mixed child at `index`."""
		mixed = index.internalPointer().mixed
		position = index.row() + (1 if after else 0)
		try:
			# Unpinned: every file holding mixed content holds the same content, so a new child goes to all of them
			new = getattr(mixed.editor(), role).append(_mixedInitialValue(getattr(mixed.aggregations(), role)))
			new.move(mixed, position)
		except Exception as e:
			from PySide6.QtWidgets import QMessageBox
			QMessageBox.critical(context.dialogParent(), 'Edit failed', str(e))
	def mixedMove(self, index, delta):
		"""Move the mixed child at `index` `delta` rows up (negative) or down."""
		mixed = index.internalPointer().mixed
		position = index.row() + delta
		if not _mixedSingles(mixed) <= position < len(mixed.children()):
			return
		try:
			mixed.children()[index.row()].editor().move(mixed, position)
		except Exception as e:
			from PySide6.QtWidgets import QMessageBox
			QMessageBox.critical(context.dialogParent(), 'Move failed', str(e))

class MultiPropertyProxyModel(QAbstractItemModel):
	"""Combines multiple root indices from one source model into a comparison view.
	Column 0 = name, columns 1..N = value per root, then type (no file column).

	_source: the single source PropertyFilterProxyModel.
	_rootIndices: list of source QPersistentModelIndex roots; defines
	  the number of data columns. `_numRoots == len(_rootIndices)`.
	  Persistent so that source inserts/removes don't silently shift
	  the roots to point at the wrong containers.
	_rootTable: top-level table. A table is a list of rows; each row is
	  `(rowindexlist, childTable_or_None)`. `rowindexlist` has length
	  `_numRoots`; entry k is the source QModelIndex for root k at this
	  row, or None if root k has no row at this position.
	_tableMap: id(table) -> table — used by `_getTable` and `parent`.
	_parentInfo: id(table) -> (parentTableId, rowInParent) — O(1) parent
	  lookup. Absent for `_rootTable`.
	_idx2source: (internalId, row, col) -> source QModelIndex — used by
	  `_mapToSource` to route data/setData/flags through to the source.
	"""

	def __init__(self, parent=None):
		super().__init__(parent)
		self._source = None
		self._rootIndices = []
		self._rootTable = []
		self._tableMap = {}
		self._parentInfo = {}
		self._idx2source = {}

	@property
	def _numRoots(self):
		return len(self._rootIndices)

	def _liveRootIndices(self):
		"""Convert stored `QPersistentModelIndex` roots back to plain
		`QModelIndex` for `_buildTable` (which calls `rowCount`/`index`
		on them). Persistent indices auto-track source structure changes
		— after an insert/remove the persistent ones still point at the
		same logical row; plain `QModelIndex` would silently shift."""
		return [QModelIndex(pi) for pi in self._rootIndices if pi.isValid()]

	def _rebuild(self):
		"""Rebuild the proxy table from `_rootIndices` against the current
		source. Wrap in beginResetModel/endResetModel; expansion state in
		the view is lost (acceptable for now — the multi-property view
		is typically expanded to depth 1)."""
		self.beginResetModel()
		self._tableMap = {}
		self._parentInfo = {}
		self._idx2source = {}
		self._rootTable = []
		live = self._liveRootIndices() if self._source else []
		if live:
			self._buildTable(live, self._rootTable)
		self.endResetModel()

	def _onSourceReset(self):
		self._rebuild()

	def _onSourceRowsChanged(self, parent, first, last):
		"""rowsInserted / rowsRemoved on the source — rebuild the proxy.
		An incremental update would preserve expansion state, but it's
		non-trivial because a single source insert may touch any/all
		roots' subtrees, and the proxy stores row-by-row alignment.
		Full rebuild is correct; the visible cost is the user re-expands."""
		self._rebuild()

	def _onSourceLayoutChanged(self, *args):
		"""`QSortFilterProxyModel` (our source) sometimes batches a
		filter re-evaluation as `layoutChanged` instead of fine-grained
		`rowsInserted`/`rowsRemoved` — when a new source row appears
		whose filter result is being decided, or when `invalidate()` is
		called. Treat it as "structure may have changed" and rebuild."""
		self._rebuild()

	def _onSourceDataChanged(self, topLeft, bottomRight, roles):
		"""Forward source dataChanged to any proxy cells that map onto
		the affected source range. Without this, edits routed through
		`setData` reach the source but the view never repaints."""
		if not self._idx2source:
			return
		srcParent = topLeft.parent()
		rFirst, rLast = topLeft.row(), bottomRight.row()
		cFirst, cLast = topLeft.column(), bottomRight.column()
		for (tableId, row, col), si in self._idx2source.items():
			if (si.parent() == srcParent
					and rFirst <= si.row() <= rLast
					and cFirst <= si.column() <= cLast):
				idx = self.createIndex(row, col, tableId)
				self.dataChanged.emit(idx, idx, roles)

	def _connectSource(self, source):
		source.modelReset.connect(self._onSourceReset)
		source.rowsInserted.connect(self._onSourceRowsChanged)
		source.rowsRemoved.connect(self._onSourceRowsChanged)
		source.layoutChanged.connect(self._onSourceLayoutChanged)
		source.dataChanged.connect(self._onSourceDataChanged)

	def _disconnectSource(self, source):
		for sig, slot in (
			(source.modelReset, self._onSourceReset),
			(source.rowsInserted, self._onSourceRowsChanged),
			(source.rowsRemoved, self._onSourceRowsChanged),
			(source.layoutChanged, self._onSourceLayoutChanged),
			(source.dataChanged, self._onSourceDataChanged),
		):
			try:
				sig.disconnect(slot)
			except (RuntimeError, TypeError):
				pass

	def setRoots(self, source, rootIndices):
		"""source: PropertyFilterProxyModel, rootIndices: list of QModelIndex into source."""
		# Only (dis)connect when the source actually changes — re-calling
		# setRoots with the same source must not stack duplicate signal
		# connections (would multiply rebuilds per source emit).
		if self._source is not source:
			if self._source is not None:
				self._disconnectSource(self._source)
			if source is not None:
				self._connectSource(source)
		self.beginResetModel()
		self._source = source
		# Promote to QPersistentModelIndex so the roots auto-track any
		# source structure change between setRoots and the next rebuild.
		self._rootIndices = [QPersistentModelIndex(r) for r in (rootIndices or [])]
		self._tableMap = {}
		self._parentInfo = {}
		self._idx2source = {}
		self._rootTable = []
		if source and self._rootIndices:
			self._buildTable(self._liveRootIndices(), self._rootTable)
		self.endResetModel()

	def _buildTable(self, parentIndices, table):
		"""Recursively build table from source model at multiple parent
		indices. `parentIndices[k]` may be None — meaning root k has no
		parent at this level — in which case root k contributes nothing
		to this level (no rowCount/index lookup against it)."""
		maxRows = max(
			(self._source.rowCount(p) for p in parentIndices if p is not None),
			default=0,
		)
		# First pass: build rows
		for row in range(maxRows):
			rowindexlist = []
			for p in parentIndices:
				if p is not None and row < self._source.rowCount(p):
					idx = self._source.index(row, 0, p)
					rowindexlist.append(idx if idx.isValid() else None)
				else:
					rowindexlist.append(None)
			table.append((rowindexlist, None))
		self._tableMap[id(table)] = table
		# Second pass: build mappings and recurse for children
		tableId = id(table)
		numRoots = len(parentIndices)
		for row in range(maxRows):
			rowindexlist = table[row][0]
			# Find first root with data for name/type columns
			firstSi = next((si for si in rowindexlist if si is not None), None)
			if firstSi is not None:
				self._idx2source[(tableId, row, 0)] = self._source.index(firstSi.row(), 0, firstSi.parent())
				self._idx2source[(tableId, row, numRoots + 1)] = self._source.index(firstSi.row(), 2, firstSi.parent())
			# Value columns: one per root
			for rootNum, si in enumerate(rowindexlist):
				if si is not None:
					self._idx2source[(tableId, row, rootNum + 1)] = self._source.index(si.row(), 1, si.parent())
			if any(si is not None and self._source.hasChildren(si) for si in rowindexlist):
				# Pass rowindexlist directly — None entries mark roots that
				# have no parent at this level and must not be looked up.
				childTable = []
				self._buildTable(list(rowindexlist), childTable)
				self._parentInfo[id(childTable)] = (tableId, row)
				table[row] = (rowindexlist, childTable)

	def _numRows(self, table):
		if table is None:
			return 0
		return len(table)

	def _getTable(self, parent):
		"""Get the child table for rows under parent."""
		if not parent.isValid():
			return self._rootTable
		table = self._tableMap.get(parent.internalId())
		if table is None or parent.row() >= self._numRows(table):
			return None
		return table[parent.row()][1]

	def _mapToSource(self, index):
		"""Map a MultiPropertyProxyModel index to a source QModelIndex."""
		if not index.isValid():
			return None
		return self._idx2source.get((index.internalId(), index.row(), index.column()))

	# --- Tree structure ---

	def index(self, row, column, parent=QModelIndex()):
		table = self._getTable(parent) if parent.isValid() else self._rootTable
		if table is None or row >= self._numRows(table):
			return QModelIndex()
		return self.createIndex(row, column, id(table))

	def parent(self, index):
		if not index.isValid():
			return QModelIndex()
		pi = self._parentInfo.get(index.internalId())
		if pi is None:
			return QModelIndex()
		parentTableId, rowInParent = pi
		return self.createIndex(rowInParent, 0, parentTableId)

	def rowCount(self, parent=QModelIndex()):
		table = self._getTable(parent) if parent.isValid() else self._rootTable
		return self._numRows(table) if table is not None else 0

	def hasChildren(self, parent=QModelIndex()):
		if not parent.isValid():
			return self._numRows(self._rootTable) > 0
		table = self._tableMap.get(parent.internalId())
		if table is None or parent.row() >= self._numRows(table):
			return False
		return table[parent.row()][1] is not None

	def columnCount(self, parent=QModelIndex()):
		if not self._rootIndices:
			return 0
		return len(self._rootIndices) + 2  # name + N values + type (no file)

	# --- Data ---

	def headerData(self, section, orientation, role):
		if role != Qt.DisplayRole or orientation != Qt.Horizontal:
			return None
		if section == 0:
			return 'Model element'
		if section <= self._numRoots:
			rootNum = section - 1
			if rootNum < len(self._rootIndices):
				ri = self._rootIndices[rootNum]
				name = self._source.data(self._source.index(ri.row(), 0, ri.parent()), Qt.DisplayRole)
				if name:
					return name
			return f'value {rootNum}'
		return 'type'

	def data(self, index, role=Qt.DisplayRole):
		if not index.isValid():
			return None
		si = self._mapToSource(index)
		if si is None:
			return '-' if role == Qt.DisplayRole else None
		return self._source.data(si, role)

	def setData(self, index, value, role):
		if not index.isValid():
			return False
		si = self._mapToSource(index)
		if si is None:
			return False
		return self._source.setData(si, value, role)

	def flags(self, index):
		if not index.isValid():
			return Qt.NoItemFlags
		si = self._mapToSource(index)
		if si is None:
			return Qt.ItemIsEnabled | Qt.ItemIsSelectable
		return self._source.flags(si)


class EcucModel(QAbstractItemModel):

	def refresh(self, modules):
		if self.module not in modules:
			return
		cont = modules[self.module]
		if cont in self.a2i:
			data = self.a2i[cont]
			cont = data[-1]
			parentidx = self.automat2index(cont)
			if isinstance(cont, complexbase.Aggregation):
				if cont.upperMultiplicity() > 1:
					new_len = len(cont)
					old_len = len(data[2])
					if new_len > old_len:
						# added subcontainer
						while True:
							for idx,c in enumerate(cont):
								if c not in data[2]:
									self.beginInsertRows(parentidx, idx, idx)
									data[2].insert(idx, c)
									self._appenddata(cont, idx, c)
									self.endInsertRows()
									break
							else:
								break
					elif new_len < old_len:
						# removed subcontainer
						while True:
							for idx,c in enumerate(data[2]):
								if c not in cont:
									self.beginRemoveRows(parentidx, idx, idx)
									data[2].remove(c)
									self._removedata(c)
									self.endRemoveRows()
									break
							else:
								break
					else:
						# moved subcontainer
						while True:
							for idx,(old_c, new_c) in enumerate(zip(data[2], cont)):
								if old_c is not new_c:
									old_idx = data[2].index(new_c)
									self.beginMoveRows(parentidx, old_idx, old_idx, parentidx, idx)
									data[2].remove(new_c)
									data[2].insert(idx, new_c)
									self.a2i[new_c][1] = idx
									self.endMoveRows()
									break
							else:
								break
				elif cont.name() == 'shortName':
					conidx = self.parent(parentidx)
					condata = self.a2i[cont.parent().ecucBinding()]
					if condata[-1].upperMultiplicity() > 1:
						newrow = condata[-1].index(cont.parent())
						if newrow != conidx.row():
							baseidx = self.parent(conidx)
							if newrow > conidx.row():
								self.beginMoveRows(baseidx, conidx.row(), conidx.row(), baseidx, newrow+1)
							else:
								self.beginMoveRows(baseidx, conidx.row(), conidx.row(), baseidx, newrow)
							condata[2].remove(cont.parent())
							condata[2].insert(newrow, cont.parent())
							self.a2i[cont.parent()][1] = newrow
							self.endMoveRows()
							conidx = self.automat2index(cont.parent())
					self.dataChanged.emit(conidx, conidx.siblingAtColumn(3))
				else:
					if not cont and data[2]:
						self.beginRemoveRows(parentidx, 0, len(data[2]) - 1)
						for c in data[2]:
							self._removedata(c)
						data[2].clear()
						self.endRemoveRows()
					elif cont and not data[2]:
						aggregations = list(cont[0].ecucAggregations())
						if aggregations:
							self.beginInsertRows(parentidx, 0, len(aggregations) - 1)
							data[2].extend(aggregations)
							for idx,a in enumerate(aggregations):
								self._appendaggr(cont, idx, a)
							self.endInsertRows()
			self.dataChanged.emit(parentidx, parentidx.siblingAtColumn(3))
					
	def _removedata(self, child):
		data = self.a2i[child]
		del self.a2i[child]
		for c in data[2]:
			self._removedata(c)
	def __init__(self, moduleConfigValues):
		super().__init__()
		self.setRoot(moduleConfigValues)
		registerEcucModel(self)
	def _appendaggr(self, parent, row, child):
		if child.upperMultiplicity() > 1:
			data = [parent,row,list(child),child]
			for row, c in enumerate(data[2]):
				self._appenddata(child,row,c)
		elif child and isinstance(child[0], autosar_r4p0.Group.Identifiable):
			data = [parent,row,[child[0].aggregations().shortName, *child[0].ecucAggregations()],child]
			for row, c in enumerate(data[2]):
				self._appendaggr(child,row,c)
		else:
			data = [parent,row,[],child]
		self.a2i[child] = data
	def _appenddata(self, parent, row,child):
		if isinstance(child, autosar_r4p0.Group.Identifiable):
			data = [parent,row,[child.aggregations().shortName, *child.ecucAggregations()],child]
		else:
			data = [parent,row,[],child]
		for row, c in enumerate(data[2]):
			self._appendaggr(child,row,c)
		self.a2i[child] = data
	def setRoot(self, automat):
		self.beginResetModel()
		self._m = automat.ecucBinding()
		self.module = automat
		self.a2i={}
		self.expanded=set()
		if automat:
			self._appendaggr(ModelNone, 0, self._m)
		self.endResetModel()
	def automat2index(self, automat):
		if isinstance(automat, complexbase.EcucAggregation):
			binding = automat
		else:
			binding = automat.ecucBinding()
		if binding.upperMultiplicity() == 1:
			automat = binding
		data = self.a2i[automat]
		return self.createIndex(data[1], 0, data[3])
	def parent(self,child):
		data = self.a2i[child.internalPointer()]
		if ModelNone is data[0]:
			return QModelIndex()
		parentdata = self.a2i[data[0]]
		return self.createIndex(parentdata[1], 0, parentdata[3])
	def index(self, row, column , parent):
		if not parent.isValid():
			return self.createIndex(0, column, self._m)
		data = self.a2i[parent.internalPointer()]
		return self.createIndex(row, column, data[2][row])
	def rowCount(self,parent):
		if not parent.isValid():
			return 1 if self._m else 0
		data = self.a2i[parent.internalPointer()]
		return len(data[2])
	def columnCount(self,parent):
		return 4

	def supportedDropActions(self):
		return Qt.CopyAction | Qt.MoveAction
	def supportedDragActions(self)->PySide6.QtCore.Qt.DropActions:
		return Qt.CopyAction | Qt.MoveAction
	def headerData(self,section, orientation,role):
		if role!=Qt.DisplayRole:
			return None
		if orientation!=Qt.Horizontal:
			return None
		if section==0:
			return 'Model element'
		if section==1:
			return 'value'
		if section==2:
			return 'type'
		if section==3:
			return 'file'

	def status(self, automat):
		return _rowStatus(automat)
	def data(self, index, role):
		# An exception escaping into Qt leaves the filter proxies above this model in a state that crashes, so it is reported and not raised
		try:
			return self._data(index, role)
		except Exception:
			sys.excepthook(*sys.exc_info())
			return None
	def _data(self,index, role):
		automat=index.internalPointer()
		match role:
			case Qt.AutoMATRole:
				return automat
			case Qt.WhatsThisRole | Qt.ToolTipRole:
				ret = ''
				if isinstance(automat, complexbase.Aggregation):
					if index.column() == 1 and automat.upperMultiplicity() == 1 and automat:
						obj = automat[0]
						if _is_html_tooltip_type(obj):
							ret = _container_to_html(obj)
						else:
							try:
								ret=str(obj.val())
							except:
								ret=_ecuc_doc(automat)
					elif index.column() <= 1:
						ret=_ecuc_doc(automat)
					elif index.column() == 2 and automat.upperMultiplicity() == 1 and automat:
						ret=automat[0].__doc__
					else:
						ret = ''
					status=self.status(automat)
				else:
					if index.column() == 1:
						if _is_html_tooltip_type(automat):
							ret = _container_to_html(automat)
						else:
							try:
								ret=str(automat.val())
							except:
								ret=_ecuc_doc(automat.ecucBinding())
					elif index.column() == 0:
						ret=_ecuc_doc(automat.ecucBinding())
					elif index.column() == 2:
						ret=_ecuc_doc(automat)
					else:
						ret = ''
					status=self.status(automat)
				if status:
					ret = (ret + '\n') if ret else ''
					ret += _statusLine(status)
				return ret
			case  Qt.DecorationRole:
				if index.column()==0:
					status = self.status(automat)
					if status:
						return _statusIcon(status)
					if (automat.editor().readonly() if isinstance(automat,complexbase.ContainerBase) else automat.parent().editor().readonly()):
						return PadLockIcon
				return None
			case Qt.ForegroundRole:
				if not automat:
					return QApplication.palette().color(QPalette.Disabled, QPalette.Text)
				file_name = context.targetFile() or None
				if file_name:
					if not isinstance(automat,complexbase.ContainerBase):
						if automat.upperMultiplicity() > 1:
							for child in automat:
								if file_name in child.file():
									return context.targetFileColor()
						else:
							if file_name in automat[0].file():
								return context.targetFileColor()
					else:
						if file_name in automat.file():
							return context.targetFileColor()
				return None
			case Qt.OkToHideRole:
				if not isinstance(automat,complexbase.ContainerBase):
					# Keep empty aggregations visible if they have a validation error.
					return not automat and not self.status(automat)
				return False
			case Qt.ReadOnlyRole:
				file = context.targetFile() or None
				if not isinstance(automat,complexbase.ContainerBase):
					binding = automat
					if automat.isProperty():
						if file and automat.name() == 'shortName' and [file,] != automat.parent().file():
							return True
						if automat and automat.upperMultiplicity() == 1:
							automat = automat[0]
						else:
							return False
					else:
						return False
				else:
					binding = automat.ecucBinding()
				if binding.isProperty():
					return file and file not in automat.file()
				return False
			case Qt.DisplayRole:
				if index.column() == 0:
					if not isinstance(automat, complexbase.ContainerBase):
						name=automat.name()
						if automat.upperMultiplicity()>1:
							return name + ('s{' if name[-1] != 's' else 'es{') + str(len(automat)) + '}'
						return name
					else:
						binding = automat.ecucBinding()
						if binding.sortable():
							if isinstance(automat, autosar_r4p0.Group.Referrable):
								return f'[{index.row()}]: {automat.shortName.val()}'
							else:
								return f'[{index.row()}]'
						if isinstance(automat, autosar_r4p0.Group.Referrable):
							return automat.shortName.val()
						return binding.name()
				if index.column() == 1:
					if not isinstance(automat,complexbase.ContainerBase):
						if automat.isProperty():
							if automat.upperMultiplicity() == 1:
								if automat:
									cont = automat[0]
									# Multi-language containers don't define
									# val(); render text instead.
									if _is_multilang_type(cont):
										return _container_to_plaintext(cont) or '-'
									# MixedBase: itertext rather than raw XML.
									if isinstance(cont, complexbase.MixedBase):
										text = cont._node().inner_text().strip()
										return text if text else '-'
									vt = automat.valuetype()
									if _showsHex(vt):
										return _hexText(_shownValue(cont))
									return str(_shownValue(cont))
								if hasattr(automat, 'defaultValue') and (defaultValue := automat.defaultValue()) != ModelNone:
									vt = automat.valuetype()
									if _showsHex(vt) and context.hex():
										ret = hex(defaultValue)
									else:
										ret = str(defaultValue)
									return '<DEFAULT> ' + ret
							return '-'
						elif automat.upperMultiplicity() == 1 and automat:
							obj = automat[0]
							if _is_html_tooltip_type(obj):
								return _container_to_plaintext(obj)
					else:
						binding = automat.ecucBinding()
						if binding.isProperty():
							# Multi-language containers don't define val();
							# render text instead.
							if _is_multilang_type(automat):
								return _container_to_plaintext(automat) or '-'
							# MixedBase: itertext rather than raw XML.
							if isinstance(automat, complexbase.MixedBase):
								text = automat._node().inner_text().strip()
								return text if text else '-'
							vt = binding.valuetype()
							if _showsHex(vt):
								return _hexText(_shownValue(automat))
							return str(_shownValue(automat))
					return None
				if index.column()==2:
					if not isinstance(automat,complexbase.ContainerBase):
						if automat and automat.upperMultiplicity() == 1:
							cont=automat[0]
						else:
							cont=None
						binding=automat
					else:
						cont=automat
						binding=automat.ecucBinding()
					desttype=binding.desttype()
					if cont:
						if isinstance(binding.definition(),autosar_r4p0.Group.EcucAbstractReferenceDef):
							val = cont.ref()
							if isinstance(val, autosar_r4p0.Group.EcucIndexableValue):
								return val.definition.ref().shortName.val()
							return val.__class__.__name__
					return binding.definition().shortName.val()
				if index.column()==3:
					if not isinstance(automat,complexbase.ContainerBase):
						if automat.upperMultiplicity() == 1:
							if not automat:
								return None
							automat=automat[0]
						else:
							return None
					files = automat.file_line()
					return str(files if len(files) > 1 else files[0])
			case Qt.FontRole:
				if index.column() == 1 and not isinstance(automat,complexbase.ContainerBase) and automat.isProperty() and automat.upperMultiplicity() == 1 and not automat and hasattr(automat, 'defaultValue') and automat.defaultValue() != ModelNone:
					font = QFont()
					font.setItalic(True)
					font.setWeight(QFont.Weight.Thin)
					return font
				return None
			case Qt.AddListRole:
				if not isinstance(automat,complexbase.ContainerBase):
					if automat.parent().editor().readonly() or automat.isProperty():
						return None
					if automat.upperMultiplicity() == 1:
						if automat:
							binding=automat
							automat = automat[0]
						else:
							# truw means "add" possible
							return True
					else:
						# this is a list root
						desttype=automat.desttype()
						if isinstance(desttype,list):
							if len(desttype) > 1:
								return {t.__name__:None for t in desttype}
							else:
								# only one option is valid, no need to specify type
								return True
						#return {desttype.__name__:None}
						return True
				else:
					binding=automat.ecucBinding()
				ret={}
				for child in automat.ecucAggregations():
					if child.isProperty():
						continue
					if child.upperMultiplicity() <= len(child):
						continue
					desttype = child.desttype()
					ret[child.name()] = None
				return ret
			case Qt.ScrollToRole:
				# Return True (not the target) for a single forward-followable
				# reference so the menu builder shows a direct 'follow' action,
				# matching the autosar Model.data behaviour. Returning the
				# target object would otherwise force the 'goto reference'
				# submenu codepath even though there's only one destination.
				# Return values:
				#   True              → forward-followable single ref → 'follow' menu
				#   non-empty list    → incoming references → 'goto reference' submenu
				#   False             → no follow/goto applicable
				automat=index.internalPointer()
				if isinstance(automat,complexbase.ContainerBase):
					if isinstance(automat, complexbase.ModelReference) and automat.ref() is not ModelNone:
						return True
					if isinstance(automat, autosar_r4p0.Group.Referrable):
						refs = automat.references()
						if refs:
							return refs
				else:
					if automat and automat.upperMultiplicity() == 1:
						target = automat[0]
						if isinstance(target, complexbase.ModelReference) and target.ref() is not ModelNone:
							return True
						if isinstance(target, autosar_r4p0.Group.Referrable):
							refs = target.references()
							if refs:
								return refs
				return False
			case Qt.GetAllNamedContainers:
				ret = []
				for x, info in self.a2i.items():
					match x:
						case autosar_r4p0.Group.Referrable():
							ret.append((x.shortName.val(), x))
						case complexbase.Aggregation():
							if x and isinstance(x[0], autosar_r4p0.Group.Referrable):
								ret.append((x.name(), x))
							else:
								ret.append((x.name(), info[0]))
						case _:
							ret.append((x.definition.ref().shortName.val(), info[0]))
				return ret
		return None
	def canDropMimeData(self, data:PySide6.QtCore.QMimeData, action:PySide6.QtCore.Qt.DropAction, row:int, column:int, parent:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex])->bool:
		return False
	def dropMimeData(self, data:PySide6.QtCore.QMimeData, action:PySide6.QtCore.Qt.DropAction, row:int, column:int, parent:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex])->bool:
		return False
	def mimeData(self, indexes)->PySide6.QtCore.QMimeData:
		mimeData = QMimeData()
		data='\n'.join((idx.internalPointer().__repr__() for idx in indexes if idx.column() == 0))
		mimeData.setData("AutoMAT/row/AUTOSAR", QByteArray(data));
		return mimeData;
	def mimeTypes(self)->List[str]:
		return ['AutoMAT/row/AUTOSAR',]
	def flags(self, index:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex])->PySide6.QtCore.Qt.ItemFlags:
		automat=index.internalPointer()
		ret=Qt.ItemIsSelectable|Qt.ItemIsEnabled|Qt.ItemIsDragEnabled|Qt.ItemIsDropEnabled
		if index.column() == 1:
			if isinstance(automat, complexbase.ContainerBase):
				automat = automat.ecucBinding()
			if automat.isProperty():# or not container and (automat.isProperty() or automat.desttype().__class__ is list and len(automat.desttype()) > 1):
				ret |= Qt.ItemIsEditable
		return ret
	def setData(self, index:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex], value:Any, role:int=...)->bool:
		automat=index.internalPointer()
		if not isinstance(automat,complexbase.ContainerBase):
			binding = automat
		else:
			binding = automat.ecucBinding()
		match role:
			case Qt.EditRole:
				file = context.targetFile() or None
				if isinstance(automat, complexbase.ContainerBase):
					# value, upper mult > 1
					automat.editor(file=file).set(value)
					self.dataChanged.emit(index.siblingAtColumn(0), index.siblingAtColumn(3), [Qt.ScrollToRole])
					return True
				if binding.upperMultiplicity() > 1:
					# create child request
					child = getattr(binding.parent().editor(file=file), binding.name()).append(value).model()
					newidx=self.automat2index(child)
					self.dataChanged.emit(newidx, newidx.siblingAtColumn(3), [Qt.ScrollToRole])
					return True
				if binding.name() == 'shortName':
					refs = {binding.parent():[*binding.parent().references()]}
					oldName = binding.parent().__str__()
					def GetReferrable(parent):
						for child in parent.children():
							if isinstance(child, autosar_r4p0.Group.Referrable):
								refs[child]=[*child.references()]
							if isinstance(child,complexbase.ComplexTypeBase):
								GetReferrable(child)
					GetReferrable(binding.parent())
					setattr(binding.parent().editor(file=file),binding.name(),value)
					reffile = context.targetFile() or None
					for cont,contrefs in refs.items():
						for ref in contrefs:
							if not reffile or len(ref.file()) == 1 and reffile == ref.file()[0]:
								ref.editor(file=reffile).set(cont)
					# The renamed container's row, which the tree shows: its view selects it again and the property view, cleared for the rename, follows
					newidx = self.automat2index(binding.parent())
					self.dataChanged.emit(newidx, newidx, [Qt.ScrollToRole])
					return True
				else:
					# The property is not set yet (a set one takes the
					# ContainerBase .set() branch above): this is a create.
					setattr(binding.parent().editor(file=file),binding.name(),value)
				# todo update model
				self.dataChanged.emit(index.siblingAtColumn(0), index.siblingAtColumn(3), [Qt.ScrollToRole])
				return True
			case Qt.CreateChildRole:
				file = context.targetFile() or None
				if not file:
					file = None
				if binding.upperMultiplicity() == 1:
					if not binding:
						if isinstance(value, str):
							child = getattr(getattr(automat.parent().editor(file=file), automat.name()), value)[0].model()
						else:
							assert value is None
							child = getattr(automat.parent().editor(file=file), automat.name()).model()
						childidx=self.automat2index(binding)
						self.dataChanged.emit(childidx, childidx.siblingAtColumn(3),[Qt.ScrollToRole])
						return True
					automat=binding[0]
				if isinstance(value, tuple):
					automat=getattr(automat.ecucAggregations(),value[0])
					value=value[1]
				if not isinstance(automat, complexbase.ContainerBase):
					if isinstance(value, str):
						child = getattr(automat.editor(file=file), value).append().model()
					else:
						assert value is None
						child = automat.editor(file=file).append().model()
					newidx=self.automat2index(child)
					self.dataChanged.emit(newidx, newidx, [Qt.ScrollToRole])
					return True
				assert isinstance(value, str)
				binding=getattr(automat.ecucAggregations(),value)
				if binding.upperMultiplicity() == 1:
					child = getattr(automat.editor(file=file), value).model()
					newidx=self.automat2index(binding)
				else:
					child = getattr(automat.editor(file=file), value).append().model()
					newidx=self.automat2index(child)
				self.dataChanged.emit(newidx, newidx.siblingAtColumn(3), [Qt.ScrollToRole])
				return True
			case Qt.DeleteRole:
				file = context.targetFile() or None
				if not file:
					file = None
				if not isinstance(automat,complexbase.ContainerBase):
					if automat.upperMultiplicity() == 1:
						if automat:
							_deleteValidated(automat[0], file)
							return True
					else:
						_deleteValidated(automat, file)
						return True
				else:
					_deleteValidated(automat, file)
					return True
				return False
			case Qt.ScrollToRole:
				if value is None:
					if not isinstance(automat,complexbase.ContainerBase):
						automat = automat[0]
					target = automat.ref()
				else:
					target = value
				# BSW property → switch to its BSW dock; otherwise → autosar
				# dock. The chosen dock is raised, the target scrolled into
				# view, and the property view (if visible) re-rooted and
				# scrolled to highlight the target.
				context.scrollTo(target)
				return False
			case Qt.ExpandedRole:
				if value:
					self.expanded.add(repr(automat))
				else:
					self.expanded.discard(repr(automat))
				#print(f'{repr(automat)} is {"expanded" if value else "collapsed"}')

		return False
	def hasChildren(self, parent):
		if not parent.isValid():
			return True
		automat=parent.internalPointer()
		if not isinstance(automat, complexbase.ContainerBase):
			if automat.upperMultiplicity() == 1:
				return bool(automat) and not automat.isProperty()
			return True
		else:
			return not automat.ecucBinding().isProperty()


class MultiPropertySelectionModel(QItemSelectionModel):
	"""Selection model for MultiPropertyProxyModel.
	Restricts selection to data columns (1..numRoots) on a single row."""
	def select(self, indexes, command):
		model = self.model()
		numRoots = model._numRoots
		# Filter to only data columns (1..numRoots)
		if isinstance(indexes, QItemSelection):
			newIdxs = [i for i in indexes.indexes() if 1 <= i.column() <= numRoots]
		else:
			newIdxs = [indexes] if indexes.isValid() and 1 <= indexes.column() <= numRoots else []
		if not newIdxs:
			if bool(command & QItemSelectionModel.Clear):
				QItemSelectionModel.select(self, QItemSelection(), command)
			return
		# Keep only first row encountered
		row = (newIdxs[0].row(), newIdxs[0].parent())
		newIdxs = [i for i in newIdxs if (i.row(), i.parent()) == row]
		# If adding to existing selection on a different row, clear first
		current = self.selectedIndexes()
		if current and not bool(command & QItemSelectionModel.Clear):
			curRow = (current[0].row(), current[0].parent())
			if curRow != row:
				command |= QItemSelectionModel.Clear
		filtered = QItemSelection()
		for i in newIdxs:
			filtered.select(i, i)
		QItemSelectionModel.select(self, filtered, command)


class ModelView(QTreeView):
	_refModel = None
	# Last known column widths; captured before model resets/swaps, reapplied
	# after, and persisted to QSettings via _saveSettings. Class default so
	# setModel (called from __init__ before _restoreSettings) can run early.
	_savedColumnWidths = None

	class Delegate(QStyledItemDelegate):

		def activatedCalled(self, index, editor):
			# self.parent().setCurrentIndex(index)
			self.commitData.emit(editor)
			self.closeEditor.emit(editor)

		def createEditor(self, parent, option, index):
			automat = index.model().data(index, Qt.AutoMATRole)
			if isinstance(automat, autosar_r4p0.Group.EcucIndexableValue):
				binding = automat.ecucBinding()
			elif isinstance(automat, complexbase.ContainerBase):
				binding = automat.binding()
			else:
				binding = automat
				if automat and binding.upperMultiplicity() == 1:
					automat = automat[0]
			# A property-shaped binding whose destination has no simple value -- the
			# multi-language wrappers (MultilanguageLongName, MultiLanguagePlainText, ...) --
			# has no `_valueType`, so probing .values/.valuetype would raise. Such content is
			# edited via the rich-text dialog on double-click, not with an inline cell editor.
			# NB: plain value leaves (Identifier, CategoryString, ...) are ContainerBase
			# subclasses too, so the test must be on `_valueType`, not on the class hierarchy.
			if _isEcucAddInfo(binding):
				# Its value is documentation: edited in the rich-text dialog on double-click
				return None
			try:
				_dtc = binding._get_desttype_class()
				complex_prop = (isinstance(_dtc, type)
					and not issubclass(_dtc, complexbase.ModelReference)
					and not hasattr(_dtc, '_valueType'))
			except (AttributeError, StopIteration):
				# An exception escaping createEditor makes Qt silently skip the
				# editor -- the double-click then does nothing at all.
				complex_prop = False
			if not binding.isProperty():
				ret = QComboBox(parent)
				if isinstance(automat, complexbase.EcucAggregation):
					vals = automat.desttype()
				else:
					vals = list(t.__name__ for t in automat.desttype())
				ret.addItems(sorted((str(val) for val in vals), key=str.lower))
				ret.activated.connect(lambda i: self.activatedCalled(i, ret))
			elif complex_prop:
				return None
			elif binding.values:
				ret = QComboBox(parent)
				vals = binding.values()
				if len(vals) == 0:
					return None
				ret.addItems(sorted((str(val) for val in vals), key=str.lower))
				ret.activated.connect(lambda i: self.activatedCalled(i, ret))
			else:
				ret = QLineEdit(parent)
				if binding.regex:
					rx = QRegularExpression(binding.regex())
					validator = QRegularExpressionValidator(rx, ret)
					ret.setValidator(validator)
					ret.setToolTip(binding.regex())
				elif binding.valuetype:
					# The simple type of the value, a float or int of its own (a time value, a positive integer): validated as its base
					valuetype = binding.valuetype()
					if isinstance(valuetype, type) and issubclass(valuetype, float):
						lo = QLocale(QLocale.C)
						lo.setNumberOptions(QLocale.RejectGroupSeparator)
						validator = QDoubleValidator(ret)  # todo: min max
						validator.setLocale(lo)
						try:
							validator.setBottom(binding.definition().min.val())
						except: pass
						try:
							validator.setTop(binding.definition().max.val())
						except: pass
						ret.setValidator(validator)
					elif _showsHex(valuetype):
						class IntValidator(QRegularExpressionValidator):
							_binding = binding
							def __init__(self, parent):
								super().__init__(QRegularExpression('[-+]?(0[xX][0-9a-fA-F]+|[0-9]+)'), parent)
							def validate(self, input, pos):
								ret = super().validate(input, pos)
								if ret[0] != QValidator.Acceptable or not isinstance(self._binding, complexbase.EcucAggregation):
									return ret
								val = int(input, 0)
								if self._binding.definition().min:
									minval = self._binding.definition().min.val()
									if val < minval:
										if minval <= 0:
											return QValidator.Invalid
										return QValidator.Intermediate
								if self._binding.definition().max:
									maxval = self._binding.definition().max.val()
									if val > maxval:
										if maxval >= 0:
											return QValidator.Invalid
										return QValidator.Intermediate
								return ret
						# validator = QRegularExpressionValidator(QRegularExpression('[-+]?(0[xX][0-9a-fA-F]+|[0-9]+)'), ret)  # todo: min max
						validator = IntValidator(ret)
						ret.setValidator(validator)
			ret.binding = binding
			ret.automat = automat
			return ret

		def setEditorData(self, editor, index):
			val = None
			if not isinstance(editor.automat, complexbase.ContainerBase):
				# non existent
				if hasattr(editor.automat, 'defaultValue') and editor.automat.defaultValue() != ModelNone:
					if _showsHex(editor.binding.valuetype()):
						val = _hexText(editor.automat.defaultValue())
					else:
						val = editor.automat.defaultValue()
			else:
				if _showsHex(editor.binding.valuetype()):
					val = _hexText(_shownValue(editor.automat))
				else:
					val = _shownValue(editor.automat)
			if val != None:
				if hasattr(editor, 'setCurrentText'):
					editor.setCurrentText(str(val))
				else:
					editor.setText(str(val))
			if isinstance(editor, QComboBox):
				editor.showPopup()

		def setModelData(self, editor, model, index):
			if hasattr(editor, 'currentText'):
				val = editor.currentText()
			else:
				val = editor.text()
				if hasattr(editor.binding, 'valuetype'):
					valuetype = editor.binding.valuetype()
					if _showsHex(valuetype):
						# Typed in hex too
						val = int(val, 0)
					else:
						val = valuetype(val)
			self.parent().expand(index)
			# In multi-property mode, apply to all selected value cells.
			# Always include the editor's own `index` — F2/double-click
			# may activate the editor on a cell that isn't in the current
			# selection, and skipping it would drop the user's edit.
			if isinstance(model, MultiPropertyProxyModel):
				view = self.parent()
				targets = list(view.selectionModel().selectedIndexes())
				if not any(si == index for si in targets):
					targets.append(index)
				for si in targets:
					model.setData(si, val, Qt.EditRole)
			else:
				model.setData(index, val, Qt.EditRole)

		def updateEditorGeometry(self, editor, option, index):
			if isinstance(index.model(), MultiPropertyProxyModel):
				view = self.parent()
				selected = sorted(
					(si for si in view.selectionModel().selectedIndexes()
					 if si.row() == index.row() and si.parent() == index.parent()),
					key=lambda si: si.column())
				if selected:
					first = view.visualRect(selected[0])
					last = view.visualRect(selected[-1])
					rect = first | last  # union of rects
					editor.setGeometry(rect)
					return
			editor.setGeometry(option.rect)

	class SelectionModel(QItemSelectionModel):
		def select(self, indexes, command):
			if not bool(QItemSelectionModel.Select & command):
				#unselect
				if not isinstance(indexes, QItemSelection):
					QItemSelectionModel.select(self, QItemSelection(indexes, indexes), command)
				else:
					QItemSelectionModel.select(self, indexes, command)
				return
			if not isinstance(indexes, QItemSelection):
				idxs = (indexes,)
			else:
				idxs = indexes.indexes()
			rows = self.selectedRows()
			if rows and not bool(command & QItemSelectionModel.Clear):
				try:
					refnode = self.model().data(rows[0], Qt.AutoMATRole)
					command = QItemSelectionModel.Select | QItemSelectionModel.Rows
				except:
					return
			else:
				try:
					refnode = self.model().data(idxs[0], Qt.AutoMATRole)
					command = QItemSelectionModel.ClearAndSelect | QItemSelectionModel.Rows
				except:
					QItemSelectionModel.select(self, indexes, command)
					return
			for idx in idxs:
				automat = self.model().data(idx, Qt.AutoMATRole)
				if not automat:
					continue
				equal=False
				if isinstance(automat,complexbase.ContainerBase):
					if isinstance(refnode,complexbase.ContainerBase):
						if automat.binding().desttype() == refnode.binding().desttype():
							if isinstance(automat,autosar_r4p0.Group.EcucIndexableValue) and isinstance(refnode,autosar_r4p0.Group.EcucIndexableValue):
								if automat.ecucBinding().desttype() == refnode.ecucBinding().desttype():
									equal=True
							else:
								equal=True
				elif not isinstance(refnode, complexbase.ContainerBase) and automat.desttype() == refnode.desttype():
					equal=True						
				if equal:
					QItemSelectionModel.select(self, QItemSelection(idx, idx), command)
					command = QItemSelectionModel.Select | QItemSelectionModel.Rows

	def captureState(self):
		"""The view's state as data: the column widths and the paths of the selected elements.
		The host decides where it is stored (GoMAT: its QSettings on close; a hosting program: its own settings)."""
		self._captureColumnWidths()
		return {
			'columns': list(self._savedColumnWidths or []),
			'selection': [str(idx.model().data(idx, Qt.AutoMATRole)) for idx in self.selectedIndexes() if idx.isValid() and idx.column() == 0],
		}

	def applyState(self, state):
		"""Apply column widths captured earlier (missing or zero widths keep the current ones). The selection is the
		host's to restore: it knows how to find and show an element (context.scrollTo)."""
		widths = [int(w) for w in (state or {}).get('columns', [])]
		if not any(widths):
			return
		current = list(self._savedColumnWidths or [250, 250, 250])
		for i, w in enumerate(widths[:3]):
			if w:
				current[i] = w
		self._savedColumnWidths = current
		self._applyColumnWidths()

	def _restoreSettings(self):
		if self.settings is None:
			return
		self.applyState({'columns': [
			self.settings.value('column0 width', 250, int),
			self.settings.value('column1 width', 250, int),
			self.settings.value('column2 width', 250, int)]})
		selections = self.settings.value('selection', '', str).split(',')
		return
		for selection in selections:
			selection = autosar if selection == '/' else eval('autosar' + '.'.join(selection.split('/')))
			if isinstance(selection, ModelList):
				selection = selection.binding()
			elif not selection:
				continue
			idx = model.automat2index(selection)
			self.selectionModel().select(QItemSelection(idx, idx.siblingAtColumn(3)), QItemSelectionModel.SelectCurrent)
			# self.selectionChanged(QItemSelection(idx, idx.siblingAtColumn(3)), QItemSelection())
			self.scrollTo(idx)

	def MydataChanged(self, topLeft, bottomRight, roles):
		if Qt.ScrollToRole in roles and self._refModel:
			self.scrollTo(topLeft)
			self.setCurrentIndex(topLeft)
			self.selectionModel().select(topLeft, QItemSelectionModel.SelectCurrent | QItemSelectionModel.Clear)
			# The selection may be UNCHANGED (re-click on the same error
			# after working in another view): selectionChanged then never
			# fires and the property view stays rooted on the OTHER view's
			# selection. Re-root it from this view's selection explicitly --
			# whenever a ScrollToRole lands in a view, the property view
			# must follow that view.
			self._onSelectionChanged(None, None)
	
	def _saveSettings(self):
		# Persist the CAPTURED widths, not the live ones: at close the view
		# may be empty (0 columns after a setSourceModel(None)) or freshly
		# reset to defaults -- the captured values hold the user's last
		# actual column layout.
		if self.settings is None:
			return
		state = self.captureState()
		for i, w in enumerate(state['columns']):
			if w:
				self.settings.setValue(f'column{i} width', w)
		self.settings.setValue('selection', ','.join(state['selection']))
		self.settings.sync()

	def _captureColumnWidths(self):
		"""Remember the current column widths (per column, only when the view
		actually shows columns -- an emptied view reads width 0). The
		multi-property comparison mode is exempt: its transient layout (one
		value column per root) must not clobber the saved single-select
		widths, which are restored when the view returns to single select."""
		if isinstance(self.model(), MultiPropertyProxyModel):
			return
		cur = [self.columnWidth(i) for i in range(3)]
		if not any(cur):
			return
		if self._savedColumnWidths is None:
			self._savedColumnWidths = [250, 250, 250]
		for i, w in enumerate(cur):
			if w:
				self._savedColumnWidths[i] = w

	def _applyColumnWidths(self):
		# See _captureColumnWidths: the comparison mode keeps its own
		# automatic layout.
		if isinstance(self.model(), MultiPropertyProxyModel):
			return
		if self._savedColumnWidths:
			for i, w in enumerate(self._savedColumnWidths):
				if w:
					self.setColumnWidth(i, w)

	def setModel(self, model):
		"""Keep column widths stable across model resets and model swaps.
		The property view re-roots via beginResetModel/endResetModel (and
		swaps to the multi-property proxy for multi-selections); Qt resets
		the header layout on both, wiping the user's column widths. Capture
		the widths just before every reset and reapply them after."""
		old = self.model()
		if old is not None:
			for sig, slot in ((old.modelAboutToBeReset, self._captureColumnWidths),
					(old.modelReset, self._applyColumnWidths)):
				try:
					sig.disconnect(slot)
				except (RuntimeError, TypeError):
					pass
		self._captureColumnWidths()
		QTreeView.setModel(self, model)
		if model is not None:
			model.modelAboutToBeReset.connect(self._captureColumnWidths)
			model.modelReset.connect(self._applyColumnWidths)
			self._applyColumnWidths()
	def __init__(self, object, model, settings=None):
		"""`settings`: the QSettings group GoMAT's window keeps this view's state in; None for a host that keeps it itself (captureState/applyState)."""
		QTreeView.__init__(self, object)
		_keepSectionSizes(self.header())
		self.setIndentation(self.indentation() // 4)
		self.setUniformRowHeights(True)
		self.setModel(model)
		self.expandToDepth(1)
		self.settings = settings
		self.setItemDelegate(self.Delegate(self))
		self.setEditTriggers(QTreeView.EditTrigger.DoubleClicked | QTreeView.EditTrigger.SelectedClicked | QTreeView.EditTrigger.AnyKeyPressed)
		self.expanded.connect(self.onExpanded)
		self.expanded.connect(lambda s:self.model().setData(s,True,Qt.ExpandedRole))
		self.collapsed.connect(lambda s:self.model().setData(s,False,Qt.ExpandedRole))
		#self._selectionModel=self.SelectionModel(model)
		self.setSelectionModel(self.SelectionModel(model))
		self.selectionModel().selectionChanged.connect(self._onSelectionChanged)
		self.setSelectionMode(QAbstractItemView.ExtendedSelection)
		self.setSelectionBehavior(QAbstractItemView.SelectRows)
		# drag drop
		self.setDragEnabled(True);
		self.setAcceptDrops(True);
		self.setDropIndicatorShown(True);
		self._restoreSettings()
		#model.dataChanged.connect(self.MydataChanged, Qt.ConnectionType.QueuedConnection)
		model.dataChanged.connect(self.MydataChanged)
	def onExpanded(self,index):
		if self._refModel and self._refModel._view.model() is not self._refModel:
			return
		d = self.model().data(index, Qt.AutoMATRole)
		if isinstance(d,autosar_r4p0.Group.Referrable):
			for i in range(0, self.model().rowCount(index)):
				idx = self.model().index(i, 0, index)
				self.setExpanded(idx, True)

	def closeEvent(self, *args, **kwargs):
		self._saveSettings()
		return QTreeView.closeEvent(self, *args, **kwargs)
	def mousePressEvent(self, event):
		if isinstance(self.model(), MultiPropertyProxyModel):
			idx = self.indexAt(event.position().toPoint())
			if not idx.isValid():
				return
			model = self.model()
			sm = self.selectionModel()
			if idx.column() == 0:
				# Column 0: toggle all data columns on this row
				allSelected = all(
					sm.isSelected(model.index(idx.row(), col, idx.parent()))
					for col in range(1, model._numRoots + 1))
				if allSelected:
					sm.clear()
				else:
					sel = QItemSelection()
					for col in range(1, model._numRoots + 1):
						ci = model.index(idx.row(), col, idx.parent())
						sel.select(ci, ci)
					sm.select(sel, QItemSelectionModel.ClearAndSelect)
			elif 1 <= idx.column() <= model._numRoots:
				if event.modifiers() & Qt.ControlModifier:
					sm.select(idx, QItemSelectionModel.Toggle)
				elif not sm.isSelected(idx):
					sm.select(idx, QItemSelectionModel.ClearAndSelect)
			return
		QTreeView.mousePressEvent(self, event)

	def mouseDoubleClickEvent(self, event):
		idx = self.indexAt(event.position().toPoint())
		if isinstance(self.model(), MultiPropertyProxyModel) and idx.isValid():
			model = self.model()
			if 1 <= idx.column() <= model._numRoots:
				selected = [si for si in self.selectionModel().selectedIndexes()
					if si.isValid() and si.row() == idx.row() and si.parent() == idx.parent()]
				if selected and model._mapToSource(selected[0]) is not None:
					self.edit(selected[0])
			return
		automat = self.model().data(idx, Qt.AutoMATRole)
		if idx.column() == 3 and automat is not None:
			self._openFileAtLine(automat)
			return
		if idx.column() == 1 and automat is not None:
			# The edit can reset the model, as creating an ECUC parameter does: the row is only told of the change while it is still there
			row = QPersistentModelIndex(idx)
			def changed():
				if row.isValid():
					self.model().dataChanged.emit(QModelIndex(row), QModelIndex(row))
			if _isEcucAddInfo(automat.ecucBinding() if isinstance(automat, autosar_r4p0.Group.EcucIndexableValue) else automat):
				if _editEcucAddInfo(self, automat):
					changed()
				return
			# Rich-text / ARXML editor for documentation-style content.
			obj = automat
			if isinstance(obj, complexbase.Aggregation) and obj.upperMultiplicity() == 1 and obj:
				obj = obj[0]
			if _is_html_editable(obj):
				# Existing mixed-content container -> open the editor directly.
				if _edit_mixed_content(self, obj, None):
					changed()
				return
			if isinstance(automat, complexbase.Aggregation) and not automat and _html_editable_binding(automat):
				# Not-yet-created child (e.g. an empty longName / desc / introduction): created on OK only
				if _edit_mixed_content(self, automat, None):
					changed()
				return
		if idx.column() == 1 and not isinstance(automat, complexbase.ContainerBase):
			if _isPropertyRow(automat):
				pass
			elif not (automat and automat.upperMultiplicity() == 1) and (not isinstance(automat.desttype(), list) or len(automat.desttype()) == 1):
				self.model().setData(idx, None, Qt.CreateChildRole)
				self.setExpanded(idx, True)
		QTreeView.mouseDoubleClickEvent(self, event)

	def _openFileAtLine(self, automat):
		"""Open the file associated with automat in the system editor at the correct line."""
		try:
			if isinstance(automat, complexbase.Aggregation):
				if automat.upperMultiplicity() == 1 and automat:
					cont = automat[0]
				else:
					return
			elif isinstance(automat, complexbase.ContainerBase):
				cont = automat
			else:
				cont = automat[0] if automat.upperMultiplicity() == 1 and automat else None
			if cont is None:
				return
			# Read file/line directly from the bridge node.
			filepath = cont._node().base
			line = cont._node().sourceline or 1
			if filepath:
				import subprocess
				if platform.system() == 'Windows':
					codepath = os.path.expandvars(r'%LOCALAPPDATA%\Programs\Microsoft VS Code\bin\code.cmd')
					subprocess.Popen([codepath, '-g', f'{filepath}:{line}'])
				else:
					subprocess.Popen(['code', '-g', f'{filepath}:{line}'])
		except Exception as e:
			print(f'Error opening file: {e}')

	def _sourceIndex(self, idx):
		"""The model below this view's proxies, and `idx` mapped down to it."""
		model = self.model()
		while isinstance(model, QAbstractProxyModel):
			idx = model.mapToSource(idx)
			model = model.sourceModel()
		return model, idx

	def contextMenuEvent(self, event):
		idx = self.indexAt(event.pos())
		if idx.column()==0:
			connections = []
			objects = []
			def selector(parent, first, last):
				newindex=self.model().index(first,0, parent)
				self.setExpanded(parent, True)
				self.setExpanded(newindex, True)
				self.selectionModel().clear()
				if self.model().rowCount(newindex) == 1:
					# the newly created container has a child, select that one instead
					newindex = self.model().index(0,0, newindex)
					self.setExpanded(newindex, True)
				self.selectionModel().select(newindex, QItemSelectionModel.SelectCurrent)
				self.setCurrentIndex(newindex)
			selectedrows = self.selectionModel().selectedRows()
			menu = QMenu(self)
			if idx.siblingAtColumn(0) not in selectedrows:
				self.clearSelection()
				selectedrows=[]
			if len(selectedrows) <= 1:
				addlist = self.model().data(idx, Qt.AddListRole)
				if addlist:
					connections.append(self.model().rowsInserted.connect(selector))
					if addlist is True:
						connections.append(menu.addAction('add').triggered.connect(lambda:self.model().setData(idx, None, Qt.CreateChildRole)))
					else:
						addmenu = menu.addMenu('add')
						groupedAddList = len(addlist) > 30
						if groupedAddList:
							currentGroup = ''
							addMenuOrg = addmenu
						for menuitem, subs in sorted(addlist.items(), key=lambda e:e[0].upper()):
							if groupedAddList and menuitem[0].upper() != currentGroup:
								currentGroup = menuitem[0].upper()
								addmenu = addMenuOrg.addMenu(currentGroup)
							if subs:
								cmenu = addmenu.addMenu(menuitem)
								groupedSubList = len(subs) > 30
								if groupedSubList:
									currentSubGroup = ''
									cmenuOrg = cmenu
								for sub in subs:
									if groupedSubList and sub[0].upper() != currentSubGroup:
										currentSubGroup = sub[0].upper()
										cmenu = cmenuOrg.addMenu(currentSubGroup)
									connections.append(cmenu.addAction(sub).triggered.connect(lambda *, val=(menuitem, sub),:self.model().setData(idx, val, Qt.CreateChildRole)))
							else:
								connections.append(addmenu.addAction(menuitem).triggered.connect(lambda *, menuitem=menuitem:self.model().setData(idx, menuitem, Qt.CreateChildRole)))
				source, sourceIdx = self._sourceIndex(idx)
				roles = source.mixedRoles(sourceIdx) if hasattr(source, 'mixedRoles') else None
				if roles:
					connections.append(self.model().rowsInserted.connect(selector))
					for label, after in (('insert before', False), ('insert after', True)):
						insertmenu = menu.addMenu(label)
						for role in roles:
							connections.append(insertmenu.addAction(role).triggered.connect(lambda *, role=role, after=after: source.mixedInsert(sourceIdx, role, after)))
					connections.append(menu.addAction('move up').triggered.connect(lambda: source.mixedMove(sourceIdx, -1)))
					connections.append(menu.addAction('move down').triggered.connect(lambda: source.mixedMove(sourceIdx, 1)))
			if selectedrows:
				selected_file = context.targetFile() or None
				if selected_file:
					for row in selectedrows:
						automat = self.model().data(idx, Qt.AutoMATRole)
						if isinstance(automat, complexbase.ContainerBase):
							if selected_file not in automat.file():
								break
						else:
							if selected_file not in automat.parent().file():
								break
					else:
						connections.append(menu.addAction('delete').triggered.connect(lambda: self._delete()))
				else:
					connections.append(menu.addAction('delete').triggered.connect(lambda: self._delete()))
			val = self.model().data(idx, Qt.ScrollToRole)
			if val is True:
				connections.append(menu.addAction('follow').triggered.connect(lambda: self.model().setData(idx, None, Qt.ScrollToRole)))
			elif val:
				gotomenu = menu.addMenu('goto reference')
				for v in val:
					# If v is the value-child of an EcucAbstractReferenceValue,
					# jump to that Ecuc value instead — the user-meaningful
					# container that lives in the BSW view.
					target = v.parent() if isinstance(v.parent(), autosar_r4p0.Group.EcucAbstractReferenceValue) else v
					class caller:
						def __init__(self, model, target, idx):
							self.model = model
							self.target = target
							# QPersistentModelIndex so the index survives any
							# model resets the first setData triggers (e.g.
							# property view setRoot → beginResetModel). A
							# plain QModelIndex becomes a dangling C++ pointer
							# after that and the 2nd setData segfaults.
							self.idx = QPersistentModelIndex(idx)
						def goto(self):
							if not self.idx.isValid():
								return
							self.model.setData(QModelIndex(self.idx), self.target.parent(), Qt.ScrollToRole)
							if not self.idx.isValid():
								return
							self.model.setData(QModelIndex(self.idx), self.target, Qt.ScrollToRole)
					my_caller = caller(self.model(), target, idx)
					objects.append(my_caller)
					connections.append(gotomenu.addAction(str(target)).triggered.connect(my_caller.goto))
			val = self.model().data(idx, Qt.AutoMATRole)
			if isinstance(val, complexbase.Aggregation) and val.upperMultiplicity() == 1 and val:
				val = val[0]
			if isinstance(val, complexbase.ContainerBase) and val.attributes():
				attribmenu = menu.addMenu('attributes')
				for attrib in val.attributes():
					attrib_type = getattr(val.__class__,attrib)
					from enum import Enum
					def returnPressed(val, attrib, edit, attribmenu):
						_setAttribute(val, attrib, edit.text())
						attribmenu.close()
					if issubclass(attrib_type._valueType, Enum):
						edit = QComboBox()
						if attrib_type._numInstancesMin == 0:
							edit.addItems([''] + list(attrib_type._valueType.__members__))
						else:
							edit.addItems(list(attrib_type._valueType.__members__))
						attrib_val = getattr(val,attrib).name or ''
						edit.setCurrentText(attrib_val)
						def activated(val, attrib, edit, attribmenu):
							_setAttribute(val, attrib, edit.currentText())
							attribmenu.close()
						edit.activated.connect(lambda e, val=val, attrib=attrib, edit=edit, attribmenu=attribmenu:activated(val, attrib, edit, attribmenu))
					elif issubclass(attrib_type._valueType, str):
						edit = QLineEdit()
						attrib_val = getattr(val,attrib) or ''
						edit.setText(attrib_val)
						edit.returnPressed.connect(lambda val=val, attrib=attrib, edit=edit, attribmenu=attribmenu:returnPressed(val, attrib, edit, attribmenu))
						regex = getattr(attrib_type._valueType, '_regex', None)
						if regex:
							# Enter is taken only for text the schema allows, as for a property
							edit.setValidator(QRegularExpressionValidator(QRegularExpression(regex), edit))
							edit.setToolTip(regex)
					elif issubclass(attrib_type._valueType, float):
						edit = QLineEdit()
						attrib_val = getattr(val,attrib)
						attrib_val = str(attrib_val) if attrib_val!=ModelNone else ''
						edit.setText(attrib_val)
						edit.returnPressed.connect(lambda val=val, attrib=attrib, edit=edit, attribmenu=attribmenu:returnPressed(val, attrib, edit, attribmenu))
						edit.setValidator(QDoubleValidator(edit))
					elif issubclass(attrib_type._valueType, int):
						edit = QLineEdit()
						attrib_val = getattr(val,attrib)
						attrib_val = str(attrib_val) if attrib_val!=ModelNone else ''
						edit.setText(attrib_val)
						edit.returnPressed.connect(lambda val=val, attrib=attrib, edit=edit, attribmenu=attribmenu:returnPressed(val, attrib, edit, attribmenu))
						edit.setValidator(QIntValidator(edit))
					else:
						continue
					edit.setPlaceholderText('-')
					edit_action = QWidgetAction(attribmenu)
					edit_action.setDefaultWidget(edit)
					attribmenu.addMenu(attrib).addAction(edit_action)
			connections.extend(context.extendContextMenu(menu, self, idx) or [])
			menu.exec(event.globalPos())
			for con in connections:
				QObject.disconnect(con)
		elif idx.isValid():
			menu = QMenu(self)
			connections = list(context.extendContextMenu(menu, self, idx) or [])
			if menu.actions():
				menu.exec(event.globalPos())
			for con in connections:
				QObject.disconnect(con)

	def _find_popup(self):
		FindPopup(self, self.model())

	def _delete(self):
		while self.selectedIndexes():
			idx = next(iter(self.selectedIndexes()))
			self.selectionModel().select(idx, QItemSelectionModel.Deselect)
			self.model().setData(idx, None, Qt.DeleteRole)
				
	def keyPressEvent(self, event:PySide6.QtGui.QKeyEvent)->None:
		if event.key()==Qt.Key_Delete:
			self._delete()
		elif event.key()==Qt.Key_F and event.modifiers()==Qt.ControlModifier:
			self._find_popup()
		else:
			super().keyPressEvent(event)

	def currentChanged(self, current, previous):
		# An exception escaping into Qt here crashes Qt while it reports the exception, so it is reported and not raised
		try:
			self._showCurrent(current, previous)
		except Exception:
			sys.excepthook(*sys.exc_info())
		return QTreeView.currentChanged(self, current, previous)

	def _showCurrent(self, current, previous):
		"""Show the selected row in the property view: documentation the rich-text editor edits as its HTML, anything else as its properties."""
		if self._refModel and not self._isMultiMode():
			if current != previous:
				if current.isValid() and self.model().data(current, Qt.AutoMATRole):
					automat = self.model().data(current, Qt.AutoMATRole)
					# Check if the selected item is a documentation container
					obj = automat
					if isinstance(obj, complexbase.Aggregation) and obj.upperMultiplicity() == 1 and obj:
						obj = obj[0]
					if _is_html_tooltip_type(obj) and _is_html_editable(obj):
						self._showHtmlPropertyView(obj)
					else:
						self._restoreTreePropertyView()
						self._refModel.setRoot(self.model().sourceModel(), self.model().mapToSource(current))
				else:
					self._restoreTreePropertyView()
					self._refModel.setRoot(None, QModelIndex())

	def _showHtmlPropertyView(self, cont):
		"""Show HTML content in property view for documentation containers."""
		if not self._refModel:
			return
		view = self._refModel._view
		# Create QTextBrowser if not exists
		if not hasattr(view, '_htmlBrowser'):
			view._htmlBrowser = QTextBrowser(view.parent())
			view._htmlBrowser.setOpenExternalLinks(True)
		html = _container_to_html(cont)
		view._htmlBrowser.setHtml(html)
		# Swap: hide tree view, show browser in same dock
		dock = view.parent()
		# GoMAT's DockWidget keeps its widget in an attribute that hides QDockWidget.widget()
		if QDockWidget.widget(dock) is not view._htmlBrowser:
			dock.setWidget(view._htmlBrowser)
		view._htmlBrowser.show()
		view._htmlCont = cont  # remember for double-click editing

	def _restoreTreePropertyView(self):
		"""Restore normal tree property view."""
		if not self._refModel:
			return
		view = self._refModel._view
		if hasattr(view, '_htmlBrowser'):
			dock = view._htmlBrowser.parent()
			if QDockWidget.widget(dock) is view._htmlBrowser:
				dock.setWidget(view)

	def focusInEvent(self, event):
		if event.gotFocus() and self._refModel:
			self._updatePropertyView()

	def _isMultiMode(self):
		return hasattr(self, '_multiProxy') and self._refModel._view.model() is self._multiProxy

	def _restoreFromMulti(self):
		if self._isMultiMode():
			self._refModel._view.setModel(self._refModel)
			self._refModel._view.setSelectionBehavior(QAbstractItemView.SelectRows)
			self._refModel._view.setSelectionMode(QAbstractItemView.ExtendedSelection)

	def _onSelectionChanged(self, selected, deselected):
		if not self._refModel:
			return
		if not hasattr(self, '_selectionTimer'):
			self._selectionTimer = QTimer(self)
			self._selectionTimer.setSingleShot(True)
			self._selectionTimer.setInterval(0)
			self._selectionTimer.timeout.connect(self._updatePropertyView)
		self._selectionTimer.start()

	def _enterMultiMode(self, sourceIndices):
		"""Configure the property view in multi-root compare mode for the
		given list of source-model indices (each pointing at a container
		root). Used both for true multi-selection and for the case where
		the user clicked a group row whose children we expand into one
		index each.

		Roots must share a `desttype` — row pairing in
		`MultiPropertyProxyModel` is by source-row index, so mixed types
		would misalign property rows (binding order differs per class)."""
		if len(sourceIndices) < 2:
			return False
		sourceModel = sourceIndices[0].model()
		# `desttype()` may return a list (DictElements with multiple
		# possible types), so equality-compare rather than set-collect.
		first_dt = None
		for si in sourceIndices:
			a = sourceModel.data(si, Qt.AutoMATRole)
			if isinstance(a, complexbase.ContainerBase):
				dt = a.binding().desttype()
			elif a is not None:
				dt = a.desttype()
			else:
				continue
			if first_dt is None:
				first_dt = dt
			elif dt != first_dt:
				return False
		# Configure the filter on the first root; addRoots threads the rest.
		self._refModel.setRoot(sourceModel, sourceIndices[0])
		self._refModel.addRoots(sourceIndices)
		if not hasattr(self, '_multiProxy'):
			self._multiProxy = MultiPropertyProxyModel(self)
		self._multiProxy.setRoots(self._refModel, [self._refModel.mapFromSource(r) for r in sourceIndices])
		view = self._refModel._view
		if view.model() is not self._multiProxy:
			view.setModel(self._multiProxy)
			view.setSelectionModel(MultiPropertySelectionModel(self._multiProxy))
		view.setSelectionBehavior(QAbstractItemView.SelectItems)
		view.setSelectionMode(QAbstractItemView.ExtendedSelection)
		view.setRootIndex(QModelIndex())
		view.expandToDepth(1)
		view.resizeColumnToContents(0)
		header = view.header()
		fm = view.fontMetrics()
		for col in range(1, self._multiProxy.columnCount()):
			text = self._multiProxy.headerData(col, Qt.Horizontal, Qt.DisplayRole) or ''
			header.resizeSection(col, fm.horizontalAdvance(text) + 20)
		view.setWindowTitle(f'Property view: comparing {len(sourceIndices)} containers')
		return True

	def _updatePropertyView(self):
		if not self._refModel:
			return
		rows = self.selectionModel().selectedRows()
		if len(rows) > 1:
			# Collect valid root indices into the source model
			rootIndices = []
			for row in rows:
				automat = self.model().data(row, Qt.AutoMATRole)
				if isinstance(automat, complexbase.ContainerBase) or (automat and automat.upperMultiplicity() == 1 and automat):
					rootIndices.append(row)
			if len(rootIndices) >= 2:
				mappedRoots = [self.model().mapToSource(r) for r in rootIndices]
				self._enterMultiMode(mappedRoots)
			else:
				self._restoreFromMulti()
		elif len(rows) == 1:
			idx = rows[0]
			automat = self.model().data(idx, Qt.AutoMATRole) if idx.isValid() else None
			# A group row (Aggregation with multi children) expands into
			# multi-mode — same effect as if the user had selected every
			# container under it. Otherwise (ContainerBase or single-mult
			# binding with content), root the property view on that
			# selection directly.
			if isinstance(automat, complexbase.Aggregation) \
					and automat.upperMultiplicity() != 1 and automat:
				sourceModel = self.model().sourceModel()
				groupSrc = self.model().mapToSource(idx)
				childIndices = []
				for r in range(sourceModel.rowCount(groupSrc)):
					childSrc = sourceModel.index(r, 0, groupSrc)
					childAutomat = sourceModel.data(childSrc, Qt.AutoMATRole)
					if isinstance(childAutomat, complexbase.ContainerBase):
						childIndices.append(childSrc)
				if len(childIndices) >= 2:
					self._enterMultiMode(childIndices)
				else:
					self._restoreFromMulti()
			else:
				self._restoreFromMulti()
				if automat:
					self._refModel._view._saveSettings()
					self._refModel.setRoot(self.model().sourceModel(), self.model().mapToSource(idx))
					self._refModel._view.setRootIndex(self._refModel.rootIndex())
					self._refModel._view._restoreSettings()
					self._refModel._view.setWindowTitle('Property view: '+self._refModel._sourceRoot)
					self._refModel._view.expandToDepth(1)
					self._refModel._view.resizeColumnToContents(0)
			# Source changed — if the property view's dock is visible but
			# tabbed behind a sibling, bring it forward so the user can see
			# the new content without hunting for the tab.
			context.raisePropertyView()
		else:
			self._restoreFromMulti()
	
class DockWidget(QDockWidget):
	def __init__(self, name, widget):
		super().__init__(name)
		self.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetMovable)
		self.setObjectName(name)
		# make it possible to set widget title and change dockwidget name
		widget.windowTitleChanged.connect(lambda e:self.setWindowTitle(e))
		self.widget=widget
		self.setWidget(widget)
		self.setAllowedAreas(Qt.AllDockWidgetAreas)
		self._emptyTitleBar = QWidget()

	def closeEvent(self, *args, **kwargs):
		self.widget.close()
		return QDockWidget.closeEvent(self, *args, **kwargs)


class _DockTitleBar(QWidget):
	"""Custom dock title bar used as fallback when a dock isn't tabified.

	Layout: <title label> <validate-icon> <close-icon>. Validate triggers
	mainwindow._validate_dock(dock); close calls dock.close(). Drag is via
	the existing dblclick → sticky-drag machinery (consistent with how the
	user already moves docks elsewhere)."""
	def __init__(self, dock, mainwindow):
		super().__init__(dock)
		self._dock = dock
		self._main = mainwindow
		layout = QHBoxLayout(self)
		layout.setContentsMargins(6, 2, 2, 2)
		layout.setSpacing(2)
		self._label = QLabel(dock.windowTitle())
		layout.addWidget(self._label, 1)
		validate_btn = QToolButton(self)
		validate_btn.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DialogApplyButton))
		validate_btn.setAutoRaise(True)
		validate_btn.setCheckable(True)
		validate_btn.setToolTip(f'Validate {dock.windowTitle()}')
		validate_btn.clicked.connect(lambda: mainwindow._validate_dock(dock))
		layout.addWidget(validate_btn)
		# Exposed so MainWindow can toggle 'pressed' state while a
		# validation run is in progress (set via setChecked).
		self._validate_btn = validate_btn
		if dock.features() & QDockWidget.DockWidgetFeature.DockWidgetClosable:
			close_btn = QToolButton(self)
			close_btn.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_TitleBarCloseButton))
			close_btn.setAutoRaise(True)
			close_btn.setToolTip('Close')
			close_btn.clicked.connect(dock.close)
			layout.addWidget(close_btn)
		# Track title changes so the label stays in sync with the dock.
		dock.windowTitleChanged.connect(self._label.setText)

class BswDockWidget(DockWidget):
	"""Per-config BSW dock with a closeEvent that can call back into MainWindow.

	A plain instance attribute won't work — Qt dispatches closeEvent through
	the C++ vtable / PySide6 metaobject, not Python attribute lookup. So we
	subclass and let MainWindow attach a callback during construction."""
	def __init__(self, name, widget, on_close):
		super().__init__(name, widget)
		self._on_close_callback = on_close

	def closeEvent(self, *args, **kwargs):
		try:
			self._on_close_callback(self)
		except Exception:
			pass
		return DockWidget.closeEvent(self, *args, **kwargs)



# --- Model-change plumbing: one set of ARObject hooks, every registered model ---------------
#
# A write to the AutoMAT model (create, set, delete) must update every tree that shows it. The
# hooks below replace three methods of ARObject once, when GoMAT is imported, and dispatch to
# the models that registered themselves: every `Model` (an AUTOSAR tree) and every `EcucModel`
# (a BSW configuration tree). A model registers when built and is skipped once Qt deleted it,
# so any number of windows and hosts can show trees without owning the hooks. A larger change
# (a load, an unload, a batch of writes) runs with the hooks paused, see pauseModelHooks.

_tree_models = weakref.WeakSet()
_ecuc_models = weakref.WeakSet()


def registerTreeModel(model):
	_tree_models.add(model)


def registerEcucModel(model):
	_ecuc_models.add(model)


def unregisterModel(model):
	_tree_models.discard(model)
	_ecuc_models.discard(model)


def registeredModels():
	"""The live registered models, trees first."""
	return _liveModels(_tree_models) + _liveModels(_ecuc_models)


def _liveModels(models):
	return [m for m in list(models) if shiboken6.isValid(m)]


def _relatedModulesOnSetxml(cont):
	"""The BSW configurations whose trees a change of `cont` touches, with the binding changed in each."""
	match cont:
		case autosar_r4p0.EcucModuleConfigurationValues():
			if cont.definition:
				modules = {cont:cont.ecucBinding()}
			else:
				modules = {cont:[]}
		case autosar_r4p0.Group.EcucIndexableValue():
			if cont.definition:
				binding = cont.ecucBinding()
				modules = {cont.module():binding}
			else:
				modules = {cont:[]}
		case autosar_r4p0.EcucModuleDef():
			modules = {m:m.ecucBinding() for m in cont.references().parent() if m.__class__ is autosar_r4p0.EcucModuleConfigurationValues}
		case autosar_r4p0.Group.EcucDefinitionElement():
			modules = {c.module():c.ecucBinding() for c in cont.references().parent() if isinstance(c, (autosar_r4p0.Group.EcucIndexableValue,autosar_r4p0.EcucModuleConfigurationValues)) and c.module().__class__ is autosar_r4p0.EcucModuleConfigurationValues}
		case autosar_r4p0.EcucEnumerationLiteralDef():
			modules = {c.module():c.ecucBinding() if c.ecucBinding().upperMultiplicity() == 1 else c for c in cont.parent().references().parent() if isinstance(c, (autosar_r4p0.Group.EcucIndexableValue,autosar_r4p0.EcucModuleConfigurationValues)) and c.module().__class__ is autosar_r4p0.EcucModuleConfigurationValues}
		case _:
			modules = {}
	return modules


def _relatedModulesOnSet(cont):
	"""The BSW configurations whose trees a change of `cont` touches, with the binding changed in each."""
	match cont:
		case autosar_r4p0.EcucModuleConfigurationValues():
			if cont.definition:
				modules = {cont:cont.ecucBinding()}
			else:
				modules = {}
		case autosar_r4p0.Group.EcucIndexableValue():
			if cont.definition:
				binding = cont.ecucBinding()
				modules = {cont.module():binding}# if binding.upperMultiplicity() == 1 else cont}
			else:
				modules = {}
		case autosar_r4p0.EcucModuleDef():
			modules = {m:m.ecucBinding() for m in cont.references().parent() if m.__class__ is autosar_r4p0.EcucModuleConfigurationValues}
		case autosar_r4p0.Group.EcucDefinitionElement():
			modules = {c.module():c.ecucBinding() for c in cont.references().parent() if isinstance(c, (autosar_r4p0.Group.EcucIndexableValue,autosar_r4p0.EcucModuleConfigurationValues)) and c.module().__class__ is autosar_r4p0.EcucModuleConfigurationValues}
		case autosar_r4p0.EcucEnumerationLiteralDef():
			modules = {c.module():c.ecucBinding() if c.ecucBinding().upperMultiplicity() == 1 else c for c in cont.parent().references().parent() if isinstance(c, (autosar_r4p0.Group.EcucIndexableValue,autosar_r4p0.EcucModuleConfigurationValues)) and c.module().__class__ is autosar_r4p0.EcucModuleConfigurationValues}
		case autosar_r4p0.Identifier() if isinstance(cont.parent(), (autosar_r4p0.Group.EcucIndexableValue, autosar_r4p0.EcucModuleConfigurationValues)):
			parent = cont.parent()
			modules = {parent if isinstance(parent, autosar_r4p0.EcucModuleConfigurationValues) else parent.module(): cont.binding()}
		case _:
			modules = {}
	return modules


def _relatedModulesOnDel(cont):
	"""The BSW configurations whose trees a change of `cont` touches, with the binding changed in each."""
	match cont:
		case autosar_r4p0.EcucModuleConfigurationValues():
			if cont.definition:
				modules = {cont:cont.ecucBinding()}
			else:
				modules = {}
		case autosar_r4p0.Group.EcucIndexableValue():
			if cont.definition:
				modules = {cont.module():cont.ecucBinding()}
			else:
				modules = {}
		case autosar_r4p0.EcucModuleDef():
			modules = {m:m.ecucBinding() for m in cont.references().parent() if m.__class__ is autosar_r4p0.EcucModuleConfigurationValues}
		case autosar_r4p0.Group.EcucDefinitionElement():
			modules = {c.module():c.ecucBinding() for c in cont.references().parent() if isinstance(c, (autosar_r4p0.Group.EcucIndexableValue,autosar_r4p0.EcucModuleConfigurationValues)) and c.module().__class__ is autosar_r4p0.EcucModuleConfigurationValues}
		case autosar_r4p0.EcucEnumerationLiteralDef():
			modules = {c.module():c.ecucBinding() for c in cont.parent().references().parent() if isinstance(c, (autosar_r4p0.Group.EcucIndexableValue,autosar_r4p0.EcucModuleConfigurationValues)) and c.module().__class__ is autosar_r4p0.EcucModuleConfigurationValues}
		case _:
			modules = {}
	return modules


def _refreshEcucModels(modules):
	for model in _liveModels(_ecuc_models):
		model.refresh(modules)


# What ARObject held of its own under each hooked name before the hooks went in: another program's hook,
# which the hooks call on. A name missing here had nothing of its own, and the inherited method is called.
_beneath = {}
# How many pauseModelHooks calls are still open.
_hook_pauses = 0
# How many _setxml calls are running, nested: setting up a container sets up its children.
_setxml_depth = 0


def _callBeneath(cont, name, *args):
	"""What ARObject did under `name` before the hooks went in."""
	own = _beneath.get(name)
	if own is not None:
		return own(cont, *args)
	return getattr(super(autosar_r4p0.Group.ARObject, cont), name)(*args)


def _rowsOfChild(model, cont):
	"""(parent index, first row, last row) of the rows `cont` makes in `model`: a child of ordered mixed content or
	of a list is one row, a single child makes the rows below its aggregation's row. The last row is below the first
	when it makes none."""
	mixed = cont.parent()
	if isinstance(mixed, complexbase.ContainerBase) and _isOrderedMixed(mixed):
		row = _positionIn(mixed.children(), cont)
		return model.automat2index(mixed), row, row
	binding = cont.binding()
	if binding.upperMultiplicity() > 1:
		row = binding.index(cont)
		return model.automat2index(binding), row, row
	return model.automat2index(binding), 0, _rowsOf(cont) - 1


def _announceRows(models, cont, binding, parent, inserting):
	"""Tell `models` that the rows of `cont` come or go. Qt reads the model as it was when a change is announced and
	as it is when the announcement ends, and AutoMAT has stored `cont` in its parent by then: it is taken out of
	the parent while announced."""
	places = [(model, *_rowsOfChild(model, cont)) for model in models]
	places = [place for place in places if place[2] <= place[3]]
	if not places:
		return
	if inserting:
		token = complexbase._detachChild(parent, binding, cont)
		assert token is not None, f'{cont} is not stored in {parent}'
	for model, index, first, last in places:
		if inserting:
			model.beginInsertRows(index, first, last)
		else:
			model.beginRemoveRows(index, first, last)
	if inserting:
		complexbase._reattachChild(cont, token)
	else:
		token = complexbase._detachChild(parent, binding, cont)
		assert token is not None, f'{cont} is not stored in {parent}'
	for model, index, first, last in places:
		if inserting:
			model.endInsertRows()
		else:
			model.endRemoveRows()
	if not inserting:
		# Back in its place for its new setup, whose rows are announced as they come
		complexbase._reattachChild(cont, token)


def _hooked_setxml(cont, xml, binding, parent):
	global _setxml_depth
	# A container's setup sets up its children too; only the outermost announces, since the views may not know the parent row of a child yet.
	# Skipped too during a larger change and for the root autosar.
	announce = not (_hook_pauses or not binding or _setxml_depth)
	models = _liveModels(_tree_models) if announce else []
	if models and cont._binding is not None:
		# Set up before, so set up anew, as mixed content set from text is: its rows are replaced
		_announceRows(models, cont, binding, parent, False)
	_setxml_depth += 1
	try:
		_callBeneath(cont, '_setxml', xml, binding, parent)
	finally:
		_setxml_depth -= 1
	if not announce:
		return
	_announceRows(models, cont, binding, parent, True)
	for model in models:
		newidx = _rowsOfChild(model, cont)[0]
		model.dataChanged.emit(newidx, newidx.siblingAtColumn(3))
	modules = _relatedModulesOnSetxml(cont)
	if not modules:
		modules = _relatedModulesOnSetxml(cont.parent())
	_refreshEcucModels(modules)


def _setAttribute(cont, attrib, text):
	"""Set attribute `attrib` of `cont` from the text of its editor, an empty text removing it; a value AutoMAT refuses is reported."""
	try:
		setattr(cont.editor(), attrib, text or ModelNone)
	except Exception as e:
		from PySide6.QtWidgets import QMessageBox
		QMessageBox.critical(context.dialogParent(), 'Edit failed', str(e))


def _hooked_set(cont, *args):
	if _hook_pauses:
		return _callBeneath(cont, '_set', *args)
	binding = cont.binding()
	# Other definitions than ECUC ones, as of an adaptive functional cluster, change no BSW view
	ecucDefinition = binding.name() == 'definition' and isinstance(cont.parent(), (autosar_r4p0.Group.EcucIndexableValue, autosar_r4p0.EcucModuleConfigurationValues))
	if ecucDefinition:
		oldEcucBinding = cont.parent().ecucBinding()
	# A value in a split key can move its container in its list: _hooked_reposition tells the views
	ret = _callBeneath(cont, '_set', *args)
	for model in _liveModels(_tree_models):
		if binding.upperMultiplicity() > 1:
			newidx = model.automat2index(cont)
		else:
			newidx = model.automat2index(binding)
			if binding.name() == 'shortName':
				parent = cont.parent()
				if not isinstance(parent, autosar_r4p0.Group.Referrable):
					parent = parent.parent()
				parentidx = model.automat2index(parent)
				model.dataChanged.emit(parentidx, parentidx)
		model.dataChanged.emit(newidx, newidx.siblingAtColumn(3))
	if ecucDefinition:
		module = cont.parent()
		if not isinstance(module, autosar_r4p0.EcucModuleConfigurationValues):
			module = module.module()
		_refreshEcucModels({module: oldEcucBinding})
		_refreshEcucModels({module: cont.parent().ecucBinding()})
	else:
		modules = _relatedModulesOnSet(cont)
		if not modules:
			modules = _relatedModulesOnSet(cont.parent())
		_refreshEcucModels(modules)
	return ret


def _hooked_del(cont):
	if _hook_pauses:
		return _callBeneath(cont, '_del')
	binding = cont.binding()
	mixed = cont.parent()
	models = _liveModels(_tree_models)
	removing = []
	for model in models:
		if isinstance(mixed, complexbase.ContainerBase) and _isOrderedMixed(mixed):
			newidx = model.automat2index(mixed)
			row = _positionIn(mixed.children(), cont)
			model.beginRemoveRows(newidx, row, row)
			removing.append((model, newidx, True))
			continue
		newidx = model.automat2index(binding)
		if binding.upperMultiplicity() > 1:
			row = binding.index(cont)
			model.beginRemoveRows(newidx, row, row)
			removing.append((model, newidx, True))
		else:
			rows = _rowsOf(cont)
			if rows:
				model.beginRemoveRows(newidx, 0, rows - 1)
			removing.append((model, newidx, bool(rows)))
	modules = _relatedModulesOnDel(cont)
	if not modules:
		modules = _relatedModulesOnDel(cont.parent())
	# delete the cont
	ret = _callBeneath(cont, '_del')
	for model, newidx, began in removing:
		if began:
			model.endRemoveRows()
		model.dataChanged.emit(newidx, newidx.siblingAtColumn(3))
	_refreshEcucModels(modules)
	return ret


def _hooked_move(cont, to_parent, to_idx, file):
	mixed = cont.parent()
	if isinstance(to_parent, Editor):
		to_parent = to_parent.model()
	if _hook_pauses or to_parent is not mixed or not (isinstance(mixed, complexbase.ContainerBase) and _isOrderedMixed(mixed)):
		return _callBeneath(cont, '_move', to_parent, to_idx, file)
	old = _positionIn(mixed.children(), cont)
	last = len(mixed.children()) - 1
	# The child's place after the move, by list.insert rules on the list without the child
	new = last if to_idx is None else min(to_idx, last) if to_idx >= 0 else max(0, last + to_idx)
	if new == old:
		return _callBeneath(cont, '_move', to_parent, to_idx, file)
	moving = []
	for model in _liveModels(_tree_models):
		parentidx = model.automat2index(mixed)
		# Qt counts the destination before the moved row is taken out
		if model.beginMoveRows(parentidx, old, old, parentidx, new + 1 if new > old else new):
			moving.append(model)
	try:
		return _callBeneath(cont, '_move', to_parent, to_idx, file)
	except Exception:
		# The move was refused after the views were told: let them start over from the unchanged model
		for model in moving:
			model.endMoveRows()
			model.beginResetModel()
			model.endResetModel()
		moving = []
		raise
	finally:
		for model in moving:
			model.endMoveRows()


def _hooked_reposition(cont, index):
	"""A container moves to `index` of its list, counted without it, as AutoMAT keeps the list sorted when a value in
	its split key changed."""
	if _hook_pauses:
		return _callBeneath(cont, '_reposition', index)
	binding = cont.binding()
	old = binding.index(cont)
	moving = []
	if index != old:
		for model in _liveModels(_tree_models):
			parentidx = model.automat2index(binding)
			# Qt counts the destination before the moved row is taken out
			if model.beginMoveRows(parentidx, old, old, parentidx, index + 1 if index > old else index):
				moving.append(model)
	ret = _callBeneath(cont, '_reposition', index)
	for model in moving:
		model.endMoveRows()
	return ret


_MODEL_HOOKS = (('_setxml', _hooked_setxml), ('_set', _hooked_set), ('_del', _hooked_del), ('_move', _hooked_move), ('_reposition', _hooked_reposition))


def installModelHooks():
	"""Put the dispatching hooks on ARObject, on top of whatever is there already, which they call on; done once
	at import, harmless to repeat."""
	for name, hook in _MODEL_HOOKS:
		own = autosar_r4p0.Group.ARObject.__dict__.get(name)
		if own is hook:
			continue
		if own is not None:
			_beneath[name] = own
		setattr(autosar_r4p0.Group.ARObject, name, hook)
	# The load caches per type whether its _setxml is the generic one; the hook replaces it on every type
	complexbase._setxml_plans.clear()


def pauseModelHooks():
	"""A larger change to the model starts: a load, an unload, a batch of writes. Until the matching
	resumeModelHooks the hooks only call on, so the change pays nothing for the models: on a load they would
	otherwise work for every element read. They stay on ARObject, so a hook beneath them keeps running. Nestable."""
	global _hook_pauses
	_hook_pauses += 1


def resumeModelHooks():
	"""The larger change is done: the hooks dispatch again, and every registered model, which missed the change,
	starts over from the model. A tree model re-reads it; a BSW configuration model is rebuilt from its module,
	so a host takes away first the configuration views a change removes, as MainWindow.suspendViews does."""
	global _hook_pauses
	if _hook_pauses == 0:
		raise RuntimeError('resumeModelHooks without pauseModelHooks')
	_hook_pauses -= 1
	if _hook_pauses:
		return
	for model in _liveModels(_tree_models):
		model.beginResetModel()
		model.endResetModel()
	for model in _liveModels(_ecuc_models):
		model.setRoot(model.module)


@contextlib.contextmanager
def modelHooksPaused():
	"""pauseModelHooks for the duration of a with block."""
	pauseModelHooks()
	try:
		yield
	finally:
		resumeModelHooks()


installModelHooks()


# --- Services both hosts call ------------------------------------------------------------------

# loadBswRules() is one of these services too. It stands above the startup code at the top of the file, which calls it.


_validation_in_progress = False


def validationInProgress():
	"""True while a validation run walks the model; the trees skip their per-paint validate() meanwhile."""
	return _validation_in_progress


def runValidation(root, validation_model, on_done=None):
	"""Validate `root` (the whole model, or one BSW configuration) into `validation_model`, which is
	cleared first. Runs on the GUI thread yielding to the event loop; `on_done` is called when the
	walk is over. Returns the worker, alive until then."""
	global _validation_in_progress
	_validation_in_progress = True
	validation_model.clear()
	worker = ValidationWorker()
	worker.errors_batch.connect(validation_model.addErrors)

	def done():
		global _validation_in_progress
		_validation_in_progress = False
		if validation_model.rowCount() > 0:
			# The icons were painted while the run was on; repaint them now that status() validates again.
			top = validation_model.index(0, 0)
			bot = validation_model.index(validation_model.rowCount() - 1, 0)
			validation_model.dataChanged.emit(top, bot, [Qt.DecorationRole])
		if on_done is not None:
			on_done()

	worker.finished_signal.connect(done)
	worker.run(root)
	return worker


class PropertyFilterProxyModel(QSortFilterProxyModel):
	_sourceRoot = 'no way'
	_parentIndices = ()
	# The value of ordered mixed content shown, when the root is that value: the view shows its content with only its row
	_only = None
	_rootIndex = QPersistentModelIndex()
	def filterAcceptsRow(self, source_row:int, source_parent:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex]) -> bool:
		model = self.sourceModel()
		if not model:
			return False
		if self._only is not None and self._only.parent() == source_parent:
			return self._only.row() == source_row
		idx = model.index(source_row, 1, source_parent)
		if model.data(idx, Qt.DisplayRole) is not None:
			return True
		#return not str(model.data(idx, Qt.AutoMATRole)).startswith(self._sourceRoot)
		row = model.index(source_row, 0, source_parent)
		return any(parent == row for parent in self._parentIndices)
	def addRoots(self, roots):
		self.beginResetModel()
		for idx in roots:
			while idx != QModelIndex():
				self._parentIndices.append(QPersistentModelIndex(idx))
				idx = idx.parent()
		self.endResetModel()
	def data(self, index:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex], role:int=...) -> Any:
		if role == Qt.ForegroundRole:
			automat = QSortFilterProxyModel.data(self, index, role=Qt.AutoMATRole)
			if not automat:
				return None
		elif role==Qt.OkToHideRole:
			return False
		elif role == Qt.DisplayRole and index.column() == 0 and self._only is not None and self.mapToSource(index) == self._only:
			# The value alone, named by its role
			return QSortFilterProxyModel.data(self, index, role=Qt.AutoMATRole).binding().name()
		elif role == Qt.DecorationRole:
			# The property view shows the error/readonly indicator
			# in the VALUE column (the multi-property comparison
			# view inherits this per root, since its value columns
			# map here). The sources differ: EcucModel keys the
			# indicator on its name column (BSW docks hide the
			# value column), the merged Model answers property
			# rows on the value column -- take whichever hits.
			if index.column() != 1:
				return None
			return (QSortFilterProxyModel.data(self, index.siblingAtColumn(0), role=role)
				or QSortFilterProxyModel.data(self, index, role=role))
		return QSortFilterProxyModel.data(self, index, role=role)

	def flags(self, index:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex]) -> PySide6.QtCore.Qt.ItemFlags:
		flags = QSortFilterProxyModel.flags(self, index)
		readOnly = QSortFilterProxyModel.data(self, index, role=Qt.ReadOnlyRole)
		if readOnly:
			flags &= ~ Qt.ItemIsEditable
		return flags

	def setData(self, index, value, role):
		if role is Qt.EditRole:
			automat = QSortFilterProxyModel.data(self, index, role=Qt.AutoMATRole)
			if not isinstance(automat, complexbase.ContainerBase) and automat.name() == 'shortName' and str(automat.parent()) + '/' == self._sourceRoot:
				sourceModel = self.sourceModel()
				sourceIndex = self.mapToSource(index)
				self.setRoot(None, None)
				return sourceModel.setData(sourceIndex,value,role)
		return super().setData(index,value,role)
		
	def setRoot(self, model, index):
		self.setSourceModel(model)
		self._only = None
		if model and index is not None and index.isValid() and isinstance(index.internalPointer(), _MixedRows) and _isPropertyRow(model.data(index, role=Qt.AutoMATRole).binding()):
			# A value has no rows of its own: shown as the one row of its content
			self._only = QPersistentModelIndex(index)
			index = index.parent()
		self._rootIndex = QPersistentModelIndex(index) if index is not None else QPersistentModelIndex()
		if not model or not index.isValid():
			automat = None
		else:
			automat = model.data(index, role=Qt.AutoMATRole)
		if not isinstance(automat, complexbase.ContainerBase):
			if automat is None or automat.upperMultiplicity() > 1 or not automat:
				# display as array
				self._view.setWindowTitle('Property view')
				self.setSourceModel(None)
				self._sourceRoot = 'no root'
				self._rootAutomat = None
				return
			automat = automat[0]
		sourceRoot = str(automat)+'/'
		self.beginResetModel()
		self._rootAutomat = automat
		self._sourceRoot = sourceRoot
		# Persistent, so they follow the rows when a list re-sorts, as on setting a value in its split key
		self._parentIndices = []
		idx = index
		while idx != QModelIndex():
			self._parentIndices.append(QPersistentModelIndex(idx))
			idx = idx.parent()
		self.endResetModel()

	def rootIndex(self):
		"""The index a view of this model is rooted at: the root set, or the content of a value set as root."""
		return self.mapFromSource(QModelIndex(self._rootIndex)) if self._rootIndex.isValid() else QModelIndex()


def makePropertyView(parent, settings=None):
	"""The property view as GoMAT's window has it: a PropertyFilterProxyModel over whichever tree is current and a
	ModelView showing it. Returns (model, view); a tree view follows it through `tree_view._refModel = model`."""
	model = PropertyFilterProxyModel(parent)
	model._rootAutomat = None
	view = ModelView(parent, model, settings)
	model._view = view
	return model, view


class BswFilterProxyModel(QSortFilterProxyModel):
	"""A BSW configuration tree without its property rows (they live in the property view) and, unless the host shows non-existing ones, without the sub-containers the configuration does not have."""
	def filterAcceptsRow(self, source_row:int, source_parent:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex]) -> bool:
		if not context.showNonExisting() and self.sourceModel().data(self.sourceModel().index(source_row, 0, source_parent), Qt.OkToHideRole):
			return False
		# Property rows live in propertyModelView, never inline.
		if self.sourceModel().data(self.sourceModel().index(source_row, 1, source_parent), Qt.DisplayRole) is not None:
			return False
		return True

	def setRoot(self, automat):
		self.sourceModel().setRoot(automat)


class BswConfigView(QWidget):
	"""One BSW module configuration as GoMAT shows it: its EcucModel, the filter above it and the ModelView.

	GoMAT's window puts one of these into a dock per opened configuration; a hosting program puts one wherever
	it shows BSW content. `settings` is the QSettings group GoMAT keeps the view's state in, None for a host
	that keeps it itself. The property view follows through setPropertyModel; refilter() re-applies the
	filter after the target file or the show-non-existing choice changed."""

	def __init__(self, config, settings=None, parent=None):
		super().__init__(parent)
		self.config = config
		self.ecucmodel = EcucModel(config)
		# The view owns the proxy. Parented to its source model instead, the two dying together corrupt a later
		# garbage collection (access violation, PySide 6.11.2, with a plain QStandardItemModel as well).
		self.filterModel = BswFilterProxyModel(self)
		self.filterModel.setSourceModel(self.ecucmodel)
		self.view = ModelView(self, self.filterModel, settings)
		self.view.expandToDepth(1)
		# Properties always live in the property view; the tree always hides column 1 (value).
		self.view.setColumnHidden(1, True)
		layout = QVBoxLayout(self)
		layout.setContentsMargins(0, 0, 0, 0)
		layout.addWidget(self.view)

	def setPropertyModel(self, property_model):
		self.view._refModel = property_model

	def refilter(self):
		self.filterModel.beginFilterChange()
		self.filterModel.endFilterChange()

	def find(self):
		"""GoMAT's find popup (Ctrl+F) on this configuration."""
		self.view._find_popup()

	def validate(self, validation_model, on_done=None):
		"""Validate this configuration alone into `validation_model` (see runValidation)."""
		return runValidation(self.config, validation_model, on_done)

	def captureState(self):
		return self.view.captureState()

	def applyState(self, state):
		self.view.applyState(state)


class WindowContext(HostContext):
	"""GoMAT's own window answering its components: the toolbar's file selector and toggles, its docks."""

	def __init__(self, window):
		self._window = window

	def targetFile(self):
		return self._window.fileselector.currentText()

	def fileChoices(self):
		selector = self._window.fileselector
		return [selector.itemText(i) for i in range(selector.count())]

	def scrollTo(self, target):
		return self._window.showTarget(target)

	def hex(self):
		return action_showHex.isChecked()

	def showNonExisting(self):
		return self._window.action_showNonExisting.isChecked()

	def validationModel(self):
		return getattr(self._window, 'validationModel', None)

	def dialogParent(self):
		return self._window

	def raisePropertyView(self):
		# Visible but tabbed behind a sibling: bring it forward so the new content is seen without hunting for the tab.
		pv_dock = getattr(self._window, 'propertyModelView', None)
		if pv_dock is not None and pv_dock.isVisible() and self._window.tabifiedDockWidgets(pv_dock):
			pv_dock.raise_()


class MainWindow(QMainWindow):
	# The validate buttons on the AUTOSAR and BSW dock tabs; a host with a Validate action of its own turns them off.
	validateTabButtons = True

	def create_new_file(self):
		file_dialog = QFileDialog()
		settings=QSettings()
		settings.beginGroup('CreateArxmlDialog')
		defaultPath = settings.value('defaultPath','')
		if defaultPath and os.path.isdir(defaultPath):
			file_dialog.setDirectory(defaultPath)
		selected_file = file_dialog.getSaveFileName(None, None, None, '*.arxml')
		if selected_file[0]:
			self.fileselector.addItem(selected_file[0], QComboBox.InsertPolicy.InsertAlphabetically)
			self.fileselector.setCurrentText(selected_file[0])
			settings.setValue('defaultPath', os.path.dirname(selected_file[0]))
			settings.sync()

	def create_new_bsw(self):
		main_self = self
		class BswDialog(QDialog):
			NO_COLLECTION = '(none)'

			def __init__(self):
				super().__init__()
				self.settings=QSettings()
				self.settings.beginGroup('BswDialog')

				self.setWindowTitle('Create new BSW module')
				# Create a QVBoxLayout instance
				layout = QVBoxLayout()

				# Create a QLabel as the title for the combobox
				self.locationLabel = QLabel('Choose namespace for the new BSW module')
				layout.addWidget(self.locationLabel)

				# Create a QComboBox and add some items
				self.location = QComboBox()
				locations = sorted(p.__str__() for p in autosar_r4p0.ARPackage.instances())
				self.location.addItems(locations)
				savedLocation = self.settings.value('location', '')
				if savedLocation in locations:
					self.location.setCurrentIndex(locations.index(savedLocation))
				layout.addWidget(self.location)

				# Create a QLabel as the title for the combobox
				self.moduleLabel = QLabel('Choose a BSW module')
				layout.addWidget(self.moduleLabel)

				# Create a QComboBox and add some items
				self.module = QComboBox()
				self.module.addItems(sorted(p.__str__() for p in autosar_r4p0.BswImplementation.instances()))
				layout.addWidget(self.module)

				# Value-collection row: pick an existing EcucValueCollection to
				# link the new module into, or click "+" to create one.
				layout.addWidget(QLabel('Add to value collection (optional)'))
				collection_row = QHBoxLayout()
				self.collection = QComboBox()
				self._refresh_collections()
				collection_row.addWidget(self.collection, 1)
				self.add_collection_btn = QPushButton('+')
				self.add_collection_btn.setFixedWidth(30)
				self.add_collection_btn.setToolTip('Create a new EcucValueCollection')
				self.add_collection_btn.clicked.connect(self._create_collection)
				collection_row.addWidget(self.add_collection_btn)
				layout.addLayout(collection_row)

				# Create QDialogButtonBox with OK and Cancel buttons
				self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)

				# Connect the signals to the slots
				self.buttons.accepted.connect(self.accept)
				self.buttons.rejected.connect(self.reject)

				# Add the button box to the layout
				layout.addWidget(self.buttons)

				# Set the dialog layout
				self.setLayout(layout)

			def _refresh_collections(self, select_path=None):
				"""Repopulate the value-collection combobox.

				select_path: if given, select that path after refresh (used after
				a sub-dialog creates a new collection). Otherwise prefer the
				current selection, falling back to the choice persisted by the
				Open-BSW dialog (shared key, so opening and creating stay
				in sync)."""
				prev = self.collection.currentText() if self.collection.count() else None
				self.collection.blockSignals(True)
				self.collection.clear()
				self.collection.addItem(self.NO_COLLECTION)
				collections = sorted(str(c) for c in autosar_r4p0.EcucValueCollection.instances())
				self.collection.addItems(collections)
				# Read the Open-dialog's persisted selection so create reflects
				# whatever was last opened.
				shared = QSettings()
				shared.beginGroup('OpenBswDialog')
				saved = shared.value('valueCollection', '', str)
				target = select_path or (prev if prev and prev != self.NO_COLLECTION else saved)
				if target and target in collections:
					self.collection.setCurrentText(target)
				else:
					self.collection.setCurrentText(self.NO_COLLECTION)
				self.collection.blockSignals(False)

			def _create_collection(self):
				# Hide while the sub-dialog runs so the user can focus on it,
				# then re-show with the new collection pre-selected.
				self.hide()
				try:
					sub = main_self._create_value_collection_dialog()
					if sub.exec():
						if sub.created_path:
							self._refresh_collections(select_path=sub.created_path)
				finally:
					self.show()

			def selected_collection(self):
				text = self.collection.currentText()
				if text == self.NO_COLLECTION:
					return None
				return eval('autosar' + text.replace('/', '.'))
		# Create and show the dialog
		dialog = BswDialog()
		if dialog.exec():
			module = eval('autosar' + dialog.module.currentText().replace('/', '.'))
			file = mainWindow.fileselector.currentText() or None
			location = eval('autosar' + dialog.location.currentText().replace('/', '.')).editor(file=file)
			# Bail out early if the package already contains an element with
			# this short name. The model exposes children by attribute lookup
			# on their shortName, so hasattr is the cheap check.
			if hasattr(location.model(), module.shortName.val()):
				return
			root = location.element.EcucModuleConfigurationValues[module.shortName.val()]
			root.definition = module.vendorSpecificModuleDef[0].ref()
			root.moduleDescription = module
			# Qt-model insert notifications happen automatically via the
			# _setxml override (see beginInsertRows/endInsertRows in
			# autosar_r4p0.Group.ARObject._setxml below); no manual hook needed.
			# If a value collection was chosen, link the new module into it
			# by appending an EcucModuleConfigurationValuesRefConditional that
			# refs the new module.
			vc = dialog.selected_collection()
			if vc is not None:
				ref_cond = vc.editor(file=file).ecucValue.append()
				ref_cond.EcucModuleConfigurationValues = root.model()
			dialog.settings.setValue('location', dialog.location.currentText())
			dialog.settings.sync()
			# Persist the chosen value collection under the Open-dialog's key
			# so creating and opening share the same selection across reruns.
			# Skip the write when the user picked "(none)" — otherwise we'd
			# overwrite whatever the Open dialog had saved.
			if vc is not None:
				shared = QSettings()
				shared.beginGroup('OpenBswDialog')
				shared.setValue('valueCollection', str(vc))
				shared.sync()
			# Open the newly-created module in a dock so the user lands
			# directly in it — same as if they'd just opened it via the
			# Open-BSW dialog.
			self._open_bsw_dock(root.model(), vc)

	def _create_value_collection_dialog(self):
		"""Sub-dialog: namespace + shortName + optional System reference.

		On accept, creates a new EcucValueCollection and stores its path on
		`self.created_path` so the calling dialog can refresh and select it.
		Returns the dialog (caller invokes .exec())."""
		class CreateValueCollectionDialog(QDialog):
			NO_SYSTEM = '(none)'

			def __init__(self):
				super().__init__()
				self.settings = QSettings()
				self.settings.beginGroup('CreateValueCollectionDialog')
				self.setWindowTitle('Create new EcucValueCollection')
				self.created_path = None
				layout = QVBoxLayout()

				layout.addWidget(QLabel('Namespace'))
				self.location = QComboBox()
				locations = sorted(p.__str__() for p in autosar_r4p0.ARPackage.instances())
				self.location.addItems(locations)
				saved_loc = self.settings.value('location', '', str)
				if saved_loc and saved_loc in locations:
					self.location.setCurrentIndex(locations.index(saved_loc))
				layout.addWidget(self.location)

				layout.addWidget(QLabel('Short name'))
				self.shortName = QLineEdit()
				layout.addWidget(self.shortName)

				layout.addWidget(QLabel('System reference (optional)'))
				self.system = QComboBox()
				self.system.addItem(self.NO_SYSTEM)
				self.system.addItems(sorted(str(s) for s in autosar_r4p0.System.instances()))
				layout.addWidget(self.system)

				self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
				self.buttons.accepted.connect(self._on_accept)
				self.buttons.rejected.connect(self.reject)
				layout.addWidget(self.buttons)
				self.setLayout(layout)

			def _on_accept(self):
				name = self.shortName.text().strip()
				if not name:
					return
				location_path = self.location.currentText()
				file = mainWindow.fileselector.currentText() or None
				location_editor = eval('autosar' + location_path.replace('/', '.')).editor(file=file)
				new_vc = location_editor.element.EcucValueCollection[name]
				sys_text = self.system.currentText()
				if sys_text and sys_text != self.NO_SYSTEM:
					system = eval('autosar' + sys_text.replace('/', '.'))
					new_vc.ecuExtract = system
				self.created_path = str(new_vc.model())
				self.settings.setValue('location', location_path)
				self.settings.sync()
				self.accept()

		return CreateValueCollectionDialog()

	def open_bsw_config(self, *_args):
		"""Show the open-BSW dialog and on accept dock the chosen config.

		The leading-underscore *_args swallows the boolean QAction.triggered
		passes when this is wired as an action slot."""
		import sys, traceback
		try:
			return self._open_bsw_config_impl()
		except Exception:
			# Surface anything that breaks the dialog so it doesn't silently
			# fail to appear — Qt's default is to print to stderr which is
			# invisible if the user launched without a console.
			from PySide6.QtWidgets import QMessageBox
			tb = traceback.format_exc()
			print(tb, file=sys.stderr)
			QMessageBox.critical(self, 'Open BSW failed', tb)

	def _open_bsw_config_impl(self):
		class OpenBswDialog(QDialog):
			# Constants chosen so they cannot collide with a real model path:
			# value collection paths always start with "/".
			NO_COLLECTION = '(no value collection)'

			def __init__(self):
				super().__init__()
				self.settings = QSettings()
				self.settings.beginGroup('OpenBswDialog')
				self.setWindowTitle('Open BSW configuration')
				layout = QVBoxLayout()

				layout.addWidget(QLabel('Value collection'))
				self.collection = QComboBox()
				collections = sorted(str(c) for c in autosar_r4p0.EcucValueCollection.instances())
				self.collection.addItem(self.NO_COLLECTION)
				self.collection.addItems(collections)
				saved = self.settings.value('valueCollection', '', str)
				if saved and saved in collections:
					self.collection.setCurrentText(saved)
				elif not saved:
					self.collection.setCurrentText(self.NO_COLLECTION)
				layout.addWidget(self.collection)

				layout.addWidget(QLabel('BSW configuration'))
				self.config = QComboBox()
				layout.addWidget(self.config)

				self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
				self.buttons.accepted.connect(self.accept)
				self.buttons.rejected.connect(self.reject)
				layout.addWidget(self.buttons)
				self.setLayout(layout)

				# Populate after all widgets exist; _refresh_configs touches
				# self.buttons to toggle the Ok button.
				self.collection.currentTextChanged.connect(self._refresh_configs)
				self._refresh_configs(self.collection.currentText())

			def _refresh_configs(self, collection_path):
				"""Repopulate the bsw-config combobox when the collection changes.

				If no collection is selected (or the model has none), list every
				EcucModuleConfigurationValues instance — otherwise only those the
				selected collection references via its ecucValue list."""
				self.config.clear()
				if collection_path and collection_path != self.NO_COLLECTION:
					vc = eval('autosar' + collection_path.replace('/', '.'))
					configs = []
					for refcond in vc.ecucValue:
						# The reference field is named with the descriptor's
						# generated capitalized name on the ref-conditional.
						target = refcond.EcucModuleConfigurationValues.ref()
						if target:
							configs.append(target)
				else:
					configs = list(autosar_r4p0.EcucModuleConfigurationValues.instances())
				configs = sorted(configs, key=str)
				self.config.addItems([str(c) for c in configs])
				# Track the live objects in insertion order so callers don't
				# need to re-resolve from the textual path.
				self._configs = configs
				# Pre-select the previously-chosen module if it's in the
				# current collection, so reopening the dialog keeps state.
				saved = self.settings.value('module', '', str)
				if saved:
					for i, c in enumerate(configs):
						if str(c) == saved:
							self.config.setCurrentIndex(i)
							break
				self.buttons.button(QDialogButtonBox.Ok).setEnabled(bool(configs))

			def selected_config(self):
				idx = self.config.currentIndex()
				if idx < 0 or idx >= len(self._configs):
					return None
				return self._configs[idx]

			def selected_collection(self):
				text = self.collection.currentText()
				if text == self.NO_COLLECTION:
					return None
				return eval('autosar' + text.replace('/', '.'))

		dialog = OpenBswDialog()
		if not dialog.exec():
			return
		config = dialog.selected_config()
		if config is None:
			return
		valueCollection = dialog.selected_collection()
		# Persist the choices — empty valueCollection string means "no collection".
		dialog.settings.setValue(
			'valueCollection',
			str(valueCollection) if valueCollection is not None else '')
		dialog.settings.setValue('module', str(config))
		dialog.settings.sync()
		self._open_bsw_dock(config, valueCollection)

	def _bsw_dock_title(self, config):
		"""Title shown on the dock and its tab.

		Prefer the module-definition's shortName so the same definition
		shown in different configs gives a consistent label."""
		try:
			definition = config.definition.ref()
			if definition:
				return definition.shortName.val()
		except Exception:
			pass
		return config.shortName.val()

	def _bsw_dock_tooltip(self, config, valueCollection):
		"""Multi-line tooltip: value collection / definition / implementation
		paths, then the module definition's desc and introduction."""
		lines = []
		if valueCollection is None:
			# The dock may have been opened without a collection (e.g. a
			# validation-error jump): derive it from the back-references --
			# the collection's ECUC-MODULE-CONFIGURATION-VALUES-REF points
			# at this module configuration.
			try:
				for ref in config.references():
					anc = ref.parent()
					while isinstance(anc, complexbase.ContainerBase) and not isinstance(anc, autosar_r4p0.EcucValueCollection):
						anc = anc.parent()
					if isinstance(anc, autosar_r4p0.EcucValueCollection):
						valueCollection = anc
						break
			except Exception:
				pass
		if valueCollection is not None:
			lines.append(f'Configuration: {valueCollection}')
		else:
			lines.append('Configuration: (none)')
		try:
			definition = config.definition.ref()
		except Exception:
			definition = None
		if definition:
			lines.append(f'Definition: {definition}')
		else:
			lines.append(f'Definition: {config.definition.val() or "(unresolved)"}')
		try:
			impl = config.moduleDescription.val()
			if impl:
				lines.append(f'Implementation: {impl}')
		except Exception:
			pass
		if definition:
			try:
				desc = definition.desc.l2[0].val()
				if desc:
					lines.append(str(desc))
			except Exception:
				pass
			try:
				for p in definition.introduction.p:
					text = ' '.join(str(l.val()) for l in p.l1 if l.val())
					if text:
						lines.append(text)
			except Exception:
				pass
		return '\n'.join(l for l in lines if l)

	def showTarget(self, target):
		"""Show `target` where it belongs: the tree scrolled to and selected on its row, or, when the tree has
		no row for it (a property row, which the property view shows; a row the non-existing filter hides), on
		the nearest ancestor row it does show, with the target's own row then selected in the property view
		rooted there. The validation list's click, the context's scrollTo (follow, goto reference) and a host's
		"show in tree" all come here. Returns what _scrollToTarget returns."""
		source_model, target_idx = self._scrollToTarget(target)
		if source_model is None:
			return None, None
		# The target is often an inner cell - we want it
		# highlighted as a row INSIDE the property view rooted on its
		# container ancestor. Walk up to the nearest container and
		# emit ScrollToRole on it (so _updatePropertyView re-roots
		# there), then highlight the actual target row in the
		# property view after the 0ms _updatePropertyView has run.
		pm = getattr(self, 'propertyModel', None)
		pv = getattr(pm, '_view', None) if pm is not None else None
		if pm is None or pv is None:
			return source_model, target_idx
		def _slot(x):
			# Normalize a validated object / property-view row object to
			# its slot: (owning container, slot name). A slot may be met
			# as the aggregation OR as the value container living in it
			# (e.g. a BSW reference value) -- both must compare equal.
			if isinstance(x, complexbase.Aggregation):
				return (id(x.parent()), x.name())
			if isinstance(x, complexbase.ContainerBase):
				b = (x.ecucBinding() if hasattr(x, 'ecucBinding')
					else x.binding())
				return (id(x.parent()), b.name())
			return None
		def _same_target(got, want):
			# Aggregations are recreated per access and their __eq__ is
			# element-wise (ModelList) -- compare slots, not objects.
			if got is want:
				return True
			a = _slot(got)
			return a is not None and a == _slot(want)
		# Does the raised tree actually SHOW the target's row? Then the
		# tree must end scrolled to and selected ON that row -- emitting
		# on an ANCESTOR here is what made container errors land on the
		# parent (the last ScrollToRole emit wins). The ancestor emit is
		# only for targets without a visible tree row: property rows
		# (never shown inline) and rows hidden by the non-existing
		# filter.
		if source_model is getattr(self, 'autosarmodel', None):
			tree_view = self._mergedview
			tree_proxy = tree_view.model()
		else:
			dock = next((d for d in self._bsw_docks.values() if d._ecucmodel is source_model), None)
			tree_view = dock._view if dock is not None else None
			tree_proxy = dock._filterModel if dock is not None else None
		tree_shows = (tree_proxy is not None
			and tree_proxy.mapFromSource(target_idx).isValid())
		if tree_shows:
			# Re-emit on the target row itself (idempotent when
			# _scrollToTarget's emit already landed): the selection
			# roots the property view there like a normal tree click.
			root_idx = target_idx
		else:
			# Walk up to the nearest ancestor row the tree actually
			# SHOWS (property rows are never inline; unset and
			# non-existing rows may be filtered out) and scroll/root
			# there; _highlight then selects the real target inside
			# the re-rooted property view.
			root_idx = target_idx
			while root_idx.isValid() and not (tree_proxy is not None
					and tree_proxy.mapFromSource(root_idx).isValid()):
				root_idx = root_idx.parent()
		if root_idx.isValid():
			source_model.dataChanged.emit(root_idx, root_idx, [Qt.ScrollToRole])
		# The view showing the target's row takes the focus, so the row looks selected as after a click, not like an unfocused view's selection
		if tree_shows:
			tree_view.setFocus(Qt.OtherFocusReason)
		def _highlight(tgt=target_idx, src=source_model, want=target, focus=not tree_shows):
			# Only map if the property view is currently rooted on the
			# same source model `tgt` came from. Otherwise tgt is from
			# the 'wrong' model and mapFromSource would warn
			# ("index from wrong model passed to mapFromSource").
			if pm.sourceModel() is not src:
				return
			pv_model = pv.model()
			if pv_model is not pm:
				return
			proxy_idx = pm.mapFromSource(tgt)
			if not proxy_idx.isValid():
				# Index mapping failed -- typically an UNSET property:
				# _scrollToTarget fell back to an ancestor row, so tgt no
				# longer points at the property. The property view rooted
				# on the container still lists the slot; find its row by
				# the object itself, among the rows under the view's root.
				root = pv.rootIndex()
				for r in range(pm.rowCount(root)):
					cand = pm.index(r, 0, root)
					if _same_target(pm.data(cand, Qt.AutoMATRole), want):
						proxy_idx = cand
						break
			if proxy_idx.isValid():
				pv.setCurrentIndex(proxy_idx)
				pv.scrollTo(proxy_idx)
				if focus:
					pv.setFocus(Qt.OtherFocusReason)
		QTimer.singleShot(10, _highlight)
		return source_model, target_idx
	def _scrollToTarget(self, target):
		"""Route a scroll-to-target request to the right view.

		Anything living under an ECUC module configuration → that module's
		BSW dock (opening if needed) -- including inner leaf cells (VALUE,
		DEFINITION-REF, shortName, ...) whose own type is not an
		EcucIndexableValue -- otherwise → the autosar tree. The chosen dock
		is raised, main view scrolls+selects target_idx (falling back to
		the nearest ancestor row the view can show), property view auto-
		re-roots via its own selectionChanged listener.

		Returns (source_model, target_idx) or (None, None) on failure.
		Callers needing to highlight target as a row inside the re-rooted
		property view (validation error click) use the return values."""
		# Find the ecuc element (or module configuration) the target
		# belongs to, walking up from inner leaves. Validation errors are
		# often reported on an Aggregation (the worker validates the
		# aggregations too) -- step through those via their parent().
		ecuc = target
		while not isinstance(
				ecuc, (autosar_r4p0.Group.EcucIndexableValue,
				       autosar_r4p0.Group.EcucModuleConfigurationValues)):
			if isinstance(ecuc, (complexbase.Aggregation, complexbase.ContainerBase)):
				ecuc = ecuc.parent()
			else:
				break
		if isinstance(ecuc, complexbase.ContainerBase):
			if isinstance(ecuc, autosar_r4p0.Group.EcucModuleConfigurationValues):
				module = ecuc
			else:
				try:
					module = ecuc.module()
				except Exception:
					module = None
			if not module:
				return None, None
			dock = self._bsw_docks.get(module)
			if dock is None:
				dock = self._open_bsw_dock(module, None)
				if dock is None:
					return None, None
			source_model = dock._ecucmodel
		else:
			dock = self.mergedModelView
			source_model = self.autosarmodel
		dock.show()
		dock.raise_()
		# The exact target may be an aggregation or an inner leaf the chosen
		# tree does not show as a row -- fall back to the nearest mappable
		# ancestor (aggregations step up via their parent()).
		while True:
			try:
				target_idx = source_model.automat2index(target)
			except Exception:
				target_idx = None
			if target_idx is not None and target_idx.isValid():
				break
			if not isinstance(target, (complexbase.Aggregation, complexbase.ContainerBase)):
				return None, None
			target = target.parent()
			if not isinstance(target, (complexbase.Aggregation, complexbase.ContainerBase)):
				return None, None
		source_model.dataChanged.emit(target_idx, target_idx, [Qt.ScrollToRole])
		return source_model, target_idx

	def _open_bsw_dock(self, config, valueCollection):
		"""Open (or focus) a dock showing the given EcucModuleConfigurationValues.

		Each dock owns its own EcucModel + filter + ModelView so refresh and
		filter state are isolated per config."""
		existing = self._bsw_docks.get(config)
		if existing is not None:
			existing.show()
			existing.raise_()
			# Defer dockWidgetChanged: Qt rebuilds the tabbar after show(),
			# so we need to wait for that before _update_tab_tooltips can
			# (re)create the validate button on the new tab.
			QTimer.singleShot(0, self.dockWidgetChanged)
			return existing

		# Per-dock settings group keyed on the config path so geometry &
		# column widths follow the config across sessions. Escape the `/`s
		# in the AUTOSAR path because QSettings treats `/` as a sub-group
		# separator — without escaping, deep paths splinter into nested
		# groups and adjacent configs can collide.
		settings = QSettings()
		settings.beginGroup('MainWindow')
		settings.beginGroup('BSW dock')
		settings.beginGroup(str(config).replace('/', '\\'))

		bsw = BswConfigView(config, settings, self)
		ecucmodel, filterModel, view = bsw.ecucmodel, bsw.filterModel, bsw.view

		title = self._bsw_dock_title(config)

		# Captured connection handles so _on_close can disconnect them; without
		# this, repeatedly opening+closing the same config would stack stale
		# lambdas pointing at deleted filterModels (RuntimeError on next toggle).
		dock_connections = []

		def _on_close(d, conns=dock_connections):
			"""Drop the dock from registries once Qt actually closes it.
			Remove by VALUE: resumeViews re-keys the registry when a
			reload replaced the config container, so a key captured at
			creation time can be stale."""
			for k, v in list(self._bsw_docks.items()):
				if v is d:
					self._bsw_docks.pop(k, None)
			if d in self._docked:
				self._docked.remove(d)
			for sig, conn in conns:
				try:
					sig.disconnect(conn)
				except (RuntimeError, TypeError):
					pass
			conns.clear()

		dock = BswDockWidget(title, bsw, _on_close)
		# Per-config dock supports move + close. We deliberately omit
		# DockWidgetFloatable so the default float button doesn't show; the
		# only way to detach is the double-click sticky-drag, which calls
		# setFloating(True) programmatically (works regardless of the flag).
		dock.setFeatures(
			QDockWidget.DockWidgetFeature.DockWidgetMovable
			| QDockWidget.DockWidgetFeature.DockWidgetClosable
		)
		dock.setWindowTitle(title)
		dock.setToolTip(self._bsw_dock_tooltip(config, valueCollection))
		# Stash the live state on the dock so the tab-double-click swap
		# can read it without a separate registry.
		dock._bsw_config = config
		dock._bsw_path = str(config)
		dock._bsw_valueCollection = valueCollection
		dock._bsw = bsw
		dock._ecucmodel = ecucmodel
		dock._filterModel = filterModel
		dock._view = view
		# Custom title bar (validate + close) used when the dock is alone in
		# its area; dockWidgetChanged swaps to/from _emptyTitleBar based on
		# tabified state.
		dock._validate_titleBar = _DockTitleBar(dock, self)

		# Hook up the dock-area-wide UI options so this view tracks the
		# show-non-existing / show-properties / file-filter toggles. Track
		# each connection in dock_connections so _on_close can drop them.
		def _track(sig, slot):
			conn = sig.connect(slot)
			dock_connections.append((sig, conn))

		_track(self.action_showNonExisting.changed, lambda b=bsw: b.refilter())
		# *_ absorbs the signal's str payload.
		_track(self.fileselector.currentTextChanged, lambda *_, b=bsw: b.refilter())

		# Property view follows whichever BSW view is focused.
		if hasattr(self, 'propertyModel'):
			bsw.setPropertyModel(self.propertyModel)

		# New BSW configs always land to the RIGHT of the AUTOSAR Model View
		# instead of tabbing: it is always present and always shown, so it is
		# a safe split anchor. Other BSW docks are not -- the user may have
		# tabbed them into groups, and Qt can't split relative to a tab-group
		# member. splitDockWidget auto-adds the dock to the main window. Show
		# before splitting, then call dockWidgetChanged synchronously to
		# refresh title bars -- splitDockWidget doesn't fire
		# dockLocationChanged so the handler has to be called explicitly.
		dock.show()
		if self.tabifiedDockWidgets(self.mergedModelView):
			# The Model View itself sits in a user-made tab group, so it
			# can't be a split anchor either. Split the whole area instead:
			# the dock still lands at the right edge, always visible.
			self.addDockWidget(self.dockWidgetArea(self.mergedModelView),
				dock, Qt.Horizontal)
		else:
			self.splitDockWidget(self.mergedModelView, dock, Qt.Horizontal)
		self._bsw_docks[config] = dock
		self._docked.append(dock)
		self._wire_dock_signals(dock)
		self.dockWidgetChanged()
		dock.raise_()
		return dock

	def _contentFiles(self, cont):
		"""Absolute paths of the files that define a container and everything inside it."""
		from AutoMAT import files as _files
		found = set()
		stack = [cont]
		while stack:
			c = stack.pop()
			found.update(str(_files.get(f)) for f in c.file())
			stack.extend(c.children())
		return found

	def _bswDockFiles(self, dock):
		"""Files a BSW dock's model is built from: its module configuration, the value collection referencing it and the module definition with its refinements."""
		config = dock._bsw_config
		found = self._contentFiles(config)
		valueCollection = dock._bsw_valueCollection
		if valueCollection is None:
			for ref in config.references():
				anc = ref.parent()
				while isinstance(anc, complexbase.ContainerBase) and not isinstance(anc, autosar_r4p0.EcucValueCollection):
					anc = anc.parent()
				if isinstance(anc, autosar_r4p0.EcucValueCollection):
					valueCollection = anc
					break
		if valueCollection is not None:
			found |= self._contentFiles(valueCollection)
		return found | self._definitionFiles(config.definition.ref())

	def _definitionFiles(self, definition):
		"""Files of an ECUC definition and of the module definitions its module refines."""
		found = set()
		if not definition:
			return found
		found |= self._contentFiles(definition)
		module_def = definition
		while isinstance(module_def, complexbase.ContainerBase) and not isinstance(module_def, autosar_r4p0.EcucModuleDef):
			module_def = module_def.parent()
		if isinstance(module_def, autosar_r4p0.EcucModuleDef):
			refined = module_def.refinedModuleDef.ref()
			while refined:
				found |= self._contentFiles(refined)
				refined = refined.refinedModuleDef.ref()
		return found

	def _rootFiles(self, root):
		"""Files the property view's root is built from: the container and, for an ECUC value, its definition like a BSW dock's."""
		found = self._contentFiles(root)
		if isinstance(root, (autosar_r4p0.Group.EcucIndexableValue, autosar_r4p0.Group.EcucModuleConfigurationValues)):
			found |= self._definitionFiles(root.definition.ref())
		return found

	def suspendViews(self, affected):
		"""Detach every BSW dock and the property view built from any of the files about to change, keeping the repr of what they showed for resumeViews."""
		docks = []
		models = set()
		for config, dock in list(self._bsw_docks.items()):
			if self._bswDockFiles(dock) & affected:
				docks.append((dock, repr(config)))
				models.add(dock._ecucmodel)
				self._detachBswDock(dock)
		pm = self.propertyModel
		root = pm._rootAutomat
		prop = None
		if root is not None and (pm.sourceModel() in models or self._rootFiles(root) & affected):
			prop = repr(root)
			pm.setRoot(None, QModelIndex())
		return docks, prop

	def resumeViews(self, suspended, added):
		"""Rebuild the views suspendViews detached from the reloaded model, closing a dock whose configuration is gone; a dock kept attached is rebuilt when an added file contributes to it."""
		docks, prop = suspended
		for dock, config_repr in docks:
			config = _evalRepr(config_repr)
			if isinstance(config, autosar_r4p0.EcucModuleConfigurationValues):
				self._attachBswDock(dock, config)
			else:
				dock.close()
		if added:
			for config, dock in list(self._bsw_docks.items()):
				if self._bswDockFiles(dock) & added:
					self._attachBswDock(dock, config)
		if prop is None:
			return
		root = _evalRepr(prop)
		if root is None:
			return
		ecuc = root
		while isinstance(ecuc, complexbase.ContainerBase) and not isinstance(ecuc, autosar_r4p0.Group.EcucModuleConfigurationValues):
			ecuc = ecuc.parent()
		if isinstance(ecuc, autosar_r4p0.Group.EcucModuleConfigurationValues):
			dock = self._bsw_docks.get(ecuc)
			if dock is None:
				return
			model = dock._ecucmodel
		else:
			model = self.autosarmodel
		self.propertyModel.setRoot(model, model.automat2index(root))

	def _detachBswDock(self, dock):
		"""Take a dock's model away before the containers it shows are torn down."""
		self._bsw_docks.pop(dock._bsw_config, None)
		dock._filterModel.setSourceModel(None)
		dock._ecucmodel = None
		dock._bsw_config = None
		dock._bsw_valueCollection = None

	def _attachBswDock(self, dock, config):
		"""Show a module configuration in a dock, replacing whatever model it had."""
		self._bsw_docks.pop(dock._bsw_config, None)
		ecucmodel = EcucModel(config)
		dock._filterModel.setSourceModel(ecucmodel)
		dock._ecucmodel = ecucmodel
		dock._bsw_config = config
		dock._bsw_path = str(config)
		# The collection container may have changed too; the tooltip helper re-derives it from back-references when passed None
		dock._bsw_valueCollection = None
		dock.setToolTip(self._bsw_dock_tooltip(config, None))
		dock._view.expandToDepth(1)
		self._bsw_docks[config] = dock

	def _update_tab_tooltips(self):
		"""Mirror each BSW dock's tooltip onto its tab in the auto-tabbar
		and install the double-click filter on any tabbar we haven't seen.

		Tabbars are created lazily by QMainWindow when docks first share an
		area; calling this from _open_bsw_dock and from dockWidgetChanged
		covers both initial-create and tabify-after-drag.

		Also takes the opportunity to hook tabsClosable on any new tabbar —
		same lazy-create timing and same call sites."""
		for tabbar in self.findChildren(QTabBar):
			if tabbar not in self._tabbars_setup:
				# Closable docks (BSW + validation) get a per-tab X. Non-
				# closable tabs (autosar / property) have their close button
				# hidden below.
				tabbar.setTabsClosable(True)
				tabbar.tabCloseRequested.connect(
					lambda idx, tb=tabbar: self._on_tab_close_requested(tb, idx))
				self._tabbars_setup.add(tabbar)
			for idx in range(tabbar.count()):
				text = tabbar.tabText(idx)
				dock = next(
					(d for d in self.findChildren(QDockWidget) if d.windowTitle() == text),
					None)
				# Hide the close X for tabs whose dock is not closable so
				# essential views (merged / property) can't be dismissed by
				# accident.
				if dock is None or not (dock.features() & QDockWidget.DockWidgetFeature.DockWidgetClosable):
					tabbar.setTabButton(idx, QTabBar.RightSide, None)
				if dock is not None and dock in self._bsw_docks.values():
					tabbar.setTabToolTip(idx, dock.toolTip())
				# Validate icon on the LeftSide of each autosar/BSW tab.
				# Clicking validates that dock's root only.
				wants_validate = dock is getattr(self, 'mergedModelView', None) \
					or (dock is not None and dock in self._bsw_docks.values())
				if wants_validate and not self.validateTabButtons:
					if tabbar.tabButton(idx, QTabBar.LeftSide) is not None:
						tabbar.setTabButton(idx, QTabBar.LeftSide, None)
				elif wants_validate:
					# Qt destroys tab buttons when their tab is removed (e.g.
					# dock closed); PySide6's wrapper may survive while the
					# C++ object is gone. shiboken6.isValid catches that.
					cached = getattr(dock, '_tab_validate_btn', None)
					current_btn = tabbar.tabButton(idx, QTabBar.LeftSide)
					if cached is not None and current_btn is cached and shiboken6.isValid(cached):
						btn = cached
					else:
						btn = QToolButton(tabbar)
						btn.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DialogApplyButton))
						btn.setToolTip(f'Validate {text}')
						btn.setAutoRaise(True)
						btn.setCheckable(True)
						sz = max(tabbar.iconSize().height(), 16)
						btn.setFixedSize(sz, sz)
						btn.clicked.connect(lambda _checked=False, d=dock: self._validate_dock(d))
						tabbar.setTabButton(idx, QTabBar.LeftSide, btn)
						dock._tab_validate_btn = btn
					# If a validation is currently running for this dock,
					# reflect that on the (re)bound tab button.
					if getattr(dock, '_validating', False):
						btn.setChecked(True)

	def _on_tab_close_requested(self, tabbar, idx):
		"""tabCloseRequested(idx) → close the matching dock if it's closable.

		The tabbar's tab text matches the dock's windowTitle; we filtered out
		non-closable tabs by hiding their close button, but be defensive and
		re-check the feature flag here in case styles still emit the signal."""
		text = tabbar.tabText(idx)
		for d in self.findChildren(QDockWidget):
			if d.windowTitle() == text and (d.features() & QDockWidget.DockWidgetFeature.DockWidgetClosable):
				d.close()
				return

	def __init__(self):
		global mainWindow, context
		mainWindow = self
		context = WindowContext(self)
		QMainWindow.__init__(self)
		settings=QSettings()
		settings.beginGroup('MainWindow')
		if settings.contains("geometry"):
			self.restoreGeometry(settings.value("geometry"))
		else:
			self.resize(QApplication.primaryScreen().availableGeometry().size() * 0.7)
			self.move(QPoint(200, 200))
		self.setWindowTitle('GoMAT')
		self._docked=[]
		
		#toolbar
		toolbar = QToolBar(self)
		toolbar.setObjectName('toolbar')
		# Kept as an attribute so a program that shows this window inside its own can hide the toolbar (it saves, picks the file and toggles hex itself).
		self.toolbar = toolbar
		action_save = QAction('save',toolbar)
		action_save.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DialogSaveButton))
		action_save.triggered.connect(lambda:_save_model(mainWindow.fileselector.currentText()))
		toolbar.addAction(action_save)

		action_find = QAction('find',toolbar)
		action_find.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogContentsView))
		action_find.triggered.connect(lambda:QApplication.sendEvent(QApplication.focusWidget(), QKeyEvent(QEvent.KeyPress, Qt.Key_F, Qt.ControlModifier)))
		toolbar.addAction(action_find)

		self.action_showNonExisting = QAction("show non-existing", toolbar)
		ShowNonExistingIcon=QIcon(os.path.join(iconpath,'eye.png'))
		ShowNonExistingIcon.addFile(os.path.join(iconpath,'eye-half.png'),state=QIcon.State.On)
		self.action_showNonExisting.setIcon(ShowNonExistingIcon)
		self.action_showNonExisting.setCheckable(True)
		self.action_showNonExisting.setChecked(settings.value('show non-existing', True, bool))
		self.action_showNonExisting.setToolTip('Check to show non-existing subcontainers')
		#action_showNonExisting.triggered.connect(self.existing_changed)
		toolbar.addAction(self.action_showNonExisting)

		global action_showHex
		action_showHex = QAction("dec", toolbar)
		action_showHex.toggled.connect(lambda checked:action_showHex.setIconText("hex" if checked else "dec"))
		action_showHex.setCheckable(True)
		action_showHex.setChecked(settings.value('hex', True, bool))
		action_showHex.setToolTip('Check to show integers as hex')
		toolbar.addAction(action_showHex)
		# isChecked() is read on every paint inside Model.data() / EcucModel.data(),
		# but Qt won't repaint until something invalidates the views — so force
		# a refresh on every dock when the toggle changes.
		def _refresh_hex_views():
			view = getattr(self, '_mergedview', None)
			if view is not None and view.model() is not None:
				view.model().invalidate()
			for d in self._bsw_docks.values():
				try:
					d._filterModel.invalidate()
				except RuntimeError:
					pass
		action_showHex.toggled.connect(lambda _c=False: _refresh_hex_views())
		
		self.fileselector = QComboBox(toolbar)
		palette = self.fileselector.palette()
		palette.setColor(QPalette.Text, QApplication.palette().color(QPalette.Highlight))
		self.fileselector.setPalette(palette)
		self.fileselector.addItem('')
		self.fileselector.addItems(sorted(autosar.file()))
		self.fileselector.setCurrentText(settings.value('selected file', '', str))
		toolbar.addWidget(self.fileselector)

		action_new_file = QAction('new file',toolbar)
		action_new_file.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_FileIcon))
		font = QFont()
		font.setBold(True)
		font.setPointSize(12);
		action_new_file.setFont(font)
		action_new_file.triggered.connect(mainWindow.create_new_file)
		action_new_file.setToolTip('Create a new file for configuration data')
		toolbar.addAction(action_new_file)

		AddConfigIcon=QIcon(os.path.join(iconpath,'equalizer--plus.png'))
		action_new_bsw_module = QAction('+',toolbar)
		action_new_bsw_module.setIcon(AddConfigIcon)
		font = QFont()
		font.setBold(True)
		font.setPointSize(12);
		action_new_bsw_module.setFont(font)
		action_new_bsw_module.triggered.connect(mainWindow.create_new_bsw)
		action_new_bsw_module.setToolTip('Add a new BSW module configuration')
		toolbar.addAction(action_new_bsw_module)

		# Open BSW configuration: replaces the previous bswselector combobox.
		# Pops a dialog (value-collection + bsw-config) and docks the chosen
		# config in its own widget. Uses the Qt standard open-folder icon
		# so the symbol clearly reads as "open" rather than "add".
		action_open_bsw = QAction('open bsw', toolbar)
		action_open_bsw.setIcon(QIcon(os.path.join(iconpath,'equalizer.png')))
		action_open_bsw.setFont(font)
		# Wrap in a lambda so we don't depend on the bound-method object Qt
		# captured at connect time, and so any extra args from the triggered
		# signal are dropped (Qt5 vs Qt6 differ on whether triggered passes
		# the checked-state bool).
		action_open_bsw.triggered.connect(lambda *args: mainWindow.open_bsw_config())
		action_open_bsw.setToolTip('Open a BSW configuration')
		toolbar.addAction(action_open_bsw)

		# Validation is invoked per-tab via the validate icon installed on each
		# tab in _update_tab_tooltips (autosar tab → root model, BSW dock tab
		# → that module). The toolbar action is gone.
		self._validation_worker = None
		self._validation_active_dock = None
		# Tabify validation+property docks only on the first Validate;
		# subsequent reopens preserve whatever layout the user has.
		self._validation_tabified_with_pv = False

		self.addToolBar(toolbar)
		
		self.setTabPosition( Qt.AllDockWidgetAreas , QTabWidget.North )
		self.setDockOptions( QMainWindow.AllowNestedDocks | QMainWindow.AllowTabbedDocks | QMainWindow.GroupedDragging)
		
		model = Model(self)
		self.autosarmodel = model
		mainwindow = self
		def ReReadModel():
			self.autosarmodel.layoutAboutToBeChanged.emit()
			self.autosarmodel.layoutChanged.emit()
			for d in self._bsw_docks.values():
				d._ecucmodel.layoutAboutToBeChanged.emit()
				d._ecucmodel.layoutChanged.emit()
		action_showHex.changed.connect(ReReadModel)
		self.fileselector.currentTextChanged.connect(ReReadModel)

		def addmerged():
			settings = QSettings()
			settings.beginGroup('MainWindow')
			settings.beginGroup('AutoSAR Model view')

			class MyQSortFilterProxyModel(QSortFilterProxyModel):

				def filterAcceptsRow(self, source_row:int, source_parent:Union[PySide6.QtCore.QModelIndex, PySide6.QtCore.QPersistentModelIndex]) -> bool:
					if not mainwindow.action_showNonExisting.isChecked() and self.sourceModel().data(self.sourceModel().index(source_row, 0, source_parent), Qt.OkToHideRole):
						return False
					# Property rows live in propertyModelView, never inline, but ordered mixed content is one list: a value in it is a row too
					row = self.sourceModel().index(source_row, 0, source_parent)
					if not isinstance(row.internalPointer(), _MixedRows) and self.sourceModel().data(row.siblingAtColumn(1), Qt.DisplayRole) is not None:
						return False
					return True#not mainwindow.fileselector.currentText() or mainwindow.fileselector.currentText() in self.sourceModel().data(self.sourceModel().index(source_row, 3, source_parent), Qt.DisplayRole)

			filterModel = MyQSortFilterProxyModel()
			filterModel.setSourceModel(model)
			self._mergedview = ModelView(self, filterModel, settings)
			self.mergedModelView = DockWidget('AutoSAR Model view', self._mergedview)
			self.addDockWidget(Qt.TopDockWidgetArea, self.mergedModelView)
			self.action_showNonExisting.changed.connect(lambda: filterModel.invalidate())
			self._mergedview.setColumnHidden(1, True)
			self.fileselector.currentTextChanged.connect(lambda: filterModel.invalidate())
			self._docked.append(self.mergedModelView)
			self._wire_dock_signals(self.mergedModelView)
			# Custom title bar with validate icon, used as fallback whenever
			# the dock isn't tabified (handed in by dockWidgetChanged).
			self.mergedModelView._validate_titleBar = _DockTitleBar(self.mergedModelView, self)

		addmerged()

		# BSW configuration docks (one per opened EcucModuleConfigurationValues).
		# Lazily populated by _open_bsw_dock from the Open-BSW dialog.
		self._bsw_docks = {}

		# Sticky-drag state: double-click on any dock tab detaches the dock
		# and has it track the cursor until the next click. Per-QTabBar
		# install (vs app-level) so we win the race against Qt's default
		# detach-on-DblClick handler.
		self._tabbars_setup = set()


		# Validation errors dock (one row per error; column 0 name+icon, column 1 message)
		self.validationModel = ValidationErrorModel(self)
		class _PathSortProxy(QSortFilterProxyModel):
			def lessThan(self, left, right):
				src = self.sourceModel()
				lt = src.data(src.index(left.row(), 0), Qt.AutoMATRole)
				rt = src.data(src.index(right.row(), 0), Qt.AutoMATRole)
				try:
					return str(lt) < str(rt)
				except Exception:
					return False
		self.validationSortModel = _PathSortProxy(self)
		self.validationSortModel.setSourceModel(self.validationModel)
		self.validationView = QTableView()
		self.validationView.setModel(self.validationSortModel)
		self.validationView.setSortingEnabled(True)
		self.validationView.sortByColumn(0, Qt.AscendingOrder)
		self.validationView.verticalHeader().setVisible(False)
		self.validationView.verticalHeader().setDefaultSectionSize(self.validationView.fontMetrics().height() + 2)
		self.validationView.verticalHeader().setSectionResizeMode(QHeaderView.Fixed)
		self.validationView.setShowGrid(False)
		self.validationView.horizontalHeader().setStretchLastSection(True)
		_keepSectionSizes(self.validationView.horizontalHeader())
		self.validationView.setSelectionBehavior(QTableView.SelectRows)
		self.validationView.setSelectionMode(QTableView.SingleSelection)
		self.validationView.setEditTriggers(QTableView.NoEditTriggers)
		self.validationView.setColumnWidth(0, 200)
		def _onValidationSelected(current, previous):
			if not current.isValid():
				return
			source_current = self.validationSortModel.mapToSource(current) if current.model() is self.validationSortModel else current
			target = self.validationModel.data(source_current, Qt.AutoMATRole)
			if target is None:
				return
			self.showTarget(target)
		self.validationView.selectionModel().currentRowChanged.connect(_onValidationSelected)
		# currentRowChanged does not refire when the already-current row is
		# clicked again -- but after the user scrolled around in the views,
		# a re-click on the same error must scroll back to it.
		self.validationView.clicked.connect(lambda idx: _onValidationSelected(idx, None))
		self.validationDock = DockWidget('Validation Errors', self.validationView)
		# Allow the user to close the validation dock; pressing Validate again
		# re-shows it via show()/raise_() in _startValidation. No Floatable —
		# the user detaches via dblclick sticky-drag instead of a title button.
		self.validationDock.setFeatures(
			QDockWidget.DockWidgetFeature.DockWidgetMovable
			| QDockWidget.DockWidgetFeature.DockWidgetClosable
		)
		self.addDockWidget(Qt.BottomDockWidgetArea, self.validationDock)
		# Start hidden — validation results only appear when the user runs
		# Validate. restoreState() further down may un-hide if the previous
		# session had it visible.
		self.validationDock.hide()
		self._docked.append(self.validationDock)
		self._wire_dock_signals(self.validationDock)


		def addProperty():

			settings = QSettings()
			settings.beginGroup('MainWindow')
			settings.beginGroup('Property view')
			self.propertyModel, view = makePropertyView(self, settings)
			self.propertyModelView = DockWidget('Property view', view)
			self.addDockWidget(Qt.BottomDockWidgetArea, self.propertyModelView)
			self._mergedview._refModel = self.propertyModel
			# Apply _refModel to any BSW docks that already exist (none at
			# this point in startup — but harmless), and to docks created
			# later via _open_bsw_dock which checks for self.propertyModel.
			for d in self._bsw_docks.values():
				d._view._refModel = self.propertyModel
			self._docked.append(self.propertyModelView)
			self._wire_dock_signals(self.propertyModelView)
			# Property dock is always visible — no toggle exposed.
			self.propertyModelView.setVisible(True)

			self.action_showNonExisting.changed.connect(lambda: self.propertyModel.setRoot(None, QModelIndex()))
			self.fileselector.currentTextChanged.connect(lambda: self.propertyModel.invalidate())

		addProperty()
		# QMainWindow.saveState/restoreState used to persist dock arrangement
		# (positions, tabified groups, hidden/visible) across sessions. It
		# turned the property dock into a stale-state landmine: a hidden
		# state from a previous session would restore on top of the
		# construction-time visible state, and Qt's restore can detach a
		# dock's inner widget on the way through, leaving a blank panel
		# even after we forced `setVisible(True)`. We now persist nothing
		# from Qt's dock model — only window geometry (saveGeometry, above)
		# and the per-treeview column widths (handled by ModelView itself).
		# Layout starts fresh on every launch from the code-level
		# `addDockWidget` calls: property dock visible, validation hidden.

	def _wire_dock_signals(self, dock):
		"""Connect dockLocationChanged + visibilityChanged on `dock` to
		dockWidgetChanged. Both are needed: location change covers
		drag-tabify and undock; visibility change covers hide/close so
		surviving siblings get their title bars re-evaluated (e.g.
		closing a tab next to another dock should restore that other
		dock's title bar / tab strip)."""
		dock.dockLocationChanged.connect(self.dockWidgetChanged)
		dock.visibilityChanged.connect(lambda _v: self.dockWidgetChanged())

	def dockWidgetChanged(self):
		"""Reconcile every dock's title bar based on current tabified state.

		Tabified-with-a-visible-sibling → empty placeholder (the tab strip
		provides the chrome). Otherwise → the dock's custom validate title
		bar if it has one, else Qt's default. Counting only VISIBLE
		siblings is what keeps a survivor's title bar visible after its
		tab sibling is closed.

		Re-entry guard: setTitleBarWidget below re-fires visibilityChanged
		on the dock during the swap, which loops back here via the
		visibilityChanged connection in _wire_dock_signals."""
		if getattr(self, '_in_dockWidgetChanged', False):
			return
		self._in_dockWidgetChanged = True
		try:
			for d in self._docked:
				visible_siblings = [s for s in self.tabifiedDockWidgets(d) if s.isVisible()]
				if visible_siblings:
					d.setTitleBarWidget(d._emptyTitleBar)
				else:
					d.setTitleBarWidget(getattr(d, '_validate_titleBar', None))
		finally:
			self._in_dockWidgetChanged = False
		# Refresh tab tooltips + (re)create validate tab-buttons after Qt
		# has settled the tabbar contents.
		QTimer.singleShot(0, self._update_tab_tooltips)

	def _setValidateButtonsDown(self, dock, checked):
		"""Mark the dock's validate buttons (custom title bar + tabbar)
		as 'pressed' while a validation run is in progress for it.

		Both buttons can be destroyed under us — tabbar buttons go away
		when Qt rebuilds the tabbar (dockLocationChanged etc.), and the
		custom title-bar swaps in/out via setTitleBarWidget. The Python
		wrappers survive the C++ delete, so guard with shiboken6.isValid.
		"""
		dock._validating = checked
		tb = getattr(dock, '_validate_titleBar', None)
		btn = getattr(tb, '_validate_btn', None) if tb is not None else None
		if btn is not None and shiboken6.isValid(btn):
			btn.setChecked(checked)
		tab_btn = getattr(dock, '_tab_validate_btn', None)
		if tab_btn is not None and shiboken6.isValid(tab_btn):
			tab_btn.setChecked(checked)

	def _validate_dock(self, dock):
		"""Validate-button slot — root scope is determined by which dock's tab
		the user clicked: autosar/merged → entire model, BSW dock → just that
		EcucModuleConfigurationValues."""
		# If a validation is already running, ignore the click and
		# re-sync the pressed state (a checkable QToolButton's click
		# auto-toggled it back to unchecked just before this slot fired).
		if self._validation_worker is not None:
			if self._validation_active_dock is not None:
				self._setValidateButtonsDown(self._validation_active_dock, True)
			return
		from AutoMAT import autosar as _autosar
		if dock is getattr(self, 'mergedModelView', None):
			root = _autosar
		else:
			root = getattr(dock, '_bsw_config', None)
			if root is None:
				return
		self._validation_active_dock = dock
		self._setValidateButtonsDown(dock, True)
		self._startValidation(root)

	def _startValidation(self, root):
		if self._validation_worker is not None:
			return
		pv_dock = getattr(self, 'propertyModelView', None)
		first_tabify = (
			pv_dock is not None
			and pv_dock.isVisible()
			and not self._validation_tabified_with_pv
		)
		# Re-attach the cached inner widget before any show(). Qt leaves a
		# hidden dock's inner widget at zero size / detached, so the panel
		# would render blank otherwise. Applies on the first Validate (the
		# dock was constructed hidden, line ~4338) AND on subsequent
		# reopens after the user closed it.
		w = self.validationDock.widget
		w.setParent(None)
		self.validationDock.setWidget(w)
		if first_tabify:
			# First Validate while the property view is visible: place the
			# error log to the RIGHT of the property view instead of tabbing
			# it. splitDockWidget doesn't fire dockLocationChanged, so call
			# the title-bar refresh handler explicitly.
			self.validationDock.show()
			if self.tabifiedDockWidgets(pv_dock):
				# The property view sits in a user-made tab group; Qt can't
				# split relative to a tab-group member, so split the whole
				# area instead -- the error log still lands at the right
				# edge, always visible.
				self.addDockWidget(self.dockWidgetArea(pv_dock),
					self.validationDock, Qt.Horizontal)
			else:
				self.splitDockWidget(pv_dock, self.validationDock, Qt.Horizontal)
			self.dockWidgetChanged()
			self._validation_tabified_with_pv = True
		else:
			self.validationDock.show()
		self.validationDock.raise_()
		# Defer one raise_() so the tab becomes current after Qt's
		# pending layout pass.
		QTimer.singleShot(0, self.validationDock.raise_)
		# runValidation returns when the walk is over (it yields to the event loop meanwhile); the marker
		# set here is what _validate_dock sees while the run is on, and _validationDone clears it.
		self._validation_worker = object()
		runValidation(root, self.validationModel, self._validationDone)

	def _validationDone(self):
		self._validation_worker = None
		# Release the validate buttons' pressed state.
		active = getattr(self, '_validation_active_dock', None)
		if active is not None:
			self._setValidateButtonsDown(active, False)
			self._validation_active_dock = None
		# Trigger one re-paint so rows with resolved errors get cleared.
				
	def detachModels(self):
		"""Take this window's models out of the write dispatch; for a host that deletes the window later (deleteLater) but keeps writing meanwhile."""
		unregisterModel(self.autosarmodel)
		for dock in self._bsw_docks.values():
			unregisterModel(dock._ecucmodel)

	def closeEvent(self, *args, **kwargs):
		settings=QSettings()
		settings.beginGroup('MainWindow')
		settings.setValue("geometry",self.saveGeometry())
		# No saveState() — we no longer persist Qt's dock arrangement.
		# See the matching block in __init__ for the rationale.
		# Drop any stale `windowState` left by previous versions so old
		# users don't carry a hidden-property-dock state forward.
		settings.remove('windowState')
		settings.setValue('show non-existing', self.action_showNonExisting.isChecked())
		settings.setValue('hex', action_showHex.isChecked())
		settings.setValue('selected file', self.fileselector.currentText())
		settings.endGroup()
		settings.sync()
		super().closeEvent(*args, **kwargs)
		self.mergedModelView.close()
		for d in list(self._bsw_docks.values()):
			d.close()
		self.propertyModelView.close()

	def keyPressEvent(self, event:PySide6.QtGui.QKeyEvent)->None:
		if event.key()==Qt.Key_S and event.modifiers() == Qt.KeyboardModifier.ControlModifier:
			_save_model()
		else:
			super().keyPressEvent(event)


# The window GoMAT's functions reach for; MainWindow sets it when it is built, by GoMAT itself below or by a program that imports GoMAT.
mainWindow = None

def main(args):
	"""Entry for loader.py, which runs GoMAT as one of its scripts (t-studio's GoMAT button) once it has loaded the
	arxml files itself: show the window over that model. The returned exit code 0 is no error to the loader."""
	global app, mainWindow
	app = _makeApplication()
	QSettings.setDefaultFormat(QSettings.IniFormat)
	mainWindow = MainWindow()
	mainWindow.show()
	return app.exec()

if __name__ == '__main__':
	QSettings.setDefaultFormat(QSettings.IniFormat)
	mainWindow=MainWindow()
	mainWindow.show()
	sys.exit(app.exec())
