import pytest
from signature_registries import TypedValue


class Page:
    pass


class HomePage(Page):
    pass


class Image:
    pass


@pytest.fixture
def pages():
    values = TypedValue()
    values[Page] = "page"
    return values


@pytest.fixture
def images():
    values = TypedValue()
    values[Image] = "image"
    return values


def test_typed_value_lookup(pages):
    pages[HomePage] = "home"
    assert list(pages.lookup(HomePage)) == ["home", "page"]
    assert list(pages.lookup(HomePage())) == ["home", "page"]
    assert list(pages.lookup(Page)) == ["page"]
    assert list(pages.lookup(Image)) == []


def test_typed_value_or(pages, images):
    merged = pages | images
    assert type(merged) is TypedValue
    assert list(merged.lookup(HomePage)) == ["page"]
    assert list(merged.lookup(Image)) == ["image"]
    # The operands are left untouched.
    assert pages == {Page: "page"}
    assert images == {Image: "image"}


def test_typed_value_or_right_wins(pages):
    assert (pages | {Page: "other"})[Page] == "other"


def test_typed_value_or_subclass(images):

    class Titles(TypedValue):
        pass

    assert type(Titles() | images) is Titles


def test_typed_value_or_wrong_type(pages):
    with pytest.raises(TypeError):
        pages | 3


def test_typed_value_ior(pages, images):
    values = pages
    values |= images
    assert values is pages
    assert list(values.lookup(Image)) == ["image"]
