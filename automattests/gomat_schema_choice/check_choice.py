"""Offers the alternatives of schema choices in GoMAT's main window offscreen as a user meets them, and prints what it got as JSON.

Run in its own process by test.py, since importing GoMAT installs its model hooks for the whole process. Argument: a
scratch directory.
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
window.action_showNonExisting.setChecked(True)
tree = window._mergedview
proxy = tree.model()
model = proxy.sourceModel()
props = window.propertyModel._view


def settle():
	end = time.monotonic() + 0.3
	while time.monotonic() < end:
		app.processEvents()


def row_of(obj):
	return proxy.mapFromSource(model.automat2index(obj))


def editable_rows(obj):
	"""The property view's rows of `obj` and whether each value can be edited."""
	tree.setCurrentIndex(row_of(obj))
	settle()
	pm = props.model()
	root = props.rootIndex()
	return {pm.data(pm.index(r, 0, root), Qt.DisplayRole): bool(pm.flags(pm.index(r, 1, root)) & Qt.ItemIsEditable) for r in range(pm.rowCount(root))}


scales = autosar.Pkg.Cm.compuInternalToPhys.compuScale
out = {}
settle()
# The scale with a constant: its other alternative is not offered, from the scale nor on its own row
out['scale_with_const_adds'] = sorted(proxy.data(row_of(scales[0]), Qt.AddListRole) or {})
out['coeffs_row_adds'] = proxy.data(row_of(scales[0].aggregations().compuRationalCoeffs), Qt.AddListRole)
# The scale without: both offered
out['empty_scale_adds'] = sorted(proxy.data(row_of(scales[1]), Qt.AddListRole) or {})
# The constant holds a V: VF and VT are not edited beside it
rows = editable_rows(scales[0].compuConst)
out['const_editable'] = {name: rows[name] for name in ('v', 'vf', 'vt')}
# Mixed content offers the roles a child is made with empty: not its references, set by choosing a target
args = autosar.Pkg.T.swDataDefProps.swDataDependency.swDataDependencyArgs
out['args_adds'] = sorted(proxy.data(row_of(args), Qt.AddListRole) or {})
print(json.dumps(out))
sys.stdout.flush()
os._exit(0)
