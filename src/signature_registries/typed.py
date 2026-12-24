from typing import TypeVar, Generic
from inspect import isclass
from collections.abc import Hashable, Iterator


H = TypeVar("H", bound=Hashable)
T = TypeVar("T", covariant=True)


class TypedValue(Generic[T, H], dict[type[T], H]):
    """A dict whose keys are types, with a value for each.

    `lookup` follows the inheritance. When merging, the right one wins.
    """
    __slots__ = ()

    @staticmethod
    def lineage(cls: type[T]):
        yield from cls.__mro__

    def lookup(self, co: type[T] | T) -> Iterator[H]:
        cls = isclass(co) and co or co.__class__
        for parent in self.lineage(cls):
            if parent in self:
                yield self[parent]

    def __or__(self, other: "TypedValue"):
        if not isinstance(other, dict):
            return NotImplemented
        new = self.__class__()
        new.update(self)
        new.update(other)
        return new


class TypedSet(Generic[T, H], dict[type[T], set[H]]):
    """A dict whose keys are types, with a set of components for each.

    `lookup` follows the inheritance: a component added to a type and to its
    parent is found twice. When merging, the sets are united.
    """
    __slots__ = ()

    def add(self, cls: type[T], component: H):
        components = self.setdefault(cls, set())
        components.add(component)

    @staticmethod
    def lineage(cls: type[T]):
        yield from cls.__mro__

    def lookup(self, co: type[T] | T) -> Iterator[H]:
        cls = isclass(co) and co or co.__class__
        for parent in self.lineage(cls):
            if parent in self:
                yield from self[parent]

    def __ior__(self, other: "TypedSet"):
        if not isinstance(other, dict):
            return NotImplemented
        for cls, components in other.items():
            # A missing set is created: `other` keeps its own.
            self.setdefault(cls, set()).update(components)
        return self

    def __or__(self, other: "TypedSet"):
        if not isinstance(other, dict):
            return NotImplemented
        new = self.__class__()
        new |= self
        new |= other
        return new
