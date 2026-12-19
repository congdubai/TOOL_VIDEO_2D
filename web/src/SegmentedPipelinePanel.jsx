import React, { useEffect, useState } from 'react';

const STATUS_COLORS = {
  pending: '#64748b',
  generating: '#0284c7',
  imported: '#2563eb',
  validation_failed: '#dc2626',
  validated: '#059669',
  previewed: '#0d9488',
  approved: '#16a34a',
  rendered: '#7c3aed',
};

export default function SegmentedPipelinePanel({ onLoadMasterJson }) {
  const [projects, setProjects] = useState([]);
  const [activeId, setActiveId] = useState('');
  const [project, setProject] = useState(null);
  const [newId, setNewId] = useState('how_laziness_8min');
  const [newTitle, setNewTitle] = useState('How Laziness Affects Your Life');
  const [splitMode, setSplitMode] = useState('smart');
  const [targetDuration, setTargetDuration] = useState(120);
  const [manualCuts, setManualCuts] = useState('120, 240, 360');
  const [selectedSegId, setSelectedSegId] = useState('');
  const [promptMd, setPromptMd] = useState('');
  const [contextJson, setContextJson] = useState('');
  const [segPreviewImg, setSegPreviewImg] = useState('');
  const [segJsonInput, setSegJsonInput] = useState('');
  const [statusMsg, setStatusMsg] = useState('');
  const [errMsg, setErrMsg] = useState('');
  const [busy, setBusy] = useState(false);

  const refreshProjects = async () => {
    try {
      const r = await fetch('/api/segmented/projects');
      const d = await r.json();
      setProjects(d.projects || []);
    } catch (e) {
      setErrMsg(String(e));
    }
  };

  useEffect(() => {
    refreshProjects();
  }, []);

  const loadProject = async (pid) => {
    if (!pid) return;
    setErrMsg('');
    const r = await fetch(`/api/segmented/projects/${encodeURIComponent(pid)}`);
    const d = await r.json();
    if (!r.ok) throw new Error(d.detail || 'Load project failed');
    setProject(d.project);
    setActiveId(pid);
    if (d.project?.segments?.length && !selectedSegId) {
      setSelectedSegId(d.project.segments[0].segment_id);
    }
  };

  const handleCreateProject = async () => {
    setBusy(true);
    setErrMsg('');
    setStatusMsg('');
    try {
      const r = await fetch('/api/segmented/projects', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ project_id: newId, title: newTitle }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || 'Create project failed');
      setProject(d.project);
      setActiveId(d.project.project_id);
      setStatusMsg(`Đã tạo project '${d.project.project_id}'.`);
      await refreshProjects();
    } catch (e) {
      setErrMsg(String(e.message || e));
    } finally {
      setBusy(false);
    }
  };

  const handleImportTimelineFile = async (e) => {
    const file = e.target.files?.[0];
    if (!file || !project) return;
    setBusy(true);
    setErrMsg('');
    try {
      const txt = await file.text();
      const raw = JSON.parse(txt);
      const r = await fetch(`/api/segmented/projects/${encodeURIComponent(project.project_id)}/timeline`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ timeline: raw }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || 'Import timeline failed');
      setProject(d.project);
      setStatusMsg(`Đã import Master Timeline (${d.cue_count} câu, ${d.total_duration.toFixed(2)}s).`);
    } catch (ex) {
      setErrMsg(String(ex.message || ex));
    } finally {
      setBusy(false);
      e.target.value = '';
    }
  };

  const handleGeneratePlan = async (overrideMode) => {
    if (!project) return;
    setBusy(true);
    setErrMsg('');
    const effMode = overrideMode || splitMode;
    try {
      const cutPts = effMode === 'manual'
        ? manualCuts.split(',').map((s) => parseFloat(s.trim())).filter((n) => !Number.isNaN(n) && n > 0)
        : null;
      const r = await fetch(`/api/segmented/projects/${encodeURIComponent(project.project_id)}/plan`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          mode: effMode,
          target_duration: Number(targetDuration) || 120,
          cut_points: cutPts,
        }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || 'Plan failed');
      setProject(d.project);
      if (d.project.segments?.length) {
        setSelectedSegId(d.project.segments[0].segment_id);
      }
      setStatusMsg(`Đã chia thành ${d.segment_count} segment (${effMode}).`);
    } catch (e) {
      setErrMsg(String(e.message || e));
    } finally {
      setBusy(false);
    }
  };

  const handleExportContext = async (sid) => {
    if (!project || !sid) return;
    setBusy(true);
    setErrMsg('');
    try {
      const r = await fetch(`/api/segmented/projects/${encodeURIComponent(project.project_id)}/segments/${encodeURIComponent(sid)}/context`);
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || 'Export context failed');
      setSelectedSegId(sid);
      setPromptMd(d.prompt_markdown || '');
      setContextJson(JSON.stringify(d.context_package, null, 2));
      setStatusMsg(`Đã tạo AI Context Package cho ${sid}.`);
    } catch (e) {
      setErrMsg(String(e.message || e));
    } finally {
      setBusy(false);
    }
  };

  const handleCopyPrompt = async () => {
    if (!promptMd) return;
    try {
      await navigator.clipboard.writeText(promptMd);
      setStatusMsg(`Đã copy Segment Prompt (${selectedSegId}) vào clipboard.`);
    } catch {
      setErrMsg('Không thể tự copy clipboard — hãy chọn và copy thủ công ở khung Prompt bên dưới.');
    }
  };

  const handleImportSegmentJson = async (sid, jsonText) => {
    if (!project || !sid) return;
    setBusy(true);
    setErrMsg('');
    try {
      const parsed = JSON.parse(jsonText);
      const r = await fetch(`/api/segmented/projects/${encodeURIComponent(project.project_id)}/segments/${encodeURIComponent(sid)}/import`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ segment_json: parsed }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || 'Import segment failed');
      setProject(d.project);
      setStatusMsg(d.ok ? `Đã import & validate ${sid} thành công.` : `Đã import ${sid} nhưng còn lỗi validation.`);
    } catch (e) {
      setErrMsg(String(e.message || e));
    } finally {
      setBusy(false);
    }
  };

  const handleUploadSegmentFile = async (sid, e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const txt = await file.text();
    setSegJsonInput(txt);
    await handleImportSegmentJson(sid, txt);
    e.target.value = '';
  };

  const handleSegAction = async (sid, action) => {
    if (!project || !sid) return;
    setBusy(true);
    setErrMsg('');
    try {
      const r = await fetch(`/api/segmented/projects/${encodeURIComponent(project.project_id)}/segments/${encodeURIComponent(sid)}/${action}`, {
        method: 'POST',
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || `${action} failed`);
      if (d.project) setProject(d.project);
      if (action === 'preview' && d.image_base64) setSegPreviewImg(d.image_base64);
      setStatusMsg(`Hoàn tất '${action}' cho ${sid}.`);
    } catch (e) {
      setErrMsg(String(e.message || e));
    } finally {
      setBusy(false);
    }
  };

  const handleAddEmptySegment = async () => {
    if (!project) return;
    setBusy(true);
    setErrMsg('');
    try {
      const r = await fetch(`/api/segmented/projects/${encodeURIComponent(project.project_id)}/segments/add`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({}),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || 'Add segment failed');
      setProject(d.project);
      setSelectedSegId(d.segment_id);
      setStatusMsg(`Đã thêm dòng mới '${d.segment_id}' — bấm Import JSON trên dòng để nạp file.`);
    } catch (e) {
      setErrMsg(String(e.message || e));
    } finally {
      setBusy(false);
    }
  };

  const handleImportMultipleFiles = async (e) => {
    const files = Array.from(e.target.files || []);
    if (!files.length || !project) return;
    files.sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: 'base' }));
    setBusy(true);
    setErrMsg('');
    let okCount = 0;
    let lastProj = null;
    let lastSid = '';
    try {
      for (const file of files) {
        const txt = await file.text();
        const parsed = JSON.parse(txt);
        const r = await fetch(`/api/segmented/projects/${encodeURIComponent(project.project_id)}/segments/add`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ segment_json: parsed }),
        });
        const d = await r.json();
        if (!r.ok) throw new Error(`${file.name}: ${d.detail || 'Import failed'}`);
        lastProj = d.project;
        lastSid = d.segment_id;
        okCount += 1;
      }
      if (lastProj) setProject(lastProj);
      if (lastSid) setSelectedSegId(lastSid);
      setStatusMsg(`Đã thêm & import ${okCount}/${files.length} file JSON thành công.`);
    } catch (ex) {
      setErrMsg(String(ex.message || ex));
    } finally {
      setBusy(false);
      e.target.value = '';
    }
  };

  const handleDeleteSegment = async (sid) => {
    if (!project || !sid) return;
    setBusy(true);
    setErrMsg('');
    try {
      const r = await fetch(`/api/segmented/projects/${encodeURIComponent(project.project_id)}/segments/${encodeURIComponent(sid)}`, {
        method: 'DELETE',
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || 'Delete segment failed');
      setProject(d.project);
      if (selectedSegId === sid) setSelectedSegId('');
      setStatusMsg(`Đã xóa dòng '${sid}'.`);
    } catch (e) {
      setErrMsg(String(e.message || e));
    } finally {
      setBusy(false);
    }
  };

  const handleMergeAll = async (exportDownload = false) => {
    if (!project) return;
    setBusy(true);
    setErrMsg('');
    try {
      const r = await fetch(`/api/segmented/projects/${encodeURIComponent(project.project_id)}/merge`, { method: 'POST' });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || 'Merge failed');
      if (exportDownload) {
        const blob = new Blob([JSON.stringify(d.master_json, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `${project.project_id}_master.json`;
        a.click();
        URL.revokeObjectURL(url);
        setStatusMsg(`Đã merge và tải xuống ${project.project_id}_master.json.`);
      } else {
        if (onLoadMasterJson) onLoadMasterJson(d.master_json);
        setStatusMsg(`Đã merge toàn bộ segment thành Master JSON (${d.master_json.scenes.length} scenes) và nạp vào trình render.`);
      }
    } catch (e) {
      setErrMsg(String(e.message || e));
    } finally {
      setBusy(false);
    }
  };

  const selectedSeg = project?.segments?.find((s) => s.segment_id === selectedSegId) || null;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12, padding: 10 }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center', background: '#161b26', padding: 10, borderRadius: 8 }}>
        <b>🧩 Project Segments</b>
        <select
          value={activeId}
          onChange={(e) => loadProject(e.target.value).catch((ex) => setErrMsg(String(ex.message || ex)))}
          style={{ padding: '4px 8px', background: '#0f131c', color: '#e2e8f0', border: '1px solid #2d3748', borderRadius: 6 }}
        >
          <option value="">-- Chọn Project --</option>
          {projects.map((p) => (
            <option key={p.project_id} value={p.project_id}>{p.title} ({p.segment_count} segs)</option>
          ))}
        </select>
        <input value={newId} onChange={(e) => setNewId(e.target.value)} placeholder="project_id" style={{ width: 150, padding: '4px 8px', background: '#0f131c', color: '#fff', border: '1px solid #2d3748', borderRadius: 6 }} />
        <input value={newTitle} onChange={(e) => setNewTitle(e.target.value)} placeholder="Tiêu đề video" style={{ width: 200, padding: '4px 8px', background: '#0f131c', color: '#fff', border: '1px solid #2d3748', borderRadius: 6 }} />
        <button className="btn btn-blue" disabled={busy} onClick={handleCreateProject}>Create Project</button>
        {project && (
          <label className="btn" style={{ cursor: 'pointer' }}>
            Import Master Timeline
            <input type="file" accept=".json,application/json" style={{ display: 'none' }} onChange={handleImportTimelineFile} />
          </label>
        )}
      </div>

      {errMsg && <div className="error-box">{errMsg}</div>}
      {statusMsg && <div style={{ background: '#112a22', color: '#6ee7b7', padding: '8px 12px', borderRadius: 6, fontSize: 13 }}>{statusMsg}</div>}

      {project && (
        <>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center', background: '#161b26', padding: 10, borderRadius: 8 }}>
            <span>Thời lượng Master: <b>{Number(project.total_duration || 0).toFixed(2)}s</b> ({project.master_timeline?.length || 0} câu)</span>
            <select value={splitMode} onChange={(e) => setSplitMode(e.target.value)} style={{ padding: '4px 8px', background: '#0f131c', color: '#fff', border: '1px solid #2d3748', borderRadius: 6 }}>
              <option value="smart">Smart Split (Theo câu/ý)</option>
              <option value="fixed">Fixed Duration</option>
              <option value="manual">Manual Split</option>
            </select>
            <select value={targetDuration} onChange={(e) => setTargetDuration(Number(e.target.value))} style={{ padding: '4px 8px', background: '#0f131c', color: '#fff', border: '1px solid #2d3748', borderRadius: 6 }}>
              <option value={30}>30 giây / phần</option>
              <option value={60}>1 phút / phần</option>
              <option value={120}>2 phút / phần (Mặc định)</option>
              <option value={180}>3 phút / phần</option>
              <option value={240}>4 phút / phần</option>
            </select>
            <input type="number" min={10} max={600} value={targetDuration} onChange={(e) => setTargetDuration(Number(e.target.value))} style={{ width: 70, padding: '4px 6px', background: '#0f131c', color: '#fff', border: '1px solid #2d3748', borderRadius: 6 }} title="Thời lượng tùy chỉnh (giây)" />
            {splitMode === 'manual' && (
              <input value={manualCuts} onChange={(e) => setManualCuts(e.target.value)} placeholder="Mốc cắt (vd: 120, 240, 360)" style={{ width: 170, padding: '4px 8px', background: '#0f131c', color: '#fff', border: '1px solid #2d3748', borderRadius: 6 }} />
            )}
            <button className="btn btn-blue" disabled={busy} onClick={handleAddEmptySegment}>+ Thêm dòng</button>
            <label className="btn btn-blue" style={{ cursor: 'pointer' }}>
              + Import nhiều JSON
              <input type="file" multiple accept=".json,application/json" style={{ display: 'none' }} onChange={handleImportMultipleFiles} />
            </label>
            <button className="btn" disabled={busy} onClick={() => handleGeneratePlan()}>Generate Segment Plan</button>
            <button className="btn" disabled={busy} onClick={() => handleGeneratePlan('smart')}>Smart Split</button>
            <button className="btn" disabled={busy} onClick={() => handleMergeAll(false)}>Merge All Segments & Load</button>
            <button className="btn" disabled={busy} onClick={() => handleMergeAll(true)}>Export Master JSON</button>
          </div>

          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
              <thead>
                <tr style={{ background: '#1e2636', textAlign: 'left' }}>
                  <th style={{ padding: 6 }}>Segment ID</th>
                  <th style={{ padding: 6 }}>Bắt đầu – Kết thúc</th>
                  <th style={{ padding: 6 }}>Thời lượng</th>
                  <th style={{ padding: 6 }}>Scenes</th>
                  <th style={{ padding: 6 }}>Trạng thái</th>
                  <th style={{ padding: 6 }}>Lỗi / Cảnh báo</th>
                  <th style={{ padding: 6 }}>Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {(project.segments || []).map((seg) => (
                  <tr key={seg.segment_id} style={{ borderBottom: '1px solid #263044', background: selectedSegId === seg.segment_id ? '#1b2436' : 'transparent' }}>
                    <td style={{ padding: 6 }}><b>{seg.segment_id}</b></td>
                    <td style={{ padding: 6 }}>{seg.start.toFixed(2)}s → {seg.end.toFixed(2)}s</td>
                    <td style={{ padding: 6 }}>{seg.duration.toFixed(2)}s</td>
                    <td style={{ padding: 6 }}>{seg.scene_count}</td>
                    <td style={{ padding: 6 }}>
                      <span style={{ background: STATUS_COLORS[seg.status] || '#475569', color: '#fff', padding: '2px 8px', borderRadius: 10, fontSize: 11 }}>{seg.status}</span>
                    </td>
                    <td style={{ padding: 6 }}>
                      <span style={{ color: seg.validation_errors?.length ? '#f87171' : '#86efac' }}>E:{seg.validation_errors?.length || 0}</span>{' '}
                      <span style={{ color: seg.validation_warnings?.length ? '#fbbf24' : '#94a3b8' }}>W:{seg.validation_warnings?.length || 0}</span>
                    </td>
                    <td style={{ padding: 6, display: 'flex', flexWrap: 'wrap', gap: 4 }}>
                      <button className="btn" onClick={() => handleExportContext(seg.segment_id)}>Context</button>
                      <label className="btn" style={{ cursor: 'pointer' }}>
                        Import JSON
                        <input type="file" accept=".json,application/json" style={{ display: 'none' }} onChange={(e) => handleUploadSegmentFile(seg.segment_id, e)} />
                      </label>
                      <button className="btn" onClick={() => handleSegAction(seg.segment_id, 'validate')}>Validate</button>
                      <button className="btn" onClick={() => handleSegAction(seg.segment_id, 'preview')}>Preview</button>
                      <button className="btn" onClick={() => handleSegAction(seg.segment_id, 'approve')}>Approve</button>
                      <button className="btn" onClick={() => handleSegAction(seg.segment_id, 'render')}>Render</button>
                      <button className="btn" style={{ color: '#f87171' }} onClick={() => handleDeleteSegment(seg.segment_id)}>Xóa</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {selectedSeg && (
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
              <div style={{ background: '#131823', padding: 10, borderRadius: 8 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
                  <b>AI Context Package & Prompt ({selectedSeg.segment_id})</b>
                  <button className="btn btn-blue" onClick={handleCopyPrompt} disabled={!promptMd}>Copy Segment Prompt</button>
                </div>
                <textarea readOnly value={promptMd || contextJson} rows={10} style={{ width: '100%', background: '#0b0f17', color: '#cbd5e1', border: '1px solid #263044', borderRadius: 6, fontSize: 11, fontFamily: 'monospace' }} />
              </div>

              <div style={{ background: '#131823', padding: 10, borderRadius: 8 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
                  <b>Import / Replace Segment JSON ({selectedSeg.segment_id})</b>
                  <button className="btn btn-blue" onClick={() => handleImportSegmentJson(selectedSeg.segment_id, segJsonInput)} disabled={busy || !segJsonInput.trim()}>Import / Replace JSON</button>
                </div>
                <textarea value={segJsonInput} onChange={(e) => setSegJsonInput(e.target.value)} placeholder="Dán JSON segment AI tạo vào đây..." rows={10} style={{ width: '100%', background: '#0b0f17', color: '#cbd5e1', border: '1px solid #263044', borderRadius: 6, fontSize: 11, fontFamily: 'monospace' }} />
              </div>
            </div>
          )}

          {selectedSeg && (selectedSeg.validation_errors?.length > 0 || selectedSeg.validation_warnings?.length > 0) && (
            <div style={{ background: '#1a1622', padding: 10, borderRadius: 8, fontSize: 12 }}>
              <b>Chi tiết Validation ({selectedSeg.segment_id}):</b>
              {selectedSeg.validation_errors?.map((e, i) => (
                <div key={`e-${i}`} style={{ color: '#f87171', marginTop: 4 }}>[ERROR] {e.json_path}: {e.reason} → {e.fix}</div>
              ))}
              {selectedSeg.validation_warnings?.map((w, i) => (
                <div key={`w-${i}`} style={{ color: '#fbbf24', marginTop: 4 }}>[WARNING] {w.json_path}: {w.reason} → {w.fix}</div>
              ))}
            </div>
          )}

          {segPreviewImg && (
            <div className="preview-frame">
              <img src={segPreviewImg} alt="Segment Preview" />
            </div>
          )}
        </>
      )}
    </div>
  );
}

