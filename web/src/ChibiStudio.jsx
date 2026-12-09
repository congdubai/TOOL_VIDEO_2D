import React, { useEffect, useMemo, useState } from 'react'

const CHIBI_TABS = [
  { id: 'scene_studio', label: '🎬 Scene Studio' },
  { id: 'char_builder', label: '🧩 Character Builder' },
  { id: 'anim_lib', label: '🎞️ Animation Library' },
  { id: 'json_editor', label: '📝 JSON Editor' },
]

const CHIBI_V2_ACTIONS = [
  { id: 'idle', desc: 'Thở nhẹ tự nhiên tại chỗ' },
  { id: 'walk', desc: 'Tịnh tiến toàn thân + nhún nhẹ (không vung tay chân)' },
  { id: 'run', desc: 'Di chuyển nhanh + nhún nhịp cao' },
  { id: 'talk', desc: 'Mở/khép miệng theo nhịp nói' },
  { id: 'blink', desc: 'Chớp mắt tự động' },
  { id: 'laugh', desc: 'Cười vui + nhún nhẹ' },
  { id: 'cry', desc: 'Khóc + rung nhẹ' },
  { id: 'angry', desc: 'Giận dữ + rung nhẹ' },
  { id: 'shocked', desc: 'Giật mình + nảy nhẹ' },
  { id: 'confused', desc: 'Nghiêng đầu thắc mắc' },
  { id: 'bow', desc: 'Cúi chào mượt' },
  { id: 'sleep', desc: 'Ngủ + thở chậm' },
  { id: 'jump', desc: 'Nhảy lên theo quỹ đạo parabol' },
  { id: 'fall', desc: 'Ngã nghiêng' },
  { id: 'hold_item', desc: 'Hiện bàn tay tròn + cầm đạo cụ' },
  { id: 'give_item', desc: 'Hiện bàn tay + đưa đạo cụ' },
  { id: 'receive_item', desc: 'Hiện bàn tay + nhận đạo cụ' },
  { id: 'drop_item', desc: 'Thả đạo cụ + tự ẩn bàn tay' },
  { id: 'magic', desc: 'Phép thuật / lơ lửng' },
  { id: 'teleport', desc: 'Dịch chuyển tức thời mượt (fade out/in)' },
]

export default function ChibiStudio({ apiJson, notify, chibiProject, setChibiProject }) {
  const [chibiTab, setChibiTab] = useState('scene_studio')
  const [selectedSceneIdx, setSelectedSceneIdx] = useState(0)
  const [timelineOpen, setTimelineOpen] = useState(false)
  const [previewImgUrl, setPreviewImgUrl] = useState('')
  const [sceneThumbs, setSceneThumbs] = useState({})
  const [videoUrl, setVideoUrl] = useState('')
  const [renderJob, setRenderJob] = useState(null)
  const [valReport, setValReport] = useState(null)
  const [jsonDraft, setJsonDraft] = useState('')

  // Character Package Manager state
  const [packages, setPackages] = useState([])
  const [openPkg, setOpenPkg] = useState(null)
  const [newPkgId, setNewPkgId] = useState('chibi_hero')

  // Smart Sprite Sheet Slicer state
  const [slicerMode, setSlicerMode] = useState('auto')
  const [slicerPadding, setSlicerPadding] = useState(6)
  const [slicerRows, setSlicerRows] = useState(2)
  const [slicerCols, setSlicerCols] = useState(4)
  const [slicerMaxDim, setSlicerMaxDim] = useState(320)
  const [slicerData, setSlicerData] = useState(null)

  const refreshPackages = async () => {
    try {
      const res = await apiJson('/api/chibi/packages')
      setPackages(res.packages || [])
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    refreshPackages()
  }, [])

  useEffect(() => {
    setJsonDraft(JSON.stringify(chibiProject, null, 2))
  }, [chibiProject])

  useEffect(() => {
    if (!renderJob || renderJob.status !== 'running') return
    const timer = setInterval(async () => {
      try {
        const st = await apiJson(`/api/render/${renderJob.job_id}`)
        setRenderJob(st)
        if (st.status === 'done') {
          setVideoUrl(st.video_url || '')
          notify?.('success', 'Render Chibi MP4 thành công')
          clearInterval(timer)
        } else if (st.status === 'error') {
          notify?.('error', 'Lỗi render Chibi', st.error)
          clearInterval(timer)
        }
      } catch {
        clearInterval(timer)
      }
    }, 1000)
    return () => clearInterval(timer)
  }, [renderJob])

  const scenes = chibiProject?.scenes || []
  const totalDuration = useMemo(() => scenes.reduce((acc, s) => acc + Number(s.duration || 5), 0), [scenes])

  const handleValidate = async () => {
    const res = await apiJson('/api/validate', { method: 'POST', body: JSON.stringify({ project: chibiProject }) })
    setValReport(res)
    notify?.(res.ok ? 'success' : 'warning', res.ok ? 'JSON Chibi hợp lệ' : `Có ${res.errors?.length || 0} lỗi`, '')
  }

  const handlePreviewScene = async (idx = selectedSceneIdx) => {
    const tOffset = scenes.slice(0, idx).reduce((acc, s) => acc + Number(s.duration || 5), 0) + 0.5
    const res = await apiJson('/api/frame-preview', { method: 'POST', body: JSON.stringify({ project: chibiProject, time: tOffset, width: 960, height: 540 }) })
    setPreviewImgUrl(res.image_url)
    setSceneThumbs((prev) => ({ ...prev, [idx]: res.image_url }))
  }

  const handleRenderMp4 = async (onlyScene = null) => {
    const payload = onlyScene !== null
      ? { project: { ...chibiProject, scenes: [scenes[onlyScene]] } }
      : { project: chibiProject }
    const res = await apiJson('/api/render-video', { method: 'POST', body: JSON.stringify(payload) })
    setRenderJob({ job_id: res.job_id, status: 'running', rendered_frames: 0, total_frames: res.total_frames, progress: 0 })
    notify?.('info', onlyScene !== null ? `Đang render Scene ${onlyScene + 1}` : 'Đang render Video Chibi MP4...')
  }

  const handleExportCatalog = async () => {
    const res = await apiJson('/api/asset-catalog/export', { method: 'POST' })
    notify?.('success', 'Đã xuất Asset Catalog JSON', res.url || '')
  }

  const handleOpenPackage = async (charId) => {
    const res = await apiJson(`/api/chibi/packages/${encodeURIComponent(charId)}`)
    setOpenPkg(res)
    setNewPkgId(charId)
  }

  const handleExportPackageZip = async (charId, syncR2 = false) => {
    const res = await fetch(`/api/chibi/packages/${encodeURIComponent(charId)}/export?sync_r2=${syncR2}`, { method: 'POST' })
    if (!res.ok) return notify?.('error', 'Xuất gói thất bại')
    const blob = await res.blob()
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `${charId}_package.zip`
    a.click()
    notify?.('success', `Đã xuất gói ${charId}_package.zip`, syncR2 ? 'Đã đồng bộ lên Cloudflare R2' : '')
  }

  const handleImportPackageZip = async (e) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    const fd = new FormData()
    fd.append('file', file)
    const res = await fetch(`/api/chibi/packages/import?char_id=${encodeURIComponent(newPkgId || 'chibi_imported')}`, { method: 'POST', body: fd })
    const data = await res.json()
    if (!res.ok) return notify?.('error', 'Import gói thất bại', data.detail)
    notify?.('success', `Đã import gói ${data.package?.char_id}`)
    refreshPackages()
    setOpenPkg(data.package)
  }

  const handleSlicerUpload = async (e) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    const fd = new FormData()
    fd.append('file', file)
    fd.append('mode', slicerMode)
    fd.append('padding_px', String(slicerPadding))
    fd.append('rows', String(slicerRows))
    fd.append('cols', String(slicerCols))
    const res = await fetch('/api/chibi/slicer/detect', { method: 'POST', body: fd })
    const data = await res.json()
    if (!res.ok) return notify?.('error', 'Lỗi phân tích sprite sheet', data.detail)
    setSlicerData(data)
    notify?.('success', `Phát hiện ${data.crops?.length || 0} vùng sprite`)
  }

  const handleSlicerCommit = async () => {
    if (!slicerData) return
    const res = await apiJson('/api/chibi/slicer/commit', {
      method: 'POST',
      body: JSON.stringify({
        char_id: newPkgId || 'chibi_hero',
        source_base64: slicerData.source_base64,
        padding_px: slicerPadding,
        target_max_dim: slicerMaxDim,
        items: slicerData.crops.map((c) => ({ box: c.box, slot_type: c.slot_type, name: c.name, alpha_trim: slicerMode !== 'grid' })),
      }),
    })
    notify?.('success', `Đã lưu ${res.saved?.length || 0} sprite vào gói '${res.char_id}'`)
    refreshPackages()
    handleOpenPackage(res.char_id)
  }

  return (
    <div style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 14 }}>
      {/* Thanh 4 tab chính của Chibi Engine V2 */}
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', borderBottom: '1px solid #263043', paddingBottom: 10 }}>
        {CHIBI_TABS.map((t) => (
          <button key={t.id} className={`btn ${chibiTab === t.id ? 'btn-blue' : ''}`} onClick={() => setChibiTab(t.id)}>
            {t.label}
          </button>
        ))}
        <span style={{ marginLeft: 'auto', fontSize: 12, color: '#9aa4b8', alignSelf: 'center' }}>
          Chibi V2 · Limbless Package Engine · {scenes.length} cảnh ({totalDuration.toFixed(1)}s)
        </span>
      </div>

      {/* TAB 1: SCENE STUDIO (Storyboard + Preview + Collapsible Timeline + Render) */}
      {chibiTab === 'scene_studio' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div className="panel">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
              <h3 style={{ margin: 0 }}>Scene Storyboard ({scenes.length} cảnh)</h3>
              <div style={{ display: 'flex', gap: 8 }}>
                <button className="btn" onClick={handleValidate}>✓ Validate</button>
                <button className="btn btn-blue" onClick={() => handlePreviewScene(selectedSceneIdx)}>👁️ Preview Cảnh</button>
                <button className="btn btn-blue" onClick={() => handleRenderMp4(null)}>🎬 Render Full MP4</button>
              </div>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(230px, 1fr))', gap: 12 }}>
              {scenes.map((sc, idx) => (
                <div
                  key={sc.id || idx}
                  onClick={() => setSelectedSceneIdx(idx)}
                  style={{
                    background: '#111622',
                    border: selectedSceneIdx === idx ? '2px solid #3b82f6' : '1px solid #263043',
                    borderRadius: 8,
                    padding: 10,
                    cursor: 'pointer',
                  }}
                >
                  <div style={{ height: 110, background: '#0b0f19', borderRadius: 6, marginBottom: 8, display: 'flex', alignItems: 'center', justifyContent: 'center', overflow: 'hidden' }}>
                    {sceneThumbs[idx] ? <img src={sceneThumbs[idx]} alt={sc.id} style={{ width: '100%', height: '100%', objectFit: 'cover' }} /> : <span style={{ fontSize: 12, color: '#64748b' }}>Nhấn Preview để tạo thumbnail</span>}
                  </div>
                  <div style={{ fontWeight: 700, fontSize: 13 }}>{sc.id || `scene_${idx + 1}`} · {sc.duration || 5}s</div>
                  <div style={{ fontSize: 11, color: '#9aa4b8', marginTop: 4 }}>
                    BG: {sc.background?.asset || 'none'} · Chars: {(sc.characters || []).length}
                  </div>
                  <div style={{ fontSize: 11, color: valReport ? (valReport.ok ? '#10b981' : '#f59e0b') : '#9aa4b8', marginTop: 2 }}>
                    Validate: {valReport ? (valReport.ok ? 'OK' : 'Check') : 'Chưa kiểm'} · Render: {renderJob?.status || 'Sẵn sàng'}
                  </div>
                  <div style={{ display: 'flex', gap: 6, marginTop: 8 }}>
                    <button className="btn" onClick={(e) => { e.stopPropagation(); handlePreviewScene(idx) }}>Preview</button>
                    <button className="btn" onClick={(e) => { e.stopPropagation(); setChibiTab('json_editor') }}>Sửa JSON</button>
                    <button className="btn" onClick={(e) => { e.stopPropagation(); handleRenderMp4(idx) }}>Render</button>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {previewImgUrl && (
            <div className="panel">
              <h3>Preview Cảnh {selectedSceneIdx + 1}</h3>
              <img src={previewImgUrl} alt="Chibi Preview" style={{ maxWidth: '100%', maxHeight: 420, borderRadius: 6 }} />
            </div>
          )}

          {videoUrl && (
            <div className="panel">
              <h3>Video Thành Phẩm MP4</h3>
              <video src={videoUrl} controls style={{ maxWidth: '100%', maxHeight: 420, borderRadius: 6 }} />
            </div>
          )}

          <div className="panel">
            <button className="btn" onClick={() => setTimelineOpen((v) => !v)}>
              {timelineOpen ? '▼ Thu gọn Timeline chi tiết' : '▶ Mở Timeline chi tiết'}
            </button>
            {timelineOpen && (
              <div style={{ marginTop: 10, fontSize: 12, color: '#9aa4b8' }}>
                {(scenes[selectedSceneIdx]?.timeline || []).map((ev, i) => (
                  <div key={i} style={{ padding: 6, borderBottom: '1px solid #1e293b' }}>
                    t={ev.time}s · <b>{ev.target}</b> → <code>{ev.action}</code> ({ev.duration || 0}s)
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 2: CHARACTER BUILDER (Package Manager + Smart Sprite Sheet Slicer) */}
      {chibiTab === 'char_builder' && (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1.2fr', gap: 16 }}>
          <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <h3>Character Package Manager</h3>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <input value={newPkgId} onChange={(e) => setNewPkgId(e.target.value)} placeholder="Character ID" />
              <label className="btn btn-blue" style={{ cursor: 'pointer' }}>
                📦 Import Package (.zip)
                <input type="file" accept=".zip" style={{ display: 'none' }} onChange={handleImportPackageZip} />
              </label>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(170px, 1fr))', gap: 10 }}>
              {packages.map((pkg) => (
                <div
                  key={pkg.char_id}
                  onClick={() => handleOpenPackage(pkg.char_id)}
                  style={{
                    background: '#111622',
                    border: openPkg?.char_id === pkg.char_id ? '2px solid #3b82f6' : '1px solid #263043',
                    borderRadius: 8,
                    padding: 8,
                    cursor: 'pointer',
                  }}
                >
                  <div style={{ height: 100, background: '#0b0f19', borderRadius: 4, display: 'flex', alignItems: 'center', justifyContent: 'center', overflow: 'hidden' }}>
                    {pkg.preview_url ? <img src={pkg.preview_url} alt={pkg.char_id} style={{ maxHeight: 100, objectFit: 'contain' }} /> : <span style={{ fontSize: 11, color: '#64748b' }}>Chưa có preview</span>}
                  </div>
                  <div style={{ fontWeight: 700, fontSize: 13, marginTop: 6 }}>{pkg.name}</div>
                  <div style={{ fontSize: 11, color: '#9aa4b8' }}>
                    Parts: {pkg.counts?.parts || 0} · Expr: {pkg.counts?.expressions || 0} · Poses: {pkg.counts?.poses || 0}
                  </div>
                </div>
              ))}
            </div>
            {openPkg && (
              <div style={{ background: '#111622', padding: 10, borderRadius: 8, fontSize: 12 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                  <b>Gói đang mở: {openPkg.char_id}</b>
                  <div style={{ display: 'flex', gap: 6 }}>
                    <button className="btn" onClick={() => handleExportPackageZip(openPkg.char_id, false)}>Xuất .zip</button>
                    <button className="btn btn-blue" onClick={() => handleExportPackageZip(openPkg.char_id, true)}>Lưu lên R2</button>
                  </div>
                </div>
                <div>Parts: {Object.keys(openPkg.parts || {}).join(', ') || '(trống)'}</div>
                <div>Expressions: {Object.keys(openPkg.expressions || {}).join(', ') || '(trống)'}</div>
                <div>Poses: {Object.keys(openPkg.poses || {}).join(', ') || '(trống)'}</div>
              </div>
            )}
          </div>

          <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <h3>Smart Sprite Sheet Slicer (Nano Banana / AI)</h3>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
              <select value={slicerMode} onChange={(e) => setSlicerMode(e.target.value)}>
                <option value="auto">Auto Detect Transparent Regions</option>
                <option value="grid">Grid Slicing</option>
              </select>
              <label style={{ fontSize: 12 }}>Padding(px): <input type="number" value={slicerPadding} onChange={(e) => setSlicerPadding(Number(e.target.value))} style={{ width: 55 }} /></label>
              <label style={{ fontSize: 12 }}>Scale Max: <input type="number" value={slicerMaxDim} onChange={(e) => setSlicerMaxDim(Number(e.target.value))} style={{ width: 65 }} /></label>
              {slicerMode === 'grid' && (
                <>
                  <label style={{ fontSize: 12 }}>Rows: <input type="number" value={slicerRows} onChange={(e) => setSlicerRows(Number(e.target.value))} style={{ width: 45 }} /></label>
                  <label style={{ fontSize: 12 }}>Cols: <input type="number" value={slicerCols} onChange={(e) => setSlicerCols(Number(e.target.value))} style={{ width: 45 }} /></label>
                </>
              )}
              <label className="btn btn-blue" style={{ cursor: 'pointer' }}>
                ✂️ Chọn Sprite Sheet PNG
                <input type="file" accept="image/png,image/webp" style={{ display: 'none' }} onChange={handleSlicerUpload} />
              </label>
            </div>
            {slicerData && (
              <>
                <img src={slicerData.preview_base64} alt="Slicer Preview" style={{ maxHeight: 240, objectFit: 'contain', background: '#0b0f19', borderRadius: 6 }} />
                <div style={{ maxHeight: 210, overflowY: 'auto', display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(170px, 1fr))', gap: 8 }}>
                  {(slicerData.crops || []).map((c, idx) => (
                    <div key={idx} style={{ background: '#111622', padding: 6, borderRadius: 6, fontSize: 11 }}>
                      <img src={c.thumb_base64} alt={c.name} style={{ height: 55, width: '100%', objectFit: 'contain' }} />
                      <input
                        value={c.name}
                        onChange={(e) => {
                          const next = [...slicerData.crops]
                          next[idx] = { ...c, name: e.target.value }
                          setSlicerData({ ...slicerData, crops: next })
                        }}
                        style={{ width: '100%', marginTop: 4 }}
                      />
                      <select
                        value={c.slot_type}
                        onChange={(e) => {
                          const next = [...slicerData.crops]
                          next[idx] = { ...c, slot_type: e.target.value }
                          setSlicerData({ ...slicerData, crops: next })
                        }}
                        style={{ width: '100%', marginTop: 4 }}
                      >
                        <option value="parts">parts (head/body/eyes/mouth/floating_hand)</option>
                        <option value="expressions">expressions</option>
                        <option value="poses">poses</option>
                        <option value="full_body">full_body</option>
                      </select>
                    </div>
                  ))}
                </div>
                <button className="btn btn-blue" onClick={handleSlicerCommit}>💾 Lưu trực tiếp vào Character Package '{newPkgId}'</button>
              </>
            )}
          </div>
        </div>
      )}

      {/* TAB 3: ANIMATION LIBRARY */}
      {chibiTab === 'anim_lib' && (
        <div className="panel">
          <h3>Chibi V2 Smart Animation Controller (20 Hành Động Tự Động)</h3>
          <p style={{ fontSize: 13, color: '#9aa4b8' }}>
            Quy tắc Limbless Chibi: Đầu và thân liền khối, không tự sinh tay chân vector, bàn tay tròn mặc định ẩn và chỉ hiện khi hold_item/give_item/receive_item hoặc JSON yêu cầu.
          </p>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(230px, 1fr))', gap: 10 }}>
            {CHIBI_V2_ACTIONS.map((a) => (
              <div key={a.id} style={{ background: '#111622', padding: 10, borderRadius: 8, border: '1px solid #263043' }}>
                <div style={{ fontWeight: 700, color: '#60a5fa' }}>{a.id}</div>
                <div style={{ fontSize: 12, color: '#cbd5e1', marginTop: 4 }}>{a.desc}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 4: JSON EDITOR (JSON-first Workflow) */}
      {chibiTab === 'json_editor' && (
        <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          <h3>JSON-first Workflow</h3>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <button className="btn" onClick={handleExportCatalog}>1. Export Asset Catalog</button>
            <button className="btn" onClick={() => { try { setChibiProject(JSON.parse(jsonDraft)); notify?.('success', 'Đã áp dụng JSON') } catch (e) { notify?.('error', 'JSON lỗi', e.message) } }}>2. Áp dụng JSON</button>
            <button className="btn" onClick={handleValidate}>3. Validate</button>
            <button className="btn btn-blue" onClick={() => { handlePreviewScene(selectedSceneIdx); setChibiTab('scene_studio') }}>4. Preview</button>
            <button className="btn btn-blue" onClick={() => handleRenderMp4(null)}>5. Render MP4</button>
          </div>
          <textarea
            value={jsonDraft}
            onChange={(e) => setJsonDraft(e.target.value)}
            rows={18}
            style={{ width: '100%', fontFamily: 'monospace', fontSize: 12, background: '#0b0f19', color: '#e2e8f0', padding: 10, borderRadius: 6 }}
          />
        </div>
      )}
    </div>
  )
}
