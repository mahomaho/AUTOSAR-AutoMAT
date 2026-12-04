from __future__ import annotations
from typing import Callable, Iterator, TypeVar, Union
import os
import lxml.etree

from . import autosar_r4p0 as autosar_r4p0

__all__ = [
	'autosar',
	'autosar_r4p0',
	'LoadFile',
	'default',
	'ModelNone',
	'validator',
	'aggregation_validator',
	'Error',
	'Warning',
	'Info',
	'_parser',
]

class ModelNoneType:
	"""AutoMAT extended none-type indicating an element does not exist
	or has no value. Behaves like a singleton in the model. Any attribute
	or item access yields the singleton again, so chained access on a
	missing element does not raise."""
	def __bool__(self) -> bool: ...
	def __len__(self) -> int: ...
	def __iter__(self) -> Iterator[object]: ...
	def __contains__(self, val: object) -> bool: ...
	def __getattr__(self, name: str) -> ModelNoneType: ...
	def __getitem__(self, key: object) -> ModelNoneType: ...
	def __call__(self, *args: object, **kwargs: object) -> ModelNoneType: ...
	def __eq__(self, other: object) -> bool: ...
	def __ne__(self, other: object) -> bool: ...
	def __hash__(self) -> int: ...

ModelNone: ModelNoneType

_T = TypeVar('_T')
def default(a: _T, b: object = ...) -> _T:
	"""Wraps a model value `b` with a fallback `a` used when the chain
	hits a missing element. Typed as returning `a`'s type so the caller
	gets the fallback's static type — the runtime object is a thin
	wrapper that propagates the default through chained attribute / call
	/ item access, but for type-checking purposes it behaves as `a`."""
	...

autosar: autosar_r4p0.AUTOSAR

_parser: lxml.etree.XMLParser

def LoadFile(file: Union[str, os.PathLike, lxml.etree._ElementTree]) -> None: ...

_F = TypeVar('_F', bound=Callable[..., object])

def validator(definition: object) -> Callable[[_F], _F]: ...
def aggregation_validator(definition: object) -> Callable[[_F], _F]: ...

class Finding:
	"""What validate() returns for a model that does not hold: a
	description and the requirements it rests on."""
	descr: object
	reqs: tuple[object, ...]
	def __init__(self, descr: object, *reqs: object) -> None: ...

class Error(Finding): ...
class Warning(Finding): ...
class Info(Finding): ...
