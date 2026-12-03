import { execFileSync } from 'node:child_process'
import { readdirSync, existsSync } from 'node:fs'
import { join, resolve } from 'node:path'

const bucket = process.env.R2_BUCKET || 'kaogong-data'
const dataDir = resolve(process.cwd(), 'data')

if (!existsSync(dataDir)) {
  console.error('未找到 cloudflare/data 目录，请先运行 backend/export_serverless_data.py 导出 JSON 数据！')
  process.exit(1)
}

const files = [
  { local: join(dataDir, 'manifest.json'), remote: 'manifest.json' },
  { local: join(dataDir, 'announcements.json'), remote: 'announcements.json' },
]

const regionsDir = join(dataDir, 'regions')
if (existsSync(regionsDir)) {
  for (const name of readdirSync(regionsDir)) {
    if (name.endsWith('.json')) {
      files.push({ local: join(regionsDir, name), remote: `regions/${name}` })
    }
  }
}

const wranglerBin = resolve(process.cwd(), 'node_modules', 'wrangler', 'bin', 'wrangler.js')
for (const item of files) {
  console.log(`正在上传 ${item.remote} -> R2(${bucket})...`)
  execFileSync(process.execPath, [wranglerBin, 'r2', 'object', 'put', `${bucket}/${item.remote}`, '--file', item.local, '--remote'], {
    stdio: 'inherit',
  })
}

console.log(`全部 ${files.length} 个数据分片上传完成！`)
