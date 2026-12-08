#!/usr/bin/env node
// Structural scan of Vue single-file components.
// Usage: node scan-vue.mjs [dir-or-file ...]   (default: client/src)
//
// Prints, per component: section sizes, reactive primitives, lifecycle hooks,
// template hotspots (v-for keyed by index, v-if together with v-for, method
// calls inside {{ }}), and then cross-file signals: functions defined in more
// than one file and identical script lines repeated across files.
// It is a heuristic map to decide where to read closely, not a verdict.

import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join, relative } from 'node:path'

const roots = process.argv.slice(2)
if (roots.length === 0) roots.push('client/src')

function walk(p, out = []) {
  const st = statSync(p)
  if (st.isFile()) {
    if (/\.(vue|js)$/.test(p)) out.push(p)
    return out
  }
  for (const name of readdirSync(p)) {
    if (name === 'node_modules' || name === 'dist' || name.startsWith('.')) continue
    walk(join(p, name), out)
  }
  return out
}

const files = roots.flatMap(r => walk(r))
const cwd = process.cwd()

// Pull the text of the first <tag ...>...</tag> block. Good enough for SFCs,
// which have at most one template, one or two scripts and some styles.
function block(src, tag) {
  const m = src.match(new RegExp(`<${tag}(\\s[^>]*)?>([\\s\\S]*?)</${tag}>`))
  return m ? { attrs: m[1] || '', body: m[2] } : null
}
const lines = s => (s ? s.split('\n').length : 0)
const count = (s, re) => (s.match(re) || []).length
const lineOf = (src, idx) => src.slice(0, idx).split('\n').length

const rows = []
const fnDefs = new Map() // name -> Set(file)
const lineIndex = new Map() // normalized line -> Set(file)

for (const f of files) {
  const src = readFileSync(f, 'utf8')
  const rel = relative(cwd, f)
  const isVue = f.endsWith('.vue')
  const tpl = isVue ? block(src, 'template') : null
  const script = isVue ? block(src, 'script') : { attrs: '', body: src }
  const styleBlocks = isVue ? [...src.matchAll(/<style(\s[^>]*)?>([\s\S]*?)<\/style>/g)] : []
  const s = script?.body || ''
  const t = tpl?.body || ''

  const scriptOffset = isVue && script ? src.indexOf(script.body) : 0
  const tplOffset = tpl ? src.indexOf(tpl.body) : 0

  const hot = []
  // v-for keyed by index, or with no :key at all
  for (const m of t.matchAll(/<[^>]*\bv-for="([^"]*)"[^>]*>/g)) {
    const tag = m[0]
    const ln = lineOf(src, tplOffset + m.index)
    const idxVar = (m[1].match(/\(\s*\w+\s*,\s*(\w+)\s*\)/) || [])[1]
    const key = (tag.match(/:key="([^"]*)"/) || [])[1]
    if (!key) hot.push(`L${ln} v-for without :key`)
    else if (idxVar && key.trim() === idxVar) hot.push(`L${ln} v-for keyed by index (${idxVar})`)
    if (/\bv-if=/.test(tag)) hot.push(`L${ln} v-if on same element as v-for`)
  }
  // Template expressions re-run on every render of the component. Cheap
  // formatters (formatCurrency, toFixed, t()) are fine there, so only flag
  // collection work, which is O(n) per render and belongs in a computed.
  const COLLECTION_WORK = /\.(filter|map|reduce|sort|find|findIndex|some|every|slice)\(/
  for (const m of t.matchAll(/\{\{([\s\S]*?)\}\}|\s:?[\w.-]+="([^"]*)"/g)) {
    const expr = (m[1] ?? m[2] ?? '').trim()
    if (COLLECTION_WORK.test(expr)) {
      hot.push(`L${lineOf(src, tplOffset + m.index)} collection work in template: ${expr.slice(0, 70)}`)
    }
  }
  // v-for over a method call recomputes the whole list on every render,
  // unlike iterating a computed, which is cached until its inputs change.
  for (const m of t.matchAll(/v-for="[^"]*\b(?:in|of)\s+([a-zA-Z_][\w.]*)\(/g)) {
    hot.push(`L${lineOf(src, tplOffset + m.index)} v-for over a function call: ${m[1]}()`)
  }
  // deep watchers and watchers on whole reactive objects
  for (const m of s.matchAll(/deep:\s*true/g)) hot.push(`L${lineOf(src, scriptOffset + m.index)} deep watcher`)
  // array methods chained inside a computed that also sorts: often fine, flag for a look
  for (const m of s.matchAll(/\.sort\(/g)) hot.push(`L${lineOf(src, scriptOffset + m.index)} .sort() (check it is not mutating a ref's array in place)`)

  if (isVue) {
    rows.push({
      file: rel,
      total: lines(src),
      template: lines(t),
      script: lines(s),
      style: styleBlocks.reduce((n, b) => n + lines(b[2]), 0),
      scoped: styleBlocks.some(b => /\bscoped\b/.test(b[1] || '')),
      api: /<script[^>]*\bsetup\b/.test(src) ? 'script-setup' : /\bsetup\s*\(/.test(s) ? 'setup()' : /\bdata\s*\(/.test(s) ? 'options' : '-',
      refs: count(s, /\bref\(/g),
      reactive: count(s, /\breactive\(/g),
      computed: count(s, /\bcomputed\(/g),
      watch: count(s, /\bwatch(Effect)?\(/g),
      hooks: count(s, /\bon(Mounted|Unmounted|BeforeMount|BeforeUnmount|Updated|Activated)\(/g),
      listeners: count(s, /addEventListener\(/g) + '/' + count(s, /removeEventListener\(/g),
      vfor: count(t, /\bv-for=/g),
      hot
    })
  }

  // Cross-file: named functions (const x = (...) => / function x()
  for (const m of s.matchAll(/(?:const|let)\s+(\w+)\s*=\s*(?:async\s*)?\([^)]*\)\s*=>|function\s+(\w+)\s*\(/g)) {
    const name = m[1] || m[2]
    if (!fnDefs.has(name)) fnDefs.set(name, new Set())
    fnDefs.get(name).add(rel)
  }
  // Cross-file: identical non-trivial script lines
  for (const raw of s.split('\n')) {
    const l = raw.trim()
    if (l.length < 35 || /^(import|\/\/|\*|return \{|export)/.test(l)) continue
    if (!lineIndex.has(l)) lineIndex.set(l, new Set())
    lineIndex.get(l).add(rel)
  }
}

rows.sort((a, b) => b.total - a.total)
console.log('# Component map (largest first)\n')
console.log('| file | total | tpl | script | style | api | ref | reactive | computed | watch | hooks | add/removeListener | v-for |')
console.log('|---|---|---|---|---|---|---|---|---|---|---|---|---|')
for (const r of rows) {
  console.log(`| ${r.file} | ${r.total} | ${r.template} | ${r.script} | ${r.style}${r.scoped ? '' : ' (unscoped)'} | ${r.api} | ${r.refs} | ${r.reactive} | ${r.computed} | ${r.watch} | ${r.hooks} | ${r.listeners} | ${r.vfor} |`)
}

console.log('\n# Template and script hotspots\n')
for (const r of rows) {
  if (r.hot.length === 0) continue
  console.log(`## ${r.file}`)
  for (const h of r.hot) console.log(`- ${h}`)
}

console.log('\n# Functions defined in more than one file (reuse candidates)\n')
const dupFns = [...fnDefs.entries()].filter(([, s]) => s.size > 1).sort((a, b) => b[1].size - a[1].size)
if (dupFns.length === 0) console.log('(none)')
for (const [name, set] of dupFns) console.log(`- \`${name}\` in ${set.size} files: ${[...set].join(', ')}`)

console.log('\n# Identical script lines in 3+ files (copy-paste signal)\n')
const dupLines = [...lineIndex.entries()].filter(([, s]) => s.size >= 3).sort((a, b) => b[1].size - a[1].size).slice(0, 25)
if (dupLines.length === 0) console.log('(none)')
for (const [l, set] of dupLines) console.log(`- ${set.size} files: \`${l.slice(0, 100)}\``)
