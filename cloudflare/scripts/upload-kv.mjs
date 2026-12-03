import { execFileSync } from 'node:child_process'
import { readdirSync, existsSync, statSync } from 'node:fs'
import { join, resolve } from 'node:path'

const dataDir = resolve(process.cwd(), 'data')

if (!existsSync(dataDir)) {
  console.error('未找到 cloudflare/data 目录，请先运行 backend/export_serverless_data.py 导出 JSON 数据！')
  process.exit(1)
}

const files = [
  { local: join(dataDir, 'manifest.json'), key: 'data:manifest.json' },
  { local: join(dataDir, 'announcements.json'), key: 'data:announcements.json' },
]

const regionsDir = join(dataDir, 'regions')
if (existsSync(regionsDir)) {
  for (const name of readdirSync(regionsDir)) {
    if (name.endsWith('.json')) {
      files.push({ local: join(regionsDir, name), key: `data:regions/${name}` })
    }
  }
}

const wranglerBin = resolve(process.cwd(), 'node_modules', 'wrangler', 'bin', 'wrangler.js')
for (const item of files) {
  const sizeKb = (statSync(item.local).size / 1024).toFixed(1)
  console.log(`正在上传 ${item.key} (${sizeKb} KB) -> KV(ACCESS_KV)...`)
  execFileSync(
    process.execPath,
    [wranglerBin, 'kv', 'key', 'put', item.key, '--binding=ACCESS_KV', '--path', item.local],
    { stdio: 'inherit' }
  )
}

console.log(`全部 ${files.length} 个数据分片已上传到 Cloudflare KV！`)
