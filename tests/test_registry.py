import copy
import pytest
from collections.abc import Iterable
from itertools import permutations
from typing import Any, NamedTuple
from signature_registries import Registry, TypedRegistry, by_order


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


@pytest.mark.parametrize("reverse", (False, True))
def test_registry_first_type_decides(reverse):
    components = [((Page, Any), page), ((Any, Image), image)]
    if reverse:
        # The order of registration doesn't matter.
        components.reverse()
    registry = Registry()
    for discriminant, component in components:
        registry.register(discriminant, name="show")(component)

    assert registry.fetch(Page(), Image(), name="show")() == "page"
    assert registry.fetch(Image(), Image(), name="show")() == "image"
    assert registry.match_grouped(Page(), Image())["show"]() == "page"
    assert [found() for found in registry.lookup(Page(), Image())] == [
        "page", "image"]


def test_registry_theme():
    """A request marked with a theme has the last word."""
    class Request: ...
    class DarkTheme(Request): ...

    registry = Registry()
    registry.register((Request, HomePage, Image), name="logo")(home)
    registry.register((DarkTheme, Any, Any), name="logo")(lambda: "dark")
    registry.register((Request, Any, Any), name="footer")(page)

    values = HomePage(), Image()
    assert registry.fetch(Request(), *values, name="logo")() == "home"
    assert registry.fetch(DarkTheme(), *values, name="logo")() == "dark"
    # What the theme does not define is the one of the site.
    assert registry.fetch(DarkTheme(), *values, name="footer")() == "page"


def test_registry_fetch_ambiguous():
    class Both(Page, Image): ...

    registry = Registry()
    registry.register((Page, Any), name="show")(page)
    registry.register((Image, Any), name="show")(image)
    with pytest.raises(LookupError):
        registry.fetch(Both(), None, name="show")


def test_registry_undecidable_types():
    # beartype raises its own error when it has to compare these two.
    registry = Registry()
    registry.register((dict[str, int],), name="show")(page)
    registry.register((Iterable[str],), name="show")(image)
    value = {"a": 1}
    with pytest.raises(LookupError):
        registry.fetch(value, name="show")
    with pytest.raises(LookupError):
        registry.match_grouped(value)
    assert [found() for found in registry.lookup(value)] == ["page", "image"]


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
    assert names_of(registry.lookup(HomePage(), name="show")) == [
        "home", "page", "image"]
    assert names_of(registry.lookup(Page(), name="show")) == ["page", "image"]
    assert names_of(registry.lookup(Image(), name="show")) == ["image"]


def test_registry_lookup_any_name(pages):
    pages.register((Page,), name="edit")(home)
    assert names_of(pages.lookup(Page())) == ["page", "home"]
    assert names_of(pages.lookup(Page(), name="edit")) == ["home"]


def test_registry_lookup_sorter():
    registry = Registry()
    registry.register((HomePage,), name="a", order=2)(home)
    registry.register((Page,), name="b", order=1)(page)
    registry.register((HomePage,), name="c", order=1)(image)
    assert names_of(registry.lookup(HomePage(), sorter=by_order)) == [
        "page", "image", "home"]
    assert names_of(registry.lookup(Page(), sorter=by_order)) == ["page"]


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
    registry.register((Image, Any), name="show")(image)
    assert registry.match_grouped(Page(), None)["show"]() == "page"

    class Both(Page, Image): ...

    with pytest.raises(LookupError):
        registry.match_grouped(Both(), None)


def test_registry_match_grouped_checks_shared_types_once():
    checked = []

    class Checked(type):
        def __instancecheck__(cls, value):
            checked.append(value)
            return super().__instancecheck__(value)

    class Item(metaclass=Checked):
        pass

    class Document(Item):
        pass

    registry = Registry()
    for name in ("show", "edit", "delete"):
        registry.register((Item,), name=name)(lambda: None)

    document = Document()
    for value, names in (
            (document, ["show", "edit", "delete"]), ("other", [])):
        checked.clear()
        assert list(registry.match_grouped(value)) == names
        assert checked == [value]


def test_registry_match_grouped_nothing(pages):
    assert pages.match_grouped(Image()) == {}


def test_registry_group_views_by_classifiers():

    def names_in(views, view, classifier):
        return [
            name for name, proxy in views.match_grouped(view).items()
            if classifier in proxy.__metadata__.classifiers
        ]

    preferences = frozenset({"UserPreferences"})
    views = Views()
    views.register(..., name="index")(page)
    views.register(..., name="password", classifiers=preferences)(page)
    views.register(
        ..., name="avatar", classifiers=preferences | {"Media"})(image)
    views.register(
        {"view": Image}, name="crop", classifiers=frozenset({"Media"}))(image)

    # A page can be in several groups, or in none.
    assert names_in(views, Page(), "UserPreferences") == ["password", "avatar"]
    assert names_in(views, Page(), "Media") == ["avatar"]
    assert names_in(views, Image(), "Media") == ["avatar", "crop"]
    assert names_in(views, Page(), "Unknown") == []

    # The most specific replaces the other one, classifiers included.
    views.register({"view": HomePage}, name="password")(home)
    assert names_in(views, HomePage(), "UserPreferences") == ["avatar"]
    assert names_in(views, Page(), "UserPreferences") == ["password", "avatar"]

    # The groups are kept when merging.
    others = Views()
    others.register(..., name="language", classifiers=preferences)(page)
    assert names_in(views | others, Page(), "UserPreferences") == [
        "password", "avatar", "language"]


@pytest.mark.parametrize("discriminant", (
    ..., (), (Any,), [Any], {}, {"view": Any}))
def test_typed_registry_discriminant(discriminant):
    views = Views()
    views.register(discriminant, name="show")(page)
    assert views.fetch(Image(), name="show")() == "page"


@pytest.mark.parametrize("discriminant", (
    Page, None, {"unknown": Page}, (Page, Page)))
def test_typed_registry_wrong_discriminant(discriminant):
    with pytest.raises(TypeError):
        Views().register(discriminant, name="show")
