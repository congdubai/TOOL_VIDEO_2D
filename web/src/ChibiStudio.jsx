import React, { useEffect, useMemo, useRef, useState } from 'react'
import { CloudSettingsPanel } from './CloudAssetLibrary'

const ASSET_CATS = ['characters', 'backgrounds', 'props', 'effects', 'audio', 'fonts']
const EMOTIONS = ['normal', 'happy', 'smile', 'laugh', 'sad', 'cry', 'angry', 'shocked', 'thinking', 'sleepy']
const TRACKS = ['Scene', 'Background', 'Character', 'Layer', 'Prop', 'Effects', 'Audio', 'Text', 'Camera']

export default function ChibiStudio({
  apiJson,
  notify,
  chibiProject,
  setChibiProject,
  studioTab,
}) {
  const [assets, setAssets] = useState([])
  const [activeCat, setActiveCat] = useState('characters')
  const [searchQ, setSearchQ] = useState('')
  const [selectedSceneIdx, setSelectedSceneIdx] = useState(0)
  const [selectedCharIdx, setSelectedCharIdx] = useState(0)
  const [currentTime, setCurrentTime] = useState(0)
  const [isPlaying, setIsPlaying] = useState(false)
  const [previewFps, setPreviewFps] = useState(15)
  const [zoomPct, setZoomPct] = useState(100)
  const [showSafeArea, setShowSafeArea] = useState(false)
  const [previewImgUrl, setPreviewImgUrl] = useState('')
  const [videoUrl, setVideoUrl] = useState('')
  const [renderJob, setRenderJob] = useState(null)
  const [valReport, setValReport] = useState(null)
  const [leftOpen, setLeftOpen] = useState(true)
  const [rightOpen, setRightOpen] = useState(true)
  const [bottomOpen, setBottomOpen] = useState(true)
  const [projectsList, setProjectsList] = useState([])
  const [projectName, setProjectName] = useState('chibi_story')

  // Character Setup Editor state
  const [setupOpen, setSetupOpen] = useState(false)
  const [charManifest, setCharManifest] = useState({
    id: 'chibi_hero',
    name: 'Chibi Hero',
    type: 'layered',
    canvas_width: 360,
    canvas_height: 440,
    layers: [
      { name: 'body', sprite: '', x: 0, y: 60, z_index: 5, parent: null, anchor_x: 0.5, anchor_y: 0.5, rotation: 0, scale: 1 },
      { name: 'head', sprite: '', x: 0, y: -40, z_index: 10, parent: 'body', anchor_x: 0.5, anchor_y: 0.5, rotation: 0, scale: 1 },
      { name: 'eyes', sprite: '', x: 0, y: -5, z_index: 12, parent: 'head', anchor_x: 0.5, anchor_y: 0.5, rotation: 0, scale: 1 },
      { name: 'mouth', sprite: '', x: 0, y: 26, z_index: 13, parent: 'head', anchor_x: 0.5, anchor_y: 0.5, rotation: 0, scale: 1 },
      { name: 'left_hand', sprite: '', x: -55, y: 55, z_index: 14, parent: 'body', anchor_x: 0.5, anchor_y: 0.5, rotation: 0, scale: 1, visible: false },
      { name: 'right_hand', sprite: '', x: 55, y: 55, z_index: 14, parent: 'body', anchor_x: 0.5, anchor_y: 0.5, rotation: 0, scale: 1, visible: false },
    ],
    expressions: {},
  })
  const [activeLayerIdx, setActiveLayerIdx] = useState(0)
  const dragRef = useRef(null)
  const previewContainerRef = useRef(null)

  const refreshAssets = async () => {
    try {
      const data = await apiJson(`/api/assets?category=${activeCat}&q=${encodeURIComponent(searchQ)}`)
      setAssets(data.assets || [])
    } catch {
      // ignore
    }
  }

  const refreshProjects = async () => {
    try {
      const data = await apiJson('/api/projects')
      setProjectsList(data.projects || [])
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    refreshAssets()
  }, [activeCat, searchQ])

  useEffect(() => {
    if (studioTab === 'project') refreshProjects()
  }, [studioTab])

  const totalDuration = useMemo(() => {
    return (chibiProject.scenes || []).reduce((acc, sc) => acc + Number(sc.duration || 5), 0)
  }, [chibiProject])

  const fetchFramePreview = async (tSec) => {
    try {
      const res = await apiJson('/api/frame-preview', {
        method: 'POST',
        body: JSON.stringify({ timeline: chibiProject, time_sec: tSec, width: 960, height: 540 }),
      })
      setPreviewImgUrl(res.image_url)
    } catch (err) {
      notify('error', 'Lỗi Preview Frame', err.message)
    }
  }

  // Play loop theo thời gian thực (previewFps không làm đổi tốc độ animation)
  useEffect(() => {
    if (!isPlaying) return
    const step = 1 / previewFps
    const id = setInterval(() => {
      setCurrentTime((prev) => {
        const next = prev + step
        if (next >= totalDuration) {
          setIsPlaying(false)
          return 0
        }
        fetchFramePreview(next)
        return next
      })
    }, Math.round(1000 / previewFps))
    return () => clearInterval(id)
  }, [isPlaying, previewFps, totalDuration, chibiProject])

  // Render job polling
  useEffect(() => {
    if (!renderJob || renderJob.status !== 'running') return
    const timer = setInterval(async () => {
      const st = await apiJson(`/api/render/${renderJob.job_id}`)
      setRenderJob(st)
      if (st.status === 'done') {
        setVideoUrl(st.video_url)
        notify('success', 'Xuất Video Chibi thành công', 'Video MP4 đã sẵn sàng.')
        clearInterval(timer)
      } else if (st.status === 'error') {
        notify('error', 'Render thất bại', st.error)
        clearInterval(timer)
      }
    }, 1000)
    return () => clearInterval(timer)
  }, [renderJob])

  const handleUploadFiles = async (files) => {
    for (const f of Array.from(files || [])) {
      const buf = await f.arrayBuffer()
      await fetch(`/api/assets/upload?filename=${encodeURIComponent(f.name)}&category=${activeCat}`, {
        method: 'POST',
        body: buf,
      })
    }
    notify('success', 'Đã import tài nguyên', `${files.length} file vào nhóm ${activeCat}`)
    refreshAssets()
  }

  const handleValidate = async () => {
    const rep = await apiJson('/api/validate', { method: 'POST', body: JSON.stringify({ timeline: chibiProject }) })
    setValReport(rep)
    notify(rep.ok ? 'success' : 'error', rep.ok ? 'JSON Hợp lệ' : 'JSON Có lỗi', `${rep.error_count} lỗi, ${rep.warning_count} cảnh báo`)
  }

  const handleExportCatalog = async () => {
    const res = await apiJson('/api/asset-catalog/export', { method: 'POST' })
    const blob = new Blob([JSON.stringify(res.catalog, null, 2)], { type: 'application/json' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = 'asset_catalog.json'
    a.click()
    notify('success', 'Đã xuất Asset Catalog JSON', 'Dùng chung với AI_GUIDE_CHIBI.md cho AI.')
  }

  const handleRenderChibi = async (previewSec = null) => {
    const data = await apiJson('/api/render', {
      method: 'POST',
      body: JSON.stringify({ timeline: chibiProject, preview_seconds: previewSec }),
    })
    setRenderJob({ job_id: data.job_id, status: 'running', progress: 0, rendered_frames: 0, total_frames: data.total_frames })
    notify('info', previewSec ? 'Đang render Scene Preview...' : 'Đang render Full Video MP4...', `${data.total_frames} frames`)
  }

  const handleSaveManifest = async () => {
    await apiJson(`/api/chibi/characters/${encodeURIComponent(charManifest.id)}`, {
      method: 'POST',
      body: JSON.stringify(charManifest),
    })
    notify('success', 'Đã lưu Character Manifest', `assets/chibi_characters/${charManifest.id}/manifest.json`)
  }

  const curScene = chibiProject.scenes?.[selectedSceneIdx] || { characters: [], timeline: [], duration: 5 }
  const curChar = curScene.characters?.[selectedCharIdx] || null

  const updateCurChar = (patch) => {
    const scenes = (chibiProject.scenes || []).map((sc, idx) => {
      if (idx !== selectedSceneIdx) return sc
      const chars = (sc.characters || []).map((c, ci) => (ci === selectedCharIdx ? { ...c, ...patch } : c))
      return { ...sc, characters: chars }
    })
    setChibiProject({ ...chibiProject, scenes })
  }

  if (studioTab === 'project') {
    return (
      <div className="card" style={{ margin: 16 }}>
        <h2>Quản lý Project (Save / Load / Autosave / Package .ZIP)</h2>
        <div className="actions-row" style={{ marginBottom: 12 }}>
          <input value={projectName} onChange={(e) => setProjectName(e.target.value)} placeholder="Tên project" />
          <button className="btn btn-primary" onClick={async () => {
            await apiJson('/api/projects/save', { method: 'POST', body: JSON.stringify({ name: projectName, timeline: chibiProject }) })
            notify('success', 'Đã lưu Project', projectName)
            refreshProjects()
          }}>Save Project</button>
          <button className="btn btn-blue" onClick={async () => {
            const res = await apiJson(`/api/projects/package/${encodeURIComponent(projectName)}`, { method: 'POST', body: JSON.stringify({ timeline: chibiProject }) })
            window.open(res.zip_url, '_blank')
            notify('success', 'Đã đóng gói Project di động (.zip)')
          }}>Package Portable .ZIP</button>
          <button className="btn" onClick={() => apiJson('/api/open-output', { method: 'POST' })}>Open Output Folder</button>
        </div>
        <div>
          {projectsList.map((p) => (
            <div key={p.name} style={{ display: 'flex', gap: 12, padding: 8, borderBottom: '1px solid #2b3245', alignItems: 'center' }}>
              <b>{p.name}</b>
              <span className="badge">{p.engine}</span>
              <span style={{ color: '#9aa4b8', fontSize: 12 }}>{p.saved_at}</span>
              <button className="btn" onClick={async () => {
                const res = await apiJson(`/api/projects/load/${encodeURIComponent(p.name)}`)
                setChibiProject(res.timeline)
                notify('success', 'Đã nạp Project', p.name)
              }}>Load Project</button>
            </div>
          ))}
        </div>
      </div>
    )
  }

  if (studioTab === 'settings') {
    const proj = chibiProject.project || {}
    const updateProj = (patch) => setChibiProject({ ...chibiProject, project: { ...proj, ...patch } })
    return (
      <div className="card" style={{ margin: 16 }}>
        <h2>Cài đặt Export & Preview</h2>
        <div className="grid-3">
          <div className="field">
            <label>Độ phân giải</label>
            <select
              value={`${proj.width || 1920}x${proj.height || 1080}`}
              onChange={(e) => {
                const [w, h] = e.target.value.split('x').map(Number)
                updateProj({ width: w, height: h })
              }}
            >
              <option value="1280x720">720p (1280x720 - 16:9)</option>
              <option value="1920x1080">1080p (1920x1080 - 16:9)</option>
              <option value="2560x1440">1440p (2560x1440 - 16:9)</option>
              <option value="3840x2160">4K (3840x2160 - 16:9)</option>
              <option value="1080x1920">Shorts/Reels (1080x1920 - 9:16)</option>
              <option value="1080x1080">Square (1080x1080 - 1:1)</option>
            </select>
          </div>
          <div className="field">
            <label>Export FPS</label>
            <select value={proj.fps || 30} onChange={(e) => updateProj({ fps: Number(e.target.value) })}>
              <option value={24}>24 FPS</option>
              <option value={30}>30 FPS</option>
              <option value={60}>60 FPS</option>
            </select>
          </div>
          <div className="field">
            <label>Preview FPS</label>
            <select value={previewFps} onChange={(e) => setPreviewFps(Number(e.target.value))}>
              <option value={5}>5 FPS (Nhanh)</option>
              <option value={15}>15 FPS (Cân bằng)</option>
              <option value={30}>30 FPS (Mượt)</option>
            </select>
          </div>
        </div>
        <CloudSettingsPanel apiJson={apiJson} notify={notify} />
      </div>
    )
  }

  return (
    <div style={{ padding: 12 }}>
      {/* Thanh công cụ Chibi Studio */}
      <div className="actions-row" style={{ marginBottom: 10, flexWrap: 'wrap' }}>
        <label className="btn btn-blue">
          Import Assets
          <input type="file" multiple style={{ display: 'none' }} onChange={(e) => handleUploadFiles(e.target.files)} />
        </label>
        <button className="btn" onClick={() => setSetupOpen(!setupOpen)}>Character Setup Editor</button>
        <button className="btn" onClick={handleExportCatalog}>Export Asset Catalog</button>
        <button className="btn" onClick={handleValidate}>Validate Project</button>
        <button className="btn" onClick={() => fetchFramePreview(currentTime)}>Preview Scene</button>
        <button className="btn btn-blue" onClick={() => handleRenderChibi(curScene.duration || 5)}>Render Scene</button>
        <button className="btn btn-primary" onClick={() => handleRenderChibi(null)}>Render Full Video</button>
        <button className="btn" onClick={() => apiJson('/api/open-output', { method: 'POST' })}>Open Output Folder</button>
        <button className="btn" onClick={() => setLeftOpen(!leftOpen)}>{leftOpen ? 'Ẩn Library' : 'Hiện Library'}</button>
        <button className="btn" onClick={() => setRightOpen(!rightOpen)}>{rightOpen ? 'Ẩn Inspector' : 'Hiện Inspector'}</button>
        <button className="btn" onClick={() => setBottomOpen(!bottomOpen)}>{bottomOpen ? 'Ẩn Timeline' : 'Hiện Timeline'}</button>
      </div>

      {valReport && (
        <div className="card" style={{ marginBottom: 10, borderColor: valReport.ok ? '#22c55e' : '#ef4444' }}>
          <b>Validation: {valReport.ok ? 'Hợp lệ' : `${valReport.error_count} lỗi`}</b>
          {valReport.issues?.slice(0, 5).map((iss, i) => (
            <div key={i} style={{ fontSize: 12, color: iss.level === 'error' ? '#fca5a5' : '#fde68a' }}>
              [{iss.level.toUpperCase()}] {iss.scene_id} {iss.json_path}: {iss.reason} → {iss.fix}
            </div>
          ))}
        </div>
      )}

      {/* Character Setup Editor */}
      {setupOpen && (
        <div className="card" style={{ marginBottom: 12, borderColor: '#38bdf8' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <h3>Character Setup Editor (Kéo thả căn chỉnh layer & lưu manifest.json)</h3>
            <button className="btn" onClick={() => setSetupOpen(false)}>Đóng</button>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '260px 1fr 260px', gap: 12 }}>
            <div>
              <div className="field">
                <label>Character ID</label>
                <input value={charManifest.id} onChange={(e) => setCharManifest({ ...charManifest, id: e.target.value })} />
              </div>
              {charManifest.layers.map((l, idx) => (
                <div
                  key={l.name}
                  onClick={() => setActiveLayerIdx(idx)}
                  style={{
                    padding: 6, marginBottom: 4, borderRadius: 6, cursor: 'pointer',
                    background: idx === activeLayerIdx ? '#1e3a5f' : '#1b202d',
                  }}
                >
                  <b>{l.name}</b> (z={l.z_index}) {l.parent ? `→ ${l.parent}` : ''}
                </div>
              ))}
            </div>
            {/* Canvas kéo thả layer */}
            <div
              style={{ position: 'relative', height: 340, background: '#111622', borderRadius: 8, overflow: 'hidden', border: '1px solid #2b3245' }}
              onMouseMove={(e) => {
                if (!dragRef.current) return
                const rect = e.currentTarget.getBoundingClientRect()
                const dx = e.clientX - dragRef.current.startX
                const dy = e.clientY - dragRef.current.startY
                const layers = charManifest.layers.map((l, i) => i === activeLayerIdx ? { ...l, x: Math.round(dragRef.current.origX + dx), y: Math.round(dragRef.current.origY + dy) } : l)
                setCharManifest({ ...charManifest, layers })
              }}
              onMouseUp={() => { dragRef.current = null }}
            >
              {charManifest.layers.map((l, idx) => (
                <div
                  key={l.name}
                  onMouseDown={(e) => {
                    setActiveLayerIdx(idx)
                    dragRef.current = { startX: e.clientX, startY: e.clientY, origX: l.x, origY: l.y }
                  }}
                  style={{
                    position: 'absolute',
                    left: 180 + l.x - 28,
                    top: 170 + l.y - 18,
                    padding: '4px 8px',
                    borderRadius: 6,
                    cursor: 'grab',
                    zIndex: l.z_index,
                    border: idx === activeLayerIdx ? '2px solid #38bdf8' : '1px dashed #64748b',
                    background: 'rgba(30,41,59,0.75)',
                    fontSize: 12,
                  }}
                >
                  {l.name}
                </div>
              ))}
            </div>
            <div>
              {charManifest.layers[activeLayerIdx] && (() => {
                const al = charManifest.layers[activeLayerIdx]
                const setL = (patch) => setCharManifest({
                  ...charManifest,
                  layers: charManifest.layers.map((item, i) => (i === activeLayerIdx ? { ...item, ...patch } : item)),
                })
                return (
                  <>
                    <div className="field"><label>Layer Sprite Asset ID</label><input value={al.sprite || ''} onChange={(e) => setL({ sprite: e.target.value })} /></div>
                    <div className="field"><label>Parent Layer</label><input value={al.parent || ''} onChange={(e) => setL({ parent: e.target.value || null })} /></div>
                    <div className="field"><label>Z-Index</label><input type="number" value={al.z_index} onChange={(e) => setL({ z_index: Number(e.target.value) })} /></div>
                    <div className="field"><label>Scale</label><input type="number" step="0.05" value={al.scale} onChange={(e) => setL({ scale: Number(e.target.value) })} /></div>
                    <button className="btn btn-primary" onClick={handleSaveManifest}>Lưu manifest.json</button>
                  </>
                )
              })()}
            </div>
          </div>
        </div>
      )}

      {/* Bố cục chính 3 cột */}
      <div style={{ display: 'grid', gridTemplateColumns: `${leftOpen ? '270px ' : ''}1fr${rightOpen ? ' 280px' : ''}`, gap: 12 }}>
        {/* Thanh bên trái: Asset Library */}
        {leftOpen && (
          <aside className="card" onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); handleUploadFiles(e.dataTransfer.files) }}>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4, marginBottom: 8 }}>
              {ASSET_CATS.map((c) => (
                <button key={c} className={`scene-pill ${activeCat === c ? 'active' : ''}`} onClick={() => setActiveCat(c)}>{c}</button>
              ))}
            </div>
            <input value={searchQ} onChange={(e) => setSearchQ(e.target.value)} placeholder="Tìm asset ID / tag..." style={{ width: '100%', marginBottom: 8 }} />
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6, maxHeight: 380, overflowY: 'auto' }}>
              {assets.map((a) => (
                <div key={a.id} style={{ background: '#181c26', padding: 6, borderRadius: 6, fontSize: 11, border: a.missing ? '1px solid #ef4444' : '1px solid #2b3245' }}>
                  {a.thumbnail_url && <img src={a.thumbnail_url} alt={a.id} style={{ width: '100%', height: 56, objectFit: 'contain' }} />}
                  <div style={{ fontWeight: 600, overflow: 'hidden', textOverflow: 'ellipsis' }}>{a.id}</div>
                  <div style={{ color: '#9aa4b8' }}>{a.width}x{a.height} {a.has_alpha ? 'α' : ''}</div>
                </div>
              ))}
            </div>
          </aside>
        )}

        {/* Khu vực trung tâm: Preview Video */}
        <section className="card" ref={previewContainerRef}>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8, flexWrap: 'wrap', gap: 6 }}>
            <div className="actions-row">
              <button className="btn btn-blue" onClick={() => setIsPlaying(!isPlaying)}>{isPlaying ? 'Pause' : 'Play'}</button>
              <button className="btn" onClick={() => { const t = Math.max(0, currentTime - 1 / 30); setCurrentTime(t); fetchFramePreview(t) }}>Prev Frame</button>
              <button className="btn" onClick={() => { const t = Math.min(totalDuration, currentTime + 1 / 30); setCurrentTime(t); fetchFramePreview(t) }}>Next Frame</button>
              <button className="btn" onClick={() => setShowSafeArea(!showSafeArea)}>Safe Area</button>
              <button className="btn" onClick={() => previewContainerRef.current?.requestFullscreen?.()}>Fullscreen</button>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <span style={{ fontSize: 12 }}>{currentTime.toFixed(2)}s / {totalDuration.toFixed(2)}s</span>
              <select value={zoomPct} onChange={(e) => setZoomPct(Number(e.target.value))}>
                <option value={75}>75%</option>
                <option value={100}>100%</option>
                <option value={125}>125%</option>
              </select>
            </div>
          </div>
          <input
            type="range" min={0} max={Math.max(0.1, totalDuration)} step={0.03}
            value={currentTime}
            onChange={(e) => { const t = Number(e.target.value); setCurrentTime(t); fetchFramePreview(t) }}
            style={{ width: '100%', marginBottom: 8 }}
          />
          <div style={{ position: 'relative', background: '#0e1118', minHeight: 340, display: 'flex', alignItems: 'center', justifyContent: 'center', overflow: 'hidden', borderRadius: 8 }}>
            {videoUrl ? (
              <video src={videoUrl} controls style={{ maxWidth: `${zoomPct}%`, maxHeight: 420 }} />
            ) : previewImgUrl ? (
              <img src={previewImgUrl} alt="Chibi Preview" style={{ maxWidth: `${zoomPct}%`, maxHeight: 420 }} />
            ) : (
              <span style={{ color: '#9aa4b8' }}>Bấm Play hoặc Preview Scene để xem khung hình Chibi</span>
            )}
            {showSafeArea && (
              <div style={{ position: 'absolute', inset: '8%', border: '1px dashed rgba(56,189,248,0.65)', pointerEvents: 'none' }} />
            )}
          </div>
          {renderJob && renderJob.status === 'running' && (
            <div style={{ marginTop: 8, fontSize: 13 }}>Đang render: {renderJob.rendered_frames}/{renderJob.total_frames} ({renderJob.progress}%)</div>
          )}
        </section>

        {/* Thanh bên phải: Inspector */}
        {rightOpen && (
          <aside className="card">
            <h3 style={{ marginTop: 0 }}>Inspector</h3>
            {curChar ? (
              <>
                <div className="field"><label>Character ID</label><input value={curChar.id} readOnly /></div>
                <div className="grid-2">
                  <div className="field"><label>Pos X</label><input type="number" step="0.02" value={curChar.position?.[0] ?? 0.5} onChange={(e) => updateCurChar({ position: [Number(e.target.value), curChar.position?.[1] ?? 0.88] })} /></div>
                  <div className="field"><label>Pos Y</label><input type="number" step="0.02" value={curChar.position?.[1] ?? 0.88} onChange={(e) => updateCurChar({ position: [curChar.position?.[0] ?? 0.5, Number(e.target.value)] })} /></div>
                </div>
                <div className="grid-2">
                  <div className="field"><label>Height</label><input type="number" step="0.05" value={curChar.height ?? 0.6} onChange={(e) => updateCurChar({ height: Number(e.target.value) })} /></div>
                  <div className="field"><label>Z-Index</label><input type="number" value={curChar.z_index ?? 10} onChange={(e) => updateCurChar({ z_index: Number(e.target.value) })} /></div>
                </div>
                <div className="field">
                  <label>Emotion</label>
                  <select value={curChar.emotion || 'normal'} onChange={(e) => updateCurChar({ emotion: e.target.value })}>
                    {EMOTIONS.map((em) => <option key={em} value={em}>{em}</option>)}
                  </select>
                </div>
                <div className="field">
                  <label>Facing</label>
                  <select value={curChar.facing || 'right'} onChange={(e) => updateCurChar({ facing: e.target.value })}>
                    <option value="right">right</option>
                    <option value="left">left</option>
                  </select>
                </div>
              </>
            ) : (
              <p style={{ color: '#9aa4b8', fontSize: 13 }}>Chọn nhân vật trong scene để chỉnh Transform & Emotion.</p>
            )}
          </aside>
        )}
      </div>

      {/* Khu vực bên dưới: Multi-Track Timeline */}
      {bottomOpen && (
        <section className="card" style={{ marginTop: 12 }}>
          <div style={{ display: 'flex', gap: 6, marginBottom: 8, flexWrap: 'wrap' }}>
            {(chibiProject.scenes || []).map((sc, i) => (
              <button key={sc.id || i} className={`scene-pill ${i === selectedSceneIdx ? 'active' : ''}`} onClick={() => { setSelectedSceneIdx(i); setSelectedCharIdx(0) }}>
                {sc.id || `Scene ${i + 1}`} ({sc.duration}s)
              </button>
            ))}
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
            {TRACKS.map((tr) => (
              <div key={tr} style={{ display: 'grid', gridTemplateColumns: '110px 1fr', alignItems: 'center', gap: 8 }}>
                <span style={{ fontSize: 12, color: '#9aa4b8' }}>{tr}</span>
                <div style={{ height: 22, background: '#181c26', borderRadius: 4, position: 'relative', overflow: 'hidden' }}>
                  {tr === 'Character' && (curScene.timeline || []).map((ev, ei) => (
                    <div key={ei} title={`${ev.target}: ${ev.action}`} style={{
                      position: 'absolute',
                      left: `${(Number(ev.time || 0) / Math.max(1, curScene.duration || 5)) * 100}%`,
                      width: `${Math.max(4, (Number(ev.duration || 0.5) / Math.max(1, curScene.duration || 5)) * 100)}%`,
                      height: '100%', background: '#2563eb', fontSize: 10, paddingLeft: 4, color: '#fff',
                    }}>{ev.action}</div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}

