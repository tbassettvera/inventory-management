# Vue 3 optimization checklist

Each entry: what it looks like, why it costs something, how to fix it, and when to leave it alone. Use the "leave it alone" notes; a report full of false positives is worse than a short one.

## Contents
- Performance: P1-P8
- Reuse: R1-R5
- Structure: S1-S2

---

## Performance

### P1. Collection work in the template
```vue
<tr v-for="item in getForecastsByTrend('increasing').slice(0, 5)" :key="item.id">
<span>{{ items.filter(i => i.low).length }}</span>
```
Template expressions re-run on every render of the component, and any reactive change in the component triggers a render. A computed is cached until its own inputs change.

Fix: one computed per distinct list (`increasingForecasts`, `lowStockCount`). For a parameterized method called with a few fixed arguments, make one computed per argument, or one computed that groups everything at once (`forecastsByTrend.increasing`).

Leave alone: cheap formatting calls such as `formatCurrency(x)`, `t('key')` and `toFixed(2)`. They are O(1) and moving them to computeds adds noise.

### P2. v-for keys
`:key="index"` on a list that can be filtered, sorted or have rows inserted makes Vue patch the wrong DOM nodes, which breaks component state and input focus and costs extra patches. A missing key does the same. CLAUDE.md requires unique, stable keys.

Fix: use the record's natural id (`sku`, `id`, `month`, `order_number`). If rows truly have no identity, build one in the computed that produces them.

Leave alone: there is no exception; it is a project rule. Rate impact Low for static lists that never reorder, but still list it.

### P3. v-if together with v-for on one element
In Vue 3, `v-if` is evaluated before `v-for` on the same element, so it cannot see the loop variable, which is usually a bug. When it does work, it still evaluates once per item.

Fix: filter in a computed, or move `v-if` to a wrapping `<template>`.

### P4. Watcher used where a computed belongs
```js
watch(items, () => { total.value = items.value.reduce(...) })
```
This is extra state, can be stale for a tick, and is easy to get out of sync. Fix: `const total = computed(() => ...)`.

Also check for:
- `deep: true` on large objects, when watching a getter for the field that matters is enough.
- Several watchers on different filters that each trigger the same fetch. Combine them into one `watch([a, b, c], load)`.
- A `watch` whose source is the same ref it writes to.

### P5. In-place mutation inside a computed
```js
const sorted = computed(() => items.value.sort(...))
```
`.sort()` and `.reverse()` mutate the source array. That changes the ref's data for every other reader and can retrigger dependents.

Fix: copy first, with `[...items.value].sort(...)` or `items.value.toSorted(...)`.

Leave alone: sorting an array that was just created by `.map()` or `.filter()` in the same expression, which is already a copy. Read the code before reporting this.

### P6. Listener and timer leaks
`addEventListener`, `setInterval` or `setTimeout` in `onMounted` with no matching cleanup in `onUnmounted`. Every visit to the route adds another listener. Fix: store the handle and clean it up, or use a small composable that does both.

### P7. Avoidable child re-renders
A parent passing a new object or array literal (`:options="{ a: 1 }"`) or an inline arrow function to a heavy child creates a new prop identity on every render.

Fix: hoist the constant out of the template, or pass primitives.

Only report this when the child is genuinely expensive, such as a large SVG chart or a long table.

### P8. Redundant or sequential fetching
- The same endpoint is fetched by several sibling components on one page.
- Independent requests are awaited one after another instead of with `Promise.all`.
- A view refetches on filter changes even though it ignores filters.

Fix: `Promise.all`, lift the fetch to the parent, or drop the watcher.

---

## Reuse

### R1. Duplicated helper functions
The same `formatDate`, `translateCategory`, `currencySymbol`, or status-to-class map appears in several files. Diff the copies before suggesting a merge.

Copies that differ are the most valuable finding. A typical case is one copy converting currency and another only swapping the symbol. Report the difference as a bug risk, and say which version should win and why.

Fix:
- Pure functions go in `client/src/utils/<topic>.js`.
- Anything that needs `useI18n` (locale or currency) goes in a composable that calls `useI18n()` internally, such as `useFormatters()`.

Check `utils/` first; the helper may already exist there.

### R2. Repeated data-loading boilerplate
Several views repeat the same shape:
- `loading` / `error` / `data` refs
- `try { loading = true; data = await api.x(getCurrentFilters()) } catch { error = ... } finally { loading = false }`
- `watch(filters, load)` and `onMounted(load)`

Fix: a composable such as `useFilteredResource(fetcher, { watchFilters })` that returns `{ data, loading, error, reload }`.

Suggest this only when three or more views match closely, and show the proposed signature. Views that combine several requests or have custom post-processing may not fit; say which ones would stay as they are.

### R3. Repeated markup
Stat cards, status badges, the empty, loading and error blocks, and modal shells (overlay, header, close button) copied across files.

Fix: a small presentational component with props and slots.

Worth it when the copies are identical, or when they have drifted apart in ways the user did not intend. Not worth it for two short instances.

### R4. Re-implementing existing shared code
A component re-creates logic that already lives in `composables/` or `utils/`, for example its own filter refs instead of `useFilters()`, or its own currency formatting instead of `utils/currency.js`. Always check those folders first.

### R5. Duplicated translation maps
The same `'Circuit Boards': t('categories.circuitBoards')` style map in several files.

Fix: one shared map or helper, such as `translateCategory` in a composable. This also keeps new categories from being added to only one copy.

---

## Structure

### S1. Oversized components
Size alone is not a finding; the scanner's line counts only tell you where to look. Look for independent sections inside one file, each with its own refs, computeds and markup, that share nothing but the page.

Fix: split along those seams into child components that receive data via props, and say what each child owns.

Leave alone: long files that are mostly CSS, or a single cohesive table. Large `<style>` blocks are not a performance problem.

### S2. Logic that belongs outside the component
Business rules such as the restocking priority fill, revenue goals, or status thresholds embedded in a view are hard to test and to reuse.

Fix: move pure functions to `utils/`, where a unit test can reach them.

Suggest this when the logic is non-trivial or used, or likely to be used, in more than one place.
