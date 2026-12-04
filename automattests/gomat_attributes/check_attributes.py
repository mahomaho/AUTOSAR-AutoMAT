"""Sets attributes in GoMAT's main window offscreen through the 'attributes' submenu of a row's context menu, as a
user does: the timestamp of a package in the tree, and the binding time of an interface's IS-SERVICE value in the
property view. Saves and prints what was offered, refused and saved as JSON.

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
from PySide6.QtGui import QContextMenuEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QComboBox, QMenu, QMessageBox, QWidgetAction

app = QApplication.instance() or QApplication([])
# GoMAT keeps its window settings with QSettings: keep them in the scratch directory
QSettings.setDefaultFormat(QSettings.IniFormat)
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tmp)
import GoMAT
from AutoMAT import autosar, LoadFile

out = {'errors': [], 'messages': []}


def excepthook(t, v, tb):
	text = ''.join(traceback.format_exception(t, v, tb))
	out['errors'].append(text)
	sys.stderr.write(text)


sys.excepthook = excepthook
QMessageBox.critical = staticmethod(lambda parent, title, text, *a, **k: out['messages'].append(f'{title}: {text}'))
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


handler = []


class Menu(QMenu):
	"""The context menu, handed to the check instead of shown."""
	def exec(self, *args, **kwargs):
		handler[0](self)


GoMAT.QMenu = Menu


def with_attribute(view, index, name, act):
	"""Open the context menu of `view` at `index` and call act() with the editor of attribute `name` in its 'attributes' submenu."""
	result = []

	def handle(menu):
		attributes = next(m for m in menu.findChildren(QMenu) if m.title() == 'attributes')
		sub = next(m for m in attributes.findChildren(QMenu) if m.title() == name)
		result.append(act(next(a.defaultWidget() for a in sub.actions() if isinstance(a, QWidgetAction))))
	handler[:] = [handle]
	view.scrollTo(index)
	rect = view.visualRect(index)
	view.contextMenuEvent(QContextMenuEvent(QContextMenuEvent.Mouse, rect.center(), view.viewport().mapToGlobal(rect.center())))
	settle()
	return result[0]


def type_and_enter(text):
	def act(edit):
		edit.clear()
		QTest.keyClicks(edit, text)
		QTest.keyClick(edit, Qt.Key_Return)
		return edit.toolTip()
	return act


package = autosar.Pkg
package_row = lambda: proxy.mapFromSource(model.automat2index(package))
# A timestamp the schema does not allow is not taken on Enter; one it allows is
out['timestamp_tooltip'] = with_attribute(tree, package_row(), 'timestamp', type_and_enter('2024-01-01T10'))
out['timestamp_after_invalid'] = str(package.timestamp) if package.timestamp else None
with_attribute(tree, package_row(), 'timestamp', type_and_enter('2024-01-01T10:00:00Z'))
out['timestamp_after_valid'] = str(package.timestamp) if package.timestamp else None
# A value AutoMAT refuses is reported, not raised
GoMAT._setAttribute(package, 'timestamp', 'yesterday')
out['timestamp_after_refused'] = str(package.timestamp) if package.timestamp else None

# The binding time of the IS-SERVICE value, an enumeration, in the property view of the interface
interface = autosar.Pkg.If
tree.setCurrentIndex(proxy.mapFromSource(model.automat2index(interface)))
settle()


def is_service_row():
	pm = props.model()
	root = props.rootIndex()
	return next(pm.index(r, 0, root) for r in range(pm.rowCount(root)) if pm.data(pm.index(r, 0, root), Qt.DisplayRole) == 'isService')


def choose(text):
	def act(combo):
		out.setdefault('binding_times', [combo.itemText(i) for i in range(combo.count())])
		i = combo.findText(text)
		combo.setCurrentIndex(i)
		combo.activated.emit(i)
	return act


with_attribute(props, is_service_row(), 'bindingTime', choose('codeGenerationTime'))
out['binding_time'] = interface.isService.bindingTime.name if interface.isService.bindingTime else None
autosar.editor().save()
with open(data, encoding='utf-8') as f:
	out['saved_is_service'] = next(line.strip() for line in f if 'IS-SERVICE' in line)
with_attribute(props, is_service_row(), 'bindingTime', choose(''))
out['binding_time_cleared'] = interface.isService.bindingTime.name if interface.isService.bindingTime else None
print(json.dumps(out))
sys.stdout.flush()
os._exit(0)
