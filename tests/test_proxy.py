import pytest
from prejudice.errors import ConstraintError
from signature_registries import Proxy, Registry


class Page:
    pass


class Image:
    pass


class Renderer:

    __slots__ = ()

    def __call__(self):
        return "slots"

    def render(self):
        return "method"


def show():
    return "show"


def refuse():
    raise ConstraintError("Refused.")


def test_proxy_call():
    assert Proxy(show, name="show")() == "show"


def test_proxy_metadata():
    proxy = Proxy(show, name="show", title="Show", order=2)
    assert proxy.__metadata__.name == "show"
    assert proxy.__metadata__.title == "Show"
    assert proxy.__metadata__.order == 2
    assert proxy.__metadata__.callable
    assert not proxy.__metadata__.isclass
    assert Proxy(Page).__metadata__.isclass


def test_proxy_metadata_leaves_the_wrapped_untouched():
    Proxy(show, name="show")
    assert not hasattr(show, "__metadata__")


def test_proxy_metadata_same_function_twice():
    registry = Registry()
    registry.register((Page,), name="page", title="Page")(show)
    registry.register((Image,), name="image", title="Image")(show)
    page = registry.fetch(Page(), name="page")
    image = registry.fetch(Image(), name="image")
    assert page.__metadata__.title == "Page"
    assert image.__metadata__.title == "Image"


@pytest.mark.parametrize("restricted_first", (True, False))
def test_proxy_conditions_same_function_twice(restricted_first):
    registry = Registry()
    entries = [("restricted", (refuse,)), ("free", None)]
    if not restricted_first:
        entries.reverse()
    for name, conditions in entries:
        registry.register((Page,), name=name, conditions=conditions)(show)
    assert registry.fetch(Page(), name="restricted").__evaluate__()
    assert not registry.fetch(Page(), name="free").__evaluate__()


@pytest.mark.parametrize("component, expected", (
    (Renderer(), "slots"),
    (Renderer().render, "method"),
    (dict, {}),
))
def test_proxy_metadata_without_attributes(component, expected):
    # These objects don't accept new attributes.
    proxy = Proxy(component, name="show")
    assert proxy.__metadata__.name == "show"
    assert proxy() == expected


def test_proxy_classifiers_are_not_shared():
    assert Proxy(show).__metadata__.classifiers == frozenset()
    with pytest.raises(AttributeError):
        Proxy(show).__metadata__.classifiers.add("admin")
