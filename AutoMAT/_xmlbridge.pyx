# This file is part of the AutoMAT distribution (https://github.com/mahomaho/AUTOSAR-AutoMAT).
# Copyright (c) 2026 Mattias Holmqvist.
#
# AutoMAT is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.

# distutils: language = c++
# cython: language_level=3, boundscheck=False, wraparound=False

"""Bridge between AutoMAT and a vendored pugixml.

`Node` is the lxml-style handle over a pugixml node; `XmlBase` is the
AUTOSAR model-container base (compact `void*` storage, never an xml node
itself — it exposes `node()` / `nodes()`); `Doc` owns the parsed
`xml_document` for a file and keeps the whole tree alive (it is what
`files.File._root` stores). Reads, mutations, serialisation and fragment
parsing are all implemented — it is a full backend, not read-only.

pugixml is namespace-agnostic — it returns the literal element name. As
AUTOSAR uses a single default namespace (no prefixes), `name()` IS the
local name and we synthesise the `{http://autosar.org/schema/r4.0}` Clark
prefix at the boundary (`tag`) and assume that namespace for the
`*_local` searches. pugixml has no per-node source-file URL (kept in a
doc->url registry here) and no source line numbers, so `sourceline`
counts newlines up to the node's byte offset over the retained parse
buffer.

pugixml is vendored under `AutoMAT/_pugixml/` (header + amalgamated
source); setup.py compiles `pugixml.cpp` into this C++ extension.
"""

cimport cython
from libcpp.string cimport string
from libc.stdint cimport uintptr_t
from cpython.bytearray cimport PyByteArray_AsString, PyByteArray_GET_SIZE
from cpython.ref cimport PyObject

cdef extern from "pugixml.hpp" namespace "pugi":
    cdef cppclass xml_node_struct
    cdef cppclass xml_attribute_struct

    ctypedef enum xml_node_type:
        node_null
        node_document
        node_element
        node_pcdata
        node_cdata
        node_comment
        node_pi
        node_declaration
        node_doctype

    ctypedef enum xml_parse_status:
        status_ok

    cdef cppclass xml_attribute:
        xml_attribute()
        const char* name()
        const char* value()
        xml_attribute next_attribute()
        bint empty()
        bint set_value(const char* rhs)
        bint set_name(const char* rhs)

    cdef cppclass xml_parse_result:
        xml_parse_status status

    cdef cppclass xml_node:
        xml_node()
        xml_node(xml_node_struct* p)
        const char* name()
        const char* value()
        const char* child_value()
        const char* child_value(const char* name)
        xml_node_type type()
        xml_node first_child()
        xml_node next_sibling()
        xml_node previous_sibling()
        xml_node parent()
        xml_node root()
        xml_node child(const char* name)
        xml_attribute first_attribute()
        xml_attribute attribute(const char* name)
        xml_node append_child(xml_node_type type)
        xml_node prepend_child(xml_node_type type)
        xml_node insert_child_after(xml_node_type type, xml_node node)
        xml_node append_copy(xml_node proto)
        xml_node append_move(xml_node moved)
        xml_node insert_copy_before(xml_node proto, xml_node node)
        xml_node insert_move_before(xml_node moved, xml_node node)
        xml_attribute append_attribute(const char* name)
        bint remove_attribute(const char* name)
        bint set_name(const char* rhs)
        bint set_value(const char* rhs)
        bint remove_child(xml_node n)
        Py_ssize_t offset_debug()
        bint set_offset_debug(Py_ssize_t offset)
        xml_node_struct* internal_object()
        bint empty()

    cdef cppclass xml_document(xml_node):
        xml_document()
        xml_parse_result load_file(const char* path, unsigned int options)
        xml_parse_result load_buffer(const void* contents, size_t size, unsigned int options)
        xml_parse_result load_buffer_inplace(void* contents, size_t size, unsigned int options)
        xml_node document_element()

    unsigned int parse_default
    unsigned int parse_comments

cdef extern from "pugi_helpers.hpp" namespace "automat_pugi":
    string node_to_string(xml_node node, bint raw)
    string doc_to_string(xml_document* doc)
    cdef cppclass TagCache:
        TagCache()
        PyObject* get(const char* name, PyObject* prefix) except NULL
    bint is_plain_number(const char* s)

cdef extern from "Python.h":
    # Decode a NUL-terminated UTF-8 C string straight to `str` in one
    # allocation — pugixml stores UTF-8, so this avoids the throwaway
    # intermediate `bytes` object that `(<bytes>p).decode('utf-8')` makes
    # on every tag / text / attribute read during the model mount.
    str PyUnicode_FromString(const char* u)

# The AUTOSAR schema namespace — constant across all r4.0 releases.
# pugixml does not resolve namespaces; we assume every element lives in
# this one (true for AUTOSAR ARXML) and synthesise the Clark prefix.
cdef str _AUTOSAR_NS_CLARK = '{http://autosar.org/schema/r4.0}'
cdef TagCache* _tags = new TagCache()

# doc-root-pointer (uintptr_t) -> source file URL. pugixml has no per-doc
# URL field, so `Doc` registers its file path here and `Node.base`
# resolves it by walking to the owning document node.
cdef dict _doc_urls = {}

# doc-root-pointer (uintptr_t) -> the `bytearray` the document was parsed
# from (in place). pugixml stores node names/values as zero-copy pointers
# into this buffer, so it must stay alive for the document's lifetime;
# keeping it also lets `sourceline` count newlines up to a node's byte
# offset (pugixml records byte offsets, not line numbers) at no extra RAM
# cost — this is the buffer pugixml would otherwise hold internally.
cdef dict _doc_bufs = {}

cdef inline Node _node_from(xml_node n):
    """A `Node` over a pugixml handle, or None when the handle is null."""
    cdef Node out
    if n.empty():
        return None
    out = Node.__new__(Node)
    out._c_node = <void*>n.internal_object()
    return out

cdef inline int _line_of(xml_node n):
    """1-based source line of `n`, by counting newlines in the parsed
    buffer up to the node's byte offset (pugixml records byte offsets, not
    lines). 0 when the offset or buffer is unavailable."""
    cdef Py_ssize_t off = n.offset_debug()
    if off < 0:
        return 0
    buf = _doc_bufs.get(<uintptr_t>n.root().internal_object())
    if buf is None:
        return 0
    return buf.count(b'\n', 0, off) + 1

# ===========================================================================
# `Node` — the canonical xml-node handle over a pugixml `xml_node_struct*`.
# ===========================================================================

@cython.final
cdef class Node:
    """Thin handle over a pugixml node. lxml-like API."""

    # --- Properties ---

    @property
    def text(self):
        """Element text — content before the first child element. Leading
        comments are skipped: `<V><!-- c -->5</V>` still reads '5'."""
        cdef xml_node n = xml_node(<xml_node_struct*>self._c_node)
        cdef xml_node first = n.first_child()
        while not first.empty() and first.type() == node_comment:
            first = first.next_sibling()
        if not first.empty() and (first.type() == node_pcdata or first.type() == node_cdata):
            return PyUnicode_FromString(first.value())
        return ''

    @property
    def tail(self):
        """Tail text — content between this element's end tag and the
        next sibling's start tag."""
        cdef xml_node n = xml_node(<xml_node_struct*>self._c_node)
        cdef xml_node nxt = n.next_sibling()
        if not nxt.empty() and (nxt.type() == node_pcdata or nxt.type() == node_cdata):
            return PyUnicode_FromString(nxt.value())
        return ''

    @property
    def tag(self):
        """Element tag in Clark notation `{namespace}localname` — the
        AUTOSAR namespace is assumed (pugixml stores only the local name)."""
        cdef xml_node n = xml_node(<xml_node_struct*>self._c_node)
        return <object>_tags.get(n.name(), <PyObject*>_AUTOSAR_NS_CLARK)

    @property
    def local_name(self):
        """Bare local element name (no namespace prefix). The AUTOSAR
        namespace is implicit; pass this (not `tag`) to `make_subelement`
        when cloning an existing element's name."""
        cdef xml_node n = xml_node(<xml_node_struct*>self._c_node)
        return PyUnicode_FromString(n.name())

    @property
    def base(self):
        """Source file URL — resolved from the doc->url registry."""
        return _doc_urls.get(<uintptr_t>((xml_node(<xml_node_struct*>self._c_node)).root().internal_object()), '')

    @property
    def sourceline(self):
        """1-based source line number, computed by counting newlines in the
        parsed buffer up to this node's byte offset. pugixml records a byte
        offset (`offset_debug()`), not a line; entity decoding may shift
        absolute offsets but never adds/removes newlines, so the count of
        '\\n' before the node is still its correct line. Returns 0 when the
        offset or buffer is unavailable."""
        return _line_of(xml_node(<xml_node_struct*>self._c_node))

    @property
    def offset(self):
        """Character offset pugixml recorded for this node in the buffer its file was parsed from, -1 when the node was not parsed from that buffer."""
        return xml_node(<xml_node_struct*>self._c_node).offset_debug()

    def set_offset(self, Py_ssize_t offset):
        """Make pugixml report `offset` for this node by re-pointing its name into the parse buffer, which must hold the same name at that offset."""
        cdef xml_node n = xml_node(<xml_node_struct*>self._c_node)
        cdef bytes name_b = n.name()
        buf = _doc_bufs.get(<uintptr_t>n.root().internal_object())
        # pugixml keeps no buffer size, so the name and its terminator are kept inside the buffer here
        if buf is None or offset < 0 or offset + len(name_b) >= len(buf) or not n.set_offset_debug(offset):
            raise ValueError(f'{self.tag} cannot take offset {offset}: the parse buffer does not hold its name there')

    # --- lxml-style conveniences (ExtractEditor reads nodes through these) ---

    @property
    def nsmap(self):
        return {None: "http://autosar.org/schema/r4.0"}

    @property
    def attrib(self):
        """Copy of the attributes as a dict; write through `set`."""
        return self.attrib_dict()

    def set(self, key, val):
        self.attr_set(key, str(val))

    def xpath(self, query):
        """Evaluate `query` with lxml on a serialised copy of this subtree; the result holds lxml elements, not bridge nodes."""
        from lxml import etree
        s = self.tostring()
        if isinstance(s, str):
            s = s.encode('utf-8')
        doc_xml = etree.fromstring(s)
        return doc_xml.xpath(query)

    # --- Attribute access ---

    cpdef attr_get(self, str name):
        """Value of attribute `name`, or None if absent."""
        cdef xml_node n = xml_node(<xml_node_struct*>self._c_node)
        cdef bytes name_b = name.encode('utf-8')
        cdef xml_attribute a = n.attribute(<const char*>name_b)
        if a.empty():
            return None
        return PyUnicode_FromString(a.value())

    cpdef attrib_dict(self):
        """Attribute snapshot as a plain dict (literal attribute names —
        pugixml does not separate namespaced attributes)."""
        cdef dict out = {}
        cdef xml_node n = xml_node(<xml_node_struct*>self._c_node)
        cdef xml_attribute a = n.first_attribute()
        while not a.empty():
            out[PyUnicode_FromString(a.name())] = PyUnicode_FromString(a.value())
            a = a.next_attribute()
        return out

    cpdef bint attribs_equal(self, Node other):
        """Whether two nodes have identical attribute sets."""
        return self.attrib_dict() == other.attrib_dict()

    # --- Tree navigation ---

    cpdef Node getparent(self):
        """Parent element, or None when root/detached."""
        cdef xml_node p = xml_node(<xml_node_struct*>self._c_node).parent()
        if p.empty() or p.type() != node_element:
            return None
        return _node_from(p)

    cpdef Py_ssize_t child_count(self):
        """Number of element-type children."""
        cdef Py_ssize_t cnt = 0
        cdef xml_node c = xml_node(<xml_node_struct*>self._c_node).first_child()
        while not c.empty():
            if c.type() == node_element:
                cnt += 1
            c = c.next_sibling()
        return cnt

    def iterchildren(self):
        """Yield Node for each element-type child."""
        cdef xml_node c = xml_node(<xml_node_struct*>self._c_node).first_child()
        cdef Node out
        while not c.empty():
            if c.type() == node_element:
                out = Node.__new__(Node)
                out._c_node = <void*>c.internal_object()
                yield out
            c = c.next_sibling()

    def iterchildren_all(self):
        """Yield `(Node, is_element)` for every child node in document
        order — elements plus non-element nodes (comments). Used by the
        save-time schema sort so comments can be kept anchored to the
        element that follows them instead of being invisible to the
        reorder."""
        cdef xml_node c = xml_node(<xml_node_struct*>self._c_node).first_child()
        cdef Node out
        while not c.empty():
            out = Node.__new__(Node)
            out._c_node = <void*>c.internal_object()
            yield out, c.type() == node_element
            c = c.next_sibling()

    def iterchildren_qname(self, str ns, str name):
        """Yield Node for each element-type child whose local name is
        `name` (the AUTOSAR namespace is assumed; `ns` is ignored)."""
        cdef bytes name_b = name.encode('utf-8')
        cdef const char* want = <const char*>name_b
        cdef xml_node c = xml_node(<xml_node_struct*>self._c_node).first_child()
        cdef Node out
        while not c.empty():
            if c.type() == node_element and _cstr_eq(c.name(), want):
                out = Node.__new__(Node)
                out._c_node = <void*>c.internal_object()
                yield out
            c = c.next_sibling()

    cpdef str findtext_by_qname(self, str ns, str name):
        """Text of the first child element with local name `name`, or ''
        (the AUTOSAR namespace is assumed)."""
        return self.findtext_local(name)

    cpdef Node find_local(self, str name):
        """First child element whose local name is `name`, or None."""
        cdef bytes name_b = name.encode('utf-8')
        cdef xml_node c = xml_node(<xml_node_struct*>self._c_node).child(<const char*>name_b)
        if c.empty():
            return None
        return _node_from(c)

    cpdef str findtext_local(self, str name):
        """Text of the first child element whose local name is `name`,
        or ''."""
        cdef xml_node n = xml_node(<xml_node_struct*>self._c_node)
        cdef bytes name_b = name.encode('utf-8')
        cdef const char* v = n.child_value(<const char*>name_b)
        if v != NULL and v[0] != 0:
            return PyUnicode_FromString(v)
        return ''

    cpdef str inner_text(self):
        """Concatenated text of this element and all descendants —
        equivalent to `''.join(xml.itertext())`."""
        cdef list parts = []
        _collect_text(xml_node(<xml_node_struct*>self._c_node), parts)
        return ''.join(parts)

    # --- Serialisation (read-only; used by the cross-file merge check) ---

    cpdef bytes tostring(self):
        """Serialise this element and its subtree as compact bytes.

        pugixml never carries an inherited `xmlns` on an inner element (a
        namespace is just an attribute on the root), so two parsed
        contributions of the same element serialise identically with no
        normalisation — exactly what the mixed-string cross-file merge
        equality check needs."""
        cdef string s = node_to_string(xml_node(<xml_node_struct*>self._c_node), True)
        return <bytes>s.c_str()[:s.size()]

    # --- Mutation: text / attributes ---

    cpdef set_text(self, value):
        """Set element text — the content before the first child element.
        Drops an existing leading PCDATA child and prepends a new one."""
        cdef xml_node n = xml_node(<xml_node_struct*>self._c_node)
        cdef xml_node first = n.first_child()
        cdef xml_node t
        cdef bytes v
        if not first.empty() and (first.type() == node_pcdata or first.type() == node_cdata):
            n.remove_child(first)
        if value:
            v = value.encode('utf-8')
            t = n.prepend_child(node_pcdata)
            t.set_value(<const char*>v)

    cpdef set_tail(self, value):
        """Set tail text — the content after this element's end tag, before
        the next sibling. Drops an existing next-sibling PCDATA and inserts
        a new one right after this element."""
        cdef xml_node n = xml_node(<xml_node_struct*>self._c_node)
        cdef xml_node parent = n.parent()
        cdef xml_node nxt = n.next_sibling()
        cdef xml_node t
        cdef bytes v
        if not nxt.empty() and (nxt.type() == node_pcdata or nxt.type() == node_cdata):
            parent.remove_child(nxt)
        if value:
            v = value.encode('utf-8')
            t = parent.insert_child_after(node_pcdata, n)
            t.set_value(<const char*>v)

    cpdef attr_set(self, str name, str value):
        """Set attribute `name` = `value` (creating it if absent)."""
        cdef xml_node n = xml_node(<xml_node_struct*>self._c_node)
        cdef bytes name_b = name.encode('utf-8')
        cdef bytes value_b = value.encode('utf-8')
        cdef xml_attribute a = n.attribute(<const char*>name_b)
        if a.empty():
            a = n.append_attribute(<const char*>name_b)
        a.set_value(<const char*>value_b)

    cpdef attr_del(self, str name):
        """Remove attribute `name`, when present."""
        cdef xml_node n = xml_node(<xml_node_struct*>self._c_node)
        cdef bytes name_b = name.encode('utf-8')
        n.remove_attribute(<const char*>name_b)

    # --- Mutation: creation / tree-shape ---

    cpdef Node make_subelement(self, str tag, dict attribs=None):
        """Create a child element with bare local name `tag` and optional
        non-namespaced attribs; return a Node for it. Everything lives in the
        document's default AUTOSAR namespace (declared once on the root), so
        `tag` carries no Clark `{ns}` prefix -- pass a bare local name (or
        `Node.local_name` when cloning an existing element)."""
        cdef xml_node n = xml_node(<xml_node_struct*>self._c_node)
        cdef xml_node child = n.append_child(node_element)
        cdef bytes local_b = tag.encode('utf-8')
        child.set_name(<const char*>local_b)
        cdef Node out = _node_from(child)
        if attribs:
            for k, v in attribs.items():
                if not k.startswith('{'):
                    out.attr_set(k, v)
        return out

    cpdef Node make_subelement_local(self, str name, dict attribs=None):
        """Alias for `make_subelement` -- both take a bare local name now (the
        AUTOSAR namespace is implicit). Retained for existing callers."""
        return self.make_subelement(name, attribs)

    cpdef append_child(self, Node child):
        """Append `child` as this element's last child. A same-document
        child is moved; a cross-document child is deep-copied and `child`
        is repointed at the attached copy (mirroring lxml's move-on-append)
        so callers that keep using `child` see the node that actually lives
        in the tree."""
        cdef xml_node parent = xml_node(<xml_node_struct*>self._c_node)
        cdef xml_node c = xml_node(<xml_node_struct*>child._c_node)
        cdef xml_node res
        if c.root().internal_object() == parent.root().internal_object():
            parent.append_move(c)
        else:
            res = parent.append_copy(c)
            child._c_node = <void*>res.internal_object()

    cpdef remove_from_parent(self):
        """Detach this element from its parent. pugixml's `remove_child`
        frees the node (it is not a pure unlink), so this handle (and any
        other pointing at the same node) becomes invalid afterwards — the
        load-time callers (delete-on-conflict, dropping unknown elements)
        read `getparent()`/`base` first and never touch the node again."""
        cdef xml_node n = xml_node(<xml_node_struct*>self._c_node)
        cdef xml_node p = n.parent()
        if not p.empty():
            p.remove_child(n)
        self._c_node = NULL

    cpdef Node clone_subtree(self):
        """Return a second handle to this node, to be attached elsewhere
        via `append_child` / `addprevious`. pugixml has no detached node;
        instead the attach step deep-copies cross-document (every caller
        attaches into a *different* document) and repoints the returned
        handle at the copy, leaving this original untouched — the same net
        effect as an explicit copy-then-attach."""
        cdef Node out = Node.__new__(Node)
        out._c_node = self._c_node
        return out

    cpdef addprevious(self, Node other):
        """Insert `other` immediately before this element. Same-document
        nodes move; cross-document nodes are copied and `other` repointed
        at the copy (see `append_child`)."""
        cdef xml_node n = xml_node(<xml_node_struct*>self._c_node)
        cdef xml_node o = xml_node(<xml_node_struct*>other._c_node)
        cdef xml_node parent = n.parent()
        cdef xml_node res
        if o.root().internal_object() == n.root().internal_object():
            parent.insert_move_before(o, n)
        else:
            res = parent.insert_copy_before(o, n)
            other._c_node = <void*>res.internal_object()

    cpdef replace_children_with(self, Node other):
        """Replace this element's whole content with copies of `other`'s children.
        Every existing child is dropped -- elements AND the PCDATA text/tail nodes
        between them -- then `other`'s children (leading text + elements + their
        tails, in order) are copied in. Used to graft a parsed mixed-content
        fragment onto a model element; the caller need not clear text first."""
        cdef xml_node n = xml_node(<xml_node_struct*>self._c_node)
        cdef xml_node o = xml_node(<xml_node_struct*>other._c_node)
        cdef xml_node c = n.first_child()
        cdef xml_node nxt
        # Remove every existing child (elements and PCDATA). Leaving the inter-element
        # PCDATA would strand the old tails ("... </E> and <SUB> ...") in the result.
        while not c.empty():
            nxt = c.next_sibling()
            n.remove_child(c)
            c = nxt
        # Copy `other`'s children in document order (text + elements + tails).
        c = o.first_child()
        while not c.empty():
            n.append_copy(c)
            c = c.next_sibling()

def element_children(Node parent not None):
    """`(tags, nodes)`: the element children of `parent` in document order
    and their Clark tags. One call per container replaces a generator step
    plus a `tag` read per child during the model mount."""
    cdef list tags = []
    cdef list nodes = []
    cdef xml_node c = xml_node(<xml_node_struct*>parent._c_node).first_child()
    cdef Node out
    while not c.empty():
        if c.type() == node_element:
            tags.append(<object>_tags.get(c.name(), <PyObject*>_AUTOSAR_NS_CLARK))
            out = Node.__new__(Node)
            out._c_node = <void*>c.internal_object()
            nodes.append(out)
        c = c.next_sibling()
    return tags, nodes


def plain_number_children(Node parent not None):
    """True when every element child is a `V` whose text is a plain number
    literal (see `is_plain_number`), so a value array of them is certain
    to convert. False means the content needs the full conversion check."""
    cdef xml_node c = xml_node(<xml_node_struct*>parent._c_node).first_child()
    cdef xml_node t
    while not c.empty():
        if c.type() == node_element:
            if c.name()[0] != b'V' or c.name()[1] != 0:
                return False
            # Same text as `Node.text`: the first non-comment child, when it is character data
            t = c.first_child()
            while not t.empty() and t.type() == node_comment:
                t = t.next_sibling()
            if t.empty() or (t.type() != node_pcdata and t.type() != node_cdata):
                return False
            if not is_plain_number(t.value()):
                return False
        c = c.next_sibling()
    return True

# ===========================================================================
# `Doc` — owns a heap `pugi::xml_document*`; frees it on GC. The model
# holds raw `xml_node_struct*`s inside it, so the Doc must outlive the
# model's use (teardown order in files.py).
# ===========================================================================

@cython.final
cdef class Doc:
    """Owns a `pugi::xml_document*`. `root()` returns the document root."""

    def __cinit__(self):
        self._c_doc = NULL

    def __dealloc__(self):
        cdef xml_document* d
        cdef uintptr_t key
        if self._c_doc != NULL:
            d = <xml_document*>self._c_doc
            key = <uintptr_t>d.internal_object()
            # Free the document FIRST (pugixml releases its node pages; it
            # never owns the inplace buffer), THEN drop the buffer/url.
            del d
            self._c_doc = NULL
            try:
                _doc_urls.pop(key, None)
                _doc_bufs.pop(key, None)
            except Exception:
                pass

    cpdef Node root(self):
        """Document root element as a Node, or None when empty."""
        cdef xml_document* d
        cdef xml_node r
        if self._c_doc == NULL:
            return None
        d = <xml_document*>self._c_doc
        r = d.document_element()
        return _node_from(r)

    @property
    def url(self):
        if self._c_doc == NULL:
            return ''
        cdef xml_document* d = <xml_document*>self._c_doc
        return _doc_urls.get(<uintptr_t>d.internal_object(), '')

    @url.setter
    def url(self, str value):
        cdef xml_document* d
        if self._c_doc != NULL:
            d = <xml_document*>self._c_doc
            _doc_urls[<uintptr_t>d.internal_object()] = value

    def set_url(self, str url):
        self.url = url

    cpdef bytes serialize(self):
        """Serialise the whole document as indented UTF-8 bytes (with an
        XML declaration). Used by the save path."""
        if self._c_doc == NULL:
            return b''
        cdef string s = doc_to_string(<xml_document*>self._c_doc)
        cdef bytes out = <bytes>s.c_str()[:s.size()]
        # pugixml emits a bare `<?xml version="1.0"?>` (its `encoding`
        # argument controls the output byte encoding, not the declaration
        # text); add the explicit `encoding="UTF-8"` so the output matches
        # the historic save byte format.
        if out.startswith(b'<?xml version="1.0"?>'):
            out = b'<?xml version="1.0" encoding="UTF-8"?>' + out[len(b'<?xml version="1.0"?>'):]
        return out

cdef Doc _doc_owning(xml_document* doc, str url, object buf):
    """Wrap a heap xml_document in a Doc and register its url + inplace
    buffer (keyed by the document node pointer)."""
    cdef Doc d = Doc.__new__(Doc)
    d._c_doc = <void*>doc
    cdef uintptr_t key = <uintptr_t>doc.internal_object()
    if url is not None:
        _doc_urls[key] = url
    if buf is not None:
        _doc_bufs[key] = buf
    return d

def parse_file(path):
    """Parse an ARXML file into a `Doc`. Raises ValueError on read/parse
    failure.

    The file is read through Python's `open()` into a `bytearray` and
    parsed in place. Python opens the path (not MSVC's `fopen`, which
    treats a byte path as ANSI and can't find files whose name has
    characters outside the active code page). The document keeps
    zero-copy pointers into that buffer, so it is retained (registered on
    the Doc) for the document's lifetime and reused by `sourceline` for
    newline counting."""
    cdef str spath = str(path)
    cdef bytearray buf
    try:
        with open(spath, 'rb') as f:
            buf = bytearray(f.read())
    except OSError as e:
        raise ValueError(f"could not read {path!r}: {e}")
    cdef char* dst = PyByteArray_AsString(buf)
    cdef Py_ssize_t size = PyByteArray_GET_SIZE(buf)
    cdef xml_document* doc = new xml_document()
    # parse_comments: keep comment nodes so a modify+save round-trip
    # preserves them (the model walk skips non-element nodes).
    cdef xml_parse_result res = doc.load_buffer_inplace(<void*>dst, size, parse_default | parse_comments)
    if res.status != status_ok:
        del doc
        raise ValueError(f"could not parse {path!r}")
    return _doc_owning(doc, spath, buf)

def parse_fragment(bytes xml_bytes, base_url=None):
    """Parse an XML byte string into a `Doc` (used by edit.py to ingest
    user-supplied mixed-content fragments). Parsed in place over a
    retained bytearray, like `parse_file`."""
    cdef xml_document* doc = new xml_document()
    cdef bytearray buf = bytearray(xml_bytes)
    cdef char* bp = PyByteArray_AsString(buf)
    cdef Py_ssize_t blen = PyByteArray_GET_SIZE(buf)
    cdef xml_parse_result res = doc.load_buffer_inplace(<void*>bp, blen, parse_default | parse_comments)
    if res.status != status_ok:
        del doc
        raise ValueError("could not parse XML fragment")
    return _doc_owning(doc, None if base_url is None else str(base_url), buf)

def make_doc_with_root(str tag, dict attribs, dict nsmap, base_url=None):
    """Create a fresh document whose root is `tag` (Clark notation) with
    the given namespace map and attributes. Used by the load path's
    parse-failure fallback to build an empty-root stub."""
    cdef str ns_uri, local
    if tag and tag[0] == '{':
        ns_uri, _, local = tag[1:].partition('}')
    else:
        ns_uri, local = '', tag
    cdef xml_document* doc = new xml_document()
    cdef xml_node root = doc.append_child(node_element)
    cdef bytes local_b = local.encode('utf-8')
    root.set_name(<const char*>local_b)
    # Namespace declarations become plain attributes (pugixml model).
    cdef bytes aname_b, aval_b
    cdef xml_attribute a
    cdef dict uri_to_prefix = {}
    for prefix, uri in (nsmap or {}).items():
        if prefix is None:
            aname_b = b'xmlns'
        else:
            aname_b = ('xmlns:' + prefix).encode('utf-8')
            uri_to_prefix[uri] = prefix
        aval_b = uri.encode('utf-8')
        a = root.append_attribute(<const char*>aname_b)
        a.set_value(<const char*>aval_b)
    # Attributes: Clark `{ns}name` keys map back to `prefix:name`.
    cdef str akey, ans_uri, alocal
    for akey, aval in (attribs or {}).items():
        if akey and akey[0] == '{':
            ans_uri, _, alocal = akey[1:].partition('}')
            prefix = uri_to_prefix.get(ans_uri)
            aname_b = ((prefix + ':' + alocal) if prefix else alocal).encode('utf-8')
        else:
            aname_b = akey.encode('utf-8')
        aval_b = aval.encode('utf-8')
        a = root.append_attribute(<const char*>aname_b)
        a.set_value(<const char*>aval_b)
    return _doc_owning(doc, None if base_url is None else str(base_url), None)

# ===========================================================================
# `XmlBase` — the AUTOSAR model-container base. Compact `void*` storage of
# one (or, when split across files, several) `xml_node_struct*`.
# ===========================================================================

cdef class XmlBase:
    """Cdef base inherited by every AUTOSAR model container. NOT an xml
    node — compact pointer storage only. `_c_node` is the first-file
    contributor; `_extras` holds additional contributors (multi-file
    split) as `xml_node_struct*` ints. Node behaviour is reached via
    `node()` / `nodes()`. The backing `xml_document` is kept alive by
    `files.File._root` (a `Doc`)."""

    cpdef Node _node(self):
        """`Node` over the primary contributor, or None."""
        cdef Node out
        if self._c_node == NULL:
            return None
        out = Node.__new__(Node)
        out._c_node = self._c_node
        return out

    # A single model container behaves as a 1-element array. These slots are
    # defined on the cdef anchor (not just on `complexbase.ContainerBase`)
    # because a @cython.cclass does NOT inherit a pure-Python base's
    # `__getitem__`/`__len__`/`__iter__` C-slots through the MRO -- only the
    # cdef base's slots propagate. The subscript logic itself lives on
    # `ContainerBase._subscript`, reached via the normal instance MRO.
    def __getitem__(self, key):
        return self._subscript(key)

    def __len__(self):
        return 1

    def __iter__(self):
        return iter((self,))

    def __bool__(self):
        return True

    def _text(self):
        """Text content of the primary contributor ('' if the element has
        no text, None if there is no backing node). Read element text
        through this method -- callers must not reach through `_node()` to
        a `Node` for text."""
        cdef xml_node n
        cdef xml_node first
        if self._c_node == NULL:
            return None
        n = xml_node(<xml_node_struct*>self._c_node)
        first = n.first_child()
        if not first.empty() and (first.type() == node_pcdata or first.type() == node_cdata):
            return PyUnicode_FromString(first.value())
        return ''

    def _nodes(self):
        """Yield a `Node` for each chain contributor (primary first)."""
        cdef Node out
        cdef uintptr_t ptr
        if self._c_node == NULL:
            return
        out = Node.__new__(Node)
        out._c_node = self._c_node
        yield out
        if self._extras is None:
            return
        for ptr_obj in self._extras:
            ptr = ptr_obj
            out = Node.__new__(Node)
            out._c_node = <void*>ptr
            yield out

    def files(self):
        """Yield the source file URL for each chain contributor."""
        cdef uintptr_t ptr
        if self._c_node == NULL:
            return
        yield _doc_urls.get(<uintptr_t>((xml_node(<xml_node_struct*>self._c_node)).root().internal_object()), '')
        if self._extras is None:
            return
        for ptr_obj in self._extras:
            ptr = ptr_obj
            yield _doc_urls.get(<uintptr_t>((xml_node(<xml_node_struct*><void*>ptr)).root().internal_object()), '')

    def file_lines(self):
        """Yield `(file_url, sourceline)` for each chain contributor."""
        cdef uintptr_t ptr
        cdef xml_node w
        if self._c_node == NULL:
            return
        w = xml_node(<xml_node_struct*>self._c_node)
        yield _doc_urls.get(<uintptr_t>((w).root().internal_object()), ''), _line_of(w)
        if self._extras is None:
            return
        for ptr_obj in self._extras:
            ptr = ptr_obj
            w = xml_node(<xml_node_struct*><void*>ptr)
            yield _doc_urls.get(<uintptr_t>((w).root().internal_object()), ''), _line_of(w)

    # --- Storage shims ---

    cpdef _set_xml(self, val):
        """Replace this container's xml backing. `val` may be None, a
        `Node`, an `XmlBase`, or a list of those (multi-file split)."""
        if val is None:
            self._c_node = NULL
            self._extras = None
            return
        if isinstance(val, list):
            if not val:
                self._c_node = NULL
                self._extras = None
                return
            self._c_node = _c_node_of(val[0])
            self._extras = None
            for v in val[1:]:
                self._xmlappend(v)
            return
        self._c_node = _c_node_of(val)
        self._extras = None

    cpdef _xmlcount(self):
        if self._c_node == NULL:
            return 0
        if self._extras is None:
            return 1
        return 1 + len(<list>self._extras)

    cpdef _xmlappend(self, xml):
        cdef void* c = _c_node_of(xml)
        if self._c_node == NULL:
            self._c_node = c
            return
        if self._extras is None:
            self._extras = []
        (<list>self._extras).append(<uintptr_t>c)

    cpdef _xml_is_set(self):
        return self._c_node != NULL

    cpdef _xml_clear(self):
        self._c_node = NULL
        self._extras = None

cdef class MixedXmlBase(XmlBase):
    pass

cdef void* _c_node_of(object x) except? NULL:
    """Extract the raw node pointer from a `Node` or an `XmlBase`."""
    cdef Node n
    cdef XmlBase h
    if isinstance(x, Node):
        n = <Node>x
        return n._c_node
    h = <XmlBase>x
    return h._c_node

# ---------------------------------------------------------------------------
# Internal helpers.
# ---------------------------------------------------------------------------

cdef inline bint _cstr_eq(const char* a, const char* b):
    cdef Py_ssize_t i = 0
    if a == NULL or b == NULL:
        return a == b
    while a[i] != 0:
        if a[i] != b[i]:
            return False
        i += 1
    return b[i] == 0

cdef void _collect_text(xml_node node, list out):
    cdef xml_node c = node.first_child()
    cdef xml_node_type t
    while not c.empty():
        t = c.type()
        if t == node_pcdata or t == node_cdata:
            out.append(PyUnicode_FromString(c.value()))
        elif t == node_element:
            _collect_text(c, out)
        c = c.next_sibling()
