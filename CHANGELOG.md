# Changelog

## 0.3 (unreleased)

### Breaking changes

- The metadata given to `register` are checked by `beartype`. The `classifiers`
  have to be a `frozenset`: replace `classifiers=("listing",)` with
  `classifiers=frozenset({"listing"})`.
- An unknown argument of `register` is not a `TypeError` anymore: see `data`.
- `ProxyMetadata` has no default values anymore: they are those of `Proxy`.

### New features

- `ProxyMetadata.data` has the arguments of `register` that are not declared,
  like `icon="pencil"`. It is a read-only dict.

### Improvements

- `Registry.match_grouped` checks the types that several components share only
  once per call. The result is the same.

## 0.2 (2026-12-24)

### Breaking changes

- `Registry.lookup` takes the name as a keyword argument. **The former calls
  don't fail: they find nothing.** Replace `lookup(obj, None)` with
  `lookup(obj)`, and `lookup(obj, "edit")` with `lookup(obj, name="edit")`.
- `Registry.match` is removed. Use `lookup(..., name=name)`.
- The `sorter` of `lookup` receives the proxy, instead of a tuple with the
  signature and the proxy. `by_order` is provided.
- `Registry.match_grouped` has no `sorter` anymore, and raises a `LookupError`
  if several components with the same name are as specific as each other.
- The types of the discriminants are compared in order: the first one that
  differs decides. `(Page, Any)` is preferred to `(Any, Page)`, which used to
  be a `LookupError`. Nothing else changes.
- Registering the same discriminant and the same name twice raises a
  `ValueError`, instead of an `AssertionError`.
- The metadata are not set on the component anymore, only on its proxy.
- `ProxyMetadata.classifiers` is a `frozenset`.
- The first argument of `TypedRegistry.register` is named `discriminant`, as
  in `Registry`. It raises a `TypeError` if it is invalid, instead of a
  `NotImplementedError`.
- `SignatureResolver` and `base_sorter` are removed. The `signed` module is
  renamed `registry`.
- `plum-dispatch` is not a dependency anymore. `Signature` is now provided by
  this package, without `precedence`, variable arguments nor `from_callable`.
  A package importing `plum` must declare it.

### Fixes

- `Registry`: `a | b` did not find with `fetch` what came from `b`.
- `Registry`: `copy()` raised an error, `copy.copy()` shared the content of
  the original, and `fetch` failed after the deletion of a signature.
- `Registry.match_grouped` did not always choose the most specific component:
  it depended on the order of registration. So did `fetch` with `Any`,
  depending on the version of `plum-dispatch`.
- `Proxy`: registering the same component twice replaced the metadata of the
  first one, including its `conditions`.
- `Proxy` accepts the components that can't have new attributes, like a bound
  method.
- `TypedValue`: `a | b` returned a `dict`.
- `TypedSet`: `a | b` did not keep the type of a subclass.
- `ProxyMetadata`: the default `classifiers` were shared by all the proxies.

### Other changes

- `fetch` and `match_grouped` are about ten times faster for classes.
- `lookup` goes from the most specific to the most general, then by order of
  registration.
