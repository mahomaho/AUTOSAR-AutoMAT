"""GoMAT's rich-text editor edits every documentation content type it is offered for, and converts between them.

The editor is offered for the multi-language wrappers (LONG-NAME, DESC and the other overview paragraphs, plain
texts such as USED-LANGUAGES, a paragraph P), the documentation blocks (INTRODUCTION, ANNOTATION-TEXT, ...), topic
content, and a list or list item inside a documentation block. It shows one language at a time as rich text and
gives back exactly the ARXML it was given when nothing was edited: every language, the markup and its attributes
(an E's TYPE, an XREF, a comment, ...), lists, verbatims and figures. Content pasted from an editor of another type
keeps what the target type allows and becomes text where it does not, so no text is lost and the target stays valid.

The dialog runs offscreen in a separate process (check_rich_text.py), since importing GoMAT installs its model hooks
for the whole process.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

_CHECK = os.path.join(os.path.dirname(__file__), 'check_rich_text.py')
_TYPES = ('longName', 'desc', 'usedLanguages', 'introduction', 'p', 'list', 'item', 'item_only_list', 'label', 'annotationText', 'itemLabel', 'texMath', 'topic')
_XREF = '<XREF><LABEL-1>link</LABEL-1><REFERRABLE-REF DEST="AR-PACKAGE">/Doc</REFERRABLE-REF></XREF>'
_LONG_NAME_EN = ('Long <E TYPE="BOLD">bold</E> name, <E TYPE="ITALIC">it</E>, <E TYPE="PLAIN">plain</E>, <E COLOR="FF0000">red</E>, '
	'<E FONT="MONO">mono</E>, <E>e<TT>tt</TT></E>, <TT TYPE="SGMLTAG">tag</TT>, <IE>index</IE>, x<SUP>2</SUP>, x<SUB>i')


@unittest.skipUnless(importlib.util.find_spec('PySide6'), 'PySide6 is not installed')
class RichTextEditorSuite(unittest.TestCase):
	"""Feature: the rich-text editor reads and writes every documentation type it is offered for without loss."""

	@classmethod
	def setUpClass(cls):
		cls.tmp = tempfile.mkdtemp()
		env = dict(os.environ, QT_QPA_PLATFORM='offscreen')
		proc = subprocess.run([sys.executable, _CHECK, cls.tmp], capture_output=True, text=True, env=env)
		line = next((l for l in reversed(proc.stdout.splitlines()) if l.startswith('{')), None)
		if line is None:
			raise AssertionError(f'check_rich_text.py failed:\n{proc.stdout}\n{proc.stderr}')
		cls.out = json.loads(line)

	@classmethod
	def tearDownClass(cls):
		shutil.rmtree(cls.tmp, ignore_errors=True)

	def test_data_loads_without_issue(self):
		"""The test data itself is valid AUTOSAR that AutoMAT loads without issue, so every later finding comes from the editor."""
		self.assertTrue(self.out['data_schema_valid'])
		self.assertEqual(self.out['load_issues'], [])

	def test_offered_for_documentation_types_only(self):
		"""Every documentation type is offered, a list only inside a documentation block, a value array never; a missing
		single container is offered for creation, a further paragraph of a block is not."""
		self.assertEqual(self.out['offered'], dict({name: True for name in _TYPES}, chapter_list=False, value_array=False))
		self.assertEqual(self.out['offered_to_create'], {'longName': True, 'desc': True, 'introduction': True, 'usedLanguages': True, 'p': False})

	def test_toolbar_offers_the_markup_of_the_type(self):
		"""The toolbar offers the inline markup the type's text allows, nothing for plain text, and images only where a FIGURE fits."""
		entries = self.out['toolbar_entries']
		for name in ('longName', 'desc', 'p', 'label', 'itemLabel'):
			self.assertEqual(entries[name], ['E (emphasis)', 'SUB', 'SUP', 'TT (code)'], name)
		for name in ('usedLanguages', 'texMath'):
			self.assertEqual(entries[name], [], name)
		for name in ('introduction', 'list', 'item', 'item_only_list', 'annotationText', 'topic'):
			self.assertEqual(entries[name], ['E (emphasis)', 'Insert Image', 'SUB', 'SUP', 'TT (code)'], name)

	def test_ok_without_edit_keeps_every_type_as_it_is(self):
		"""Opening the editor on any type and pressing OK keeps the content exactly and writes nothing."""
		for name in _TYPES:
			self.assertEqual(self.out['unchanged'][name], {'changed': False, 'same': True}, name)

	def test_typed_text_goes_into_the_markup_the_type_allows(self):
		"""A new paragraph becomes a BR where the text allows one, a newline in preserved plain text, a space in a long
		name, a P in a documentation block and an item in a list; typed text continues the formatting before it."""
		typed = self.out['typed']
		self.assertEqual(typed['longName'], f'<LONG-NAME><L-4 L="EN">{_LONG_NAME_EN} more line</SUB></L-4><L-4 L="DE">Langer Name</L-4></LONG-NAME>')
		self.assertEqual(typed['desc'], f'<DESC><L-2 L="EN">Overview with <TT>code</TT>, <E>emph</E>, H<SUB>2</SUB>O<BR/>second line, {_XREF}, <FT>formatted <E>text</E></FT> &amp; &lt;escaped&gt; <!-- a comment -->end more<BR/>line</L-2><L-2 L="DE">Uebersicht</L-2></DESC>')
		self.assertEqual(typed['usedLanguages'], '<USED-LANGUAGES><L-10 L="EN" xml:space="preserve">line one\n  line two\nthree</L-10><L-10 L="DE" xml:space="default">Deutsch</L-10></USED-LANGUAGES>')
		self.assertEqual(typed['p'], '<P><L-1 L="EN">First <E TYPE="ITALIC">paragraph more</E><BR/><E TYPE="ITALIC">line</E></L-1><L-1 L="DE">Erster Absatz</L-1></P>')
		self.assertEqual(typed['itemLabel'], '<ITEM-LABEL><L-2 L="EN">Label more</L-2></ITEM-LABEL>')
		self.assertEqual(typed['label'], '<LABEL><L-4 L="EN">Note label more line</L-4></LABEL>')
		self.assertEqual(typed['texMath'], '<TEX-MATH><L-10 L="EN" xml:space="preserve">x^2 + 1</L-10></TEX-MATH>')
		self.assertEqual(typed['annotationText'], '<ANNOTATION-TEXT><P><L-1 L="EN">Annotation text</L-1></P><P><L-1 L="EN">new para</L-1></P></ANNOTATION-TEXT>')
		self.assertEqual(typed['topic'], '<MSR-QUERY-RESULT-P-1><P><L-1 L="EN">Topic text</L-1></P><TABLE><TGROUP COLS="1"><TBODY><ROW><ENTRY><P><L-1 L="EN">cell</L-1></P></ENTRY></ROW></TBODY></TGROUP></TABLE><P><L-1 L="EN">new para</L-1></P></MSR-QUERY-RESULT-P-1>')
		self.assertEqual(typed['item'], '<ITEM><P><L-1 L="EN">item b</L-1></P><LIST><ITEM><P><L-1 L="EN">nested</L-1></P></ITEM><ITEM><P><L-1 L="EN">after nested</L-1></P></ITEM></LIST></ITEM>')
		self.assertEqual(typed['list'], '<LIST TYPE="NUMBER"><ITEM><P><L-1 L="EN">item a</L-1><L-1 L="DE">Punkt a</L-1></P><P><L-1 L="EN">more of a</L-1></P></ITEM>'
			'<ITEM><P><L-1 L="EN">item b</L-1></P></ITEM><ITEM><P><L-1 L="EN">inserted item</L-1></P><LIST><ITEM><P><L-1 L="EN">nested</L-1></P></ITEM><ITEM><P><L-1 L="EN">after nested</L-1></P></ITEM></LIST></ITEM>'
			'<ITEM><LIST TYPE="NUMBER"><ITEM><P><L-1 L="EN">only nested</L-1></P></ITEM></LIST></ITEM></LIST>')

	def test_edit_in_one_language_keeps_the_others(self):
		"""The language box switches the language edited; a paragraph keeps its other languages when its text is edited,
		split, merged or has a paragraph inserted before it, and a removed paragraph keeps what other languages hold."""
		lang = self.out['languages']
		self.assertEqual(lang['longName'], f'<LONG-NAME><L-4 L="EN">{_LONG_NAME_EN} more line en</SUB></L-4><L-4 L="DE">Langer Name de</L-4></LONG-NAME>')
		self.assertTrue(lang['desc'].endswith('<L-2 L="DE">Uebersicht de</L-2></DESC>'))
		en, de = 'EN', 'DE'
		first, second, german = [[en, 'First paragraph more moreline'], [de, 'Erster Absatz']], [[en, 'Second paragraph'], [de, 'Zweiter Absatz']], [[de, 'Nur deutsch']]
		self.assertEqual(lang['intro_before'], [[[en, 'First paragraph moreline'], [de, 'Erster Absatz']], second, german])
		self.assertEqual(lang['edited'], [first, second, german])
		self.assertEqual(lang['inserted_before'], [first, [[en, 'Inserted']], second, german])
		self.assertEqual(lang['split'], [[[en, 'First paragraph'], [de, 'Erster Absatz']], [[en, 'more moreline']], [[en, 'Inserted']], second, german])
		self.assertEqual(lang['merged'][2], [[en, 'InsertedSecond paragraph'], [de, 'Zweiter Absatz']])
		self.assertEqual(lang['removed'][2:], [[[de, 'Zweiter Absatz']], german])
		self.assertEqual(lang['verbatims'], ['<VERBATIM><L-5 L="EN" xml:space="preserve">  code<BR/>x <TT>t</TT>\n    indented</L-5><L-5 L="DE" xml:space="preserve">Kode de</L-5></VERBATIM>',
			'<VERBATIM><L-5 L="EN" xml:space="preserve">second verbatim</L-5></VERBATIM>'])
		self.assertEqual(lang['fr'], [['FR', 'bonjour']])
		self.assertEqual(lang['list'], self.out['typed']['list'])

	def test_paste_keeps_all_text_in_markup_the_target_allows(self):
		"""Pasted into a long name a documentation block becomes text, into an overview paragraph or a paragraph text with
		line breaks, into preserved plain text lines; inline markup and an XREF stay where the target allows them, a
		list stays a list in a documentation block, list or item, and every other block of the source too."""
		paste = self.out['paste']
		self.assertEqual(paste['introduction>longName'], '<LONG-NAME><L-4 L="EN">First <E TYPE="ITALIC">paragraph more more line</E> item a more of a item b inserted item nested after nested only nested code x <TT>t</TT> indented second verbatim Note text x^2 + 1 Label more</L-4></LONG-NAME>')
		self.assertEqual(paste['introduction>usedLanguages'], '<USED-LANGUAGES><L-10 L="EN" xml:space="preserve">First paragraph\nmore more\nline\n\n\nitem a\nmore of a\nitem b\ninserted item\nnested\nafter nested\nonly nested\n  code\nx t\n    indented\nsecond verbatim\nNote text\nx^2 + 1\nLabel more\n</L-10></USED-LANGUAGES>')
		self.assertEqual(paste['introduction>item'], self.out['paste']['introduction>introduction'].replace('INTRODUCTION', 'ITEM'))
		for kept in ('<VERBATIM>', '<NOTE NOTE-TYPE="HINT">', '<FORMULA>', '<SHORT-LABEL>pic.png</SHORT-LABEL>', '<SHORT-LABEL>missing.png</SHORT-LABEL>', '<LABELED-LIST>'):
			self.assertIn(kept, paste['introduction>introduction'])
		self.assertEqual(paste['desc>longName'], '<LONG-NAME><L-4 L="EN">Overview with <TT>code</TT>, <E>emph</E>, H<SUB>2</SUB>O second line, link, formatted text &amp; &lt;escaped&gt; <!-- a comment -->end more line</L-4></LONG-NAME>')
		self.assertEqual(paste['desc>p'], f'<P><L-1 L="EN">Overview with <TT>code</TT>, <E>emph</E>, H<SUB>2</SUB>O<BR/>second line, {_XREF}, <FT>formatted <E>text</E></FT> &amp; &lt;escaped&gt; <!-- a comment -->end more<BR/>line</L-1></P>')
		self.assertEqual(paste['desc>introduction'], paste['desc>p'].replace('<P>', '<INTRODUCTION><P>').replace('</P>', '</P></INTRODUCTION>'))
		self.assertEqual(paste['longName>usedLanguages'], '<USED-LANGUAGES><L-10 L="EN" xml:space="preserve">Long bold name, it, plain, red, mono, ett, tag, index, x2, xi more line en</L-10></USED-LANGUAGES>')
		self.assertEqual(paste['longName>desc'], self.out['toolbar']['cleared'].replace('LONG-NAME', 'DESC').replace('L-4', 'L-2').replace('<L-2 L="DE">Langer Name de</L-2>', ''))
		self.assertEqual(paste['list>desc'], '<DESC><L-2 L="EN">item a<BR/>more of a<BR/>item b<BR/>inserted item<BR/>nested<BR/>after nested<BR/>only nested</L-2></DESC>')
		self.assertEqual(paste['list>introduction'], '<INTRODUCTION>' + self.out['languages']['list'].replace('<L-1 L="DE">Punkt a</L-1>', '').replace('<LIST>', '<LIST TYPE="UNNUMBER">') + '</INTRODUCTION>')

	def test_created_container_is_valid_for_its_type(self):
		"""A not-yet-existing long name, description, introduction or plain text is created on OK with its content;
		Cancel, and OK without content, create nothing."""
		created = self.out['created']
		self.assertEqual(created['longName'], '<LONG-NAME><L-4 L="EN">Hello world</L-4></LONG-NAME>')
		self.assertEqual(created['desc'], '<DESC><L-2 L="EN">Hello<BR/>world</L-2></DESC>')
		self.assertEqual(created['introduction'], '<INTRODUCTION><P><L-1 L="EN">Hello</L-1></P><P><L-1 L="EN">world</L-1></P></INTRODUCTION>')
		self.assertEqual(created['usedLanguages'], '<USED-LANGUAGES><L-10 L="EN" xml:space="default">English</L-10></USED-LANGUAGES>')
		self.assertEqual(created['cancel'], [False, False])
		self.assertEqual(created['ok_without_content'], [False, False])

	def test_arxml_view_edits_all_languages_and_refuses_invalid_content(self):
		"""Text edited in the ARXML view is written, a new language included; content its schema does not allow, or that
		does not parse, is refused with a message and nothing is written."""
		xml = self.out['xml_view']
		self.assertEqual(xml['edited'], '<LABEL><L-4 L="EN">Note <E>label</E> more line</L-4><L-4 L="DE">Etikett</L-4></LABEL>')
		self.assertEqual(xml['invalid'], [False, ['LABEL/L-4: P is not allowed here'], True])
		self.assertEqual(xml['broken'], [False, 1, True])

	def test_toolbar_sets_and_clears_markup(self):
		"""E on a selection makes it an E; E or TT pressed on and off removes an element that carries attributes."""
		self.assertEqual(self.out['toolbar']['emphasis_on'], '<DESC><L-2 L="EN"><E>Target</E> desc</L-2></DESC>')
		self.assertEqual(self.out['toolbar']['cleared'], f'<LONG-NAME><L-4 L="EN">{_LONG_NAME_EN} more line en</SUB></L-4><L-4 L="DE">Langer Name de</L-4></LONG-NAME>'
			.replace('<E TYPE="ITALIC">it</E>', 'it').replace('<TT TYPE="SGMLTAG">tag</TT>', 'tag'))

	def test_inserted_image_becomes_a_figure_next_to_the_file(self):
		"""An image inserted in a documentation block is written as a FIGURE and its file copied next to the ARXML file."""
		self.assertEqual(self.out['figure'][0], '<ANNOTATION-TEXT><P><L-1 L="EN">Annotation text</L-1></P><P><L-1 L="EN">new para</L-1></P><FIGURE><L-GRAPHIC L="EN"><GRAPHIC><SHORT-LABEL>new.png</SHORT-LABEL><CATEGORY>IMG</CATEGORY></GRAPHIC></L-GRAPHIC></FIGURE></ANNOTATION-TEXT>')
		self.assertTrue(self.out['figure'][1])

	def test_written_content_is_valid_and_reads_back(self):
		"""After every edit the saved file is valid AUTOSAR, loads without issue and reads back as written."""
		self.assertEqual(self.out['schema_errors'], [])
		self.assertEqual(self.out['reload_issues'], [])
		self.assertEqual(self.out['reread_differs'], [])


if __name__ == '__main__':
	unittest.main()
