"""Drives mixed content through GoMAT's main window offscreen, through the tree's filter as a user meets it, and prints what it got as JSON.

Run in its own process by test.py, since importing GoMAT installs its model hooks for the whole process. Argument: a
scratch directory.
"""
import json
import os
import shutil
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
tmp = sys.argv[1]
sys.path.insert(0, ROOT)
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import Qt, QSettings, QTimer
from PySide6.QtGui import QContextMenuEvent
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
# GoMAT keeps its window settings with QSettings: keep them in the scratch directory
QSettings.setDefaultFormat(QSettings.IniFormat)
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tmp)
import GoMAT
from AutoMAT import autosar, LoadFile

for src in (os.path.join(ROOT, 'automattests', 'mixed_order', 'data1.xml'), os.path.join(os.path.dirname(__file__), 'values.xml')):
	shutil.copy(src, tmp)
	LoadFile(os.path.join(tmp, os.path.basename(src)))
GoMAT.app = app
window = GoMAT.MainWindow()
window.show()
window.action_showNonExisting.setChecked(True)
tree = window._mergedview
proxy = tree.model()
model = proxy.sourceModel()
props = window.propertyModel._view


def settle():
	end = time.monotonic() + 0.3
	while time.monotonic() < end:
		app.processEvents()


def tree_row(obj):
	"""The tree's row of `obj`, invalid when the tree does not show it."""
	return proxy.mapFromSource(model.automat2index(obj))


def tree_children(index):
	return [proxy.data(proxy.index(r, 0, index), Qt.DisplayRole) for r in range(proxy.rowCount(index))]


def property_rows(obj):
	"""The rows of the property view when `obj` is selected in the tree."""
	tree.setCurrentIndex(tree_row(obj))
	settle()
	pm = props.model()
	root = props.rootIndex()
	return [[pm.data(pm.index(r, c, root), Qt.DisplayRole) for c in (0, 1)] for r in range(pm.rowCount(root))]


def menu_of(index):
	"""The entries of the tree's context menu on `index`, with the entries of their submenus."""
	seen = {}
	def pick():
		menu = app.activePopupWidget()
		if menu is None:
			QTimer.singleShot(20, pick)
			return
		for action in menu.actions():
			seen[action.text()] = [a.text() for a in action.menu().actions()] if action.menu() else None
		menu.close()
	tree.scrollTo(index)
	settle()
	pos = tree.visualRect(index).center()
	QTimer.singleShot(20, pick)
	tree.contextMenuEvent(QContextMenuEvent(QContextMenuEvent.Mouse, pos, tree.viewport().mapToGlobal(pos)))
	settle()
	return seen


settle()
out = {}
content = autosar.Hw.Ecu.G1.hwPinGroupContent
out['content_in_tree'] = tree_row(content).isValid()
out['content_tree_children'] = tree_children(tree_row(content))
out['pin_menu'] = menu_of(tree_row(content.children()['P2']))

full = autosar.Vals.Full.valueSpec[0].swValueCont.swValuesPhys
out['array_in_tree'] = tree_row(full).isValid()
out['array_tree_children'] = tree_children(tree_row(full))
out['array_property_rows'] = property_rows(full)
out['value_property_rows'] = property_rows(full.children()[0])
# A value edited in its content's property view: the view keeps listing the content's values
property_rows(full)
pm = props.model()
pm.setData(pm.index(1, 1, props.rootIndex()), '4', Qt.EditRole)
settle()
root = props.rootIndex()
out['array_rows_after_edit'] = [[pm.data(pm.index(r, c, root), Qt.DisplayRole) for c in (0, 1)] for r in range(pm.rowCount(root))]

grouped = autosar.Vals.Grouped.valueSpec[0].swValueCont.swValuesPhys
out['grouped_tree_children'] = tree_children(tree_row(grouped))
out['group_tree_children'] = tree_children(tree_row(grouped.vg[0]))
out['grouped_value_property_rows'] = property_rows(grouped.children()[0])
out['vtf_property_rows'] = property_rows(grouped.vg[0].children()[0])

cont = autosar.Vals.Empty.valueSpec[0].swValueCont
missing = cont.aggregations().swValuesPhys
out['missing_in_tree'] = tree_row(missing).isValid()
out['container_property_rows'] = [row[0] for row in property_rows(cont)]
out['container_menu'] = menu_of(tree_row(cont))
proxy.setData(tree_row(missing), None, Qt.CreateChildRole)
settle()
created = cont.swValuesPhys
out['created_in_tree'] = bool(created) and tree_row(created).isValid()
out['created_menu'] = menu_of(tree_row(created))
proxy.setData(tree_row(created), 'v', Qt.CreateChildRole)
settle()
entry = created.children()[0]
model.setData(model.automat2index(entry).siblingAtColumn(1), '5', Qt.EditRole)
proxy.setData(tree_row(created), 'vf', Qt.CreateChildRole)
settle()
out['created_entries'] = [[type(c).__name__, c._text()] for c in created.children()]
out['created_tree_children'] = tree_children(tree_row(created))
out['created_property_rows'] = property_rows(created.children()[0])
autosar.editor().save()
from AutoMAT import complexbase
from AutoMAT.files import unloadallfiles
unloadallfiles()
del complexbase._load_issues[:]
LoadFile(os.path.join(tmp, 'values.xml'))
out['reload_issues'] = [i.kind for i in complexbase.getLoadIssues() if '/Vals/Empty/' in str(i.path)]
out['reloaded_values'] = list(autosar.Vals.Empty.valueSpec[0].swValueCont.swValuesPhys.val())
print(json.dumps(out))
sys.stdout.flush()
os._exit(0)
