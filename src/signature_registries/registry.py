from inspect import isclass
from beartype import beartype
from wrapt import ObjectProxy
from types import EllipsisType, MappingProxyType
from collections import UserDict
from collections.abc import (
    Callable, Iterable, Iterator, Mapping, Sequence)
from typing import Any, ClassVar, NamedTuple

from prejudice.errors import ConstraintsErrors
from prejudice.types import Predicate
from prejudice.utils import resolve_constraints
from .signature import Signature, most_specific, sort_by_specificity


DEFAULT = ""


class ProxyMetadata(NamedTuple):
    """What is known of a component, besides its discriminant.

    Only the name and the conditions have a meaning for this package. The
    others are there for the application: `order` for `by_order`, and
    `classifiers` to put a component in one or several groups. The `data` are
    the arguments that are not declared here, like an `icon`: a read-only dict.
    """
    callable: bool
    isclass: bool
    name: str
    title: str
    order: int
    description: str
    classifiers: frozenset[str]
    conditions: Sequence[Predicate] | None
    data: Mapping[str, Any]


class Proxy(ObjectProxy):
    """A registered component, with its metadata.

    It behaves like the component, which is left untouched: the same one can
    be registered several times, with different metadata.
    """
    # The value matters: wrapt only keeps on the proxy the attributes defined
    # by its class. It sets all the others on the wrapped object.
    __metadata__: ProxyMetadata | None = None

    @beartype
    def __init__(
            self,
            wrapped: Any,
            *,
            name: str = "",
            title: str = "",
            order: int = 0,
            description: str = "",
            classifiers: Iterable[str] = (),
            conditions: Sequence[Callable] | None = None,
            **data: Any):
        if isinstance(classifiers, str):
            # Its letters would be the classifiers.
            raise TypeError(f"Not a group of classifiers: {classifiers!r}.")
        super().__init__(wrapped)
        self.__metadata__ = ProxyMetadata(
            callable(wrapped), isclass(wrapped), name, title, order,
            description, frozenset(classifiers), conditions,
            MappingProxyType(data))

    def __evaluate__(self, *args, **kwargs) -> ConstraintsErrors | None:
        """The errors of the conditions, or None if they all pass.

        A registry never calls it: this is up to the application.
        """
        if self.__metadata__.conditions:
            return resolve_constraints(
                self.__metadata__.conditions, *args, **kwargs)

    def __call__(self, *args, **kwargs):
        return self.__wrapped__(*args, **kwargs)


def by_order(proxy: Proxy) -> int:
    """A sorter for `Registry.lookup`."""
    return proxy.__metadata__.order


class Registry(UserDict[Signature, Proxy]):
    """Components registered for a discriminant and a name.

    The discriminant is a sequence of types, one for each argument given to
    find a component. The name is the key: it tells what the component is
    for, and the discriminant which one to use.

    Registries can be merged with `|` and `|=`. For the same discriminant and
    the same name, the right one wins.
    """

    def __setitem__(self, signature: Signature, proxy: Proxy):
        if signature in self:
            raise ValueError(f"Signature already registered: {signature}.")
        super().__setitem__(signature, proxy)

    def _find_most_specific(
            self, signatures: list[Signature], values: tuple, name: str
    ) -> Proxy:
        found = most_specific(signatures)
        if len(found) != 1:
            # Nothing was found, or several are as specific as each other.
            raise LookupError(values, name, found)
        return self[found[0]]

    def lookup(
            self,
            *args,
            name: str | None = None,
            sorter: Callable[[Proxy], Any] | None = None
    ) -> Iterator[Proxy]:
        """All that match, whatever their name if none is given.

        They go from the most specific to the most general, unless a sorter
        gives the value to sort them by. Equal ones are kept in the order of
        registration.
        """
        found = [
            signature for signature in self if signature.match(args, name)]
        if sorter is None:
            found = sort_by_specificity(found)
        else:
            found.sort(key=lambda signature: sorter(self[signature]))
        return (self[signature] for signature in found)

    def match_grouped(self, *args) -> dict[str, Proxy]:
        """The matches grouped by name: for each one, only the most specific.

        The names are in the order of registration.
        """
        names = {}
        checked = {}
        for signature in self:
            # Many components share the same types: they are checked once.
            types = signature.accepted
            matched = checked.get(types)
            if matched is None:
                matched = checked[types] = signature.match(args, None)
            if matched:
                names.setdefault(signature.name, []).append(signature)
        return {
            name: self._find_most_specific(signatures, args, name)
            for name, signatures in names.items()
        }

    def fetch(self, *args, name: str = DEFAULT) -> Proxy:
        """The most specific one with this name."""
        found = [
            signature for signature in self if signature.match(args, name)]
        return self._find_most_specific(found, args, name)

    def register(
            self,
            discriminant: Sequence[type],
            name: str = DEFAULT,
            **kwargs
    ):
        """Decorate a component to register it.

        The other arguments are those of `Proxy`.
        """
        def register_component(component):
            proxy = Proxy(component, name=name, **kwargs)
            signature = Signature(*discriminant, name=name)
            self[signature] = proxy
            return component

        return register_component


class TypedRegistry(Registry):
    """A registry whose discriminant is described by a named tuple.

        class Views(TypedRegistry):

            class Types(NamedTuple):
                request: type = Request
                view: type = Any

    It can be given in order, by name, or left to its defaults with `...`.
    """
    Types: ClassVar[type[NamedTuple]]

    def register(
        self,
        discriminant: Sequence[type] | Mapping[str, type] | EllipsisType,
        name: str = DEFAULT,
        **kwargs,
    ):
        if discriminant is ...:
            types = self.Types()
        elif isinstance(discriminant, Mapping):
            types = self.Types(**discriminant)
        elif isinstance(discriminant, Sequence):
            types = self.Types(*discriminant)
        else:
            raise TypeError(f"Unknown type of discriminant: {discriminant!r}.")
        return super().register(types, name, **kwargs)
