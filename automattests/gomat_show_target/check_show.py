"""Shows targets in GoMAT's main window offscreen, as a click in the validation list does, and prints how they end up shown as JSON.

Run in its own process by test.py, since importing GoMAT installs its model hooks for the whole process. Arguments:
a scratch directory, and optionally the directory of the GoMAT.py to drive (default: this repository's).
"""
import json
import os
import shutil
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
tmp = sys.argv[1]
sys.path.insert(0, ROOT)
sys.path.insert(0, sys.argv[2] if len(sys.argv) > 2 else ROOT)
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import Qt, QSettings
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
# GoMAT keeps its window settings with QSettings: keep them in the scratch directory
QSettings.setDefaultFormat(QSettings.IniFormat)
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tmp)
import GoMAT
from AutoMAT import autosar, complexbase, LoadFile

data = os.path.join(tmp, 'data.xml')
shutil.copy(os.path.join(os.path.dirname(__file__), 'data.xml'), data)
LoadFile(data)
GoMAT.app = app
window = GoMAT.MainWindow()
window.show()
window.activateWindow()
tree = window._mergedview
props = window.propertyModel._view


def settle(until=lambda: True):
	"""Run the event loop until the deferred highlighting of showTarget has run: half a second, and on a busy machine on until `until` holds, at most ten."""
	start = time.monotonic()
	while time.monotonic() < start + 0.5 or (not until() and time.monotonic() < start + 10):
		app.processEvents()


def is_target(obj, target):
	"""Aggregations are made anew on every access, so one is matched by its parent and name."""
	if isinstance(target, complexbase.Aggregation):
		return isinstance(obj, complexbase.Aggregation) and obj.parent() is target.parent() and obj.name() == target.name()
	return obj is target


def shown(view, target):
	"""Which view has the focus, and the columns of the target's row that `view` has selected."""
	model = view.model()
	columns = [i.column() for i in view.selectionModel().selectedIndexes() if is_target(model.data(i.siblingAtColumn(0), Qt.AutoMATRole), target)]
	focus = app.focusWidget()
	return {'focus': 'tree' if focus is tree else 'properties' if focus is props else type(focus).__name__,
		'selected_columns': sorted(columns), 'columns': model.columnCount(view.rootIndex())}


settle()
out = {}
de1 = autosar.Pkg.If1.De1
# The target row is in the tree; the focus is elsewhere, as when the validation list was clicked
props.setFocus(Qt.OtherFocusReason)
settle()
out['focus_before_tree_target'] = 'properties' if app.focusWidget() is props else type(app.focusWidget()).__name__
window.showTarget(de1)
settle(lambda: app.focusWidget() is tree)
out['tree_target'] = shown(tree, de1)
# A property is not a tree row: it is shown in the property view rooted on its container
category = autosar.Pkg.If1.aggregations().category
tree.setFocus(Qt.OtherFocusReason)
settle()
window.showTarget(category)
settle(lambda: app.focusWidget() is props)
out['property_target'] = shown(props, category)
print(json.dumps(out))
sys.stdout.flush()
os._exit(0)
