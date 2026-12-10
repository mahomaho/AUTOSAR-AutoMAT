"""Build AutoMAT.

Output layout:
    AutoMAT/<runtime>.pyd                       — one per runtime module
    AutoMAT/<AUTOSAR_release>/_combined.pyd     — one per AUTOSAR release
                                                  (linker-merged bundle of all
                                                  Group / SimpleTypes / types /
                                                  _reftypes batches)

The combined .pyd uses a hand-written C shim (`_combined_init.c`, emitted by
AutoMAT2p0.py) that exports PyInit__combined and calls each batch's PyInit_*
sub-init, registering the returned module in sys.modules under its full
dotted name. CYTHON_PEP489_MULTI_PHASE_INIT=0 is required so each
PyInit_* returns a real module instead of a PyModuleDef.
"""
import setuptools
from setuptools.command.build_ext import build_ext
from setuptools import Extension
import os
import shutil
import sys
from Cython.Build import cythonize

# Force MSVC's 64-bit host compiler to handle the large generated C files
# (the 32-bit cl.exe runs out of address space mid-compile on the types
# batches). Only relevant on Windows + MSVC; harmless to leave the
# monkey-patch installed on other platforms (the module is loaded
# lazily and the patch only fires inside MSVCCompiler.initialize).
if sys.platform == 'win32':
    try:
        import distutils._msvccompiler as _msvc

        _orig_init_msvc = _msvc.MSVCCompiler.initialize

        def _init_msvc_x64(self, *args, **kwargs):
            _orig_init_msvc(self, *args, **kwargs)
            for attr in ('cc', 'linker', 'lib', '_paths'):
                val = getattr(self, attr, None)
                if isinstance(val, str) and 'HostX86' in val:
                    setattr(self, attr, val.replace('HostX86', 'HostX64'))

        _msvc.MSVCCompiler.initialize = _init_msvc_x64
    except ImportError:
        pass  # MinGW / Clang build — no MSVC compiler to patch

# Auto-discover every schema shipped in this tree — each
# `AutoMAT/AUTOSAR_*.xsd` (excluding the generic xml.xsd helper) becomes
# a candidate release. The default release (used as fallback when no
# AUTOSAR_RELEASE env var is set) is the highest-numbered AUTOSAR_<N>;
# only that release owns the .pyi type stubs (others are generated with
# --no-pyi so they don't clobber the default's stubs).
#
# Build scope rules:
#   * Wheel / install build (no `--inplace` in argv): only the DEFAULT
#     release is generated + compiled + shipped. The other XSDs ship
#     too, and their trees are generated on demand at runtime when
#     AUTOSAR_RELEASE selects them (see __main__._ensure_schema_generated).
#   * In-place dev build (`setup.py build_ext --inplace`, e.g. invoked
#     by `python -m AutoMAT`'s ensure-schema-generated path): build
#     only the requested release (env var or default). Avoids spending
#     dozens of minutes rebuilding releases the dev didn't touch.
import glob as _glob, re as _re
_re_numeric = _re.compile(r'^AUTOSAR_(\d+)\.xsd$')
_DISCOVERED = [
    os.path.basename(p)[:-4]
    for p in sorted(_glob.glob(os.path.join('AutoMAT', 'AUTOSAR_*.xsd')))
    if os.path.basename(p) != 'xml.xsd'
]
_numeric_candidates = []
for _r in _DISCOVERED:
    _m = _re_numeric.match(_r + '.xsd')
    if _m:
        _numeric_candidates.append((int(_m.group(1)), _r))
DEFAULT_RELEASE = max(_numeric_candidates)[1] if _numeric_candidates else (
    _DISCOVERED[-1] if _DISCOVERED else 'AUTOSAR_00055')

if '--inplace' in sys.argv:
    _requested = os.environ.get('AUTOSAR_RELEASE') or DEFAULT_RELEASE
    ACTIVE_RELEASES = [_requested] if _requested in _DISCOVERED else _DISCOVERED
    print(f'In-place build: limiting to {ACTIVE_RELEASES} (set AUTOSAR_RELEASE '
          f'to switch). All discovered: {_DISCOVERED}')
else:
    # Distribution (wheel/sdist) build: ship ONLY the default release,
    # generated and compiled. Every other AUTOSAR_*.xsd still ships, and
    # its tree is generated on demand at runtime (python -m AutoMAT -R ...,
    # see _ensure_schema_generated) -- keeping the wheel a fraction of the
    # size of an all-releases build.
    ACTIVE_RELEASES = [DEFAULT_RELEASE]
    print(f'Distribution build: default release only ({DEFAULT_RELEASE}); '
          f'others generate on demand. All discovered: {_DISCOVERED}')


def _regen_release_if_missing(release):
    """Run AutoMAT2p0.py to (re)generate `release` if its tree is absent.

    The sdist carries only the schemas and AutoMAT2p0.py, so a pip install
    generates the release here before cythonize runs.

    Only the default release writes .pyi stubs; secondary releases pass
    --no-pyi to leave the default's stubs untouched.
    """
    release_dir = os.path.join('AutoMAT', release)
    shim = os.path.join(release_dir, '_combined_init.c')
    has_tree = os.path.isdir(release_dir) and any(
        f.startswith('_types_batch_') and f.endswith('.py')
        for f in os.listdir(release_dir)
    ) if os.path.isdir(release_dir) else False
    if has_tree and os.path.exists(shim):
        return
    print(f'Regenerating {release} (tree present={has_tree}, shim present={os.path.exists(shim)})')
    env = os.environ.copy()
    env['AUTOSAR_RELEASE'] = release
    import subprocess
    args = [sys.executable, 'AutoMAT2p0.py']
    if release != DEFAULT_RELEASE:
        args.append('--no-pyi')
    subprocess.check_call(args, env=env)

# pip runs the metadata commands and the sdist in processes of their own, which need neither the generated release nor Cython's C
BUILDING_SDIST = any(command in sys.argv for command in ('sdist', 'egg_info', 'dist_info'))
# Regenerate the default first so its .pyi stubs land before any
# secondary release runs (which use --no-pyi, but ordering this way
# keeps the .pyi state deterministic regardless).
if not BUILDING_SDIST:
    for _r in [DEFAULT_RELEASE] + [r for r in ACTIVE_RELEASES if r != DEFAULT_RELEASE]:
        _regen_release_if_missing(_r)

# ----------------------------------------------------------------------
# Collect .py sources.
#   runtime_py:   AutoMAT/*.py (the shared runtime — one .pyd per file)
#   release_py:   AutoMAT/<release>/<...>/_X_batch_*.py + _reftypes.py
#                 (bundled into one .pyd per release via the C shim)
# ----------------------------------------------------------------------
runtime_py = []
release_py = {r: [] for r in ACTIVE_RELEASES}

for root, dirs, files in os.walk('AutoMAT'):
    parts = root.replace('\\', '/').split('/')
    # Identify which release (if any) this path belongs to.
    in_release = next((r for r in parts if r.startswith('AUTOSAR_')), None)
    if in_release and in_release not in ACTIVE_RELEASES:
        continue  # skip inactive releases entirely
    if '__pycache__' in root or '.claude' in root:
        continue
    for f in files:
        # `.py` for pure-Python Cython sources; `.pyx` for the one
        # bridge module that uses cdef-only syntax (_xmlbridge).
        # `__init__.py` is always plain Python — never cythonised.
        # `__main__.py` must stay source too: `python -m AutoMAT` runs the
        # package's __main__ submodule, and runpy cannot execute a compiled
        # extension as __main__ ("cannot be directly executed").
        # validate.py runs as a script of the AutoMAT command, which takes a source file
        if f in ('__init__.py', '__main__.py', 'validate.py'):
            continue
        if not (f.endswith('.py') or f.endswith('.pyx')):
            continue
        path = os.path.join(root, f)
        if in_release:
            release_py[in_release].append(path)
        else:
            runtime_py.append(path)

all_py = runtime_py + [p for files in release_py.values() for p in files]

# The sdist is source-only: MANIFEST.in decides its content, so declare
# no ext_modules and never cythonize. Extension sources are force-added
# to the sdist AFTER MANIFEST.in processing, so the cython-generated C
# under build/cython/** would otherwise be swept into the archive
# (`prune build` cannot remove them; measured: a 72 MB sdist). The wheel
# build re-cythonizes from the shipped .py/.pyx sources — the
# build-system requires Cython.
if not BUILDING_SDIST:
    print(f'Cythonizing {len(runtime_py)} runtime + '
          f'{sum(len(v) for v in release_py.values())} release .py files')

def _dotted(py_path):
    """Map a source .py / .pyx path to its physical dotted module name."""
    stem, _ = os.path.splitext(py_path)
    return stem.replace(os.sep, '.').replace('/', '.')

def _alias_dotted(py_path):
    """Map a source .py path to its dotted module name under the
    `AutoMAT.autosar_r4p0` alias (release name substituted out).

    Keep the full batch filename in the name so cythonize emits a unique
    .c file per source. We strip the batch suffix from tp_name in a
    post-cythonize pass — see `_patch_batch_tp_names`.
    """
    d = _dotted(py_path)
    for r in ACTIVE_RELEASES:
        d = d.replace(f'AutoMAT.{r}.', 'AutoMAT.autosar_r4p0.', 1)
    return d

def _tp_name_parent(py_path):
    """The dotted prefix we want every cclass declared in `py_path` to
    carry as its tp_name — i.e. the alias name with the batch / leading-
    underscore leaf stripped. Runtime files return None (no rewrite).
    """
    d = _alias_dotted(py_path)
    in_release = any(f'AutoMAT.{r}.' in _dotted(py_path) for r in ACTIVE_RELEASES)
    if not in_release:
        return None
    parent, _, leaf = d.rpartition('.')
    if leaf.startswith('_'):
        return parent
    return None

# Pass Extension objects (with alias-substituted names) to cythonize so
# each batch's PyModuleDef carries the `AutoMAT.autosar_r4p0.*` name —
# avoiding any post-load rewrite of `__module__` on the user side.
#
# Vendored pugixml (AutoMAT/_pugixml/): header + amalgamated source +
# the small node_to_string helper. _xmlbridge is a C++ extension that
# `#include`s pugixml directly and compiles pugixml.cpp in; no other
# module needs these headers (the .pxd exposes only `void*`), but passing
# the include dir everywhere is harmless.
# Relative on purpose: absolute paths in Extension sources are rejected
# by bdist_wheel ("setup() arguments must always be /-separated paths
# relative to the setup.py directory").
_pugixml_dir = 'AutoMAT/_pugixml'
_extra_includes = [_pugixml_dir]

def _is_xmlbridge(p):
    return os.path.basename(p) in ('_xmlbridge.py', '_xmlbridge.pyx')

def _cythonize_ext(p):
    # _xmlbridge transpiles to C++ (it drives pugixml); the `# distutils:
    # language = c++` directive in the source also sets this, but pin it
    # here so cythonize emits a .cpp regardless.
    kw = dict(include_dirs=_extra_includes)
    if _is_xmlbridge(p):
        kw['language'] = 'c++'
    return Extension(_alias_dotted(p), [p], **kw)

if not BUILDING_SDIST:
    cythonize(
        [_cythonize_ext(p) for p in all_py],
        build_dir='build/cython',
        compiler_directives={
            'language_level': '3',
            'boundscheck': True,
            'wraparound': True,
        },
        nthreads=0,
    )

def _c_path(py_path):
    """Map a source .py / .pyx path to its Cython-generated .c path.

    Cython mirrors the source path under `build_dir/`, independent of the
    Extension's `name` (the alias name is only baked into the moduledef
    in the generated .c).
    """
    stem, _ = os.path.splitext(py_path)
    ext = '.cpp' if _is_xmlbridge(py_path) else '.c'
    return os.path.join('build/cython', stem.replace(os.sep, '/') + ext)

import re as _re

def _patch_batch_tp_names():
    """Rewrite the tp_name string baked into each batch .c so that
    cclasses report `AutoMAT.autosar_r4p0.<Class>` (or the relevant
    sub-package), with no batch-filename leaf. Cython sets every
    cclass's tp_name from its Extension.name during code generation,
    but we need unique Extension.names so cythonize doesn't collide on
    output paths — hence this post-pass on the resulting .c strings.

    Each tp_name appears as a quoted string like
    `"AutoMAT.autosar_r4p0._types_batch_0.ARPackage"` inside PyType_Spec
    initialisers. The moduledef's m_name (no class suffix) is left
    intact so sys.modules / spec lookups still work.
    """
    for p in all_py:
        target = _tp_name_parent(p)
        if target is None:
            continue
        full = _alias_dotted(p)  # e.g. AutoMAT.autosar_r4p0._types_batch_0
        c = _c_path(p)
        if not os.path.exists(c):
            continue
        # Cython emits tp_name in two forms depending on which
        # type-creation path it chose:
        #   (a) PyType_Spec: a single literal `"<full>.<Class>"`
        #   (b) static PyTypeObject: split literals `"<full>.""<Class>"`
        # The split form is two adjacent C strings that the compiler
        # concatenates. We rewrite both. The leading `"` and trailing
        # `.<word>"` (or `.""..."`) anchor to tp_name — not to m_name,
        # which has no class-name suffix.
        single = _re.compile(r'"' + _re.escape(full) + r'\.([A-Za-z_][A-Za-z0-9_]*)"')
        split = _re.compile(r'"' + _re.escape(full) + r'\."\s*"([A-Za-z_][A-Za-z0-9_]*)"')
        with open(c, 'r', encoding='utf-8') as f:
            src = f.read()
        src, n1 = single.subn(r'"' + target + r'.\1"', src)
        src, n2 = split.subn(r'"' + target + r'.""\1"', src)
        if n1 + n2:
            with open(c, 'w', encoding='utf-8') as f:
                f.write(src)
            print(f'  patched {n1}+{n2} tp_name refs in {os.path.basename(c)} ({full} -> {target})')

if not BUILDING_SDIST:
    print('Post-cythonize tp_name patch:')
    _patch_batch_tp_names()
    print('Post-cythonize tp_name patch done.')

# ----------------------------------------------------------------------
# Runtime extensions — one .pyd / .so per runtime .py. Per-compiler
# flags (`/bigobj`, `/Brepro`, `-fvisibility=hidden`, ...) are appended
# inside `BuildExtFixedInplace.build_extensions` once self.compiler is
# known.
# ----------------------------------------------------------------------
def _runtime_ext(p):
    # _xmlbridge is C++ and compiles pugixml.cpp in directly; the other
    # runtime modules stay plain C (they cimport `XmlBase` as `void*`).
    kw = dict(name=_dotted(p), sources=[_c_path(p)], include_dirs=_extra_includes)
    if _is_xmlbridge(p):
        kw['language'] = 'c++'
        kw['sources'] = [_c_path(p), os.path.join(_pugixml_dir, 'pugixml.cpp')]
    return Extension(**kw)

runtime_extensions = [] if BUILDING_SDIST else [
    _runtime_ext(p) for p in runtime_py]

# ----------------------------------------------------------------------
# Release extensions — one .pyd per AUTOSAR release, linker-merged from
# all per-release batch .c files + the generator-emitted shim .c file.
# ----------------------------------------------------------------------
release_extensions = []
for release in () if BUILDING_SDIST else ACTIVE_RELEASES:
    shim = f'AutoMAT/{release}/_combined_init.c'
    if not os.path.exists(shim):
        print(f'WARN: shim missing for {release} ({shim}) — run AutoMAT2p0.py first')
        continue
    sources = [shim] + [_c_path(p) for p in release_py[release]]
    release_extensions.append(Extension(
        name=f'AutoMAT.{release}._combined',
        sources=sources,
        # Each batch builds with Cython 3.x's default multi-phase init;
        # the shim drives PyModule_FromDefAndSpec + PyModule_ExecDef so
        # __package__ / __spec__ land in the module dict before the
        # batch's body runs (relative imports require this).
        #
        # lxml headers needed because XmlBase inherits XmlHandle
        # (declared in _xmlbridge.pxd) — the cdef pxd transitively
        # cimports `xmlNode` from `lxml.includes.tree`.
        include_dirs=_extra_includes,
    ))

extensions = runtime_extensions + release_extensions
print(f'Building {len(runtime_extensions)} runtime .pyd + '
      f'{len(release_extensions)} per-release .pyd')


# Map dotted module name back to source directory so build_ext --inplace
# drops the .pyd next to the original source.
_source_dir = {}
for p in runtime_py:
    _source_dir[_dotted(p)] = os.path.dirname(p)
for release in ACTIVE_RELEASES:
    _source_dir[f'AutoMAT.{release}._combined'] = (
        f'AutoMAT/{release}'
    )


def _physical_memory():
    """The machine's memory in bytes, 0 when unknown."""
    if sys.platform == 'win32':
        import ctypes

        class MemoryStatus(ctypes.Structure):
            _fields_ = [('dwLength', ctypes.c_ulong), ('dwMemoryLoad', ctypes.c_ulong), ('ullTotalPhys', ctypes.c_ulonglong),
                        ('ullAvailPhys', ctypes.c_ulonglong), ('ullTotalPageFile', ctypes.c_ulonglong), ('ullAvailPageFile', ctypes.c_ulonglong),
                        ('ullTotalVirtual', ctypes.c_ulonglong), ('ullAvailVirtual', ctypes.c_ulonglong), ('ullAvailExtendedVirtual', ctypes.c_ulonglong)]
        status = MemoryStatus(dwLength=ctypes.sizeof(MemoryStatus))
        return status.ullTotalPhys if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) else 0
    try:
        return os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES')
    except (AttributeError, ValueError, OSError):
        return 0


def _compile_jobs():
    """Sources compiled at once: one per core, as many as the memory holds (gcc takes up to 4 GB for a generated batch)."""
    return max(1, min(os.cpu_count() or 1, _physical_memory() // (5 << 30)))


# The clang toolchain a Windows machine without Microsoft's compiler gets from winget, installed for the user without admin rights
_LLVM_MINGW = 'MartinStorsjo.LLVM-MinGW.UCRT'


def _msvc_usable():
    """Whether Microsoft's C++ compiler, which Python for Windows is built with, is installed."""
    if os.environ.get('AUTOMAT_WINDOWS_COMPILER', '').lower() == 'clang':
        return False
    from distutils.ccompiler import new_compiler
    try:
        new_compiler(compiler='msvc').initialize()
        return True
    # Any error: a recent setuptools raises a PlatformError of its own, which is no DistutilsPlatformError
    except Exception:
        return False


def _windows_clang():
    """The bin directory of a MinGW clang: one on PATH (llvm-mingw, MSYS2 clang64), else winget's llvm-mingw, installed when missing."""
    import glob as _g
    import subprocess
    clang = shutil.which('clang')
    if clang and 'windows-gnu' in subprocess.run([clang, '-dumpmachine'], capture_output=True, text=True).stdout:
        return os.path.dirname(clang)

    def installed():
        roots = [os.environ.get('LOCALAPPDATA', ''), os.path.join(os.environ.get('ProgramFiles', ''), 'WinGet')]
        found = [p for root in roots if root for p in _g.glob(os.path.join(root, 'Microsoft', 'WinGet', 'Packages', _LLVM_MINGW + '_*', '*', 'bin', 'clang.exe'))
                 + _g.glob(os.path.join(root, 'Packages', _LLVM_MINGW + '_*', '*', 'bin', 'clang.exe'))]
        return os.path.dirname(sorted(found)[-1]) if found else None

    if (bindir := installed()) is None:
        if shutil.which('winget') is None:
            sys.exit('AutoMAT needs a C++ compiler: install the Microsoft C++ Build Tools, or the LLVM MinGW toolchain '
                     '(https://github.com/mstorsjo/llvm-mingw), and run the install again.')
        print(f'No C++ compiler found: installing the LLVM MinGW toolchain with winget ({_LLVM_MINGW}, for this user only)', file=sys.stderr, flush=True)
        subprocess.call(['winget', 'install', '--id', _LLVM_MINGW, '--exact', '--silent', '--scope', 'user',
                         '--accept-source-agreements', '--accept-package-agreements'])
        if (bindir := installed()) is None:
            sys.exit(f'winget could not install {_LLVM_MINGW}: install a C++ compiler and run the install again.')
    return bindir


def _parallel_compile(self, sources, output_dir=None, macros=None, include_dirs=None, debug=0, extra_preargs=None, extra_postargs=None, depends=None):
    """CCompiler.compile of a gcc / clang compiler, compiling the sources in parallel: the release module has about a hundred."""
    import concurrent.futures
    macros, objects, extra_postargs, pp_opts, build = self._setup_compile(output_dir, macros, include_dirs, sources, depends, extra_postargs)
    cc_args = self._get_cc_args(pp_opts, debug, extra_preargs)

    def compile_one(obj):
        src, ext = build[obj]
        self._compile(obj, src, ext, cc_args, extra_postargs, pp_opts)

    with concurrent.futures.ThreadPoolExecutor(_compile_jobs()) as pool:
        list(pool.map(compile_one, [obj for obj in objects if obj in build]))
    return objects


class BuildExtFixedInplace(build_ext):
    def finalize_options(self):
        super().finalize_options()
        # Without Microsoft's compiler Windows builds with clang through setuptools' MinGW support
        if sys.platform == 'win32' and self.compiler in (None, 'msvc') and self.extensions and not _msvc_usable():
            bindir = _windows_clang()
            os.environ['PATH'] = bindir + os.pathsep + os.environ.get('PATH', '')
            os.environ['CC'], os.environ['CXX'] = 'clang', 'clang++'
            self.compiler = 'mingw32'

    def build_extensions(self):
        """Apply compiler-specific flags now that self.compiler is set.

        compiler_type is one of:
          'msvc'   — Visual Studio cl.exe
          'mingw32' — MinGW-w64 (GCC on Windows)
          'unix'   — GCC / Clang on Linux / macOS / WSL
          'cygwin' — Cygwin gcc
        """
        ctype = self.compiler.compiler_type
        for ext in self.extensions:
            if ctype == 'msvc':
                # /bigobj: relax the 64K-section limit per .obj (some
                # types batches need it). /Brepro: deterministic timestamps
                # in the linker output so identical sources produce
                # identical binaries. /O1: optimize for SIZE -- Cython's
                # generated code is huge and mostly cold. Measured on the
                # AUTOSAR_00054 _combined: 190 MB -> 177 MB with runtime
                # identical to /O2 (the /GL+/LTCG link governs most codegen,
                # which caps the effect). The later flag wins over
                # distutils' default /O2.
                ext.extra_compile_args = (ext.extra_compile_args or []) + ['/bigobj', '/O1']
                ext.extra_link_args = (ext.extra_link_args or []) + ['/Brepro']
            elif ctype in ('unix', 'mingw32', 'cygwin'):
                # GCC / Clang. No /bigobj equivalent needed — these
                # toolchains handle large .o files via different section
                # numbering. -fvisibility=hidden keeps non-PyInit symbols
                # out of the export table, speeding link and shrinking
                # the resulting .so / .pyd. Whole-program optimisation
                # via LTO parallels MSVC's /GL + /LTCG: clang gets
                # ThinLTO (much faster link, ~95% of full-LTO gains);
                # GCC gets regular -flto (no ThinLTO equivalent).
                is_clang = 'clang' in (
                    self.compiler.compiler[0] if self.compiler.compiler else ''
                )
                lto_flag = '-flto=thin' if is_clang else '-flto'
                if ext.name.endswith('._combined'):
                    # Hundreds of MB of generated, mostly cold C: optimised, gcc needs hours and more memory than a 16 GB machine has for it
                    ext.extra_compile_args = (ext.extra_compile_args or []) + ['-O0', '-g0', '-fvisibility=hidden']
                else:
                    ext.extra_compile_args = (ext.extra_compile_args or []) + ['-O2', '-g0', '-fvisibility=hidden', lto_flag]
                    ext.extra_link_args = (ext.extra_link_args or []) + [lto_flag]
                if ctype == 'mingw32':
                    # Python's headers know a 64-bit build by MSVC's defines only; -static leaves out the toolchain's runtime DLLs
                    ext.define_macros = (ext.define_macros or []) + [('MS_WIN64', None)]
                    ext.extra_link_args = (ext.extra_link_args or []) + ['-static']
        if ctype in ('unix', 'mingw32', 'cygwin'):
            self.compiler.compile = _parallel_compile.__get__(self.compiler)
        super().build_extensions()

    def copy_extensions_to_source(self):
        for ext in self.extensions:
            fullname = ext.name
            filename = self.get_ext_filename(fullname)
            src = os.path.join(self.build_lib, filename)
            if not os.path.exists(src):
                continue
            dest_dir = _source_dir.get(fullname, os.path.dirname(fullname.replace('.', os.sep)))
            os.makedirs(dest_dir, exist_ok=True)
            dest = os.path.join(dest_dir, os.path.basename(filename))
            print(f'  {src} -> {dest}')
            shutil.copy2(src, dest)


setuptools.setup(
    ext_modules=extensions,
    cmdclass={'build_ext': BuildExtFixedInplace},
)
