from collections.abc import Sequence
from types import NoneType, UnionType
from typing import Any, Union, get_args, get_origin


def expand_type(hint) -> tuple[type, ...] | None:
    """The classes accepted by a type hint, or None if it accepts anything.

    Classes, unions of classes and Any are supported.
    """
    if hint is Any:
        return None
    if hint is None:
        return (NoneType,)
    if isinstance(hint, type) and get_origin(hint) is None:
        # Some protocols refuse this check: better now than while matching.
        issubclass(NoneType, hint)
        return (hint,)
    if get_origin(hint) in (Union, UnionType):
        members = [expand_type(member) for member in get_args(hint)]
        if None in members:
            return None
        classes = {cls for member in members for cls in member}
        # A | B is A, if B is a subclass of A.
        return tuple(
            cls for cls in classes
            if not any(cls is not other and issubclass(cls, other)
                       for other in classes))
    raise TypeError(f"Unsupported type in a signature: {hint!r}.")


def is_covered(classes, others) -> bool:
    """Whether the types accepting `classes` are accepted by `others`."""
    if others is None:
        return True
    if classes is None:
        return False
    for cls in classes:
        if not issubclass(cls, others):
            return False
    return True


class Signature:
    """The types of the arguments and the name of a registration."""

    __slots__ = ("types", "name", "classes", "key")

    def __init__(self, *types, name: str = ""):
        self.types = types
        self.name = name
        self.classes = tuple([expand_type(hint) for hint in types])
        self.key = (name, tuple([
            classes and frozenset(classes) for classes in self.classes]))

    def __repr__(self) -> str:
        types = ", ".join(
            getattr(hint, "__qualname__", None) or str(hint)
            for hint in self.types)
        return f"Signature({types}, name={self.name!r})"

    def __hash__(self) -> int:
        return hash(self.key)

    def __eq__(self, other) -> bool:
        if not isinstance(other, Signature):
            return NotImplemented
        return self.key == other.key

    def match(self, values: Sequence, name: str | None) -> bool:
        """Whether the values are instances of the types.

        Without a name, any name is accepted.
        """
        if name is not None and name != self.name:
            return False
        if len(values) != len(self.classes):
            return False
        for value, classes in zip(values, self.classes):
            if classes is not None and not isinstance(value, classes):
                return False
        return True

    def is_more_specific(self, other: "Signature") -> bool:
        """Whether `other` accepts all that this signature does, and more."""
        if self.name != other.name or len(self.classes) != len(other.classes):
            return False
        for classes, others in zip(self.classes, other.classes):
            if not is_covered(classes, others):
                return False
        return self.key != other.key


def most_specific(signatures: list[Signature]) -> list[Signature]:
    """The signatures for which no other one is more specific."""
    if len(signatures) < 2:
        return signatures
    return [
        signature for signature in signatures
        if not any([other.is_more_specific(signature) for other in signatures])
    ]


def sort_by_specificity(signatures: list[Signature]) -> list[Signature]:
    """From the most specific to the most general.

    Signatures that can't be compared are kept in the same order.
    """
    ordered = []
    while signatures:
        found = most_specific(signatures)
        ordered.extend(found)
        signatures = [
            signature for signature in signatures if signature not in found]
    return ordered
