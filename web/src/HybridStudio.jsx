import React, { useEffect, useRef, useState } from 'react'

async function apiJson(url, options = {}) {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`)
  return data
}

const SUBTABS = [
  { id: 'project', label: '📁 Project' },
  { id: 'fxstudio', label: '✨ FX Preview Studio' },
  { id: 'bglib', label: '🏞️ Background Library' },
  { id: 'proplib', label: '🪑 Prop Library' },
  { id: 'editor', label: '🎯 Interaction Editor' },
  { id: 'preview', label: '👁️ Scene Preview' },
  { id: 'render', label: '🎬 Render' },
]

export default function HybridStudio({ timeline, setTimeline, onRender, renderJob, previewUrl, onPreviewScene, notify }) {
  const [subTab, setSubTab] = useState('project')
  const [capsData, setCapsData] = useState({ vector_props: [], interactions: [], layers: [], gpu: {} })
  const [fxCatalog, setFxCatalog] = useState({ groups: {}, quality_presets: ['preview', 'standard', 'ultra'] })
  const [fxGroup, setFxGroup] = useState('Environment')
  const [fxType, setFxType] = useState('rain')
  const [fxIntensity, setFxIntensity] = useState(1.0)
  const [fxTime, setFxTime] = useState(1.2)
  const [fxQuality, setFxQuality] = useState('preview')
  const [fxEnabled, setFxEnabled] = useState(true)
  const [fxPreviewRes, setFxPreviewRes] = useState(null)
  const [library, setLibrary] = useState({ backgrounds: [], transparent_props: [], vector_objects: [], characters: [], effects: [], masks: [], interaction_metadata: [] })
  const [selectedProp, setSelectedProp] = useState(null)
  const [anchorTool, setAnchorTool] = useState('seat_anchor')
  const [showOverlay, setShowOverlay] = useState(true)
  const [propScale, setPropScale] = useState(1.0)
  const [anchorMeta, setAnchorMeta] = useState({
    pivot: [0.5, 1.0],
    seat_anchor: [0.5, 0.56],
    ground_contact: [0.5, 0.96],
    hand_anchor: [0.5, 0.45],
    surface_anchor: [0.5, 0.42],
    occlusion_box: null,
  })
  const editorImgRef = useRef(null)

  const refreshAll = async () => {
    try {
      const [p, lib, cat] = await Promise.all([
        apiJson('/api/v7/capabilities'),
        apiJson('/api/v6/library'),
        apiJson('/api/v8/fx/catalog').catch(() => ({ groups: {}, quality_presets: ['preview', 'standard', 'ultra'] })),
      ])
      setCapsData(p)
      setLibrary(lib.library || {})
      if (cat?.groups) setFxCatalog(cat)
    } catch (e) {
      notify?.('error', 'Không tải được dữ liệu Vector V7', e.message)
    }
  }

  useEffect(() => {
    refreshAll()
  }, [])

  const handleClearCache = async (assetId = null) => {
    await apiJson(assetId ? `/api/v6/library/cache?asset_id=${encodeURIComponent(assetId)}` : '/api/v6/library/cache', { method: 'DELETE' })
    notify?.('info', assetId ? `Đã xóa cache ${assetId}` : 'Đã xóa toàn bộ cache tài nguyên')
    refreshAll()
  }

  const handleCanvasClick = (e) => {
    const rect = editorImgRef.current?.getBoundingClientRect()
    if (!rect) return
    const nx = Math.max(0, Math.min(1, Number(((e.clientX - rect.left) / rect.width).toFixed(3))))
    const ny = Math.max(0, Math.min(1, Number(((e.clientY - rect.top) / rect.height).toFixed(3))))
    if (anchorTool === 'occlusion') {
      setAnchorMeta((prev) => ({ ...prev, occlusion_box: [nx, ny, Math.min(1, nx + 0.25), Math.min(1, ny + 0.25)] }))
    } else {
      setAnchorMeta((prev) => ({ ...prev, [anchorTool]: [nx, ny] }))
    }
  }

  const savePropAnchors = async () => {
    if (!selectedProp) return
    await apiJson(`/api/v6/library/metadata/${encodeURIComponent(selectedProp.asset_id)}`, {
      method: 'POST',
      body: JSON.stringify({ ...anchorMeta, preview_scale: propScale }),
    })
    notify?.('success', 'Đã lưu Anchor & Metadata', selectedProp.asset_id)
    refreshAll()
  }

  const scenes = timeline?.scenes || []

  return (
    <div style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', borderBottom: '1px solid #263043', paddingBottom: 10 }}>
        {SUBTABS.map((t) => (
          <button key={t.id} className={`btn ${subTab === t.id ? 'btn-blue' : ''}`} onClick={() => setSubTab(t.id)}>
            {t.label}
          </button>
        ))}
        <span style={{ marginLeft: 'auto', fontSize: 12, color: '#9aa4b8', alignSelf: 'center' }}>
          Pure Vector V7 · GPU: {capsData.gpu?.device_name || 'N/A'} ({capsData.gpu?.total_vram_gb || '?'} GB)
        </span>
      </div>

      {subTab === 'project' && (
        <div className="panel" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
          <div>
            <h3>Cấu hình Pure Vector V7</h3>
            <p style={{ fontSize: 13, color: '#9aa4b8', lineHeight: 1.5 }}>
              Engine hoạt động hoàn toàn bằng code JSON/SVG và Vector Props ({(capsData.vector_props || []).join(', ')}), không dùng model sinh ảnh AI.
            </p>
            <button className="btn" onClick={() => handleClearCache(null)}>🗑️ Dọn cache tài nguyên</button>
          </div>
          <div>
            <h3>Chế độ Render theo từng Scene</h3>
            {scenes.map((sc, idx) => (
              <div key={sc.id || idx} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8, padding: 8, background: '#111622', borderRadius: 6 }}>
                <span>Scene {idx + 1}: {sc.id || `scene_${idx + 1}`}</span>
                <select
                  value={sc.render_mode || 'vector_only'}
                  onChange={(e) => {
                    const next = [...scenes]
                    next[idx] = { ...sc, render_mode: e.target.value }
                    setTimeline({ ...timeline, scenes: next })
                  }}
                >
                  <option value="vector_only">Vector Only (JSON / SVG)</option>
                  <option value="hybrid_vector">Vector + External PNG/SVG</option>
                </select>
              </div>
            ))}
          </div>
        </div>
      )}

      {subTab === 'bglib' && (
        <div className="panel">
          <h3>Background Library ({(library.backgrounds || []).length})</h3>
          {(library.backgrounds || []).length === 0 ? (
            <p style={{ color: '#9aa4b8' }}>Chưa có ảnh nền nhập ngoài. Bạn có thể thiết kế nền hoàn toàn bằng Vector/SVG trong JSON.</p>
          ) : (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))', gap: 12 }}>
              {(library.backgrounds || []).map((bg) => (
                <div key={bg.filename} style={{ background: '#111622', padding: 8, borderRadius: 8 }}>
                  <img src={bg.url} alt={bg.asset_id} style={{ width: '100%', borderRadius: 4 }} />
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 6, fontSize: 12 }}>
                    <span>{bg.asset_id} ({bg.size_kb} KB)</span>
                    <button className="btn" onClick={() => handleClearCache(bg.asset_id)}>Xóa</button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {subTab === 'proplib' && (
        <div className="panel">
          <h3>Vector & Imported Prop Library</h3>
          <div style={{ marginBottom: 12, fontSize: 13, color: '#9aa4b8' }}>
            Vector Props tích hợp sẵn: <b>{(capsData.vector_props || []).join(', ')}</b>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: 12 }}>
            {(library.transparent_props || []).map((pr) => (
              <div key={pr.filename} style={{ background: '#111622', padding: 8, borderRadius: 8 }}>
                <img src={pr.url} alt={pr.asset_id} style={{ width: '100%', height: 150, objectFit: 'contain', background: 'repeating-conic-gradient(#1f2937 0% 25%, #111827 0% 50%) 50% / 16px 16px', borderRadius: 4 }} />
                <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 6, fontSize: 12 }}>
                  <span>{pr.asset_id}</span>
                  <button className="btn btn-blue" onClick={() => { setSelectedProp(pr); if (pr.metadata) setAnchorMeta({ ...anchorMeta, ...pr.metadata }); setSubTab('editor') }}>
                    Chỉnh Anchor
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {subTab === 'editor' && (
        <div className="panel" style={{ display: 'grid', gridTemplateColumns: '280px 1fr', gap: 16 }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            <h3>Visual Anchor Editor</h3>
            <label>
              Chọn Prop:
              <select
                value={selectedProp?.asset_id || ''}
                onChange={(e) => {
                  const found = (library.transparent_props || []).find((x) => x.asset_id === e.target.value)
                  setSelectedProp(found || null)
                  if (found?.metadata) setAnchorMeta({ ...anchorMeta, ...found.metadata })
                }}
                style={{ width: '100%' }}
              >
                <option value="">-- Chọn prop --</option>
                {(library.transparent_props || []).map((p) => (
                  <option key={p.asset_id} value={p.asset_id}>{p.asset_id}</option>
                ))}
              </select>
            </label>
            {[
              ['seat_anchor', '🪑 Điểm ngồi (seat_anchor)'],
              ['ground_contact', '👣 Điểm chạm đất (ground_contact)'],
              ['hand_anchor', '✋ Điểm cầm (hand_anchor)'],
              ['surface_anchor', '🛏️ Mặt nằm/đặt (surface_anchor)'],
              ['pivot', '📍 Tâm xoay (pivot)'],
              ['occlusion', '🧱 Vùng che khuất (occlusion)'],
            ].map(([id, label]) => (
              <button key={id} className={`btn ${anchorTool === id ? 'btn-blue' : ''}`} onClick={() => setAnchorTool(id)}>
                {label}
              </button>
            ))}
            <label>
              Tỷ lệ (Scale {propScale}x):
              <input type="range" min="0.5" max="2.0" step="0.05" value={propScale} onChange={(e) => setPropScale(Number(e.target.value))} style={{ width: '100%' }} />
            </label>
            <label>
              <input type="checkbox" checked={showOverlay} onChange={(e) => setShowOverlay(e.target.checked)} /> Hiện Anchor & Skeleton Overlay
            </label>
            <button className="btn btn-blue" onClick={savePropAnchors} disabled={!selectedProp}>💾 Lưu Metadata</button>
          </div>
          <div style={{ position: 'relative', background: '#0d1117', borderRadius: 8, minHeight: 420, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            {selectedProp ? (
              <div style={{ position: 'relative', display: 'inline-block', cursor: 'crosshair' }} onClick={handleCanvasClick}>
                <img ref={editorImgRef} src={selectedProp.url} alt={selectedProp.asset_id} style={{ maxHeight: 420, transform: `scale(${propScale})` }} />
                {showOverlay && ['seat_anchor', 'ground_contact', 'hand_anchor', 'surface_anchor', 'pivot'].map((k) => {
                  const pt = anchorMeta[k]
                  if (!pt) return null
                  return (
                    <div
                      key={k}
                      title={k}
                      style={{
                        position: 'absolute',
                        left: `${pt[0] * 100}%`,
                        top: `${pt[1] * 100}%`,
                        width: 12,
                        height: 12,
                        marginLeft: -6,
                        marginTop: -6,
                        borderRadius: '50%',
                        background: k === anchorTool ? '#f59e0b' : '#10b981',
                        border: '2px solid #fff',
                      }}
                    />
                  )
                })}
              </div>
            ) : (
              <span style={{ color: '#9aa4b8' }}>Chọn một prop PNG/SVG nhập ngoài từ Prop Library để chỉnh anchor trực quan.</span>
            )}
          </div>
        </div>
      )}

      {subTab === 'fxstudio' && (
        <div className="panel" style={{ display: 'grid', gridTemplateColumns: '320px 1fr', gap: 14 }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <h3>V8 FX Preview Studio</h3>
            <label>Nhóm hiệu ứng:
              <select value={fxGroup} onChange={(e) => {
                const g = e.target.value
                setFxGroup(g)
                const list = fxCatalog.groups?.[g] || []
                if (list.length) setFxType(list[0])
              }}>
                {Object.keys(fxCatalog.groups || {}).map((g) => <option key={g} value={g}>{g}</option>)}
              </select>
            </label>
            <label>Hiệu ứng:
              <select value={fxType} onChange={(e) => setFxType(e.target.value)}>
                {(fxCatalog.groups?.[fxGroup] || []).map((t) => <option key={t} value={t}>{t}</option>)}
              </select>
            </label>
            <label><input type="checkbox" checked={fxEnabled} onChange={(e) => setFxEnabled(e.target.checked)} /> Bật hiệu ứng</label>
            <label>Cường độ ({fxIntensity.toFixed(2)}):
              <input type="range" min="0.1" max="2.0" step="0.05" value={fxIntensity} onChange={(e) => setFxIntensity(parseFloat(e.target.value))} />
            </label>
            <label>Thời điểm t ({fxTime.toFixed(1)}s):
              <input type="range" min="0.1" max="3.0" step="0.1" value={fxTime} onChange={(e) => setFxTime(parseFloat(e.target.value))} />
            </label>
            <label>Chất lượng:
              <select value={fxQuality} onChange={(e) => setFxQuality(e.target.value)}>
                {(fxCatalog.quality_presets || ['preview', 'standard', 'ultra']).map((q) => <option key={q} value={q}>{q}</option>)}
              </select>
            </label>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <button className="btn btn-blue" onClick={async () => {
                const res = await apiJson('/api/v8/fx/preview', {
                  method: 'POST',
                  body: JSON.stringify({ group: fxGroup, type: fxType, intensity: fxEnabled ? fxIntensity : 0, time_sec: fxTime, quality: fxQuality }),
                })
                setFxPreviewRes(res)
              }}>▶ Preview FX</button>
              <button className="btn" onClick={() => { setFxIntensity(1.0); setFxTime(1.2); setFxEnabled(true) }}>↺ Reset</button>
              {fxPreviewRes?.config && (
                <button className="btn" onClick={() => {
                  navigator.clipboard?.writeText(JSON.stringify(fxPreviewRes.config, null, 2))
                  notify?.('success', 'Đã copy JSON hiệu ứng')
                }}>📋 Copy JSON</button>
              )}
            </div>
            {fxPreviewRes?.config && (
              <pre style={{ fontSize: 11, background: '#0c101a', padding: 8, borderRadius: 6, overflow: 'auto', maxHeight: 160 }}>
                {JSON.stringify(fxPreviewRes.config, null, 2)}
              </pre>
            )}
          </div>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', background: '#0c101a', borderRadius: 8, minHeight: 340, padding: 10 }}>
            {fxPreviewRes?.kind === 'image' && <img src={`data:image/png;base64,${fxPreviewRes.image_base64}`} alt="FX Preview" style={{ maxWidth: '100%', maxHeight: 420, borderRadius: 6 }} />}
            {fxPreviewRes?.kind === 'audio' && <audio controls src={`data:audio/wav;base64,${fxPreviewRes.audio_base64}`} />}
            {!fxPreviewRes && <p style={{ opacity: 0.7 }}>Chọn nhóm & hiệu ứng rồi nhấn <b>Preview FX</b> để xem trước.</p>}
          </div>
        </div>
      )}

      {subTab === 'preview' && (
        <div className="panel">
          <div style={{ display: 'flex', gap: 10, marginBottom: 10 }}>
            <button className="btn btn-blue" onClick={() => onPreviewScene?.()}>👁️ Preview Scene hiện tại</button>
          </div>
          {previewUrl ? <img src={previewUrl} alt="Scene Preview" style={{ width: '100%', maxHeight: 520, objectFit: 'contain' }} /> : <p>Nhấn Preview để kiểm tra cảnh trước khi render.</p>}
        </div>
      )}

      {subTab === 'render' && (
        <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          <h3>Render Video Vector & Ghép Âm Thanh</h3>
          <div style={{ display: 'flex', gap: 10 }}>
            <button className="btn btn-blue" onClick={() => onRender?.(null)}>🎬 Render Full MP4</button>
            <button className="btn" onClick={() => onRender?.(5)}>⚡ Render Preview 5s</button>
          </div>
          {renderJob && (
            <div style={{ padding: 10, background: '#111622', borderRadius: 8 }}>
              <div>Trạng thái Video Rendering: <b>{renderJob.status}</b> ({renderJob.rendered_frames}/{renderJob.total_frames} frames)</div>
              <div style={{ height: 8, background: '#263043', borderRadius: 4, marginTop: 6 }}>
                <div style={{ width: `${Math.round((renderJob.progress || 0) * 100)}%`, height: '100%', background: '#10b981' }} />
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
