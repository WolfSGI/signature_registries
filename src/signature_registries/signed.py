from inspect import isclass
from wrapt import ObjectProxy
from types import EllipsisType
from collections import UserDict
from collections.abc import Iterator, Mapping, Sequence
from typing import NamedTuple, Literal, ClassVar

from prejudice.errors import ConstraintsErrors
from prejudice.types import Predicate
from prejudice.utils import resolve_constraints
from .signature import Signature, most_specific, sort_by_specificity


DEFAULT = ""
Default = Literal[DEFAULT]


class ProxyMetadata(NamedTuple):
    callable: bool
    isclass: bool
    name: str = ""
    title: str = ""
    order: int = 0
    description: str = ""
    classifiers: set[str] = set()
    conditions: Sequence[Predicate] | None = None


class Proxy(ObjectProxy):
    __metadata__: ProxyMetadata

    def __init__(self, wrapped, **kwargs):
        super().__init__(wrapped)
        self.__metadata__ = ProxyMetadata(
            callable(wrapped),
            isclass(wrapped),
            **kwargs
        )

    def __evaluate__(self, *args, **kwargs) -> ConstraintsErrors | None:
        if self.__metadata__.conditions:
            return resolve_constraints(
                self.__metadata__.conditions, *args, **kwargs)

    def __call__(self, *args, **kwargs):
        return self.__wrapped__(*args, **kwargs)


class Registry(UserDict[Signature, ObjectProxy]):

    def __setitem__(self, signature: Signature, proxy: ObjectProxy):
        if signature in self:
            raise ValueError(f"Signature already registered: {signature}.")
        super().__setitem__(signature, proxy)

    def find_most_specific(
            self, signatures: list[Signature], values: tuple, name: str
    ) -> Proxy:
        found = most_specific(signatures)
        if len(found) != 1:
            # Nothing was found, or several are as specific as each other.
            raise LookupError(values, name, found)
        return self[found[0]]

    def lookup(self, *args, sorter=None) -> Iterator[Proxy]:
        """All that match, from the most specific to the most general.

        The last argument is the name, or None to accept any name.
        `sorter` is a sort key, receiving a signature and its proxy.
        """
        *values, name = args
        found = [
            signature for signature in self if signature.match(values, name)]
        if sorter is None:
            found = sort_by_specificity(found)
        else:
            found.sort(key=lambda signature: sorter(
                (signature, self[signature])))
        return (self[signature] for signature in found)

    def match(self, *args, name: str, sorter=None) -> Iterator[Proxy]:
        return self.lookup(*args, name, sorter=sorter)

    def match_grouped(self, *args) -> dict[str, Proxy]:
        """The most specific of each name, in the order of registration."""
        names = {}
        for signature in self:
            if signature.match(args, None):
                names.setdefault(signature.name, []).append(signature)
        return {
            name: self.find_most_specific(signatures, args, name)
            for name, signatures in names.items()
        }

    def fetch(self, *args, name: str = DEFAULT) -> Proxy:
        """The most specific one with this name."""
        found = [
            signature for signature in self if signature.match(args, name)]
        return self.find_most_specific(found, args, name)

    def register(
            self,
            discriminant: Sequence[type],
            name: str = DEFAULT,
            **kwargs
    ):
        def register_resolver(func):
            proxy = Proxy(func, name=name, **kwargs)
            signature = Signature(*discriminant, name=name)
            self[signature] = proxy
            return func

        return register_resolver


class TypedRegistry(Registry):
    Types: ClassVar[type[NamedTuple]]

    def register(
        self,
        types: Sequence[type] | Mapping[str, type] | EllipsisType,
        name: str = DEFAULT,
        **kwargs,
    ):
        if types is ...:
            discriminant = self.Types()
        elif isinstance(types, Mapping):
            discriminant = self.Types(**types)
        elif isinstance(types, Sequence):
            discriminant = self.Types(*types)
        else:
            raise NotImplementedError('Unknown type of discriminants.')
        return super().register(discriminant, name, **kwargs)
