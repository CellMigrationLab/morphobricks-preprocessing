"""The ``sys.meta_path`` entries consumer discovery accounts for (Spec ADR 0009, reader step 4).

Python's metadata search (``importlib.metadata``) calls the optional ``find_distributions``
method of every ``sys.meta_path`` finder, so a finder may supply distributions that no file on
``sys.path`` shows. Discovery never calls a finder; it classifies each entry instead:

- the standard library's own finders (``BuiltinImporter``, ``FrozenImporter``, ``PathFinder``
  and ``WindowsRegistryFinder``), compared by identity, are standard: ``PathFinder``'s metadata
  search is the one the reader reproduces as data, the others have none;
- any other entry is ignored only when Python's attribute lookup **provably** finds no
  ``find_distributions`` on it (:func:`finder_problem`); setuptools' editable finders and
  ``_distutils_hack``'s finder, which define ``find_spec`` only, qualify;
- every other entry is an **unknown source**, "a finder discovery does not run": the search is
  incomplete and every consumer is unavailable (a run with no consumer named is unaffected).

The proof reads class namespaces through ``type``'s own descriptors and compares by identity
and ``type()`` only: no ``getattr``, ``hasattr``, ``isinstance``, and no ``__hash__``,
``__eq__``, ``__str__``, ``__repr__`` or ``__getattr__`` of an object discovery did not create
is called (P101, P102). A class counts as defined in Python source when it is a heap type that
is not immutable (``type.__flags__``): the interpreter's own and most extension types are
immutable or static, so their attribute lookup is not provable here. An extension's mutable
type passes that test, so every class of an ignored finder must also come from a real ``.py``
file (owner decision of 15 December 2026): the module its ``__module__`` names is loaded, and
that module's ``__file__`` ends in ``.py`` and is a regular file.
"""

from __future__ import annotations

import importlib.machinery as machinery
import types
from collections.abc import Callable, Iterable, Iterator

_MRO = type.__dict__["__mro__"]
_NAMESPACE = type.__dict__["__dict__"]
_FLAGS = type.__dict__["__flags__"]
_QUALNAME = type.__dict__["__qualname__"]
_HEAP_TYPE = 1 << 9
_IMMUTABLE_TYPE = 1 << 8
_GETSET = types.GetSetDescriptorType
_MODULE_DICT = types.ModuleType.__dict__["__dict__"]
_STANDARD = tuple(
    finder
    for finder in (
        machinery.BuiltinImporter,
        machinery.FrozenImporter,
        machinery.PathFinder,
        getattr(machinery, "WindowsRegistryFinder", None),
    )
    if finder is not None
)
_FORBIDDEN = ("find_distributions", "__getattr__", "__getattribute__")
NOT_RUN = "a finder discovery does not run"


class _Unprovable(Exception):
    """The proof cannot be made: ``args`` are the reason and whether the class may be named."""


def unknown_finders(
    meta_path: object, modules: object, is_file: Callable[[str], bool]
) -> list[str]:
    """Return the unknown sources of ``sys.meta_path``: one text per entry not proven inert.

    Parameters
    ----------
    meta_path
        ``sys.meta_path`` as read once when discovery starts; not exactly a ``list``: one
        unknown source.
    modules
        ``sys.modules``, read as data.
    is_file
        Returns whether a path is a regular file (this module reads no file itself).
    """
    if type(meta_path) is not list:
        return ["sys.meta_path is not a list: its finders cannot be accounted for"]
    out = []
    for index, entry in enumerate(meta_path):
        if any(entry is finder for finder in _STANDARD):
            continue
        problem = finder_problem(entry, modules, is_file)
        if problem is not None:
            out.append(f"{NOT_RUN}: sys.meta_path[{index}] {problem}")
    return out


def finder_problem(entry: object, modules: object, is_file: Callable[[str], bool]) -> str | None:
    """Return why ``entry`` may have a ``find_distributions``, naming it; None when it has none.

    The lookup classes are the method resolution order of ``type(entry)`` (for a class entry,
    its metaclass), and also of the entry itself when it is a class. Each must be exactly a
    tuple of classes; the classes whose lookup applies (``type(entry)``'s) are defined in
    Python source, or ``object`` or ``type``; every namespace key is exactly ``str`` (checked
    before any name is looked up); no lookup class has ``find_distributions``, ``__getattr__``
    or ``__getattribute__`` (but ``object``'s and ``type``'s own); and an instance's dictionary,
    read through the interpreter's own ``__dict__`` slot, holds only ``str`` keys, none of
    them ``find_distributions``. Every lookup class but ``object`` and ``type`` comes from a
    real ``.py`` file (:func:`_source_file`).
    """
    kind = type(entry)
    try:
        applied = _classes(kind)
        lookup = applied + (_classes(entry) if _is_class(entry) else ())
        namespaces = [(cls, _NAMESPACE.__get__(cls)) for cls in lookup]
        for _, namespace in namespaces:
            _text_keys(namespace)
        for cls in applied:
            if not (cls is object or cls is type or _python_class(cls)):
                raise _Unprovable("is not a class defined in Python source", True)
        for cls, namespace in namespaces:
            for key in _keys(namespace):
                own = cls is object or cls is type
                if key in _FORBIDDEN and not (key == "__getattribute__" and own):
                    raise _Unprovable(f"defines {key}", True)
        if not _is_class(entry):
            _instance_dict(entry, applied)
        for cls, namespace in namespaces:
            if cls is object or cls is type:
                continue
            file = _source_file(namespace, modules)
            if file is None or not is_file(file):
                raise _Unprovable("does not come from a real .py file", True)
    except _Unprovable as exc:
        reason, named = exc.args
        named_class = entry if _is_class(entry) else kind
        return f"{_name(named_class) if named else '<class not inspected>'}: {reason}"
    return None


def _is_class(value: object) -> bool:
    """Return whether ``value`` is a class: ``type`` is in its type's resolution order."""
    return any(cls is type for cls in _MRO.__get__(type(value)))


def _classes(cls: object) -> tuple[type, ...]:
    """Return a class's resolution order, read through ``type``'s own descriptor, checked."""
    order = _MRO.__get__(cls)
    if type(order) is not tuple or not all(_is_class(item) for item in order):
        raise _Unprovable("has a resolution order that is not a tuple of classes", False)
    return order


def _keys(namespace: object) -> Iterator[str]:
    """Yield a namespace's keys (iterating calls none of their methods)."""
    yield from iter(namespace)


def _text_keys(namespace: object) -> None:
    """Refuse a namespace with a key that is not exactly ``str`` (before any lookup in it)."""
    for key in _keys(namespace):
        if type(key) is not str:
            raise _Unprovable("has a namespace key that is not text", False)


def _python_class(cls: type) -> bool:
    """Return whether a class is a mutable heap type: one a ``class`` statement made."""
    flags = _FLAGS.__get__(cls)
    return bool(flags & _HEAP_TYPE) and not flags & _IMMUTABLE_TYPE


def _source_file(namespace: object, modules: object) -> str | None:
    """Return the ``.py`` path of the loaded module a class's ``__module__`` names, or None.

    Stored values only: the module's dictionary is read through ``ModuleType``'s own
    descriptor, and names are found by iteration, so no key or module is asked anything.
    """
    name = _stored(namespace.items(), "__module__")
    if type(name) is not str or type(modules) is not dict:
        return None
    module = _stored(dict.items(modules), name)
    if not any(cls is types.ModuleType for cls in _MRO.__get__(type(module))):
        return None
    held = _MODULE_DICT.__get__(module)
    file = _stored(dict.items(held), "__file__") if type(held) is dict else None
    return file if type(file) is str and file.endswith(".py") else None


def _stored(items: Iterable[tuple[object, object]], name: str) -> object:
    """Return the value under the key exactly ``name``; None when there is none."""
    for key, value in list(items):  # copied at once: another thread may be importing
        if type(key) is str and key == name:
            return value
    return None


def _instance_dict(entry: object, applied: tuple[type, ...]) -> None:
    """Refuse an instance whose dictionary is not provably free of ``find_distributions``."""
    slot = None
    for cls in applied:
        namespace = _NAMESPACE.__get__(cls)
        for key in _keys(namespace):
            if key != "__dict__":
                continue
            value = namespace[key]
            own = type(value) is _GETSET and value.__objclass__ is cls
            if not own or value.__name__ != "__dict__":
                raise _Unprovable("defines __dict__", True)
            if slot is None:
                slot = value
    if slot is None:
        return
    found = _GETSET.__get__(slot, entry, type(entry))
    if type(found) is not dict:
        raise _Unprovable("has an instance dictionary that is not a dict", True)
    _text_keys(found)
    if any(key == "find_distributions" for key in _keys(found)):
        raise _Unprovable("has find_distributions on the instance", True)


def _name(cls: type) -> str:
    """Return ``module.qualname`` from the stored values only; ``<module not text>`` otherwise."""
    qualname = _QUALNAME.__get__(cls)
    qualname = qualname if type(qualname) is str else "<name not text>"  # never formatted (fc B3)
    namespace = _NAMESPACE.__get__(cls)
    module = "<module not text>"
    for key in _keys(namespace):
        if key == "__module__":
            value = namespace[key]
            module = value if type(value) is str else module
    return f"{module}.{qualname}"


__all__ = ["NOT_RUN", "finder_problem", "unknown_finders"]
