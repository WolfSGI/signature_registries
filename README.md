# signature_registries

Registries of components, found by **name** and by the **types** of the
arguments.

Think of the named multi-adapters of `zope.interface`, without the interfaces:
plain classes are enough, and registries are merged with `|`.

```
pip install signature_registries
```

## Registering and fetching

A component is registered for a *discriminant*, which is a sequence of types,
and a *name*, which is the key. The name tells what the component is for, and
the discriminant which one to use.

```python
from signature_registries import Registry


class User: ...
class Admin(User): ...
class Page: ...


views = Registry()


@views.register((User, Page), name="edit")
def suggest_changes(user, page):
    return "suggest"


@views.register((Admin, Page), name="edit")
def edit_page(user, page):
    return "edit"


@views.register((User, Page), name="history")
def show_history(user, page):
    return "history"
```

`fetch` returns the most specific component with this name:

```python
view = views.fetch(Admin(), Page(), name="edit")
assert view(Admin(), Page()) == "edit"

view = views.fetch(User(), Page(), name="edit")
assert view(User(), Page()) == "suggest"
```

It raises a `LookupError` if there is none. The order of registration never
decides.

`match_grouped` does the same for every name, and returns a dict. This is what
a menu needs:

```python
menu = views.match_grouped(Admin(), Page())
assert list(menu) == ["edit", "history"]
assert menu["edit"](Admin(), Page()) == "edit"
```

`lookup` returns all that match:

```python
found = views.lookup(Admin(), Page(), name="edit")
assert [view(Admin(), Page()) for view in found] == ["edit", "suggest"]
```

Without a `sorter`, they go from the most specific to the most general. To list
many components, like the subscribers of an event, give `sorter=by_order`: it
follows their [`order`](#order), and is faster.

### Which one is preferred

The types are compared **in order: the first one that differs decides**,
whatever the next ones. So the first arguments are the most important. This is
how a theme can take over a whole site, with a class of request:

```python
class Request: ...
class DarkTheme(Request): ...


elements = Registry()


@elements.register((Request, Page), name="header")
def page_header(request, context):
    return "page header"


@elements.register((DarkTheme, object), name="header")
def dark_header(request, context):
    return "dark header"


header = elements.fetch(Request(), Page(), name="header")
assert header(Request(), Page()) == "page header"

# More general for the context, but the request comes first.
header = elements.fetch(DarkTheme(), Page(), name="header")
assert header(DarkTheme(), Page()) == "dark header"
```

The next arguments decide between components with the same first types. To
make an exception for a context, repeat what comes before it:

```python
@elements.register((DarkTheme, Page), name="header")
def dark_page_header(request, context):
    return "dark page header"


header = elements.fetch(DarkTheme(), Page(), name="header")
assert header(DarkTheme(), Page()) == "dark page header"
```

A `LookupError` is raised if the first types that differ can't be compared:
for an argument that inherits from both `Page` and `Image`, with a component
for each.

## Metadata

`register` also accepts a `title`, a `description`, an `order`, `classifiers`
and `conditions`. They are found in the `__metadata__` of what the registry
returns. The component itself is left untouched, so it can be registered
several times.

They are checked by `beartype` when the component is registered: an `order="3"`
raises an error.

### Order

This is useful for the subscribers of an event, which must all be called:

```python
from signature_registries import by_order

subscribers = Registry()


@subscribers.register((Page,), name="index", order=2)
def index(page):
    return "index"


@subscribers.register((Page,), name="validate", order=1)
def validate(page):
    return "validate"


called = [
    subscriber(Page())
    for subscriber in subscribers.lookup(Page(), sorter=by_order)
]
assert called == ["validate", "index"]
```

Without a sorter, the order is not used.

### Classifiers

They put a component in one or several groups:

```python
@views.register(
    (User, Page), name="password", title="Password",
    classifiers=["UserPreferences"])
def change_password(user, page):
    return "password"


titles = [
    view.__metadata__.title
    for view in views.match_grouped(User(), Page()).values()
    if "UserPreferences" in view.__metadata__.classifiers
]
assert titles == ["Password"]
```

Any iterable of strings will do: it becomes a `frozenset`. A string alone raises
a `TypeError`.

### Conditions

They are functions raising a `ConstraintError`, from the `prejudice` package:

```python
from prejudice.errors import ConstraintError


def is_admin(user, page):
    if not isinstance(user, Admin):
        raise ConstraintError("Only for administrators.")


@views.register((User, Page), name="delete", conditions=(is_admin,))
def delete_page(user, page):
    return "deleted"


view = views.fetch(User(), Page(), name="delete")
assert view.__evaluate__(User(), Page())
assert view.__evaluate__(Admin(), Page()) is None
```

**A registry never evaluates the conditions.** `fetch` returns the component
even if they refuse it: call `__evaluate__` before using it.

### Other data

Any other argument is put in `data`, a read-only dict, without being checked:

```python
@views.register((User, Page), name="share", title="Share", icon="link")
def share_page(user, page):
    return "shared"


view = views.fetch(User(), Page(), name="share")
assert view.__metadata__.title == "Share"
assert view.__metadata__.data == {"icon": "link"}
```

A mistake in the name of an argument is thus not an error: `tilte="Share"` is in
`data`.

## Describing the discriminant

With a `TypedRegistry`, the types have a name and a default:

```python
from typing import Any, NamedTuple
from signature_registries import TypedRegistry


class Slots(TypedRegistry):

    class Types(NamedTuple):
        user: type = User
        context: type = Any


slots = Slots()


@slots.register(..., name="footer")
def footer(user, context):
    return "footer"


@slots.register({"context": Page}, name="footer")
def page_footer(user, context):
    return "page footer"


assert slots.fetch(User(), None, name="footer")(User(), None) == "footer"
assert slots.fetch(User(), Page(), name="footer")(User(), None) == (
    "page footer")
```

The discriminant can also be given in order, like `(User, Page)`.

## Merging

`|` creates a registry, and leaves the others untouched. `|=` updates one:

```python
theme = Slots()


@theme.register(..., name="footer")
def other_footer(user, context):
    return "other footer"


merged = slots | theme
assert merged.fetch(User(), None, name="footer")(User(), None) == (
    "other footer")
assert slots.fetch(User(), None, name="footer")(User(), None) == "footer"
```

For the same discriminant and the same name, the right one wins. Registering
it twice in the same registry raises a `ValueError`.

## Types

A discriminant accepts:

- **classes**, including abstract ones, `Any`, and unions like `Page | None`.
  They are checked with `isinstance`;
- **other type hints**, like `list[str]`, `Literal["draft"]` or `type[Page]`.
  They are checked by `beartype`, which is slower.

```python
exports = Registry()
exports.register((list[str],), name="csv")(lambda rows: "strings")
exports.register((list[int],), name="csv")(lambda rows: "integers")
assert exports.fetch(["a", "b"], name="csv")([]) == "strings"
assert exports.fetch([1, 2], name="csv")([]) == "integers"
```

Two things to know about the content of the containers:

- an empty list is both a `list[str]` and a `list[int]`. In the example above,
  `fetch` would raise a `LookupError`;
- `beartype` only checks **one item, chosen at random**. The result for a list
  mixing strings and integers is not predictable.

A protocol must accept `issubclass`: it has to be decorated with
`runtime_checkable`, and to only have methods.

## Dicts of types

`TypedValue` and `TypedSet` are simpler. Their keys are types, without a name,
and `lookup` follows the inheritance:

```python
from signature_registries import TypedSet, TypedValue

icons = TypedValue()
icons[User] = "user.png"
icons[Admin] = "admin.png"
assert list(icons.lookup(Admin)) == ["admin.png", "user.png"]

permissions = TypedSet()
permissions.add(User, "read")
permissions.add(Admin, "write")
assert list(permissions.lookup(Admin())) == ["write", "read"]
```

Both are merged with `|` and `|=` too: the right value wins in a `TypedValue`,
and the sets are united in a `TypedSet`.
