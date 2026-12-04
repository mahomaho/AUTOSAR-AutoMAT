"""Works with the list of a chapter in GoMAT's main window offscreen, as a user does: selects the list and its item in
the tree, adds an item through the tree's add menu, adds a paragraph to it and writes the paragraph in the rich-text
editor. Saves and prints what the views showed and what was saved as JSON.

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


def row(obj):
	return proxy.mapFromSource(model.automat2index(obj))


def property_names():
	pm = props.model()
	root = props.rootIndex()
	return [pm.data(pm.index(r, 0, root), Qt.DisplayRole) for r in range(pm.rowCount(root))] if pm is not None else []


chapter = autosar.P.S.systemDocumentation[0]
tree.setCurrentIndex(row(chapter))
settle()
out['chapter_properties'] = property_names()
lst = chapter.list[0]
out['list_in_tree'] = row(lst).isValid()
out['item_in_tree'] = row(lst.item[0]).isValid()
tree.setCurrentIndex(row(lst.item[0]))
settle()
out['item_shown'] = str(props.model().data(props.rootIndex(), Qt.AutoMATRole)) if props.rootIndex().isValid() else None
out['list_offers'] = sorted(proxy.data(row(lst), Qt.AddListRole) or {})
proxy.setData(row(lst), 'item', Qt.CreateChildRole)
settle()
item = lst.item[1]
proxy.setData(row(item), 'p', Qt.CreateChildRole)
settle()


def write(dialog):
	dialog._xmlBtn.setChecked(True)
	dialog._toggleXmlView(True)
	dialog.editor.setPlainText('<P><L-1 L="EN">Two</L-1></P>')
	dialog.accept()
	return dialog.result()


GoMAT.RichTextEditDialog.exec = write
GoMAT.context.targetFile = lambda: None
out['written'] = GoMAT._edit_mixed_content(props, item.p[0], None)
settle()
autosar.editor().save()
with open(data, encoding='utf-8') as f:
	text = f.read()
out['saved'] = [line.strip() for line in text[text.index('<CHAPTER>'):text.index('</CHAPTER>')].splitlines() if 'L-1' in line or 'LIST>' in line]
print(json.dumps(out))
sys.stdout.flush()
os._exit(0)
