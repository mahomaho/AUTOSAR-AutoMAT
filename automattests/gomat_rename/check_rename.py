"""Renames an element in GoMAT's main window offscreen, through the property view as a user does, so that it sorts
elsewhere among its siblings, and gives a parameter value the definition it lacked, which moves it among its siblings
too. Prints the tree and the property view after each as JSON.

Run in its own process by test.py, since importing GoMAT installs its model hooks for the whole process. Arguments:
a scratch directory, and optionally the directory of the GoMAT.py to drive (default: this repository's).
"""
import faulthandler
import json
import os
import shutil
import sys
import time

faulthandler.enable()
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
from AutoMAT import autosar, LoadFile

data = os.path.join(tmp, 'data.xml')
shutil.copy(os.path.join(os.path.dirname(__file__), 'data.xml'), data)
LoadFile(data)
GoMAT.app = app
window = GoMAT.MainWindow()
window.show()
tree = window._mergedview
proxy = tree.model()
model = proxy.sourceModel()
props = window.propertyModel._view


def settle():
	end = time.monotonic() + 0.3
	while time.monotonic() < end:
		app.processEvents()


def tree_rows(aggregation=None):
	"""The members of a list as the tree's rows show them, in row order: by default the base and data types of the package."""
	types = aggregation is None
	aggregation = aggregation or autosar.Pkg.aggregations().element
	tree.expand(proxy.mapFromSource(model.automat2index(aggregation)))
	settle()
	index = proxy.mapFromSource(model.automat2index(aggregation))
	rows = [str(proxy.data(proxy.index(r, 0, index), Qt.AutoMATRole)) for r in range(proxy.rowCount(index))]
	return [r for r in rows if r not in ('/Pkg/M', '/Pkg/MCfg')] if types else rows


def data_types():
	return [e for e in autosar.Pkg.element if str(e) not in ('/Pkg/M', '/Pkg/MCfg')]


def row_of(element):
	return proxy.mapFromSource(model.automat2index(element))


out = {'before': tree_rows()}
# A, a data type, has other rows below it than its siblings, base types: the user has it expanded
tree.expand(row_of(autosar.Pkg.A))
tree.setCurrentIndex(row_of(autosar.Pkg.A))
settle()
pm = props.model()
root = props.rootIndex()
name_row = next(r for r in range(pm.rowCount(root)) if pm.data(pm.index(r, 0, root), Qt.DisplayRole) == 'shortName')
pm.setData(pm.index(name_row, 1, root), 'D', Qt.EditRole)
settle()
out['model'] = [str(e) for e in data_types()]
out['after'] = tree_rows()
out['current'] = str(proxy.data(tree.currentIndex(), Qt.AutoMATRole))
out['expanded'] = [str(e) for e in data_types() if tree.isExpanded(row_of(e))]
# The rows below each element as the tree's filter has them, against a filter that has seen only the renamed model
fresh = type(proxy)()
fresh.setSourceModel(model)
out['child_rows'] = {str(e): [proxy.rowCount(row_of(e)), fresh.rowCount(fresh.mapFromSource(model.automat2index(e)))] for e in data_types()}
root = props.rootIndex()
out['property_root'] = str(props.model().data(root, Qt.AutoMATRole)) if root.isValid() else None
# The parameter value without a definition sorts first; given one after its sibling's, it moves last
cont = autosar.Pkg.MCfg.Cont
first = cont.parameterValue[0]
out['parameters_before'] = [p.value.val() for p in cont.parameterValue]
tree.setCurrentIndex(row_of(first))
settle()
pm = props.model()
root = props.rootIndex()
definition_row = next(r for r in range(pm.rowCount(root)) if pm.data(pm.index(r, 0, root), Qt.DisplayRole) == 'definition')
pm.setData(pm.index(definition_row, 1, root), '/Pkg/M/Cont/z', Qt.EditRole)
settle()
out['parameters_after'] = [p.value.val() for p in cont.parameterValue]
root = props.rootIndex()
out['parameter_shown'] = props.model().data(root, Qt.AutoMATRole) is first if root.isValid() else False
out['parameter_rows'] = tree_rows(cont.aggregations().parameterValue) == [str(p) for p in cont.parameterValue]
print(json.dumps(out))
sys.stdout.flush()
os._exit(0)
