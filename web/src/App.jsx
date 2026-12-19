import React, { useEffect, useState } from 'react'
import ChibiStudio from './ChibiStudio'
import CloudAssetLibrary from './CloudAssetLibrary'
import HybridStudio from './HybridStudio'
import SegmentedPipelinePanel from './SegmentedPipelinePanel'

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
  const [studioMode, setStudioMode] = useState('voice') // voice | video | chibi | project | settings
  const [chibiProject, setChibiProject] = useState({
    engine: 'chibi',
    schema_version: '1.0',
    project: { title: 'Chibi Story Demo', width: 1920, height: 1080, fps: 30 },
    scenes: [
      { id: 'scene_001', duration: 6, background: { asset: '', fit: 'cover' }, characters: [], props: [], effects: [], texts: [], timeline: [], camera: { keyframes: [{ time: 0, zoom: 1 }] }, audio: [] },
    ],
  })
  const [previewUrl, setPreviewUrl] = useState('')
  const [sheetUrl, setSheetUrl] = useState('')
  const [galleryUrl, setGalleryUrl] = useState('')
  const [catalogMd, setCatalogMd] = useState('')
  const [videoUrl, setVideoUrl] = useState('')
  const [renderJob, setRenderJob] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [jsonText, setJsonText] = useState('')
  const [notifications, setNotifications] = useState([])

  const notify = (type, message, description = '') => {
    const id = `${Date.now()}_${Math.random().toString(36).slice(2, 7)}`
    setNotifications((prev) => [...prev, { id, type, message, description }])
    setTimeout(() => {
      setNotifications((prev) => prev.filter((n) => n.id !== id))
    }, 4000)
  }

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
          notify('success', 'Xuất Video MP4 thành công', 'Video đã sẵn sàng để xem và tải xuống.')
          clearInterval(timer)
        } else if (status.status === 'error') {
          setError(status.error || 'Render thất bại')
          notify('error', 'Render thất bại', status.error || 'Có lỗi xảy ra khi xuất MP4.')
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
      notify('error', 'Thao tác thất bại', err.message)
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
      notify('success', 'Đã tạo ảnh xem trước cảnh', `Cảnh ${selectedScene + 1}`)
    })

  const handleStoryboard = () =>
    runAction(async () => {
      const data = await apiJson('/api/storyboard', {
        method: 'POST',
        body: JSON.stringify({ timeline }),
      })
      setPreviewUrl(data.image_url)
      setPreviewTab('preview')
      notify('success', 'Tạo Storyboard thành công', `${timeline.scenes.length} cảnh`)
    })

  const handleGallery = () =>
    runAction(async () => {
      const data = await apiJson('/api/scene-gallery')
      setGalleryUrl(data.image_url)
      setPreviewTab('gallery')
      notify('success', 'Đã tạo Scene Gallery')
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
      notify('success', 'Đã xuất Catalog ChatGPT')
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
      notify('info', previewSeconds ? `Đang render Preview ${previewSeconds}s...` : 'Đang xuất Video MP4...', `Tổng ${data.total_frames} frames`)
    })

  const handleUploadAudio = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    setError('')
    setBusy(true)
    try {
      const buf = await file.arrayBuffer()
      const res = await fetch(`/api/upload-audio?filename=${encodeURIComponent(file.name)}`, {
        method: 'POST',
        body: buf,
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Upload audio lỗi')
      setTimeline((prev) => {
        const next = { ...prev, audio: data.audio_path }
        setJsonText(JSON.stringify(next, null, 2))
        return next
      })
      notify('success', 'Nạp Audio thành công', `${file.name} (${data.audio_path})`)
    } catch (err) {
      setError(err.message)
      notify('error', 'Upload Audio thất bại', err.message)
    } finally {
      setBusy(false)
    }
  }

  const handleImportSrt = async (e) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    try {
      const srt = await file.text()
      const data = await apiJson('/api/v8/subtitles/parse-srt', {
        method: 'POST',
        body: JSON.stringify({ srt }),
      })
      const nextSub = {
        ...(timeline.subtitle_settings || {}),
        preset: 'montserrat_green_karaoke',
        karaoke_mode: true,
        font_family: 'Montserrat',
        font_weight: 800,
        font_size: 32,
        normal_color: '#FFFFFF',
        active_color: '#BAFF00',
        outline_color: '#333333',
        outline_width: 3,
        shadow: true,
        shadow_color: '#000000',
        shadow_opacity: 0.65,
        shadow_blur: 3,
        shadow_offset_y: 2,
        bg_opacity: 0.0,
        bottom_margin: 55,
        max_words_per_chunk: 10,
        highlight_mode: 'active_word_only',
        enabled: true,
        burn_in: true,
      }
      const baseNext = { ...timeline, subtitles: data.subtitles, subtitle_settings: nextSub }
      updateTimeline(baseNext)
      try {
        const wt = await apiJson('/api/v8/subtitles/word-timestamps', {
          method: 'POST',
          body: JSON.stringify({ timeline: baseNext, max_words_per_chunk: 10, allow_estimated_fallback: true }),
        })
        if (wt.subtitles?.length) {
          updateTimeline({ ...baseNext, subtitles: wt.subtitles })
        }
      } catch (_) {}
      notify('success', 'Nạp SRT & Karaoke thành công', `${data.count} câu phụ đề (sẵn sàng xuất MP4)`)
    } catch (err) {
      notify('error', 'Import SRT thất bại', err.message)
    }
  }

  const handleImportAudioTimeline = async (e) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    try {
      const tlData = JSON.parse(await file.text())
      const items = tlData.segments || tlData.sentences || []
      const cues = items
        .filter((it) => (it.type || 'speech') === 'speech' && (it.text || '').trim())
        .map((it) => ({ start: Number(it.start), end: Number(it.end), text: String(it.text).trim() }))
      const nextSub = {
        ...(timeline.subtitle_settings || {}),
        preset: 'montserrat_green_karaoke',
        karaoke_mode: true,
        font_family: 'Montserrat',
        font_weight: 800,
        font_size: 32,
        normal_color: '#FFFFFF',
        active_color: '#BAFF00',
        outline_color: '#333333',
        outline_width: 3,
        shadow: true,
        shadow_color: '#000000',
        shadow_opacity: 0.65,
        shadow_blur: 3,
        shadow_offset_y: 2,
        bg_opacity: 0.0,
        bottom_margin: 55,
        max_words_per_chunk: 10,
        highlight_mode: 'active_word_only',
        enabled: true,
        burn_in: true,
      }
      const baseNext = { ...timeline, timeline_data: tlData, subtitles: cues, subtitle_settings: nextSub }
      updateTimeline(baseNext)
      try {
        const wt = await apiJson('/api/v8/subtitles/word-timestamps', {
          method: 'POST',
          body: JSON.stringify({ timeline: baseNext, max_words_per_chunk: 10, allow_estimated_fallback: true }),
        })
        if (wt.subtitles?.length) {
          updateTimeline({ ...baseNext, subtitles: wt.subtitles })
        }
      } catch (_) {}
      notify('success', 'Nạp Timeline & Karaoke thành công', `${cues.length} câu phụ đề (sẵn sàng xuất MP4)`)
    } catch (err) {
      notify('error', 'Import Timeline thất bại', err.message)
    }
  }

  const handleExportSrt = async () => {
    try {
      const data = await apiJson('/api/v8/subtitles/export-srt', {
        method: 'POST',
        body: JSON.stringify({ timeline }),
      })
      const blob = new Blob([data.srt || ''], { type: 'text/plain;charset=utf-8' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `${(timeline.title || 'subtitles').replace(/[^\w\-]+/g, '_')}.srt`
      a.click()
      URL.revokeObjectURL(url)
      notify('success', 'Xuất SRT thành công', `${data.count} câu phụ đề`)
    } catch (err) {
      notify('error', 'Xuất SRT thất bại', err.message)
    }
  }

  const [wordTsBusy, setWordTsBusy] = useState(false)

  const handleGenerateWordTimestamps = async () => {
    if (wordTsBusy) return
    setWordTsBusy(true)
    try {
      const maxWords = Number(timeline.subtitle_settings?.max_words_per_chunk || 10)
      const data = await apiJson('/api/v8/subtitles/word-timestamps', {
        method: 'POST',
        body: JSON.stringify({ timeline, max_words_per_chunk: maxWords, allow_estimated_fallback: true }),
      })
      updateTimeline({
        ...timeline,
        subtitles: data.subtitles,
        subtitle_settings: {
          preset: 'montserrat_green_karaoke',
          karaoke_mode: true,
          font_family: 'Montserrat',
          font_weight: 800,
          font_size: 32,
          normal_color: '#FFFFFF',
          active_color: '#BAFF00',
          outline_color: '#333333',
          outline_width: 3,
          shadow: true,
          shadow_color: '#000000',
          shadow_opacity: 0.65,
          shadow_blur: 3,
          shadow_offset_y: 2,
          bg_opacity: 0.0,
          bottom_margin: 55,
          max_words_per_chunk: maxWords,
          highlight_mode: 'active_word_only',
          ...(timeline.subtitle_settings || {}),
          enabled: true,
          burn_in: true,
        },
      })
      if (!data.subtitles || data.subtitles.length === 0) {
        notify('warning', 'Chưa có dữ liệu phụ đề', data.warnings?.[0] || 'Hãy bấm Import SRT hoặc Import Timeline trước khi tạo Word Timestamps.')
      } else if (data.estimated) {
        notify('warning', 'Đã tạo Word Timestamps (Ước lượng)', data.warnings?.[0] || `${data.subtitles?.length || 0} cụm`)
      } else {
        notify('success', 'Tạo Word Timestamps thành công', `Nguồn: ${data.source} (${data.subtitles?.length || 0} cụm)`)
      }
    } catch (err) {
      notify('error', 'Tạo Word Timestamps thất bại', err.message)
    } finally {
      setWordTsBusy(false)
    }
  }

  const handleExportAss = async () => {
    try {
      const data = await apiJson('/api/v8/subtitles/export-ass', {
        method: 'POST',
        body: JSON.stringify({ timeline }),
      })
      const blob = new Blob([data.ass || ''], { type: 'text/plain;charset=utf-8' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `${(timeline.title || 'karaoke').replace(/[^\w\-]+/g, '_')}.ass`
      a.click()
      URL.revokeObjectURL(url)
      notify('success', 'Xuất ASS Karaoke thành công', `${data.count} cụm`)
    } catch (err) {
      notify('error', 'Xuất ASS thất bại', err.message)
    }
  }

  const handleExportWordsJson = () => {
    const blob = new Blob([JSON.stringify({ subtitles: timeline.subtitles || [] }, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${(timeline.title || 'words').replace(/[^\w\-]+/g, '_')}_words.json`
    a.click()
    URL.revokeObjectURL(url)
    notify('success', 'Đã xuất Word Timeline JSON')
  }

  const applyJsonText = () => {
    setError('')
    try {
      const parsed = JSON.parse(jsonText)
      const next = !parsed.audio && timeline?.audio ? { ...parsed, audio: timeline.audio } : parsed
      updateTimeline(next)
      setSelectedScene(0)
      notify('success', 'Áp dụng JSON thành công', `${next.scenes?.length || 0} cảnh`)
    } catch (err) {
      setError(`JSON không hợp lệ: ${err.message}`)
      notify('error', 'JSON không hợp lệ', err.message)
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
      if (String(parsed.engine || '').toLowerCase() === 'chibi') {
        setChibiProject(parsed)
        setStudioMode('chibi')
        notify('success', 'Import Chibi JSON thành công', `${file.name} (${parsed.scenes.length} cảnh)`)
        return
      }
      // Chuẩn hóa nhẹ nếu file dùng key v2 `character`
      parsed.scenes = parsed.scenes.map((sc) => {
        if (!sc.characters && sc.character) {
          const arr = Array.isArray(sc.character) ? sc.character : [sc.character]
          return { ...sc, characters: arr }
        }
        return sc
      })
      const nextParsed = !parsed.audio && timeline?.audio ? { ...parsed, audio: timeline.audio } : parsed
      updateTimeline(nextParsed)
      setSelectedScene(0)
      const data = await apiJson('/api/storyboard', {
        method: 'POST',
        body: JSON.stringify({ timeline: nextParsed }),
      })
      setPreviewUrl(data.image_url)
      setPreviewTab('preview')
      notify('success', 'Import JSON thành công', `${file.name} (${parsed.scenes.length} cảnh)`)
    } catch (err) {
      setError(`Lỗi import JSON: ${err.message}`)
      notify('error', 'Lỗi import JSON', err.message)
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
    notify('success', 'Đã tải xuống file JSON')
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
      {/* Ant Design-style Notification Toast Stack (Góc phải trên) */}
      <div
        style={{
          position: 'fixed',
          top: 16,
          right: 16,
          zIndex: 9999,
          display: 'flex',
          flexDirection: 'column',
          gap: 10,
          maxWidth: 360,
          pointerEvents: 'none',
        }}
      >
        {notifications.map((n) => {
          const colors = {
            success: { border: '#10b981', icon: '✅' },
            info: { border: '#3b82f6', icon: 'ℹ️' },
            warning: { border: '#f59e0b', icon: '⚠️' },
            error: { border: '#ef4444', icon: '❌' },
          }[n.type] || { border: '#3b82f6', icon: 'ℹ️' }
          return (
            <div
              key={n.id}
              style={{
                pointerEvents: 'auto',
                background: '#171d27',
                color: '#e6edf7',
                border: '1px solid #283244',
                borderLeft: `4px solid ${colors.border}`,
                borderRadius: 8,
                padding: '12px 14px',
                boxShadow: '0 8px 24px rgba(0,0,0,0.45)',
                display: 'flex',
                alignItems: 'flex-start',
                gap: 10,
                minWidth: 280,
              }}
            >
              <span style={{ fontSize: 16, lineHeight: '20px' }}>{colors.icon}</span>
              <div style={{ flex: 1 }}>
                <div style={{ fontWeight: 600, fontSize: 14, marginBottom: n.description ? 3 : 0 }}>{n.message}</div>
                {n.description && <div style={{ fontSize: 12, color: '#9aa4b8' }}>{n.description}</div>}
              </div>
              <button
                onClick={() => setNotifications((prev) => prev.filter((x) => x.id !== n.id))}
                style={{ background: 'none', border: 'none', color: '#9aa4b8', cursor: 'pointer', fontSize: 14 }}
              >
                ✕
              </button>
            </div>
          )
        })}
      </div>
      <header className="topbar">
        <div className="brand">
          <span>TOOL_VIDEO_2D</span>
          <span className="badge">Studio</span>
          <button
            className={`btn ${studioMode === 'voice' ? 'btn-blue' : ''}`}
            onClick={() => setStudioMode('voice')}
            style={{ marginLeft: 12, fontWeight: 700 }}
          >
            🎙️ Tab 1: Tạo Voice
          </button>
          <button
            className={`btn ${studioMode === 'video' ? 'btn-blue' : ''}`}
            onClick={() => setStudioMode('video')}
            style={{ fontWeight: 700 }}
          >
            🎬 Vector Animation
          </button>
          <button
            className={`btn ${studioMode === 'hybrid' ? 'btn-blue' : ''}`}
            onClick={() => setStudioMode('hybrid')}
            style={{ fontWeight: 700 }}
          >
            ✨ V7 Vector Studio
          </button>
          <button
            className={`btn ${studioMode === 'chibi' ? 'btn-blue' : ''}`}
            onClick={() => setStudioMode('chibi')}
            style={{ fontWeight: 700 }}
          >
            🎨 Chibi Animation
          </button>
          <button
            className={`btn ${studioMode === 'assets' ? 'btn-blue' : ''}`}
            onClick={() => setStudioMode('assets')}
            style={{ fontWeight: 700 }}
          >
            ☁️ Asset Library
          </button>
          <button
            className={`btn ${studioMode === 'project' ? 'btn-blue' : ''}`}
            onClick={() => setStudioMode('project')}
            style={{ fontWeight: 700 }}
          >
            📁 Project
          </button>
          <button
            className={`btn ${studioMode === 'settings' ? 'btn-blue' : ''}`}
            onClick={() => setStudioMode('settings')}
            style={{ fontWeight: 700 }}
          >
            ⚙️ Settings
          </button>
        </div>
        {(studioMode === 'chibi' || studioMode === 'project' || studioMode === 'settings') && (
          <div className="actions-row">
            <label className="btn btn-blue" style={{ display: 'inline-flex', alignItems: 'center' }}>
              Import JSON
              <input type="file" accept=".json,application/json" style={{ display: 'none' }} onChange={handleImportJson} />
            </label>
          </div>
        )}
        {studioMode === 'video' && (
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
        )}
      </header>

      {studioMode === 'hybrid' && (
        <HybridStudio
          timeline={timeline}
          setTimeline={updateTimeline}
          onRender={handleRender}
          renderJob={renderJob}
          previewUrl={previewUrl}
          onPreviewScene={handleScenePreview}
          notify={notify}
        />
      )}
      {studioMode === 'assets' && (
        <CloudAssetLibrary apiJson={apiJson} notify={notify} />
      )}

      {(studioMode === 'chibi' || studioMode === 'project' || studioMode === 'settings') && (
        <ChibiStudio
          apiJson={apiJson}
          notify={notify}
          chibiProject={chibiProject}
          setChibiProject={setChibiProject}
          studioTab={studioMode}
        />
      )}

      <main className="layout" style={{ display: studioMode === 'video' ? undefined : 'none' }}>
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
              <label>Audio (lip-sync / ghép nhạc nền)</label>
              <input type="file" accept="audio/*" onChange={handleUploadAudio} />
              {timeline.audio ? (
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 6, marginTop: 4, fontSize: 11, color: '#4ade80' }}>
                  <span>✅ Đã gắn: <code>{timeline.audio}</code></span>
                  <button
                    type="button"
                    className="btn-secondary"
                    style={{ padding: '2px 6px', fontSize: 11 }}
                    onClick={() => updateTimeline({ ...timeline, audio: undefined })}
                  >
                    Gỡ
                  </button>
                </div>
              ) : (
                <div style={{ marginTop: 4, fontSize: 11, color: '#9aa4b8' }}>
                  Chưa gắn audio (video xuất ra sẽ không có tiếng).
                </div>
              )}
            </div>
          </div>

          <div style={{ marginTop: 12, padding: '10px', borderRadius: 8, background: '#11161f', border: '1px solid #283244', display: 'flex', flexDirection: 'column', gap: 8 }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, fontWeight: 600, color: '#e2e8f0' }}>
                <input
                  type="checkbox"
                  checked={((timeline.subtitle_settings?.enabled ?? timeline.subtitle_style?.enabled ?? true) !== false) && ((timeline.subtitle_settings?.burn_in ?? true) !== false)}
                  onChange={(e) => {
                    const on = e.target.checked
                    updateTimeline({
                      ...timeline,
                      subtitle_style: { ...(timeline.subtitle_style || {}), enabled: on },
                      subtitle_settings: { ...(timeline.subtitle_settings || {}), enabled: on, burn_in: on },
                    })
                  }}
                />
                Bật Phụ đề (Burn-in MP4) {Array.isArray(timeline.subtitles) && timeline.subtitles.length > 0 ? `• ${timeline.subtitles.length} câu` : ''}
              </label>
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                <label className="btn-secondary" style={{ padding: '4px 8px', fontSize: 11, cursor: 'pointer' }}>
                  Import SRT
                  <input type="file" accept=".srt,.vtt" style={{ display: 'none' }} onChange={handleImportSrt} />
                </label>
                <label className="btn-secondary" style={{ padding: '4px 8px', fontSize: 11, cursor: 'pointer' }}>
                  Import Timeline
                  <input type="file" accept=".json" style={{ display: 'none' }} onChange={handleImportAudioTimeline} />
                </label>
                <button type="button" className="btn-secondary" style={{ padding: '4px 8px', fontSize: 11 }} disabled={wordTsBusy} onClick={handleGenerateWordTimestamps}>
                  {wordTsBusy ? 'Đang tách từ...' : `Word Timestamps${timeline.subtitles?.length ? ` (${timeline.subtitles.length})` : ''}`}
                </button>
                <button type="button" className="btn-secondary" style={{ padding: '4px 8px', fontSize: 11 }} onClick={handleExportSrt}>
                  Xuất SRT
                </button>
                <button type="button" className="btn-secondary" style={{ padding: '4px 8px', fontSize: 11 }} onClick={handleExportAss}>
                  Xuất ASS
                </button>
                <button type="button" className="btn-secondary" style={{ padding: '4px 8px', fontSize: 11 }} onClick={handleExportWordsJson}>
                  Words JSON
                </button>
              </div>
            </div>
            {((timeline.subtitle_settings?.enabled ?? timeline.subtitle_style?.enabled ?? true) !== false) && ((timeline.subtitle_settings?.burn_in ?? true) !== false) && Array.isArray(timeline.subtitles) && timeline.subtitles.length > 0 && (
              <>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap', fontSize: 11 }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: 4, color: '#a8f536', fontWeight: 600 }}>
                <input
                  type="checkbox"
                  checked={Boolean(timeline.subtitle_settings?.karaoke_mode)}
                  onChange={(e) => updateTimeline({ ...timeline, subtitle_settings: { ...(timeline.subtitle_settings || {}), karaoke_mode: e.target.checked, preset: e.target.checked ? (timeline.subtitle_settings?.preset || 'montserrat_green_karaoke') : 'classic_white' } })}
                />
                Karaoke Mode
              </label>
              <select
                style={{ fontSize: 11, padding: '2px 6px' }}
                value={timeline.subtitle_settings?.preset || (timeline.subtitle_settings?.karaoke_mode ? 'montserrat_green_karaoke' : 'classic_white')}
                onChange={(e) => {
                  const p = e.target.value
                  const presets = {
                    montserrat_green_karaoke: { preset: 'montserrat_green_karaoke', karaoke_mode: true, font_family: 'Montserrat', font_weight: 800, font_size: 32, normal_color: '#FFFFFF', active_color: '#BAFF00', outline_color: '#333333', outline_width: 3, shadow: true, shadow_color: '#000000', shadow_opacity: 0.65, shadow_blur: 3, shadow_offset_y: 2, bg_opacity: 0.0, bottom_margin: 55, max_words_per_chunk: 10, highlight_mode: 'active_word_only' },
                    green_karaoke: { preset: 'green_karaoke', karaoke_mode: true, font_size: 52, normal_color: '#FFFFFF', active_color: '#A8F536', outline_color: '#111111', outline_width: 3, bg_opacity: 0.0, bottom_margin: 75, max_words_per_chunk: 7, highlight_mode: 'active_word_only' },
                    yellow_karaoke: { preset: 'yellow_karaoke', karaoke_mode: true, font_size: 52, normal_color: '#FFFFFF', active_color: '#FACC15', outline_color: '#111111', outline_width: 3, bg_opacity: 0.0, bottom_margin: 75, max_words_per_chunk: 7, highlight_mode: 'active_word_only' },
                    cyan_karaoke: { preset: 'cyan_karaoke', karaoke_mode: true, font_size: 52, normal_color: '#FFFFFF', active_color: '#22D3EE', outline_color: '#111111', outline_width: 3, bg_opacity: 0.0, bottom_margin: 75, max_words_per_chunk: 7, highlight_mode: 'active_word_only' },
                    classic_white: { preset: 'classic_white', karaoke_mode: false, font_size: 44, normal_color: '#FFFFFF', active_color: '#FFFFFF', outline_color: '#111111', outline_width: 3, bg_opacity: 0.65, bottom_margin: 55 },
                    custom: { preset: 'custom' },
                  }
                  updateTimeline({ ...timeline, subtitle_settings: { ...(timeline.subtitle_settings || {}), ...(presets[p] || {}) } })
                }}
              >
                <option value="montserrat_green_karaoke">Preset: Montserrat Green Karaoke</option>
                <option value="green_karaoke">Preset: Green Karaoke</option>
                <option value="yellow_karaoke">Preset: Yellow Karaoke</option>
                <option value="cyan_karaoke">Preset: Cyan Karaoke</option>
                <option value="classic_white">Preset: Classic White</option>
                <option value="custom">Preset: Custom</option>
              </select>
              <select
                style={{ fontSize: 11, padding: '2px 6px' }}
                value={timeline.subtitle_settings?.highlight_mode || 'active_word_only'}
                onChange={(e) => updateTimeline({ ...timeline, subtitle_settings: { ...(timeline.subtitle_settings || {}), highlight_mode: e.target.value } })}
              >
                <option value="active_word_only">Chỉ từ đang đọc</option>
                <option value="cumulative">Giữ màu các từ đã đọc</option>
              </select>
              <label style={{ display: 'flex', alignItems: 'center', gap: 4, color: '#9aa4b8' }}>
                Từ đang đọc
                <input
                  type="color"
                  value={timeline.subtitle_settings?.active_color || '#BAFF00'}
                  onChange={(e) => updateTimeline({ ...timeline, subtitle_settings: { ...(timeline.subtitle_settings || {}), preset: 'custom', active_color: e.target.value } })}
                />
              </label>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', gap: 6, fontSize: 11 }}>
              <div>
                <span style={{ color: '#9aa4b8' }}>Cỡ chữ</span>
                <input
                  type="number"
                  min={24}
                  max={72}
                  value={timeline.subtitle_settings?.font_size ?? 44}
                  onChange={(e) => updateTimeline({ ...timeline, subtitle_settings: { ...(timeline.subtitle_settings || {}), font_size: Number(e.target.value) } })}
                />
              </div>
              <div>
                <span style={{ color: '#9aa4b8' }}>Màu chữ</span>
                <input
                  type="color"
                  value={timeline.subtitle_settings?.font_color || '#ffffff'}
                  onChange={(e) => updateTimeline({ ...timeline, subtitle_settings: { ...(timeline.subtitle_settings || {}), font_color: e.target.value } })}
                />
              </div>
              <div>
                <span style={{ color: '#9aa4b8' }}>Vị trí</span>
                <select
                  value={timeline.subtitle_settings?.position || 'bottom'}
                  onChange={(e) => updateTimeline({ ...timeline, subtitle_settings: { ...(timeline.subtitle_settings || {}), position: e.target.value } })}
                >
                  <option value="bottom">Dưới</option>
                  <option value="top">Trên</option>
                </select>
              </div>
              <div>
                <span style={{ color: '#9aa4b8' }}>Nền mờ</span>
                <input
                  type="number"
                  min={0}
                  max={1}
                  step={0.1}
                  value={timeline.subtitle_settings?.bg_opacity ?? 0.65}
                  onChange={(e) => updateTimeline({ ...timeline, subtitle_settings: { ...(timeline.subtitle_settings || {}), bg_opacity: Number(e.target.value) } })}
                />
              </div>
            </div>
              </>
            )}
          </div>

          <div style={{ marginTop: 12, padding: '8px 10px', borderRadius: 6, background: '#11161f', border: '1px solid #283244', fontSize: 12, color: '#9aa4b8' }}>
            Đang nạp: <b>{timeline.scenes.length}</b> cảnh
            {timeline.schema_version === '4.0' ? ' (V4 Engine)' : ''}
            {timeline.scenes.length > 0 ? ` • Thời lượng: ${Number(timeline.scenes[timeline.scenes.length - 1]?.end || 0).toFixed(1)}s` : ''}
            . Bấm <b>Import JSON</b> ở trên để nạp kịch bản mới hoặc <b>Xuất Video MP4</b>.
          </div>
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
            <button className={`scene-pill ${previewTab === 'segments' ? 'active' : ''}`} onClick={() => setPreviewTab('segments')}>🧩 Project Segments</button>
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

          {previewTab === 'segments' && (
            <SegmentedPipelinePanel
              onLoadMasterJson={(doc) => {
                setTimeline(doc)
                setJsonText(JSON.stringify(doc, null, 2))
                setPreviewTab('json')
              }}
            />
          )}
        </section>
      </main>
      <iframe
        title="TOOL_VOICE_2D Studio"
        src="/voice/"
        style={{
          display: studioMode === 'voice' ? 'block' : 'none',
          width: '100%',
          height: 'calc(100vh - 58px)',
          border: 'none',
          background: '#0f131a',
        }}
      />
    </div>
  )
}

