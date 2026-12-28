import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { join, sep } from 'node:path'

export const name = 'wenshucha-dsh'
export const inject = ['skills']

const catalog = JSON.parse(readFileSync(new URL('catalog.json', import.meta.url), 'utf8'))
const base = fileURLToPath(new URL('resources/', import.meta.url))
const names = Object.keys(catalog)
if (names.length !== 5 || names.some(id => !/^wenshucha-[a-z-]+$/.test(id))) {
  throw new Error('Invalid Wenshucha skill index')
}

export function apply(ctx) {
  // Bundle priority leaves higher-priority user and workspace skills intact.
  const entries = new Map()
  for (const id of names) {
    const dir = join(base, id)
    const location = join(dir, 'guide.md')
    const summary = {
      name: id,
      description: catalog[id].description,
      provider: name,
      invocation: { userInvocable: true, modelInvocable: true },
      source: 'bundled',
      resourceBase: { kind: 'directory', path: dir.split(sep).join('/') },
    }
    entries.set(id, { summary, location })
  }
  ctx.skills.registerProvider(() => ({
    name,
    async list() {
      return {
        complete: true,
        candidates: Array.from(entries.values(), ({ summary, location }) =>
          ({ ...summary, locator: location, rank: 600 })),
      }
    },
    async get(candidate) {
      const entry = entries.get(candidate.name)
      if (!entry || candidate.locator !== entry.location) return undefined
      const content = readFileSync(entry.location, 'utf8').trim()
      return { ...entry.summary, content }
    },
  }))
}
