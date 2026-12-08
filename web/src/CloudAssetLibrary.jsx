import React, { useEffect, useState } from 'react'

const CLOUD_CATS = [
  { id: 'all', label: 'All Assets' },
  { id: 'characters', label: 'Characters' },
  { id: 'backgrounds', label: 'Backgrounds' },
  { id: 'props', label: 'Props' },
  { id: 'effects', label: 'Effects' },
]

export function CloudSettingsPanel({ apiJson, notify }) {
  const [cfg, setCfg] = useState(null)
  const [secretInput, setSecretInput] = useState('')
  const [testResult, setTestResult] = useState(null)

  const loadCfg = async () => {
    try {
      const data = await apiJson('/api/cloud/settings')
      setCfg(data)
      setSecretInput(data.secret_access_key_masked || '')
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    loadCfg()
  }, [])

  if (!cfg) return null

  const save = async () => {
    await apiJson('/api/cloud/settings', {
      method: 'POST',
      body: JSON.stringify({ ...cfg, secret_access_key: secretInput }),
    })
    notify('success', 'Đã lưu Cloud Storage Settings', 'Cấu hình đã được cập nhật vào .env')
    loadCfg()
  }

  const testConn = async () => {
    const res = await apiJson('/api/cloud/test-connection', { method: 'POST' })
    setTestResult(res)
    notify(res.ok ? 'success' : 'error', res.ok ? 'Kết nối R2 thành công' : 'Kết nối R2 thất bại', res.message)
  }

  return (
    <div className="card" style={{ marginTop: 14, borderColor: '#38bdf8' }}>
      <h3>Cloud Storage Settings (Cloudflare R2 & Smart Local Cache)</h3>
      <div className="grid-3">
        <div className="field">
          <label>Storage Provider</label>
          <select value={cfg.storage_provider} onChange={(e) => setCfg({ ...cfg, storage_provider: e.target.value })}>
            <option value="r2">Cloudflare R2</option>
            <option value="local">Local Storage</option>
          </select>
        </div>
        <div className="field">
          <label>Account ID</label>
          <input value={cfg.account_id || ''} onChange={(e) => setCfg({ ...cfg, account_id: e.target.value })} />
        </div>
        <div className="field">
          <label>Bucket Name</label>
          <input value={cfg.bucket_name || ''} onChange={(e) => setCfg({ ...cfg, bucket_name: e.target.value })} />
        </div>
        <div className="field">
          <label>Access Key ID</label>
          <input value={cfg.access_key_id || ''} onChange={(e) => setCfg({ ...cfg, access_key_id: e.target.value })} />
        </div>
        <div className="field">
          <label>Secret Access Key (ẩn)</label>
          <input type="password" value={secretInput} onChange={(e) => setSecretInput(e.target.value)} placeholder="********" />
        </div>
        <div className="field">
          <label>Region</label>
          <input value={cfg.region || 'auto'} onChange={(e) => setCfg({ ...cfg, region: e.target.value })} />
        </div>
        <div className="field">
          <label>Endpoint</label>
          <input value={cfg.endpoint || ''} onChange={(e) => setCfg({ ...cfg, endpoint: e.target.value })} />
        </div>
        <div className="field">
          <label>Local Cache Path</label>
          <input value={cfg.local_cache_path || ''} onChange={(e) => setCfg({ ...cfg, local_cache_path: e.target.value })} />
        </div>
        <div className="field">
          <label>Max Cache Size (MB) / Max Upload (GB)</label>
          <div style={{ display: 'flex', gap: 6 }}>
            <input type="number" value={cfg.max_cache_mb} onChange={(e) => setCfg({ ...cfg, max_cache_mb: Number(e.target.value) })} />
            <input type="number" step="0.5" value={cfg.max_upload_gb} onChange={(e) => setCfg({ ...cfg, max_upload_gb: Number(e.target.value) })} />
          </div>
        </div>
      </div>
      <div className="actions-row" style={{ marginTop: 10 }}>
        <button className="btn btn-primary" onClick={save}>Lưu Settings</button>
        <button className="btn btn-blue" onClick={testConn}>Test Connection</button>
        <button className="btn" onClick={async () => {
          const r = await apiJson('/api/cloud/refresh', { method: 'POST' })
          notify('success', 'Đã đồng bộ Catalog từ R2', `Catalog v${r.catalog_version}`)
          loadCfg()
        }}>Refresh Catalog</button>
        <button className="btn" onClick={async () => {
          const r = await apiJson('/api/cloud/clear-cache', { method: 'POST', body: JSON.stringify({ keep_pinned: true }) })
          notify('success', 'Đã dọn Local Cache', `Đã xóa ${r.removed_files} file tạm (giữ file ghim offline)`)
          loadCfg()
        }}>Clear Cache</button>
      </div>
      {testResult && (
        <div style={{ marginTop: 8, fontSize: 13, color: testResult.ok ? '#86efac' : '#fca5a5' }}>
          {testResult.message}
        </div>
      )}
    </div>
  )
}

export default function CloudAssetLibrary({ apiJson, notify }) {
  const [assets, setAssets] = useState([])
  const [usage, setUsage] = useState(null)
  const [cacheStats, setCacheStats] = useState(null)
  const [category, setCategory] = useState('all')
  const [uploadCat, setUploadCat] = useState('characters')
  const [subpath, setSubpath] = useState('')
  const [tags, setTags] = useState('')
  const [query, setQuery] = useState('')
  const [selectedAsset, setSelectedAsset] = useState(null)

  const loadAssets = async (refreshRemote = false) => {
    try {
      const data = await apiJson(`/api/cloud/assets?category=${category}&q=${encodeURIComponent(query)}&refresh=${refreshRemote}`)
      setAssets(data.assets || [])
      setUsage(data.usage || null)
      setCacheStats(data.cache || null)
    } catch (err) {
      notify('error', 'Lỗi tải Cloud Library', err.message)
    }
  }

  useEffect(() => {
    loadAssets(false)
  }, [category, query])

  const uploadFiles = async (fileList) => {
    const arr = Array.from(fileList || [])
    if (!arr.length) return
    let okCount = 0
    for (const f of arr) {
      try {
        const buf = await f.arrayBuffer()
        const url = `/api/cloud/upload?filename=${encodeURIComponent(f.name)}&category=${uploadCat}&subpath=${encodeURIComponent(subpath)}&tags=${encodeURIComponent(tags)}`
        const res = await fetch(url, { method: 'POST', body: buf })
        const data = await res.json().catch(() => ({}))
        if (!res.ok) throw new Error(data.detail || 'Upload lỗi')
        okCount += 1
      } catch (err) {
        notify('error', `Upload thất bại: ${f.name}`, err.message)
      }
    }
    if (okCount > 0) {
      notify('success', 'Upload lên Cloudflare R2 thành công', `${okCount} tài nguyên đã đồng bộ vào catalog.json`)
      loadAssets(false)
    }
  }

  return (
    <div style={{ padding: 14 }}>
      {/* Thanh công cụ Cloud Asset Library */}
      <div className="card" style={{ marginBottom: 12 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10, alignItems: 'center' }}>
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
            {CLOUD_CATS.map((c) => (
              <button key={c.id} className={`scene-pill ${category === c.id ? 'active' : ''}`} onClick={() => setCategory(c.id)}>
                {c.label}
              </button>
            ))}
          </div>
          <div className="actions-row">
            <button className="btn btn-blue" onClick={() => loadAssets(true)}>Refresh Library</button>
            <button className="btn" onClick={async () => {
              const res = await apiJson('/api/asset-catalog/export', { method: 'POST' })
              const blob = new Blob([JSON.stringify(res.catalog, null, 2)], { type: 'application/json' })
              const a = document.createElement('a')
              a.href = URL.createObjectURL(blob)
              a.download = 'asset_catalog.json'
              a.click()
              notify('success', 'Đã xuất Asset Catalog')
            }}>Export Asset Catalog</button>
          </div>
        </div>

        {/* Upload & Kéo thả */}
        <div
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => { e.preventDefault(); uploadFiles(e.dataTransfer.files) }}
          style={{ marginTop: 10, padding: 12, border: '1px dashed #38bdf8', borderRadius: 8, background: '#111622', display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' }}
        >
          <select value={uploadCat} onChange={(e) => setUploadCat(e.target.value)}>
            <option value="characters">characters/</option>
            <option value="backgrounds">backgrounds/</option>
            <option value="props">props/</option>
            <option value="effects">effects/</option>
          </select>
          <input value={subpath} onChange={(e) => setSubpath(e.target.value)} placeholder="Thư mục con (vd: ancient)" style={{ width: 170 }} />
          <input value={tags} onChange={(e) => setTags(e.target.value)} placeholder="Tags (vd: chibi,monk)" style={{ width: 170 }} />
          <label className="btn btn-primary">
            Upload File / Nhiều File
            <input type="file" multiple style={{ display: 'none' }} onChange={(e) => uploadFiles(e.target.files)} />
          </label>
          <label className="btn btn-blue">
            Import Thư mục
            <input type="file" webkitdirectory="true" multiple style={{ display: 'none' }} onChange={(e) => uploadFiles(e.target.files)} />
          </label>
          <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Tìm ID / tên / tag..." style={{ marginLeft: 'auto', width: 220 }} />
        </div>

        {/* Kiểm soát chi phí & Cache */}
        {usage && (
          <div style={{ marginTop: 10, fontSize: 12, display: 'flex', flexWrap: 'wrap', gap: 14, color: '#cbd5e1' }}>
            <span>☁️ Cloud: <b>{usage.used_gb} GB</b> / {usage.max_upload_gb} GB ({usage.total_assets} assets)</span>
            {cacheStats && <span>💾 Local Cache: <b>{cacheStats.cache_used_mb} MB</b> / {cacheStats.max_cache_mb} MB (Hit: {cacheStats.cache_hits} / Miss: {cacheStats.cache_misses})</span>}
            <span>📊 API Ops: R={usage.api_stats?.reads || 0} W={usage.api_stats?.writes || 0} L={usage.api_stats?.lists || 0}</span>
            {usage.warnings?.map((w, i) => <span key={i} style={{ color: '#fbbf24' }}>⚠️ {w}</span>)}
          </div>
        )}
      </div>

      {/* Lưới Thumbnail + Chi tiết */}
      <div style={{ display: 'grid', gridTemplateColumns: selectedAsset ? '1fr 320px' : '1fr', gap: 12 }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(185px, 1fr))', gap: 10 }}>
          {assets.map((a) => (
            <div
              key={a.id}
              onClick={() => setSelectedAsset(a)}
              className="card"
              style={{
                padding: 8, cursor: 'pointer',
                borderColor: selectedAsset?.id === a.id ? '#38bdf8' : '#2b3245',
              }}
            >
              <div style={{ height: 110, background: '#0e1118', borderRadius: 6, display: 'flex', alignItems: 'center', justifyContent: 'center', overflow: 'hidden' }}>
                {a.thumbnail_url ? <img src={a.thumbnail_url} alt={a.name} style={{ maxWidth: '100%', maxHeight: '100%', objectFit: 'contain' }} /> : <span>{a.file_format}</span>}
              </div>
              <div style={{ marginTop: 6, fontWeight: 700, fontSize: 13 }}>{a.name}</div>
              <div style={{ fontSize: 11, color: '#94a3b8' }}>ID: {a.id} · v{a.version}</div>
              <div style={{ fontSize: 11, color: '#94a3b8' }}>{a.width}x{a.height} · {(a.file_size / 1024).toFixed(1)} KB</div>
              <div style={{ fontSize: 11, marginTop: 4, color: a.cached ? '#86efac' : '#fde68a' }}>
                {a.cached ? '● Cached Offline' : '○ Cloud Only'} {a.pinned_offline ? '📌' : ''}
              </div>
            </div>
          ))}
        </div>

        {selectedAsset && (
          <aside className="card">
            <h3 style={{ marginTop: 0 }}>{selectedAsset.name}</h3>
            <div style={{ fontSize: 12, color: '#94a3b8', marginBottom: 8 }}>
              <div>ID ổn định: <code>{selectedAsset.id}</code></div>
              <div>Key: <code>{selectedAsset.object_key}</code></div>
              <div>SHA-256: <code>{String(selectedAsset.sha256 || '').slice(0, 16)}...</code></div>
              <div>Version: v{selectedAsset.version}</div>
            </div>
            <div className="field">
              <label>Đổi tên hiển thị</label>
              <input
                defaultValue={selectedAsset.name}
                onBlur={async (e) => {
                  if (e.target.value !== selectedAsset.name) {
                    await apiJson(`/api/cloud/assets/${selectedAsset.id}`, { method: 'PATCH', body: JSON.stringify({ name: e.target.value }) })
                    notify('success', 'Đã đổi tên hiển thị', `ID '${selectedAsset.id}' giữ nguyên`)
                    loadAssets(false)
                  }
                }}
              />
            </div>
            <div className="actions-row" style={{ flexWrap: 'wrap', gap: 6 }}>
              <button className="btn btn-blue" onClick={async () => {
                await apiJson(`/api/cloud/download/${selectedAsset.id}`, { method: 'POST' })
                notify('success', 'Đã tải về Local Cache', selectedAsset.id)
                loadAssets(false)
              }}>Download Offline</button>
              <button className="btn" onClick={async () => {
                await apiJson(`/api/cloud/pin/${selectedAsset.id}`, { method: 'POST', body: JSON.stringify({ pinned: !selectedAsset.pinned_offline }) })
                loadAssets(false)
              }}>{selectedAsset.pinned_offline ? 'Bỏ ghim Offline' : 'Ghim Offline'}</button>
              <label className="btn">
                Thay thế file
                <input type="file" style={{ display: 'none' }} onChange={async (e) => {
                  const f = e.target.files?.[0]
                  if (!f) return
                  const buf = await f.arrayBuffer()
                  await fetch(`/api/cloud/replace/${selectedAsset.id}?filename=${encodeURIComponent(f.name)}`, { method: 'POST', body: buf })
                  notify('success', 'Đã thay thế file trên R2', `Giữ nguyên ID '${selectedAsset.id}'`)
                  loadAssets(false)
                }} />
              </label>
              <button className="btn" style={{ background: '#7f1d1d' }} onClick={async () => {
                if (!window.confirm(`Xác nhận xóa '${selectedAsset.id}' khỏi Cloudflare R2?`)) return
                await apiJson(`/api/cloud/assets/${selectedAsset.id}`, { method: 'DELETE' })
                setSelectedAsset(null)
                notify('success', 'Đã xóa asset khỏi R2')
                loadAssets(false)
              }}>Xóa Asset</button>
            </div>
          </aside>
        )}
      </div>
    </div>
  )
}

