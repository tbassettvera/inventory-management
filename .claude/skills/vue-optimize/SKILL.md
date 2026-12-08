---
name: vue-optimize
description: Analyze Vue 3 component structure and produce a ranked report of performance and code-reuse improvements (oversized components, duplicated helpers that belong in a composable or util, template work that should be a computed, unstable v-for keys, leaking listeners, watcher misuse), then offer to apply the fixes. Use this whenever the user asks to audit, review, optimize, refactor, clean up, or speed up Vue components or views, asks where code is duplicated across components, what should become a composable or shared component, why a page re-renders or feels slow, or whether a .vue file is too big, even if they don't say "optimize". Not for writing a new feature or fixing a single named bug.
---

# Vue component optimization

Your job is to give the user a short list of changes that are actually worth making, each backed by evidence from their code, and then make the ones they pick. A good report reads like a senior reviewer's notes: specific lines, the reason it matters here, and the concrete change. A bad one is a generic Vue best-practices list pasted over the codebase.

## 1. Map the code before judging it

Run the bundled scanner from the repo root. It is plain Node with no dependencies:

```bash
node .claude/skills/vue-optimize/scripts/scan-vue.mjs client/src
```

Pass a narrower path (a single file or folder) if the user asked about one component. The output has four parts: a size and reactivity table per component, template/script hotspots with line numbers, functions defined in several files, and identical lines repeated across 3+ files.

Treat the scan as a map of where to look, not as findings. Every candidate needs you to open the file and confirm it, because the scanner is regex-based. A `.sort()` on a copied array is fine; a "duplicated" `close` function in six modals is just an emit, not a reuse opportunity.

Then read:
- The files the scan points at, around the flagged lines.
- `client/src/composables/` and `client/src/utils/`, so you know what shared code already exists. The most valuable reuse finding is often "this already exists in `utils/currency.js` and five components re-implement it".
- `client/src/api.js` if data loading looks duplicated.

## 2. Follow the code's conventions, not textbook ones

Match what the files actually do. In this repo most views use `export default { setup() { ... return {...} } }`, while several modals use `<script setup>`. Do not recommend converting between the two styles as an optimization: it changes no behavior and creates a large diff. If an extraction creates a new composable, model it on the existing ones (`useFilters.js` keeps module-level refs as a singleton; `useI18n` exposes `t`, `currentLocale`, `currentCurrency`).

Project rules that shape your suggestions (from CLAUDE.md):
- v-for keys must be unique and stable (`sku`, `id`, `month`), never the index.
- Raw data lives in refs, derived data in computed properties.
- Validate dates before calling `.getMonth()` and similar.
- Comment non-obvious logic in any code you write.

## 3. What to look for

Read `references/checklist.md` for the full catalog with examples. In short:

**Performance** (only where it plausibly matters at this data size):
- Collection work in the template or a `v-for` over a method call, which re-runs on every render. Move it to a computed.
- `v-if` on the same element as `v-for`, and index keys on lists that reorder or filter.
- Watchers that just copy one ref into another (should be computed), `deep: true` on big objects, and watchers that refetch when a single combined watch would do.
- Event listeners or timers added in `onMounted` without cleanup in `onUnmounted`.
- Sorting a ref's array in place inside a computed, which mutates state and can loop.
- Large static content re-rendered for no reason, and expensive child components that re-render because a parent passes a fresh object or inline function each time.

**Reuse:**
- The same helper (formatters, translation maps, status-to-class maps) defined in several files.
- The same load/loading/error/watch-filters block repeated across views, which is a candidate for a composable.
- Repeated markup (stat cards, badges, modals' shells) that could be a small component.
- Hand-rolled versions of something already in `utils/` or `composables/`.

**Structure:**
- Components so large that unrelated concerns are tangled (for example, one view holding several independent cards, each with its own data and computed). Suggest a split only along a real seam, and say what each piece would own.

Be honest about magnitude. These views render tens to low hundreds of rows, so most "performance" issues are minor; say so rather than inflating them. Duplication that has already caused inconsistent behavior (for example, one copy converts currency and another does not) is worth more than a theoretical render saving, because it is a live bug risk.

## 4. Write the report

Use this structure so findings are easy to scan and pick from:

```markdown
# Vue optimization report: <scope>

## Summary
<2-4 sentences: overall shape of the code, the top 1-3 things worth doing, and anything that looked suspicious but is fine.>

## Findings

### 1. <Short title> — <Impact: High | Medium | Low> · <Effort: S | M | L> · <Category: Performance | Reuse | Structure>
**Where:** [file.vue:42](client/src/views/file.vue#L42), [other.vue:88](client/src/views/other.vue#L88)
**What:** <what the code does now, with a 3-10 line excerpt if it helps>
**Why it matters here:** <the concrete cost in this codebase: renders, bugs it invites, lines duplicated, inconsistency already present>
**Suggested change:** <specific: the new composable/util/component name, its signature, which files change, a short code sketch>

### 2. ...

## Looked at and left alone
- <Things the scan flagged that are fine, and why, in one line each. This shows the user you checked rather than skipped.>
```

Order findings by value (impact relative to effort), not by file. Number them so the user can say "do 1 and 3". Aim for roughly 5-10 findings for a whole-app audit and fewer for one component; merge near-duplicates into a single finding that lists every location. Give file references as markdown links with line numbers.

## 5. Offer fixes, then apply only what the user picks

End the report by asking which findings to apply, for example "Want me to apply any of these? Reply with the numbers." Do not edit files before the user answers.

When applying:
- Per CLAUDE.md, creating or significantly modifying a `.vue` file must be delegated to the `vue-expert` subagent. Give it the finding text, the exact files and lines, and the conventions from section 2 (including the `setup()` style the file uses, since vue-expert's own notes assume `<script setup>`). You may write new `.js` composables or utils yourself.
- Change behavior only where the finding says so. A refactor that extracts `formatDate` must produce the same strings as before in every caller; if the copies differ, point out the difference and ask which behavior is correct instead of silently picking one.
- Afterwards, run `npm run build` in `client/` to catch breakage, and if the dev server is running, load the affected pages. Use the code-reviewer agent for larger refactors.
