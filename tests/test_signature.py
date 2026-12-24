import pytest
from abc import ABC
from collections.abc import Sequence
from typing import Any, Literal, Protocol, Union
from signature_registries import Signature


class Page:
    pass


class HomePage(Page):
    pass


class Image:
    pass


class Visible(ABC):
    pass


Visible.register(Image)


class Titled(Protocol):
    title: str


@pytest.mark.parametrize("hint, value, expected", (
    (Page, Page(), True),
    (Page, HomePage(), True),
    (HomePage, Page(), False),
    (Visible, Image(), True),
    (Visible, Page(), False),
    (Any, None, True),
    (None, None, True),
    (None, Page(), False),
    (Page | None, None, True),
    (Union[Page, Image], Image(), True),
    (Page | Image, None, False),
    (Page | Any, Image(), True),
    (list[int], [1, 2], True),
    (list[int], ["a", "b"], False),
    (list[int], [], True),
    (list[int] | None, None, True),
    (list[int] | None, ["a"], False),
    (list[Any], ["a"], True),
    (dict[str, int], {"a": 1}, True),
    (dict[str, int], {"a": "b"}, False),
    (type[Page], HomePage, True),
    (type[Page], Image, False),
    (Literal["show"], "show", True),
    (Literal["show"], "edit", False),
))
def test_signature_match(hint, value, expected):
    assert Signature(hint).match((value,), None) is expected


def test_signature_match_name():
    signature = Signature(Page, name="show")
    assert signature.match((Page(),), "show")
    assert signature.match((Page(),), None)
    assert not signature.match((Page(),), "edit")


def test_signature_match_number_of_values():
    signature = Signature(Page, Any)
    assert not signature.match((Page(),), None)
    assert not signature.match((Page(), None, None), None)


@pytest.mark.parametrize("specific, general", (
    ((HomePage,), (Page,)),
    ((Page,), (Any,)),
    ((object,), (Any,)),
    ((Image,), (Visible,)),
    ((Page,), (Page | None,)),
    ((HomePage | None,), (Page | None,)),
    ((HomePage, Any), (Page, Any)),
    ((list[int],), (list,)),
    ((list[int],), (list[Any],)),
    ((list[int],), (Sequence[int],)),
    ((list[int],), (list[int] | None,)),
    ((list[HomePage],), (list[Page],)),
    ((list,), (object,)),
    ((list[int],), (Any,)),
    ((Literal["show"],), (str,)),
))
def test_signature_is_more_specific(specific, general):
    specific, general = Signature(*specific), Signature(*general)
    assert specific.is_more_specific(general)
    assert not general.is_more_specific(specific)


@pytest.mark.parametrize("left, right", (
    (Signature(Page), Signature(Page)),
    (Signature(Page), Signature(Image)),
    # The first types can't be compared: the next ones don't matter.
    (Signature(Page, Page), Signature(Image, Any)),
    (Signature(HomePage), Signature(Page, Any)),
    (Signature(list[int]), Signature(list[str])),
    (Signature(HomePage, name="show"), Signature(Page, name="edit")),
))
def test_signature_not_comparable(left, right):
    assert not left.is_more_specific(right)
    assert not right.is_more_specific(left)


def test_signature_is_covered_by():
    expected = Signature(Page, Page)
    assert Signature(Page, Page).is_covered_by(expected)
    assert Signature(Page, HomePage).is_covered_by(expected)
    # Preferred because of the first type, but it accepts something else.
    other = Signature(HomePage, Any)
    assert other.is_more_specific(expected)
    assert not other.is_covered_by(expected)


@pytest.mark.parametrize("preferred, other", (
    ((Page, Any), (Any, Page)),
    ((HomePage, Any), (Page, HomePage)),
    ((Page, HomePage, Any), (Page, Page, HomePage)),
    ((Page, Image), (Page | Image, HomePage)),
))
def test_signature_first_different_type_decides(preferred, other):
    preferred, other = Signature(*preferred), Signature(*other)
    assert preferred.is_more_specific(other)
    assert not other.is_more_specific(preferred)


def test_signature_equality():
    assert Signature(Page, name="show") == Signature(Page, name="show")
    assert Signature(Page, name="show") != Signature(Page, name="edit")
    assert Signature(Page) != Signature(HomePage)
    assert Signature(Any) != Signature(object)
    assert Signature(Page) != "Page"

    # The order of a union doesn't matter, nor do its redundant members.
    signature = Signature(Page | Image)
    assert signature == Signature(Image | Page | HomePage)
    assert hash(signature) == hash(Signature(Image | Page | HomePage))


def test_signature_representation():
    assert repr(Signature(Page, Any, name="show")) == (
        "Signature(Page, Any, name='show')")


@pytest.mark.parametrize(
    "hint", ("Page", Titled, 3))
def test_signature_unsupported_type(hint):
    with pytest.raises(TypeError):
        Signature(hint)
