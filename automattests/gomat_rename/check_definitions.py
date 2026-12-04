"""Renames definitions in GoMAT's main window offscreen, through the property view as a user does: an adaptive
functional cluster definition another element refers to as its definition, and a literal of an ECUC enumeration
parameter a configuration value uses. Prints the names and references after, and any error raised, as JSON.

Run in its own process by test.py, since importing GoMAT installs its model hooks for the whole process. Arguments:
a scratch directory, and optionally the directory of the GoMAT.py to drive (default: this repository's).
"""
import faulthandler
import json
import os
import shutil
import sys
import time
import traceback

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

out = {'errors': []}


def excepthook(t, v, tb):
	text = ''.join(traceback.format_exception(t, v, tb))
	out['errors'].append(text)
	sys.stderr.write(text)


sys.excepthook = excepthook
data = os.path.join(tmp, 'definitions.xml')
shutil.copy(os.path.join(os.path.dirname(__file__), 'definitions.xml'), data)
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


def rename(element, name):
	"""Select `element` in the tree and type `name` into its shortName row, as setModelData does."""
	tree.setCurrentIndex(proxy.mapFromSource(model.automat2index(element)))
	settle()
	pm = props.model()
	root = props.rootIndex()
	row = next(r for r in range(pm.rowCount(root)) if pm.data(pm.index(r, 0, root), Qt.DisplayRole) == 'shortName')
	try:
		pm.setData(pm.index(row, 1, root), name, Qt.EditRole)
	except Exception:
		excepthook(*sys.exc_info())
	settle()


rename(autosar.Pkg.Def, 'Cluster')
out['cluster_definition'] = str(autosar.Pkg.Val.definition.ref())
literal = autosar.Pkg.M.Cont.e.literal[0]
rename(literal, 'C')
out['literals'] = [l.shortName.val() for l in autosar.Pkg.M.Cont.e.literal]
print(json.dumps(out))
sys.stdout.flush()
os._exit(0)
