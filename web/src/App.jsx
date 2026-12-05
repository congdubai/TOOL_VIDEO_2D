import React, { useEffect, useState } from 'react'

async function apiJson(url, options = {}) {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new Error(data.detail || `HTTP ${res.status}`)
  }
  return data
}

export default function App() {
  const [catalog, setCatalog] = useState(null)
  const [timeline, setTimeline] = useState(null)
  const [selectedScene, setSelectedScene] = useState(0)
  const [previewTab, setPreviewTab] = useState('preview') // preview | sheets | gallery | json | catalog
  const [previewUrl, setPreviewUrl] = useState('')
  const [sheetUrl, setSheetUrl] = useState('')
  const [galleryUrl, setGalleryUrl] = useState('')
  const [catalogMd, setCatalogMd] = useState('')
  const [videoUrl, setVideoUrl] = useState('')
  const [renderJob, setRenderJob] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [jsonText, setJsonText] = useState('')

  useEffect(() => {
    apiJson('/api/catalog')
      .then((data) => {
        setCatalog(data)
        const tl = data.example_timeline || {
          title: 'Video 2D V3',
          resolution: '1920x1080',
          fps: 30,
          seed: 42,
          scenes: [],
        }
        setTimeline(tl)
        setJsonText(JSON.stringify(tl, null, 2))
      })
      .catch((err) => setError(`Không kết nối được API backend: ${err.message}`))
  }, [])

  // Polling tiến độ render video
  useEffect(() => {
    if (!renderJob || renderJob.status !== 'running') return
    const timer = setInterval(async () => {
      try {
        const status = await apiJson(`/api/render/${renderJob.job_id}`)
        setRenderJob(status)
        if (status.status === 'done') {
          setVideoUrl(status.video_url)
          setPreviewTab('video')
          clearInterval(timer)
        } else if (status.status === 'error') {
          setError(status.error || 'Render thất bại')
          clearInterval(timer)
        }
      } catch (err) {
        setError(err.message)
        clearInterval(timer)
      }
    }, 1000)
    return () => clearInterval(timer)
  }, [renderJob])

  const updateTimeline = (nextTl) => {
    setTimeline(nextTl)
    setJsonText(JSON.stringify(nextTl, null, 2))
  }

  const updateScene = (idx, patch) => {
    const scenes = timeline.scenes.map((s, i) => (i === idx ? { ...s, ...patch } : s))
    updateTimeline({ ...timeline, scenes })
  }

  const updateSceneBg = (idx, patch) => {
    const sc = timeline.scenes[idx]
    updateScene(idx, { background: { ...(sc.background || {}), ...patch } })
  }

  const updateCharacter = (sceneIdx, charIdx, patch) => {
    const sc = timeline.scenes[sceneIdx]
    const chars = (sc.characters || []).map((c, i) => (i === charIdx ? { ...c, ...patch } : c))
    updateScene(sceneIdx, { characters: chars })
  }

  const addScene = () => {
    const lastEnd = timeline.scenes.length ? timeline.scenes[timeline.scenes.length - 1].end : 0
    const newScene = {
      start: Number(lastEnd.toFixed(2)),
      end: Number((lastEnd + 4).toFixed(2)),
      background: { template: 'office', time_of_day: 'day', weather: 'clear', mood: 'warm', seed: 1 },
      characters: [{ id: 'hero', pose: 'idle', expression: 'neutral', stand_at: 'center', facing: 'right' }],
      camera: 'static',
      transition: 'crossfade',
      subtitle: 'Nội dung cảnh mới',
    }
    const scenes = [...timeline.scenes, newScene]
    updateTimeline({ ...timeline, scenes })
    setSelectedScene(scenes.length - 1)
  }

  const deleteScene = (idx) => {
    if (timeline.scenes.length <= 1) return
    const scenes = timeline.scenes.filter((_, i) => i !== idx)
    updateTimeline({ ...timeline, scenes })
    setSelectedScene(Math.max(0, idx - 1))
  }

  const addCharacter = (sceneIdx) => {
    const sc = timeline.scenes[sceneIdx]
    const chars = [
      ...(sc.characters || []),
      { id: 'hero', pose: 'idle', expression: 'neutral', stand_at: 'center', facing: 'right' },
    ]
    updateScene(sceneIdx, { characters: chars })
  }

  const removeCharacter = (sceneIdx, charIdx) => {
    const sc = timeline.scenes[sceneIdx]
    const chars = (sc.characters || []).filter((_, i) => i !== charIdx)
    updateScene(sceneIdx, { characters: chars })
  }

  const runAction = async (fn) => {
    setError('')
    setBusy(true)
    try {
      await fn()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const handleScenePreview = () =>
    runAction(async () => {
      const sc = timeline.scenes[selectedScene]
      const data = await apiJson('/api/scene-preview', {
        method: 'POST',
        body: JSON.stringify({ scene: sc, width: 1280, height: 720 }),
      })
      setPreviewUrl(data.image_url)
      setPreviewTab('preview')
    })

  const handleStoryboard = () =>
    runAction(async () => {
      const data = await apiJson('/api/storyboard', {
        method: 'POST',
        body: JSON.stringify({ timeline }),
      })
      setPreviewUrl(data.image_url)
      setPreviewTab('preview')
    })

  const handleGallery = () =>
    runAction(async () => {
      const data = await apiJson('/api/scene-gallery')
      setGalleryUrl(data.image_url)
      setPreviewTab('gallery')
    })

  const handleSheet = (kind, charId) =>
    runAction(async () => {
      const data = await apiJson(`/api/${kind}/${charId}`)
      setSheetUrl(data.image_url)
      setPreviewTab('sheets')
    })

  const handleExportCatalog = () =>
    runAction(async () => {
      const data = await apiJson('/api/export-catalog', { method: 'POST' })
      setCatalogMd(data.content)
      setPreviewTab('catalog')
    })

  const handleRender = (previewSeconds = null) =>
    runAction(async () => {
      const data = await apiJson('/api/render', {
        method: 'POST',
        body: JSON.stringify({ timeline, preview_seconds: previewSeconds }),
      })
      setRenderJob({
        job_id: data.job_id,
        status: 'running',
        rendered_frames: 0,
        total_frames: data.total_frames,
        progress: 0,
      })
    })

  const handleUploadAudio = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    setError('')
    try {
      const buf = await file.arrayBuffer()
      const res = await fetch(`/api/upload-audio?filename=${encodeURIComponent(file.name)}`, {
        method: 'POST',
        body: buf,
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Upload audio lỗi')
      updateTimeline({ ...timeline, audio: data.audio_path })
    } catch (err) {
      setError(err.message)
    }
  }

  const applyJsonText = () => {
    setError('')
    try {
      const parsed = JSON.parse(jsonText)
      setTimeline(parsed)
      setSelectedScene(0)
    } catch (err) {
      setError(`JSON không hợp lệ: ${err.message}`)
    }
  }

  const handleImportJson = async (e) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    setError('')
    setBusy(true)
    try {
      const text = await file.text()
      const parsed = JSON.parse(text)
      if (!Array.isArray(parsed.scenes) || parsed.scenes.length === 0) {
        throw new Error('File JSON không có danh sách scenes hợp lệ.')
      }
      // Chuẩn hóa nhẹ nếu file dùng key v2 `character`
      parsed.scenes = parsed.scenes.map((sc) => {
        if (!sc.characters && sc.character) {
          const arr = Array.isArray(sc.character) ? sc.character : [sc.character]
          return { ...sc, characters: arr }
        }
        return sc
      })
      updateTimeline(parsed)
      setSelectedScene(0)
      const data = await apiJson('/api/storyboard', {
        method: 'POST',
        body: JSON.stringify({ timeline: parsed }),
      })
      setPreviewUrl(data.image_url)
      setPreviewTab('preview')
    } catch (err) {
      setError(`Lỗi import JSON: ${err.message}`)
    } finally {
      setBusy(false)
    }
  }

  const handleDownloadJson = () => {
    const blob = new Blob([JSON.stringify(timeline, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${(timeline.title || 'timeline').replace(/[^\w\-]+/g, '_')}.json`
    a.click()
    URL.revokeObjectURL(url)
  }

  if (!catalog || !timeline) {
    return (
      <div style={{ padding: 24 }}>
        <h2>TOOL_VIDEO_2D V3 Studio</h2>
        {error ? <div className="error-box">{error}</div> : <p>Đang kết nối API...</p>}
      </div>
    )
  }

  const sc = timeline.scenes[selectedScene] || timeline.scenes[0]
  const tmplMeta = catalog.templates.find((t) => t.id === sc?.background?.template) || catalog.templates[0]
  const seatAnchors = tmplMeta?.anchors?.seat || []
  const standAnchors = tmplMeta?.anchors?.stand || ['left', 'center', 'right']

  return (
    <div>
      <header className="topbar">
        <div className="brand">
          <span>TOOL_VIDEO_2D</span>
          <span className="badge">V3 Studio</span>
        </div>
        <div className="actions-row">
          <label className="btn btn-blue" style={{ display: 'inline-flex', alignItems: 'center' }}>
            Import JSON
            <input type="file" accept=".json,application/json" style={{ display: 'none' }} onChange={handleImportJson} />
          </label>
          <button className="btn" disabled={busy} onClick={handleDownloadJson}>
            Tải JSON
          </button>
          <button className="btn" disabled={busy} onClick={handleScenePreview}>
            Xem cảnh này
          </button>
          <button className="btn" disabled={busy} onClick={handleStoryboard}>
            Tạo Storyboard
          </button>
          <button className="btn" disabled={busy} onClick={handleGallery}>
            Scene Gallery
          </button>
          <button className="btn" disabled={busy} onClick={handleExportCatalog}>
            Catalog ChatGPT
          </button>
          <button className="btn btn-blue" disabled={busy || renderJob?.status === 'running'} onClick={() => handleRender(20)}>
            Render Preview 20s
          </button>
          <button className="btn btn-primary" disabled={busy || renderJob?.status === 'running'} onClick={() => handleRender(null)}>
            Xuất Video MP4
          </button>
        </div>
      </header>

      <main className="layout">
        {/* Cột trái: Chỉnh sửa Timeline */}
        <section className="card">
          <div className="section-title">
            <span>Cấu hình Video</span>
          </div>
          <div className="grid-3">
            <div className="field">
              <label>Tiêu đề video</label>
              <input value={timeline.title || ''} onChange={(e) => updateTimeline({ ...timeline, title: e.target.value })} />
            </div>
            <div className="field">
              <label>Độ phân giải</label>
              <select value={timeline.resolution || '1920x1080'} onChange={(e) => updateTimeline({ ...timeline, resolution: e.target.value })}>
                <option value="1920x1080">1920x1080 (Full HD)</option>
                <option value="1280x720">1280x720 (HD)</option>
                <option value="1080x1920">1080x1920 (Dọc/Shorts)</option>
              </select>
            </div>
            <div className="field">
              <label>Audio (lip-sync)</label>
              <input type="file" accept="audio/*" onChange={handleUploadAudio} />
            </div>
          </div>

          <div className="section-title">
            <span>Danh sách cảnh ({timeline.scenes.length})</span>
            <button className="btn" onClick={addScene}>+ Thêm cảnh</button>
          </div>
          <div className="scene-tabs">
            {timeline.scenes.map((item, idx) => (
              <button
                key={idx}
                className={`scene-pill ${idx === selectedScene ? 'active' : ''}`}
                onClick={() => setSelectedScene(idx)}
              >
                Cảnh {idx + 1} ({item.background?.template})
              </button>
            ))}
          </div>

          {sc && (
            <>
              <div className="section-title">
                <span>Chi tiết Cảnh {selectedScene + 1}</span>
                {timeline.scenes.length > 1 && (
                  <button className="btn btn-danger" onClick={() => deleteScene(selectedScene)}>Xóa cảnh</button>
                )}
              </div>

              <div className="grid-3">
                <div className="field">
                  <label>Bắt đầu (s)</label>
                  <input type="number" step="0.5" value={sc.start} onChange={(e) => updateScene(selectedScene, { start: Number(e.target.value) })} />
                </div>
                <div className="field">
                  <label>Kết thúc (s)</label>
                  <input type="number" step="0.5" value={sc.end} onChange={(e) => updateScene(selectedScene, { end: Number(e.target.value) })} />
                </div>
                <div className="field">
                  <label>Template nền</label>
                  <select value={sc.background?.template || 'office'} onChange={(e) => updateSceneBg(selectedScene, { template: e.target.value })}>
                    {catalog.templates.map((t) => (
                      <option key={t.id} value={t.id}>{t.id}</option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid-3">
                <div className="field">
                  <label>Giờ trong ngày</label>
                  <select value={sc.background?.time_of_day || 'day'} onChange={(e) => updateSceneBg(selectedScene, { time_of_day: e.target.value })}>
                    {catalog.time_of_day.map((t) => <option key={t} value={t}>{t}</option>)}
                  </select>
                </div>
                <div className="field">
                  <label>Thời tiết</label>
                  <select value={sc.background?.weather || 'clear'} onChange={(e) => updateSceneBg(selectedScene, { weather: e.target.value })}>
                    {catalog.weather.map((w) => <option key={w} value={w}>{w}</option>)}
                  </select>
                </div>
                <div className="field">
                  <label>Bảng màu</label>
                  <select value={sc.background?.palette || catalog.palettes[0]} onChange={(e) => updateSceneBg(selectedScene, { palette: e.target.value })}>
                    {catalog.palettes.map((p) => <option key={p} value={p}>{p}</option>)}
                  </select>
                </div>
              </div>

              <div className="grid-2">
                <div className="field">
                  <label>Camera</label>
                  <select value={sc.camera || 'static'} onChange={(e) => updateScene(selectedScene, { camera: e.target.value })}>
                    {catalog.cameras.map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                </div>
                <div className="field">
                  <label>Chuyển cảnh</label>
                  <select value={sc.transition || 'cut'} onChange={(e) => updateScene(selectedScene, { transition: e.target.value })}>
                    {catalog.transitions.map((tr) => <option key={tr} value={tr}>{tr}</option>)}
                  </select>
                </div>
              </div>

              <div className="field">
                <label>Phụ đề</label>
                <input value={sc.subtitle || ''} onChange={(e) => updateScene(selectedScene, { subtitle: e.target.value })} />
              </div>

              <div className="section-title">
                <span>Nhân vật trong cảnh ({(sc.characters || []).length})</span>
                <button className="btn" onClick={() => addCharacter(selectedScene)}>+ Thêm nhân vật</button>
              </div>

              {(sc.characters || []).map((ch, cIdx) => (
                <div key={cIdx} className="char-box">
                  <div className="grid-3">
                    <div className="field">
                      <label>Nhân vật</label>
                      <select value={ch.id} onChange={(e) => updateCharacter(selectedScene, cIdx, { id: e.target.value })}>
                        {catalog.characters.map((c) => (
                          <option key={c.id} value={c.id}>{c.id} ({c.tier})</option>
                        ))}
                      </select>
                    </div>
                    <div className="field">
                      <label>Hành động (Pose)</label>
                      <select value={ch.pose} onChange={(e) => updateCharacter(selectedScene, cIdx, { pose: e.target.value })}>
                        {catalog.poses.map((p) => <option key={p} value={p}>{p}</option>)}
                      </select>
                    </div>
                    <div className="field">
                      <label>Biểu cảm</label>
                      <select value={ch.expression} onChange={(e) => updateCharacter(selectedScene, cIdx, { expression: e.target.value })}>
                        {catalog.expressions.map((ex) => <option key={ex} value={ex}>{ex}</option>)}
                      </select>
                    </div>
                  </div>

                  <div className="grid-3">
                    <div className="field">
                      <label>Vị trí Anchor</label>
                      <select
                        value={ch.sit_at ? `sit:${ch.sit_at}` : ch.stand_at ? `stand:${ch.stand_at}` : 'stand:center'}
                        onChange={(e) => {
                          const val = e.target.value
                          if (val.startsWith('sit:')) {
                            updateCharacter(selectedScene, cIdx, { sit_at: val.slice(4), stand_at: null })
                          } else {
                            updateCharacter(selectedScene, cIdx, { stand_at: val.slice(6), sit_at: null })
                          }
                        }}
                      >
                        {seatAnchors.map((a) => <option key={`sit:${a}`} value={`sit:${a}`}>Ngồi: {a}</option>)}
                        {standAnchors.map((a) => <option key={`stand:${a}`} value={`stand:${a}`}>Đứng: {a}</option>)}
                      </select>
                    </div>
                    <div className="field">
                      <label>Hướng nhìn</label>
                      <select value={ch.facing || 'right'} onChange={(e) => updateCharacter(selectedScene, cIdx, { facing: e.target.value })}>
                        <option value="right">right</option>
                        <option value="left">left</option>
                      </select>
                    </div>
                    <div className="field">
                      <label>Cầm đồ (Hold)</label>
                      <select
                        value={ch.hold?.prop || ''}
                        onChange={(e) => updateCharacter(selectedScene, cIdx, { hold: e.target.value ? { hand: 'r', prop: e.target.value } : null })}
                      >
                        <option value="">Không cầm</option>
                        {catalog.held_props.map((hp) => <option key={hp} value={hp}>{hp}</option>)}
                      </select>
                    </div>
                  </div>

                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <label style={{ fontSize: 12, display: 'flex', gap: 6, alignItems: 'center' }}>
                      <input
                        type="checkbox"
                        checked={Boolean(ch.speaking)}
                        onChange={(e) => updateCharacter(selectedScene, cIdx, { speaking: e.target.checked })}
                      />
                      Đang nói (speaking / lip-sync)
                    </label>
                    <button className="btn btn-danger" onClick={() => removeCharacter(selectedScene, cIdx)}>Xóa</button>
                  </div>
                </div>
              ))}
            </>
          )}
        </section>

        {/* Cột phải: Xem trước & Render */}
        <section className="card">
          <div className="scene-tabs">
            <button className={`scene-pill ${previewTab === 'preview' ? 'active' : ''}`} onClick={() => setPreviewTab('preview')}>Preview / Storyboard</button>
            <button className={`scene-pill ${previewTab === 'video' ? 'active' : ''}`} onClick={() => setPreviewTab('video')}>Video MP4</button>
            <button className={`scene-pill ${previewTab === 'sheets' ? 'active' : ''}`} onClick={() => setPreviewTab('sheets')}>Character / Pose Sheet</button>
            <button className={`scene-pill ${previewTab === 'gallery' ? 'active' : ''}`} onClick={() => setPreviewTab('gallery')}>Scene Gallery</button>
            <button className={`scene-pill ${previewTab === 'json' ? 'active' : ''}`} onClick={() => setPreviewTab('json')}>JSON</button>
            <button className={`scene-pill ${previewTab === 'catalog' ? 'active' : ''}`} onClick={() => setPreviewTab('catalog')}>Catalog</button>
          </div>

          {error && <div className="error-box">{error}</div>}

          {renderJob && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12 }}>
                <span>Trạng thái render: <b>{renderJob.status}</b></span>
                <span>{renderJob.rendered_frames}/{renderJob.total_frames} frames ({renderJob.progress}%)</span>
              </div>
              <div className="progress-bar">
                <div className="progress-fill" style={{ width: `${renderJob.progress}%` }} />
              </div>
            </div>
          )}

          {previewTab === 'preview' && (
            <div className="preview-frame">
              {previewUrl ? <img src={previewUrl} alt="Preview" /> : <p style={{ color: '#9aa4b8' }}>Bấm "Xem cảnh này" hoặc "Tạo Storyboard" để xem trước.</p>}
            </div>
          )}

          {previewTab === 'video' && (
            <div className="preview-frame">
              {videoUrl ? <video src={videoUrl} controls autoPlay /> : <p style={{ color: '#9aa4b8' }}>Chưa có video render trong phiên này. Bấm "Render Preview 20s" hoặc "Xuất Video MP4".</p>}
            </div>
          )}

          {previewTab === 'sheets' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <div className="actions-row">
                {catalog.characters.map((c) => (
                  <React.Fragment key={c.id}>
                    <button className="btn" onClick={() => handleSheet('character-sheet', c.id)}>Char: {c.id}</button>
                    <button className="btn" onClick={() => handleSheet('pose-sheet', c.id)}>Pose: {c.id}</button>
                  </React.Fragment>
                ))}
              </div>
              <div className="preview-frame">
                {sheetUrl ? <img src={sheetUrl} alt="Sheet" /> : <p style={{ color: '#9aa4b8' }}>Chọn nhân vật ở trên để xem Character Sheet hoặc Pose Sheet.</p>}
              </div>
            </div>
          )}

          {previewTab === 'gallery' && (
            <div className="preview-frame">
              {galleryUrl ? <img src={galleryUrl} alt="Gallery" /> : <p style={{ color: '#9aa4b8' }}>Bấm "Scene Gallery" ở thanh trên để xem 10 template.</p>}
            </div>
          )}

          {previewTab === 'json' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              <textarea className="json-editor" value={jsonText} onChange={(e) => setJsonText(e.target.value)} />
              <button className="btn btn-blue" onClick={applyJsonText}>Áp dụng JSON vào trình chỉnh sửa</button>
            </div>
          )}

          {previewTab === 'catalog' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              <textarea className="json-editor" readOnly value={catalogMd || 'Bấm "Catalog ChatGPT" ở thanh trên để tạo catalog.md'} />
            </div>
          )}
        </section>
      </main>
    </div>
  )
}

