import pytest
from signature_registries import TypedSet


class Page:
    pass


class HomePage(Page):
    pass


class Image:
    pass


@pytest.fixture
def pages():
    components = TypedSet()
    components.add(Page, "page")
    return components


@pytest.fixture
def others():
    components = TypedSet()
    components.add(Page, "other")
    components.add(Image, "image")
    return components


def test_typed_set_lookup(pages):
    pages.add(HomePage, "home")
    assert list(pages.lookup(HomePage)) == ["home", "page"]
    assert list(pages.lookup(HomePage())) == ["home", "page"]
    assert list(pages.lookup(Page)) == ["page"]
    assert list(pages.lookup(Image)) == []


def test_typed_set_lookup_same_component_twice(pages):
    # A component is unique for a class, not among its parents.
    pages.add(Page, "page")
    pages.add(HomePage, "page")
    assert list(pages.lookup(HomePage)) == ["page", "page"]


def test_typed_set_or(pages, others):
    merged = pages | others
    assert type(merged) is TypedSet
    assert merged == {Page: {"page", "other"}, Image: {"image"}}


def test_typed_set_or_keeps_the_operands(pages, others):
    merged = pages | others
    merged.add(Page, "new")
    merged.add(Image, "new")
    assert pages == {Page: {"page"}}
    assert others == {Page: {"other"}, Image: {"image"}}


def test_typed_set_or_subclass(pages):

    class Components(TypedSet):
        pass

    assert type(Components() | pages) is Components


def test_typed_set_or_wrong_type(pages):
    with pytest.raises(TypeError):
        pages | 3


def test_typed_set_ior(pages, others):
    components = pages
    components |= others
    assert components is pages
    assert components == {Page: {"page", "other"}, Image: {"image"}}

    components.add(Image, "new")
    assert others == {Page: {"other"}, Image: {"image"}}


def test_typed_set_ior_wrong_type(pages):
    with pytest.raises(TypeError):
        pages |= 3
