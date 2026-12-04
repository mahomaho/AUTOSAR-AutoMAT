"""Drives GoMAT's tree model over mixed content offscreen and prints what it observed as JSON.

Run in its own process by test.py: importing GoMAT installs its model hooks on every AUTOSAR type, which must not
leak into the other suites of a test run.
"""
import json
import os
import shutil
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, ROOT)
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
import GoMAT
from AutoMAT import autosar, complexbase, LoadFile
from AutoMAT.files import unloadallfiles

DATA = os.path.join(ROOT, 'automattests', 'mixed_order')
tmp = sys.argv[1]
for name in ('data1.xml', 'data2.xml', 'text.xml'):
	shutil.copy(os.path.join(DATA, name), tmp)
files = [os.path.join(tmp, name) for name in ('data1.xml', 'data2.xml', 'text.xml')]
for f in files:
	LoadFile(f)

model = GoMAT.Model(None)
moved, inserted = [], []
model.rowsMoved.connect(lambda parent, first, last, dest, row: moved.append([first, last, row]))
model.rowsInserted.connect(lambda parent, first, last: inserted.append([first, last]))
out = {}


def labels(parent):
	return [model.data(model.index(r, 0, parent), Qt.DisplayRole) for r in range(model.rowCount(parent))]


def roundtrip_failures(parent, depth=0):
	"""Rows below `parent` whose parent() is not `parent` or that resolve to no object."""
	bad = 0
	for r in range(model.rowCount(parent)):
		child = model.index(r, 0, parent)
		if model.parent(child) != parent or model.data(child, Qt.AutoMATRole) is None:
			bad += 1
		if depth < 2:
			bad += roundtrip_failures(child, depth + 1)
	return bad


def names(content):
	return [c.shortName.val() for c in content.children()]


content = autosar.Hw.Ecu.G1.hwPinGroupContent
row = model.automat2index(content)
out['content_value'] = model.data(row.siblingAtColumn(1), Qt.DisplayRole)
out['content_expandable'] = model.hasChildren(row)
out['content_editable'] = bool(model.flags(row.siblingAtColumn(1)) & Qt.ItemIsEditable)
out['content_add_list'] = model.data(row, Qt.AddListRole)
out['labels'] = labels(row)
out['roundtrip_failures'] = roundtrip_failures(row)
p2 = content.children()['P2']
p2row = model.automat2index(p2)
out['p2_row_is_p2'] = model.data(p2row, Qt.AutoMATRole) is p2 and model.parent(p2row) == row and p2row.row() == 2
out['insert_roles'] = model.mixedRoles(p2row)

model.mixedMove(p2row, -1)
out['after_move_up'] = names(content)
out['move_signal'] = moved[-1] if moved else None
model.mixedInsert(model.automat2index(content.children()['P1']), 'hwPinGroup', False)
out['after_insert_before_p1'] = names(content)
out['insert_signal'] = inserted[-1] if inserted else None
mime = model.mimeData([model.automat2index(content.children()['Sub'])])
out['can_drop_in_content'] = model.canDropMimeData(mime, Qt.MoveAction, 0, 0, row)
out['can_drop_elsewhere'] = model.canDropMimeData(mime, Qt.MoveAction, 0, 0, model.automat2index(autosar.Hw.Ecu))
model.dropMimeData(mime, Qt.MoveAction, 0, 0, row)
out['after_drop_first'] = names(content)
model.dropMimeData(model.mimeData([model.automat2index(content.children()['Sub'])]), Qt.MoveAction, -1, 0, row)
out['after_drop_on_content'] = names(content)
out['labels_after_edits'] = labels(row)
out['roundtrip_failures_after_edits'] = roundtrip_failures(row)

# With data1.xml selected as target file: 'add > hwPin' on the content row, a new pin number for P2, 'delete' on P1's row
GoMAT.context.targetFile = lambda: files[0]


def xml_children(cont):
	return {os.path.basename(n.base): [c.tag.split('}')[1] for c in n.iterchildren()] for n in cont._nodes()}


removed = []
model.rowsRemoved.connect(lambda parent, first, last: removed.append([first, last]))
rows_before_add = model.rowCount(row)
model.setData(row, 'hwPin', Qt.CreateChildRole)
out['after_add_role'] = [type(c).__name__ for c in content.children()]
out['add_signal'] = inserted[-1] if inserted else None
out['rows_before_and_after_add'] = [rows_before_add, model.rowCount(row)]
out['xml_after_add'] = xml_children(content)
p2 = content.children()['P2']
model.setData(model.automat2index(p2.aggregations().pinNumber).siblingAtColumn(1), '5', Qt.EditRole)
out['p2_pin_numbers'] = {os.path.basename(n.base): n.findtext_local('PIN-NUMBER') for n in p2._nodes()}
p1row = model.automat2index(content.children()['P1'])
out['p1_row_before_delete'] = p1row.row()
model.setData(p1row, None, Qt.DeleteRole)
out['after_delete'] = names(content)
out['delete_signal'] = removed[-1] if removed else None
out['xml_after_delete'] = {os.path.basename(n.base): [c.findtext_local('SHORT-NAME') for c in n.iterchildren()] for n in content._nodes()}
out['roundtrip_failures_after_add_delete'] = roundtrip_failures(row)
GoMAT.context.targetFile = lambda: None

sv = autosar.Txt.C.valueSpec[0].swValueCont.swValuesPhys
svrow = model.automat2index(sv)
out['array_value'] = model.data(svrow.siblingAtColumn(1), Qt.DisplayRole)
out['array_row_editable'] = bool(model.flags(svrow.siblingAtColumn(1)) & Qt.ItemIsEditable)
out['array_rows'] = [[model.data(model.index(r, c, svrow), Qt.DisplayRole) for c in (0, 1)] for r in range(model.rowCount(svrow))]
first = model.index(0, 1, svrow)
out['array_entry_editable'] = bool(model.flags(first) & Qt.ItemIsEditable)
model.setData(first, '7', Qt.EditRole)
out['array_after_edit'] = list(sv.val())

autosar.editor().save()
unloadallfiles()
del complexbase._load_issues[:]
LoadFile(files[0])
LoadFile(files[1])
out['reload_issues'] = [i.kind for i in complexbase.getLoadIssues()]
out['reload_order'] = names(autosar.Hw.Ecu.G1.hwPinGroupContent)
print(json.dumps(out))
sys.stdout.flush()
os._exit(0)
