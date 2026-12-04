"""Edits ECUC configuration values in GoMAT's BSW dock offscreen, through the property view as a user does: an add-info
parameter, a boolean shown in hex mode and the rename of a container. Prints what it got as JSON.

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

from PySide6.QtCore import Qt, QSettings, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QStyleOptionViewItem
from lxml import etree

app = QApplication.instance() or QApplication([])
# GoMAT keeps its window settings with QSettings: keep them in the scratch directory
QSettings.setDefaultFormat(QSettings.IniFormat)
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tmp)
import GoMAT
import AutoMAT
from AutoMAT import autosar, LoadFile

data = os.path.join(tmp, 'data.xml')
shutil.copy(os.path.join(os.path.dirname(__file__), 'data.xml'), data)
LoadFile(data)
GoMAT.app = app
window = GoMAT.MainWindow()
window.show()
general = autosar.Cfg.MCfg.General
dock = window._open_bsw_dock(autosar.Cfg.MCfg, None)
tree = dock._view
props = window.propertyModel._view


def settle():
	end = time.monotonic() + 0.3
	while time.monotonic() < end:
		app.processEvents()


def select(container):
	tree.setCurrentIndex(dock._filterModel.mapFromSource(dock._ecucmodel.automat2index(container)))
	settle()


def shown():
	"""The property view's root and the names of its rows."""
	pm = props.model()
	root = props.rootIndex()
	return str(pm.data(root, Qt.AutoMATRole)) if root.isValid() else None, [pm.data(pm.index(r, 0, root), Qt.DisplayRole) for r in range(pm.rowCount(root))]


def row(name, column):
	"""The property view's cell of the parameter `name` of General, as shown when General is selected in the dock."""
	select(general)
	pm = props.model()
	root = props.rootIndex()
	r = next(r for r in range(pm.rowCount(root)) if pm.data(pm.index(r, 0, root), Qt.DisplayRole) == name)
	return pm.index(r, column, root)


def double_click(name):
	"""Double-click the value cell of the parameter `name`; a model index does not outlive the events run in between."""
	props.scrollTo(row(name, 1))
	settle()
	QTest.mouseDClick(props.viewport(), Qt.LeftButton, Qt.NoModifier, props.visualRect(row(name, 1)).center())
	settle()


# The rich-text dialog, shown modal, is answered as a user would: text typed and OK, or Cancel
answer = {}


def answer_dialog():
	dialog = app.activeModalWidget()
	if isinstance(dialog, GoMAT.RichTextEditDialog):
		if answer['ok']:
			dialog.editor.setPlainText('Some info')
			dialog.accept()
		else:
			dialog.reject()
	QTimer.singleShot(20, answer_dialog)


QTimer.singleShot(20, answer_dialog)
out = {}
info = row('Info', 1)
out['inline_editor'] = type(props.itemDelegate().createEditor(props.viewport(), QStyleOptionViewItem(), info)).__name__
answer['ok'] = False
double_click('Info')
out['after_cancel'] = [type(p).__name__ for p in general.parameterValue]
answer['ok'] = True
double_click('Info')
out['after_ok'] = [type(p).__name__ for p in general.parameterValue]
added = [p for p in general.parameterValue if type(p).__name__ == 'EcucAddInfoParamValue']
out['info_text'] = added[0].value._node().inner_text().strip() if added else None
# Hex display is for integers: a boolean shows as one
GoMAT.context.hex = lambda: True
out['flag_shown'] = props.model().data(row('Flag', 1), Qt.DisplayRole)
# A container renamed in the property view stays shown there, under its new name
select(autosar.Cfg.MCfg.Target_0)
out['before_rename'] = shown()
pm = props.model()
pm.setData(pm.index(shown()[1].index('shortName'), 1, props.rootIndex()), 'Renamed', Qt.EditRole)
settle()
out['after_rename'] = shown()
autosar.editor().save()
# The saved file, read as plain xml: the model stays loaded under the window, as GoMAT keeps it
saved = etree.parse(data)
schema = etree.XMLSchema(etree.parse(os.path.join(os.path.dirname(AutoMAT.__file__), AutoMAT._autosar_release + '.xsd')))
out['schema_errors'] = [] if schema.validate(saved) else [e.message for e in schema.error_log]
ns = {'ar': 'http://autosar.org/schema/r4.0'}
out['saved_text'] = [''.join(v.itertext()).strip() for v in saved.iterfind('.//ar:ECUC-ADD-INFO-PARAM-VALUE/ar:VALUE', ns)]
print(json.dumps(out))
sys.stdout.flush()
os._exit(0)
