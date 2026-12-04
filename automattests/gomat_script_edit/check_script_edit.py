"""Edits documentation through AutoMAT, as a script does, while GoMAT's main window shows the package holding it,
with integers shown in hex as GoMAT starts by default: a paragraph with emphasized text and an index entry is added
to the introduction. Then shows an array size given as a formula of a system constant in the property view and
opens its editor. Prints the index entries and what the views show as JSON.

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
from PySide6.QtWidgets import QApplication, QStyleOptionViewItem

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


def settle():
	end = time.monotonic() + 0.3
	while time.monotonic() < end:
		app.processEvents()


out = {'hex': GoMAT.context.hex()}
tree.setCurrentIndex(proxy.mapFromSource(model.automat2index(autosar.Pkg)))
settle()
paragraph = autosar.Pkg.editor().introduction.p.append().l1.append().model()
paragraph.editor().e.append()
entry = paragraph.editor().ie.append('Alarm').model()
settle()
out['entries'] = [e.val() for e in autosar.Pkg.desc.l2[0].ie] + [e.val() for e in paragraph.ie]
out['shown'] = model.data(model.automat2index(entry).siblingAtColumn(1), Qt.DisplayRole)
# The array size is a formula: shown and edited as its text
element = autosar.Pkg.T.subElement[0]
tree.setCurrentIndex(proxy.mapFromSource(model.automat2index(element)))
settle()
props = window.propertyModel._view
pm = props.model()
root = props.rootIndex()
row = next(r for r in range(pm.rowCount(root)) if pm.data(pm.index(r, 0, root), Qt.DisplayRole) == 'arraySize')
cell = pm.index(row, 1, root)
out['array_size_shown'] = pm.data(cell, Qt.DisplayRole)
delegate = props.itemDelegateForColumn(1) or props.itemDelegate()
editor = delegate.createEditor(props.viewport(), QStyleOptionViewItem(), cell)
delegate.setEditorData(editor, cell)
out['array_size_edited'] = editor.text()
print(json.dumps(out))
sys.stdout.flush()
os._exit(0)
