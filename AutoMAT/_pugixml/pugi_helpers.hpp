// Small C++ helpers over pugixml that are awkward to express directly in
// Cython (subclassing pugi::xml_writer, std::string assembly). Kept
// header-only so the pugixml-backed xmlbridge can `cdef extern` them.
//
// Part of the AutoMAT distribution. GPL v3 (see AutoMAT/__init__.py).
#ifndef AUTOMAT_PUGI_HELPERS_HPP
#define AUTOMAT_PUGI_HELPERS_HPP

#include <Python.h>

#include "pugixml.hpp"
#include <cctype>
#include <cstring>
#include <memory>
#include <string>
#include <unordered_map>
#include <vector>

namespace automat_pugi {

// Serialise a node and its subtree to a std::string. `raw` selects
// pugixml's compact (no-indent) output — used for the byte-equality
// check in the mixed-string cross-file merge, where two contributions
// must serialise identically. pugixml is namespace-agnostic, so an
// element never carries an inherited `xmlns` (it lives only as an
// attribute on the root), which keeps two parsed contributions of the
// same element byte-identical without any normalisation.
inline std::string node_to_string(pugi::xml_node node, bool raw)
{
    struct string_writer : pugi::xml_writer
    {
        std::string result;
        void write(const void* data, size_t size) override
        {
            result.append(static_cast<const char*>(data), size);
        }
    };
    string_writer w;
    node.print(w, "", raw ? pugi::format_raw : pugi::format_indent);
    return w.result;
}

// Serialise a whole document (with the `<?xml ...?>` declaration and
// 2-space indentation, UTF-8) to a std::string — used by the save path.
inline std::string doc_to_string(pugi::xml_document* doc)
{
    struct string_writer : pugi::xml_writer
    {
        std::string result;
        void write(const void* data, size_t size) override
        {
            result.append(static_cast<const char*>(data), size);
        }
    };
    string_writer w;
    // format_no_empty_element_tags: write empty elements as <X></X>, not <X/>.
    // AUTOSAR tooling expects the explicit open/close form for empty nodes.
    doc->save(w, "  ", pugi::format_indent | pugi::format_no_empty_element_tags, pugi::encoding_utf8);
    return w.result;
}

// One interned `{namespace}local` tag string per element local name: a model mount reads millions of tags but only a few thousand distinct names
class TagCache
{
    struct Key
    {
        const char* p;
        size_t n;
    };
    struct KeyHash
    {
        size_t operator()(const Key& k) const noexcept
        {
            // FNV-1a
            size_t h = 14695981039346656037ULL;
            for (size_t i = 0; i < k.n; ++i)
            {
                h ^= static_cast<unsigned char>(k.p[i]);
                h *= 1099511628211ULL;
            }
            return h;
        }
    };
    struct KeyEq
    {
        bool operator()(const Key& a, const Key& b) const noexcept
        {
            return a.n == b.n && std::memcmp(a.p, b.p, a.n) == 0;
        }
    };
    std::unordered_map<Key, PyObject*, KeyHash, KeyEq> map_;
    // Owned copies of the names: the parsed buffers the keys come from are freed with their documents
    std::vector<std::unique_ptr<char[]>> names_;

public:
    // Borrowed reference, or NULL with a Python exception set
    PyObject* get(const char* name, PyObject* prefix)
    {
        Key probe{name, std::strlen(name)};
        auto it = map_.find(probe);
        if (it != map_.end())
            return it->second;
        PyObject* local = PyUnicode_FromStringAndSize(name, static_cast<Py_ssize_t>(probe.n));
        if (!local)
            return nullptr;
        PyObject* tag = PyUnicode_Concat(prefix, local);
        Py_DECREF(local);
        if (!tag)
            return nullptr;
        PyUnicode_InternInPlace(&tag);
        std::unique_ptr<char[]> copy(new char[probe.n + 1]);
        std::memcpy(copy.get(), name, probe.n + 1);
        map_.emplace(Key{copy.get(), probe.n}, tag);
        names_.push_back(std::move(copy));
        return tag;
    }
};

// True only for literals that Python's int(s, 0) or float(s) is certain to accept; anything else needs the full conversion to decide
inline bool is_plain_number(const char* s)
{
    if (!std::strcmp(s, "INF") || !std::strcmp(s, "-INF") || !std::strcmp(s, "NaN"))
        return true;
    const char* p = s;
    if (p[0] == '0' && (p[1] == 'x' || p[1] == 'X'))
    {
        p += 2;
        if (!*p)
            return false;
        for (; *p; ++p)
            if (!std::isxdigit(static_cast<unsigned char>(*p)))
                return false;
        return true;
    }
    if (*p == '+' || *p == '-')
        ++p;
    bool digits = false;
    while (*p >= '0' && *p <= '9')
    {
        ++p;
        digits = true;
    }
    if (*p == '.')
    {
        ++p;
        while (*p >= '0' && *p <= '9')
        {
            ++p;
            digits = true;
        }
    }
    if (!digits)
        return false;
    if (*p == 'e' || *p == 'E')
    {
        ++p;
        if (*p == '+' || *p == '-')
            ++p;
        if (!(*p >= '0' && *p <= '9'))
            return false;
        while (*p >= '0' && *p <= '9')
            ++p;
    }
    return *p == '\0';
}

} // namespace automat_pugi

#endif // AUTOMAT_PUGI_HELPERS_HPP
