import copy
import pytest
from itertools import permutations
from typing import Any, NamedTuple
from signature_registries import Registry, TypedRegistry


class Page:
    pass


class HomePage(Page):
    pass


class Image:
    pass


class Views(TypedRegistry):

    class Types(NamedTuple):
        view: type = Any


def page():
    return "page"


def home():
    return "home"


def image():
    return "image"


@pytest.fixture
def pages():
    registry = Registry()
    registry.register((Page,), name="show")(page)
    return registry


@pytest.fixture
def images():
    registry = Registry()
    registry.register((Image,), name="show")(image)
    return registry


def test_registry_fetch_most_specific(pages):
    pages.register((HomePage,), name="show")(home)
    assert pages.fetch(Page(), name="show")() == "page"
    assert pages.fetch(HomePage(), name="show")() == "home"


@pytest.mark.parametrize("reverse", (False, True))
def test_registry_fetch_any_is_the_least_specific(reverse):
    registry = Registry()
    for view, func in sorted(
            ((Any, home), (Page, page)),
            key=lambda x: x[1].__name__, reverse=reverse):
        registry.register((view,), name="show")(func)
    assert registry.fetch(Page(), name="show")() == "page"
    assert registry.fetch(Image(), name="show")() == "home"


def test_registry_fetch_unknown(pages):
    with pytest.raises(LookupError):
        pages.fetch(Image(), name="show")
    with pytest.raises(LookupError):
        pages.fetch(Page(), name="unknown")


def test_registry_fetch_ambiguous():
    registry = Registry()
    registry.register((Page, Any), name="show")(page)
    registry.register((Any, Image), name="show")(image)
    with pytest.raises(LookupError):
        registry.fetch(Page(), Image(), name="show")


def test_registry_register_twice(pages):
    with pytest.raises(ValueError):
        pages.register((Page,), name="show")(home)
    assert pages.fetch(Page(), name="show")() == "page"


def test_registry_or(pages, images):
    merged = pages | images
    assert merged.fetch(Page(), name="show")() == "page"
    assert merged.fetch(Image(), name="show")() == "image"
    # The operands are left untouched.
    assert len(merged) == 2
    assert len(pages) == len(images) == 1


def test_registry_or_right_wins(pages):
    other = Registry()
    other.register((Page,), name="show")(home)
    assert (pages | other).fetch(Page(), name="show")() == "home"
    assert (other | pages).fetch(Page(), name="show")() == "page"


def test_registry_or_wrong_type(pages):
    with pytest.raises(TypeError):
        pages | 3


def test_registry_ior(pages, images):
    registry = pages
    registry |= images
    assert registry is pages
    assert registry.fetch(Page(), name="show")() == "page"
    assert registry.fetch(Image(), name="show")() == "image"
    assert len(images) == 1


def test_registry_ior_right_wins(pages):
    other = Registry()
    other.register((Page,), name="show")(home)
    pages |= other
    assert pages.fetch(Page(), name="show")() == "home"


@pytest.mark.parametrize("duplicate", (Registry.copy, copy.copy))
def test_registry_copy(pages, images, duplicate):
    copied = duplicate(pages)
    copied |= images
    assert copied.fetch(Page(), name="show")() == "page"
    assert copied.fetch(Image(), name="show")() == "image"
    with pytest.raises(LookupError):
        pages.fetch(Image(), name="show")


def test_registry_delete(pages):
    before = set(pages)
    pages.register((HomePage,), name="show")(home)
    signature, = set(pages) - before
    del pages[signature]
    assert pages.fetch(HomePage(), name="show")() == "page"


def test_typed_registry_or():
    left, right = Views(), Views()
    left.register(..., name="show")(page)
    right.register({"view": Image}, name="show")(image)
    merged = left | right
    assert type(merged) is Views
    assert merged.fetch(Page(), name="show")() == "page"
    assert merged.fetch(Image(), name="show")() == "image"


def names_of(proxies):
    return [proxy() for proxy in proxies]


def test_registry_lookup_order():
    registry = Registry()
    registry.register((Any,), name="show")(image)
    registry.register((Page,), name="show")(page)
    registry.register((HomePage,), name="show")(home)
    assert names_of(registry.lookup(HomePage(), "show")) == [
        "home", "page", "image"]
    assert names_of(registry.lookup(Page(), "show")) == ["page", "image"]
    assert names_of(registry.match(Image(), name="show")) == ["image"]


def test_registry_lookup_any_name(pages):
    pages.register((Page,), name="edit")(home)
    assert names_of(pages.lookup(Page(), None)) == ["page", "home"]
    assert names_of(pages.lookup(Page(), "edit")) == ["home"]


def test_registry_lookup_sorter():
    registry = Registry()
    registry.register((HomePage,), name="a", order=2)(home)
    registry.register((Page,), name="b", order=1)(page)
    found = registry.lookup(
        HomePage(), None, sorter=lambda x: x[1].__metadata__.order)
    assert names_of(found) == ["page", "home"]


@pytest.mark.parametrize("order", tuple(permutations(range(5))))
def test_registry_match_grouped_most_specific(order):
    entries = (
        (Any, "show", image), (Page, "show", page), (HomePage, "show", home),
        (Any, "edit", image), (Page, "edit", page),
    )
    registry = Registry()
    for index in order:
        view, name, func = entries[index]
        registry.register((view,), name=name)(func)
    grouped = registry.match_grouped(HomePage())
    assert grouped["show"]() == "home"
    assert grouped["edit"]() == "page"


def test_registry_match_grouped_order(pages):
    pages.register((Page,), name="edit")(page)
    pages.register((HomePage,), name="show")(home)
    assert list(pages.match_grouped(HomePage())) == ["show", "edit"]


def test_registry_match_grouped_ambiguous():
    registry = Registry()
    registry.register((Page, Any), name="show")(page)
    registry.register((Any, Image), name="show")(image)
    assert registry.match_grouped(Page(), Page())["show"]() == "page"
    with pytest.raises(LookupError):
        registry.match_grouped(Page(), Image())


def test_registry_match_grouped_nothing(pages):
    assert pages.match_grouped(Image()) == {}
