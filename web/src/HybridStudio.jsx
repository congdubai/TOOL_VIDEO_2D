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
  { id: 'imggen', label: '🖼️ Image Generation' },
  { id: 'bglib', label: '🏞️ Background Library' },
  { id: 'proplib', label: '🪑 Prop Library' },
  { id: 'editor', label: '🎯 Interaction Editor' },
  { id: 'preview', label: '👁️ Scene Preview' },
  { id: 'render', label: '🎬 Render' },
]

export default function HybridStudio({ timeline, setTimeline, onRender, renderJob, previewUrl, onPreviewScene, notify }) {
  const [subTab, setSubTab] = useState('project')
  const [profilesData, setProfilesData] = useState({ profiles: [], vram_modes: [], interactions: [], gpu: {} })
  const [library, setLibrary] = useState({ backgrounds: [], transparent_props: [], vector_objects: [], characters: [], effects: [], masks: [], interaction_metadata: [] })
  const [vramMode, setVramMode] = useState('sequential_cpu_offload')
  const [selectedProfile, setSelectedProfile] = useState('sdxl_standard')
  const [prepJob, setPrepJob] = useState(null)
  const [selectedProp, setSelectedProp] = useState(null)
  const [anchorTool, setAnchorTool] = useState('seat_anchor') // seat_anchor | ground_contact | hand_anchor | pivot | surface_anchor | occlusion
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
      const [p, lib] = await Promise.all([apiJson('/api/v6/profiles'), apiJson('/api/v6/library')])
      setProfilesData(p)
      setLibrary(lib.library || {})
    } catch (e) {
      notify?.('error', 'Không tải được dữ liệu V6', e.message)
    }
  }

  useEffect(() => {
    refreshAll()
  }, [])

  useEffect(() => {
    if (!prepJob || prepJob.status !== 'running') return
    const timer = setInterval(async () => {
      try {
        const st = await apiJson(`/api/v6/prepare/${prepJob.job_id}`)
        setPrepJob(st)
        if (st.status === 'done') {
          notify?.('success', 'Stage 1 hoàn tất', st.message || 'Đã chuẩn bị xong ảnh AI')
          refreshAll()
          clearInterval(timer)
        } else if (st.status === 'error') {
          notify?.('error', 'Lỗi Stage 1', st.error)
          clearInterval(timer)
        }
      } catch (e) {
        clearInterval(timer)
      }
    }, 1000)
    return () => clearInterval(timer)
  }, [prepJob])

  const startStage1 = async (regen = false) => {
    try {
      const res = await apiJson('/api/v6/prepare', {
        method: 'POST',
        body: JSON.stringify({ timeline, regen, only_missing: !regen, vram_mode: vramMode }),
      })
      setPrepJob({ job_id: res.job_id, status: 'running', stage: 'asset_generation', current: 0, total: 1, message: 'Đang khởi chạy...' })
    } catch (e) {
      notify?.('error', 'Không thể bắt đầu Stage 1', e.message)
    }
  }

  const handleClearCache = async (assetId = null) => {
    await apiJson(assetId ? `/api/v6/library/cache?asset_id=${encodeURIComponent(assetId)}` : '/api/v6/library/cache', { method: 'DELETE' })
    notify?.('info', assetId ? `Đã xóa cache ${assetId}` : 'Đã xóa toàn bộ cache V6')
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

  const styleDir = timeline?.style_direction || {}
  const scenes = timeline?.scenes || []
  const stagePct = prepJob ? Math.round(((prepJob.current || 0) / Math.max(1, prepJob.total || 1)) * 100) : 0

  return (
    <div style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', borderBottom: '1px solid #263043', paddingBottom: 10 }}>
        {SUBTABS.map((t) => (
          <button key={t.id} className={`btn ${subTab === t.id ? 'btn-blue' : ''}`} onClick={() => setSubTab(t.id)}>
            {t.label}
          </button>
        ))}
        <span style={{ marginLeft: 'auto', fontSize: 12, color: '#9aa4b8', alignSelf: 'center' }}>
          GPU: {profilesData.gpu?.device_name || 'N/A'} ({profilesData.gpu?.total_vram_gb || '?'} GB VRAM)
        </span>
      </div>

      {subTab === 'project' && (
        <div className="panel" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
          <div>
            <h3>Định hướng mỹ thuật (Style Direction)</h3>
            {['cartoon_style', 'color_palette', 'outline_style', 'lighting', 'perspective'].map((k) => (
              <div key={k} style={{ marginBottom: 8 }}>
                <label style={{ fontSize: 12, color: '#9aa4b8' }}>{k}</label>
                <input
                  value={styleDir[k] || ''}
                  placeholder={`Mặc định V6 (${k})`}
                  onChange={(e) => setTimeline({ ...timeline, style_direction: { ...styleDir, [k]: e.target.value } })}
                  style={{ width: '100%' }}
                />
              </div>
            ))}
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
                  <option value="vector_only">A. Vector Only (V5)</option>
                  <option value="ai_background">B. AI Background + Vector Char</option>
                  <option value="hybrid">C. Hybrid (AI BG + Props + Vector)</option>
                </select>
              </div>
            ))}
          </div>
        </div>
      )}

      {subTab === 'imggen' && (
        <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <h3>Stage 1: Chuẩn bị & Sinh ảnh AI Local (SDXL + U2-Net)</h3>
          <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', alignItems: 'center' }}>
            <label>
              Model Profile:{' '}
              <select value={selectedProfile} onChange={(e) => setSelectedProfile(e.target.value)}>
                {(profilesData.profiles || []).map((p) => (
                  <option key={p.profile_id} value={p.profile_id}>
                    {p.label} {p.weights_ready ? '✓' : '(Chưa tải LoRA)'}
                  </option>
                ))}
              </select>
            </label>
            <label>
              VRAM Mode:{' '}
              <select value={vramMode} onChange={(e) => setVramMode(e.target.value)}>
                {(profilesData.vram_modes || []).map((m) => (
                  <option key={m} value={m}>{m}</option>
                ))}
              </select>
            </label>
            <button className="btn btn-blue" onClick={() => startStage1(false)}>⚡ Chỉ sinh ảnh còn thiếu</button>
            <button className="btn" onClick={() => startStage1(true)}>🔄 Tái sinh toàn bộ</button>
            <button className="btn" onClick={() => handleClearCache(null)}>🗑️ Xóa cache V6</button>
          </div>
          {prepJob && (
            <div style={{ padding: 10, background: '#111622', borderRadius: 8 }}>
              <div style={{ fontSize: 13, marginBottom: 6 }}>
                Stage: <b>{prepJob.stage}</b> — {prepJob.message} ({stagePct}%)
              </div>
              <div style={{ height: 8, background: '#263043', borderRadius: 4, overflow: 'hidden' }}>
                <div style={{ width: `${stagePct}%`, height: '100%', background: '#3b82f6' }} />
              </div>
            </div>
          )}
        </div>
      )}

      {subTab === 'bglib' && (
        <div className="panel">
          <h3>Background Library ({(library.backgrounds || []).length})</h3>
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
        </div>
      )}

      {subTab === 'proplib' && (
        <div className="panel">
          <h3>Transparent Prop Library ({(library.transparent_props || []).length})</h3>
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
              <span style={{ color: '#9aa4b8' }}>Chọn một prop từ Prop Library để chỉnh anchor trực quan.</span>
            )}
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
          <h3>Stage 2: Render Video & Ghép Âm Thanh</h3>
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

