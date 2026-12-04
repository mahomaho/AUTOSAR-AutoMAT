"""Creates containers through GoMAT's main window offscreen, the way its context menu does, and prints what it got as JSON.

Run in its own process by test.py: a crash of the tree models ends the process, and importing GoMAT installs its
model hooks for the whole process. Arguments: a scratch directory, and optionally the directory of the GoMAT.py
to drive (default: this repository's).
"""
import faulthandler
import json
import os
import shutil
import sys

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
from AutoMAT import autosar, autosar_r4p0, LoadFile

# Pkg is split over both files; If1 is only in data.xml
paths = []
for name in ('data.xml', 'data2.xml'):
	paths.append(os.path.join(tmp, name))
	shutil.copy(os.path.join(os.path.dirname(__file__), name), paths[-1])
	LoadFile(paths[-1])
GoMAT.app = app
window = GoMAT.MainWindow()
window.show()
app.processEvents()
view = window.findChildren(GoMAT.ModelView)[0]
proxy = view.model()
model = proxy.sourceModel()


def row(obj):
	"""The tree view's row of `obj`, expanded and scrolled to as a user would have it before right-clicking."""
	index = proxy.mapFromSource(model.automat2index(obj))
	view.scrollTo(index)
	view.expand(index)
	app.processEvents()
	return index


def names(interface):
	return [d.shortName.val() for d in interface.dataElement]


def files(cont):
	return sorted(os.path.basename(str(f)) for f in cont.file())


out = {}
if1 = autosar.Pkg.If1
row(autosar.Pkg)
row(if1)
# 'add' on the dataElement row of an interface that has no data element
proxy.setData(row(if1.aggregations().dataElement), None, Qt.CreateChildRole)
app.processEvents()
out['add_on_dataElement_row'] = names(if1)
# 'add > dataElement' on the interface row
proxy.setData(row(if1), 'dataElement', Qt.CreateChildRole)
app.processEvents()
out['add_on_interface_row'] = names(if1)
# A new interface from 'add > SenderReceiverInterface' on the package's elements, then 'add' on its dataElement row
proxy.setData(row(autosar.Pkg.aggregations().element), 'SenderReceiverInterface', Qt.CreateChildRole)
app.processEvents()
new = next(i for i in autosar_r4p0.SenderReceiverInterface.instances() if i is not if1)
row(new)
proxy.setData(row(new.aggregations().dataElement), None, Qt.CreateChildRole)
app.processEvents()
out['new_interface'] = new.shortName.val()
out['new_interface_files'] = files(new)
out['add_on_new_interface'] = names(new)
# The same with data2.xml selected as target file
GoMAT.context.targetFile = lambda: paths[1]
before = set(autosar_r4p0.SenderReceiverInterface.instances())
proxy.setData(row(autosar.Pkg.aggregations().element), 'SenderReceiverInterface', Qt.CreateChildRole)
app.processEvents()
pinned = next(i for i in autosar_r4p0.SenderReceiverInterface.instances() if i not in before)
out['pinned_interface_files'] = files(pinned)
GoMAT.context.targetFile = lambda: None


def proxy_rows(parent):
	"""The source rows the tree's filter proxy maps the rows below `parent` to, and how many rows the model has there."""
	index = proxy.mapFromSource(model.automat2index(parent))
	mapped = [proxy.mapToSource(proxy.index(r, 0, index)).row() for r in range(proxy.rowCount(index))]
	return mapped, model.rowCount(proxy.mapToSource(index))


# A single child with rows of its own, on a package whose rows the tree shows: its rows are new to the proxy
row(autosar.Pkg)
proxy.setData(row(autosar.Pkg), 'adminData', Qt.CreateChildRole)
app.processEvents()
out['admin_data_rows'] = proxy_rows(autosar.Pkg.adminData)
# The first member of a list whose row the tree shows but never expanded
proxy.setData(row(autosar.Pkg), 'arPackage', Qt.CreateChildRole)
app.processEvents()
out['sub_package_rows'] = proxy_rows(autosar.Pkg.aggregations().arPackage)
print(json.dumps(out))
sys.stdout.flush()
os._exit(0)
