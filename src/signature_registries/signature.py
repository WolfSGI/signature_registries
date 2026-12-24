from collections.abc import Sequence
from functools import reduce
from operator import or_
from types import NoneType, UnionType
from typing import Any, Literal, Union, get_args, get_origin
from beartype.door import TypeHint
from beartype.roar import (
    BeartypeDoorIsSubhintException, BeartypeDoorNonpepException)


def replace_nested_any(hint):
    """list[Any] becomes list[object].

    For beartype, Any is as specific as any other type.
    """
    if hint is Any:
        return object
    if isinstance(hint, list):
        # The parameters of a Callable.
        return [replace_nested_any(member) for member in hint]
    origin = get_origin(hint)
    if origin is None or origin is Literal:
        return hint
    members = tuple(replace_nested_any(member) for member in get_args(hint))
    if members == get_args(hint):
        return hint
    if origin is UnionType:
        return reduce(or_, members)
    return origin[members]


def expand_type(hint) -> tuple[type, ...] | TypeHint | None:
    """What a type hint accepts: some classes, or anything if it is None.

    Classes and their unions are by far the most common, and don't need more
    than isinstance and issubclass. The others are left to beartype.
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
        if all([isinstance(member, tuple) for member in members]):
            classes = {cls for member in members for cls in member}
            # A | B is A, if B is a subclass of A.
            return tuple(
                cls for cls in classes
                if not any(cls is not other and issubclass(cls, other)
                           for other in classes))
    if isinstance(hint, str):
        raise TypeError(f"Unsupported type in a signature: {hint!r}.")
    try:
        return TypeHint(replace_nested_any(hint))
    except BeartypeDoorNonpepException as exc:
        raise TypeError(
            f"Unsupported type in a signature: {hint!r}.") from exc


def is_covered(accepted, others) -> bool:
    """Whether all that is accepted is also accepted by the others."""
    if others is None:
        return True
    if accepted is None:
        return False
    if isinstance(accepted, tuple) and isinstance(others, tuple):
        for cls in accepted:
            if not issubclass(cls, others):
                return False
        return True
    if isinstance(accepted, tuple):
        accepted = TypeHint(Union[accepted])
    if isinstance(others, tuple):
        others = TypeHint(Union[others])
    try:
        return accepted <= others
    except BeartypeDoorIsSubhintException:
        # beartype can't compare them: neither one is preferred.
        return False


class Signature:
    """The types of the arguments and the name of a registration."""

    __slots__ = ("types", "name", "accepted", "key")

    def __init__(self, *types, name: str = ""):
        self.types = types
        self.name = name
        self.accepted = tuple([expand_type(hint) for hint in types])
        self.key = (name, tuple([
            frozenset(accepted) if isinstance(accepted, tuple)
            else accepted and accepted.hint
            for accepted in self.accepted]))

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
        if len(values) != len(self.accepted):
            return False
        for value, accepted in zip(values, self.accepted):
            if accepted is None:
                continue
            if isinstance(accepted, tuple):
                if not isinstance(value, accepted):
                    return False
            elif not accepted.is_bearable(value):
                return False
        return True

    def is_covered_by(self, other: "Signature") -> bool:
        """Whether `other` accepts all that this signature does."""
        if self.name != other.name:
            return False
        if len(self.accepted) != len(other.accepted):
            return False
        for accepted, others in zip(self.accepted, other.accepted):
            if not is_covered(accepted, others):
                return False
        return True

    def is_more_specific(self, other: "Signature") -> bool:
        """Whether this signature is preferred to `other`.

        The types are compared in order, and the first one that differs
        decides, whatever the next ones. If these two can't be compared,
        neither signature is preferred.
        """
        if self.name != other.name:
            return False
        if len(self.accepted) != len(other.accepted):
            return False
        for accepted, others in zip(self.accepted, other.accepted):
            covered = is_covered(accepted, others)
            if not covered or not is_covered(others, accepted):
                return covered
        return False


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
