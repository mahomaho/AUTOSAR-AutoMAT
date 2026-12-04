"""Drives GoMAT's rich-text editor dialog offscreen over every content type it is offered for and prints what it
observed as JSON.

Every edit goes through _edit_mixed_content, the path a double-click in the tree takes: the dialog loads the
content, the script stands in for the user (typing, switching language, copying and pasting, the ARXML view) and
presses OK, and the dialog's result is written to the model. Run in its own process by test.py: importing GoMAT
installs its model hooks on every AUTOSAR type, which must not leak into the other suites of a test run.
"""
import base64
import json
import os
import re
import shutil
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, ROOT)
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from lxml import etree
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox

app = QApplication.instance() or QApplication([])
import GoMAT
import AutoMAT
from AutoMAT import autosar, complexbase, LoadFile
from AutoMAT.files import unloadallfiles

DATA = os.path.join(os.path.dirname(__file__), 'data.xml')
# A 1x1 PNG, the image the data's first FIGURE shows
PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==')
tmp = sys.argv[1]
path = os.path.join(tmp, 'data.xml')
shutil.copy(DATA, path)
with open(os.path.join(tmp, 'pic.png'), 'wb') as f:
	f.write(PNG)
LoadFile(path)
out = {'load_issues': [i.kind for i in complexbase.getLoadIssues()]}
# The data is valid AUTOSAR, so whatever the checks below find comes from the editor
out['data_schema_valid'] = etree.XMLSchema(etree.parse(os.path.join(os.path.dirname(AutoMAT.__file__), AutoMAT._autosar_release + '.xsd'))).validate(etree.parse(DATA))
warnings = []
QMessageBox.warning = staticmethod(lambda parent, title, text, *rest: warnings.append(text))


def canon(cont):
	"""The ARXML of `cont`, whitespace normalised outside preserved text, without the AUTOSAR namespace."""
	elem = etree.fromstring(cont._node().tostring())
	space = '{http://www.w3.org/XML/1998/namespace}space'
	for e in elem.iter(tag=etree.Element):
		preserve = any(a.get(space) == 'preserve' for a in [e] + list(e.iterancestors()))
		parent = e.getparent()
		if e.text is not None and not preserve:
			e.text = re.sub(r'\s+', ' ', e.text) if e.text.strip() or not len(e) else None
		if e.tail is not None and not (parent is not None and any(a.get(space) == 'preserve' for a in [parent] + list(parent.iterancestors()))):
			e.tail = re.sub(r'\s+', ' ', e.tail) if e.tail.strip() else None
	return etree.tostring(elem, encoding='unicode').replace(' xmlns="http://autosar.org/schema/r4.0"', '')


def edit(target, *actions):
	"""Open the editor on `target` (a container, or the empty aggregation of one), apply `actions` and press OK.
	Returns whether the model changed."""
	def run(dlg):
		for action in actions:
			action(dlg)
		dlg.accept()
		return dlg.result()
	GoMAT.RichTextEditDialog.exec = run
	return GoMAT._edit_mixed_content(None, target, None)


def type_at_end(text):
	"""Type `text` at the end of the editor; a newline is the Return key."""
	def act(dlg):
		cursor = dlg.editor.textCursor()
		cursor.movePosition(QTextCursor.End)
		dlg.editor.setTextCursor(cursor)
		for n, part in enumerate(text.split('\n')):
			if n:
				QTest.keyClick(dlg.editor, Qt.Key_Return)
			QTest.keyClicks(dlg.editor, part)
	return act


def put_cursor(text, end=False):
	def act(dlg):
		found = dlg.editor.document().find(text)
		cursor = dlg.editor.textCursor()
		cursor.setPosition(found.selectionEnd() if end else found.selectionStart())
		dlg.editor.setTextCursor(cursor)
	return act


def key(k):
	return lambda dlg: QTest.keyClick(dlg.editor, k)


def keys(text):
	return lambda dlg: QTest.keyClicks(dlg.editor, text)


def language(lang):
	return lambda dlg: dlg._langBox.setCurrentText(lang)


def select(text):
	return lambda dlg: dlg.editor.setTextCursor(dlg.editor.document().find(text))


def button(text):
	return lambda dlg: next(a for a in dlg.findChildren(QAction) if a.text() == text).trigger()


def copy_all(target):
	"""Select everything in the editor on `target`, copy it and cancel."""
	def run(dlg):
		dlg.editor.selectAll()
		dlg.editor.copy()
		return QDialog.Rejected
	GoMAT.RichTextEditDialog.exec = run
	GoMAT._edit_mixed_content(None, target, None)


def paste_all(dlg):
	dlg.editor.selectAll()
	dlg.editor.paste()


def paragraphs(intro):
	"""(language, text) of each paragraph of a documentation block."""
	return [[[leaf.get('L'), ''.join(leaf.itertext())] for leaf in p] for p in etree.fromstring(intro._node().tostring()) if etree.QName(p).localname == 'P']


def inner(cont):
	"""The content of `cont` as ARXML text, as a mixed-content container is set from."""
	return re.sub(r'^<[^>]*>|</[^>]*>$', '', cont._node().tostring().decode())


def toolbar(target):
	"""The toolbar entries of the editor on `target`."""
	seen = []
	def run(dlg):
		seen.extend(a.text() for a in dlg.findChildren(QAction) if a.text())
		return QDialog.Rejected
	GoMAT.RichTextEditDialog.exec = run
	GoMAT._edit_mixed_content(None, target, None)
	return sorted(seen)


Doc = autosar.Doc
Target = autosar.Target
topic = Doc.Swc.swComponentDocumentation[0].swFeatureDef.msrQueryP1[0].msrQueryResultP1
targets = {
	'longName': lambda: Doc.longName,
	'desc': lambda: Doc.desc,
	'usedLanguages': lambda: Doc.adminData.usedLanguages,
	'introduction': lambda: Doc.introduction,
	'p': lambda: Doc.introduction.p[0],
	'list': lambda: Doc.introduction.list[0],
	'item': lambda: Doc.introduction.list[0].item[0],
	'item_only_list': lambda: Doc.introduction.list[0].item[2],
	'label': lambda: Doc.Annotated.annotation[0].label,
	'annotationText': lambda: Doc.Annotated.annotation[0].annotationText,
	'itemLabel': lambda: Doc.introduction.labeledList[0].labeledItem[0].itemLabel,
	'texMath': lambda: Doc.introduction.formula[0].texMath,
	'topic': lambda: topic,
}

# What the editor is offered for: every documentation type, a list or item only inside a documentation block, no value array
out['offered'] = {name: GoMAT._is_html_editable(get()) for name, get in targets.items()}
out['offered']['chapter_list'] = GoMAT._is_html_editable(Doc.Swc.swComponentDocumentation[0].swFeatureDesc.list[0])
out['offered']['value_array'] = GoMAT._is_html_editable(Doc.Values.valueSpec.swValueCont.swValuesPhys)
empty = autosar.Doc.Empty
out['offered_to_create'] = {name: GoMAT._html_editable_binding(getattr(empty.aggregations(), name)) for name in ('longName', 'desc', 'introduction')}
out['offered_to_create']['usedLanguages'] = GoMAT._html_editable_binding(empty.adminData.aggregations().usedLanguages)
out['offered_to_create']['p'] = GoMAT._html_editable_binding(Target.introduction.aggregations().p)
out['toolbar_entries'] = {name: toolbar(get()) for name, get in targets.items()}

# Opening each type and pressing OK gives back exactly what it holds and writes nothing
out['unchanged'] = {}
for name, get in targets.items():
	before = canon(get())
	changed = edit(get())
	out['unchanged'][name] = {'changed': changed, 'same': canon(get()) == before}

# Text typed into each type lands in its language child, in the markup the type allows
out['typed'] = {}
for name, text in (('longName', ' more\nline'), ('desc', ' more\nline'), ('usedLanguages', '\nthree'), ('p', ' more\nline'),
		('itemLabel', ' more'), ('label', ' more\nline'), ('texMath', ' + 1'), ('annotationText', '\nnew para'), ('topic', '\nnew para')):
	edit(targets[name](), type_at_end(text))
	out['typed'][name] = canon(targets[name]())
edit(Doc.introduction.list[0].item[1], type_at_end('\nafter nested'))
out['typed']['item'] = canon(Doc.introduction.list[0].item[1])
edit(Doc.introduction.list[0], put_cursor('item b', end=True), key(Qt.Key_Return), keys('inserted item'))
out['typed']['list'] = canon(Doc.introduction.list[0])

# Editing one language keeps every other one, also when paragraphs are split, inserted, merged or removed
before_de = [p for p in paragraphs(Doc.introduction)]
edit(Doc.longName, language('DE'), type_at_end(' de'), language('EN'), type_at_end(' en'))
edit(Doc.desc, language('DE'), type_at_end(' de'))
out['languages'] = {'longName': canon(Doc.longName), 'desc': canon(Doc.desc), 'intro_before': before_de}
edit(Doc.introduction, put_cursor('paragraph', end=True), keys(' more'))
out['languages']['edited'] = paragraphs(Doc.introduction)
edit(Doc.introduction, put_cursor('Second'), key(Qt.Key_Return), key(Qt.Key_Up), keys('Inserted'))
out['languages']['inserted_before'] = paragraphs(Doc.introduction)
edit(Doc.introduction, put_cursor(' more'), key(Qt.Key_Return))
out['languages']['split'] = paragraphs(Doc.introduction)
edit(Doc.introduction, put_cursor('Second'), key(Qt.Key_Backspace))
out['languages']['merged'] = paragraphs(Doc.introduction)
def remove_block(text):
	def act(dlg):
		cursor = dlg.editor.document().find(text)
		cursor.movePosition(QTextCursor.StartOfBlock)
		cursor.movePosition(QTextCursor.NextBlock, QTextCursor.KeepAnchor)
		cursor.removeSelectedText()
	return act
edit(Doc.introduction, remove_block('Inserted'))
out['languages']['removed'] = paragraphs(Doc.introduction)
edit(Doc.introduction, language('DE'), put_cursor('Kode', end=True), keys(' de'), language('FR'), type_at_end('bonjour'))
out['languages']['verbatims'] = [canon(v) for v in Doc.introduction.verbatim]
out['languages']['fr'] = paragraphs(Doc.introduction)[-1]
out['languages']['list'] = canon(Doc.introduction.list[0])

# The toolbar sets and clears markup, the attributes of an element included
edit(Target.desc, select('Target'), button('E (emphasis)'))
out['toolbar'] = {'emphasis_on': canon(Target.desc)}
edit(Doc.longName, select('it'), button('E (emphasis)'), button('E (emphasis)'), select('tag'), button('TT (code)'), button('TT (code)'))
out['toolbar']['cleared'] = canon(Doc.longName)

# Content pasted from an editor of another type keeps what the target allows and becomes text where it does not: no text is lost, the target stays valid
out['paste'] = {}
sources = {'introduction': lambda: Doc.introduction, 'desc': lambda: Doc.desc, 'longName': lambda: Doc.longName,
	'list': lambda: Doc.introduction.list[0]}
paste_targets = {'longName': lambda: Target.longName, 'desc': lambda: Target.desc, 'usedLanguages': lambda: Target.adminData.usedLanguages,
	'p': lambda: Target.introduction.p[0], 'item': lambda: Target.introduction.list[0].item[0], 'list': lambda: Target.introduction.list[0],
	'introduction': lambda: Target.introduction}
target_content = inner(Target.introduction)
for source_name, source in sources.items():
	for target_name, target in paste_targets.items():
		Target.introduction._set(None, target_content)
		copy_all(source())
		edit(target(), paste_all)
		out['paste'][f'{source_name}>{target_name}'] = canon(target())

# A container that does not exist yet is created on OK, valid for its type; Cancel or no content creates nothing
created = {}
for name in ('longName', 'desc', 'introduction'):
	edit(getattr(empty.aggregations(), name), type_at_end('Hello\nworld'))
	created[name] = canon(getattr(empty, name))
edit(empty.adminData.aggregations().usedLanguages, type_at_end('English'))
created['usedLanguages'] = canon(empty.adminData.usedLanguages)
GoMAT.RichTextEditDialog.exec = lambda dlg: QDialog.Rejected
created['cancel'] = [GoMAT._edit_mixed_content(None, Doc.Annotated.aggregations().desc, None), bool(Doc.Annotated.desc)]
created['ok_without_content'] = [edit(Doc.Annotated.aggregations().desc), bool(Doc.Annotated.desc)]
out['created'] = created

# The ARXML view edits every language at once; content its schema does not allow is refused and nothing is written
def xml_view(change):
	def act(dlg):
		dlg._xmlBtn.click()
		dlg.editor.setPlainText(change(dlg.editor.toPlainText()))
	return act
edit(Doc.Annotated.annotation[0].label, xml_view(lambda t: t.replace('Note label', 'Note <E>label</E>').replace('</LABEL>', '<L-4 L="DE">Etikett</L-4></LABEL>')))
out['xml_view'] = {'edited': canon(Doc.Annotated.annotation[0].label)}
before = canon(Doc.Annotated.annotation[0].label)
del warnings[:]
out['xml_view']['invalid'] = [edit(Doc.Annotated.annotation[0].label, xml_view(lambda t: t.replace('Etikett', 'Eti<P>kett</P>'))), list(warnings),
	canon(Doc.Annotated.annotation[0].label) == before]
del warnings[:]
out['xml_view']['broken'] = [edit(Doc.Annotated.annotation[0].label, xml_view(lambda t: '<LABEL><L-4>')), len(warnings),
	canon(Doc.Annotated.annotation[0].label) == before]

# An inserted image becomes a FIGURE whose file is copied next to the ARXML file
image = os.path.join(tmp, 'source', 'new.png')
os.makedirs(os.path.dirname(image))
shutil.copy(os.path.join(tmp, 'pic.png'), image)
QFileDialog.getOpenFileName = staticmethod(lambda *args, **kwargs: (image, ''))
edit(Doc.Annotated.annotation[0].annotationText, type_at_end(''), lambda dlg: dlg._insertImage())
out['figure'] = [canon(Doc.Annotated.annotation[0].annotationText), os.path.isfile(os.path.join(tmp, 'new.png'))]

# What the edits wrote loads again without issue and reads back the same
written = {name: canon(get()) for name, get in list(targets.items()) + [(name, lambda name=name: getattr(autosar.Doc.Empty, name)) for name in ('longName', 'desc', 'introduction')] + [('created_usedLanguages', lambda: autosar.Doc.Empty.adminData.usedLanguages)] + [('target_' + name, paste_targets[name]) for name in ('longName', 'desc', 'usedLanguages', 'introduction')]}
autosar.editor().save()
schema = etree.XMLSchema(etree.parse(os.path.join(os.path.dirname(AutoMAT.__file__), AutoMAT._autosar_release + '.xsd')))
out['schema_errors'] = [str(e) for e in schema.error_log] if not schema.validate(etree.parse(path)) else []
unloadallfiles()
del complexbase._load_issues[:]
LoadFile(path)
Doc = autosar.Doc
Target = autosar.Target
topic = Doc.Swc.swComponentDocumentation[0].swFeatureDef.msrQueryP1[0].msrQueryResultP1
out['reload_issues'] = [i.kind for i in complexbase.getLoadIssues()]
reread = {name: canon(get()) for name, get in list(targets.items()) + [(name, lambda name=name: getattr(autosar.Doc.Empty, name)) for name in ('longName', 'desc', 'introduction')] + [('created_usedLanguages', lambda: autosar.Doc.Empty.adminData.usedLanguages)] + [('target_' + name, paste_targets[name]) for name in ('longName', 'desc', 'usedLanguages', 'introduction')]}
out['reread_differs'] = sorted(name for name in written if written[name] != reread[name])
print(json.dumps(out))
sys.stdout.flush()
os._exit(0)
