import { build } from 'esbuild'
import { mkdir, copyFile, readdir } from 'node:fs/promises'
import { existsSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const here = path.dirname(fileURLToPath(import.meta.url))
const outdir = path.join(here, 'dist')

await mkdir(outdir, { recursive: true })

await build({
  entryPoints: [path.join(here, 'src', 'main.jsx')],
  outfile: path.join(outdir, 'app.js'),
  bundle: true,
  minify: true,
  format: 'iife',
  target: ['es2020'],
  jsx: 'automatic',
  loader: { '.js': 'jsx', '.svg': 'dataurl', '.png': 'dataurl', '.jpg': 'dataurl', '.woff': 'file', '.woff2': 'file', '.ttf': 'file', '.eot': 'file' },
  define: {
    'process.env.NODE_ENV': '"production"',
    global: 'globalThis',
  },
  logLevel: 'info',
})

const files = await readdir(outdir)
console.log('dist files:', files)
for (const f of files) {
  const p = path.join(outdir, f)
  const { statSync } = await import('node:fs')
  console.log(' ', f, statSync(p).size)
}
