const API_BASE = location.pathname.startsWith("/voice") ? "/voice" : "";

const state = {
  projectId: null,
  project: null,
  voices: [],
  presets: [],
  selectedSentences: new Set(),
  ws: null,
  wasRunning: false,
};

function notify(type, title, desc = "") {
  let stack = document.getElementById("toastStack");
  if (!stack) {
    stack = document.createElement("div");
    stack.id = "toastStack";
    stack.className = "toast-stack";
    document.body.appendChild(stack);
  }
  const icons = { success: "✅", info: "ℹ️", warning: "⚠️", error: "❌" };
  const el = document.createElement("div");
  el.className = `toast-item toast-${type}`;
  el.innerHTML = `
    <span style="font-size:16px;line-height:20px">${icons[type] || "ℹ️"}</span>
    <div style="flex:1">
      <div class="toast-title">${title}</div>
      ${desc ? `<div class="toast-desc">${desc}</div>` : ""}
    </div>
    <button class="toast-close">✕</button>`;
  el.querySelector(".toast-close").onclick = () => el.remove();
  stack.appendChild(el);
  setTimeout(() => el.remove(), 4000);
}

const QUICK_TAGS = [
  "[neutral]", "[calm]", "[warm]", "[curious]", "[mysterious]",
  "[dramatic]", "[serious]", "[surprised]", "[sad]", "[happy]",
  "[excited]", "[whispering]", "[ominous]", "[tense]", "[thoughtful]",
  "[hopeful]", "[amazed]", "[emotional]", "[urgent]", "[confident]",
  "[explaining]", "[documentary]", "[storytelling]", "[epic]", "[fearful]",
  "[pause=0.5]", "[pause=1.0]", "[pause=2.0]", "[slow]", "[fast]", "[normal]",
  "[emphasis]", "[soft]", "[strong]", "[speed=1.05]", "[pitch=-1]", "[volume=0.9]", "[reset]",
];

const EMOTION_OPTIONS = [
  "neutral", "calm", "warm", "curious", "mysterious",
  "dramatic", "serious", "surprised", "sad", "happy",
  "excited", "whispering", "ominous", "tense", "thoughtful",
  "hopeful", "amazed", "emotional", "urgent", "confident",
  "explaining", "documentary", "storytelling", "epic", "fearful",
  "angry", "worried", "emphasis",
];

async function api(url, opts = {}) {
  const fullUrl = url.startsWith("/") ? `${API_BASE}${url}` : url;
  const res = await fetch(fullUrl, opts);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `HTTP ${res.status}`);
  }
  return data;
}

function logMsg(msg) {
  const box = document.getElementById("systemLogs");
  const line = document.createElement("div");
  line.textContent = `[${new Date().toLocaleTimeString()}] ${msg}`;
  box.appendChild(line);
  box.scrollTop = box.scrollHeight;
}

function renderTagToolbar() {
  const bar = document.getElementById("tagToolbar");
  bar.innerHTML = "";
  for (const tag of QUICK_TAGS) {
    const btn = document.createElement("button");
    btn.className = "tag-btn";
    btn.textContent = tag;
    btn.onclick = () => {
      const ta = document.getElementById("scriptInput");
      const start = ta.selectionStart ?? ta.value.length;
      const end = ta.selectionEnd ?? ta.value.length;
      ta.value = ta.value.slice(0, start) + tag + " " + ta.value.slice(end);
      ta.focus();
      previewScriptParse();
    };
    bar.appendChild(btn);
  }
}

async function refreshSystemStatus() {
  try {
    const s = await api("/api/system/status");
    const sys = s.system || {};
    const eng = s.engine_status || {};
    document.getElementById("pillGpu").textContent = sys.cuda_available
      ? `GPU: ${sys.gpu_name || "CUDA"}`
      : "GPU: CPU Mode";
    document.getElementById("pillVram").textContent = sys.cuda_available
      ? `VRAM: ${sys.vram_used_mb} / ${sys.vram_total_mb} MB`
      : "VRAM: N/A";
    document.getElementById("pillRam").textContent = `RAM: ${sys.ram_used_mb || 0} / ${sys.ram_total_mb || 0} MB`;
    document.getElementById("pillEngine").textContent = eng.active_engine
      ? `Model: ${eng.active_engine} (${eng.active_health?.backend || ""})`
      : "Model: Chưa tải";
    updateQueueUI(s.queue);
  } catch (e) {
    // ignore polling hiccup
  }
}

function updateQueueUI(q) {
  if (!q) return;
  const pct = q.total > 0 ? Math.round(((q.completed + q.failed) / q.total) * 100) : 0;
  document.getElementById("queueProgressBar").style.width = `${pct}%`;
  if (q.running) {
    document.getElementById("queueStatsText").textContent =
      `Đang chạy (${q.completed}/${q.total}, lỗi ${q.failed}) • Câu: ${q.current_sentence_id || "..."} • Còn ~${q.eta_sec}s`;
  } else if (q.total > 0) {
    document.getElementById("queueStatsText").textContent =
      `Hoàn tất: ${q.completed}/${q.total}, lỗi: ${q.failed} (${q.elapsed_sec}s)`;
  }
}

async function loadVoices(engineId = "vieneu_v3turbo") {
  const [cloned, presets] = await Promise.all([
    api("/api/voices"),
    api(`/api/engines/${encodeURIComponent(engineId)}/presets`),
  ]);
  state.voices = cloned;
  state.presets = presets;

  const sel = document.getElementById("activeVoiceSelect");
  sel.innerHTML = "";
  for (const v of cloned) {
    const opt = document.createElement("option");
    opt.value = v.voice_id;
    opt.textContent = `🎙️ [Clone] ${v.voice_name}`;
    sel.appendChild(opt);
  }
  for (const p of presets) {
    const opt = document.createElement("option");
    opt.value = p.voice_id;
    opt.textContent = `⭐ ${p.label || p.voice_id}`;
    sel.appendChild(opt);
  }

  const list = document.getElementById("voiceList");
  list.innerHTML = "";
  if (cloned.length === 0) {
    list.innerHTML = `<div class="muted">Chưa có giọng clone tùy chỉnh. Có thể dùng giọng Preset hoặc tải file mẫu bên dưới.</div>`;
  }
  for (const v of cloned) {
    const row = document.createElement("div");
    row.className = "voice-item";
    row.innerHTML = `
      <span><b>${v.voice_name}</b> (${v.language})</span>
      <span class="form-row">
        <button class="btn btn-sm" onclick="previewVoice('${v.voice_id}')">Nghe</button>
        <button class="btn btn-danger btn-sm" onclick="deleteVoice('${v.voice_id}')">Xóa</button>
      </span>`;
    list.appendChild(row);
  }
}

window.previewVoice = (vid) => {
  const player = document.getElementById("mainAudioPlayer");
  player.src = `${API_BASE}/api/voices/${encodeURIComponent(vid)}/preview?t=${Date.now()}`;
  player.play();
};

window.deleteVoice = async (vid) => {
  await api(`/api/voices/${encodeURIComponent(vid)}`, { method: "DELETE" });
  logMsg(`Đã xóa hồ sơ giọng: ${vid}`);
  await loadVoices();
};

async function loadProjects() {
  const list = await api("/api/projects");
  const sel = document.getElementById("projectSelect");
  sel.innerHTML = "";
  for (const p of list) {
    const opt = document.createElement("option");
    opt.value = p.project_id;
    opt.textContent = `${p.project_name} (${p.sentences?.length || 0} câu)`;
    sel.appendChild(opt);
  }
  if (list.length > 0) {
    const target = state.projectId && list.some((p) => p.project_id === state.projectId)
      ? state.projectId
      : list[0].project_id;
    sel.value = target;
    await openProject(target);
  }
}

async function openProject(pid) {
  state.projectId = pid;
  state.project = await api(`/api/projects/${encodeURIComponent(pid)}`);
  document.getElementById("scriptInput").value = state.project.script_with_emotions || "";
  if (state.project.voice_id) {
    document.getElementById("activeVoiceSelect").value = state.project.voice_id;
  }
  renderSentenceTable();
  await previewScriptParse();
  await refreshWaveform();
}

async function previewScriptParse() {
  const text = document.getElementById("scriptInput").value;
  const lineMode = document.getElementById("lineModeCheck").checked;
  const res = await api("/api/script/preview-parse", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ script_with_emotions: text, line_mode: lineMode }),
  });
  document.getElementById("scriptStats").textContent =
    `${res.total_sentences} câu • ${res.total_chars} ký tự • Thời lượng: ~${res.estimated_duration_sec}s (ước lượng)`;
  document.getElementById("invalidTagsBadge").textContent =
    res.invalid_tags?.length ? `Thẻ chưa hỗ trợ: ${res.invalid_tags.join(", ")}` : "";
}

function renderSentenceTable() {
  const tbody = document.getElementById("sentenceTableBody");
  tbody.innerHTML = "";
  const sentences = state.project?.sentences || [];
  for (const s of sentences) {
    const tr = document.createElement("tr");
    const stClass = `st-${s.status || "pending"}`;
    const emoOpts = EMOTION_OPTIONS.map(
      (e) => `<option value="${e}" ${s.emotion === e ? "selected" : ""}>${e}</option>`
    ).join("");
    tr.innerHTML = `
      <td><input type="checkbox" class="sent-chk" data-id="${s.id}" ${state.selectedSentences.has(s.id) ? "checked" : ""} /></td>
      <td>${s.index}</td>
      <td><input type="text" value="${(s.original_text || "").replace(/"/g, "&quot;")}" onchange="updateSentence('${s.id}', {original_text: this.value})" style="min-width:260px;width:100%" /></td>
      <td><select onchange="updateSentence('${s.id}', {emotion: this.value})">${emoOpts}</select></td>
      <td><input type="number" step="0.05" min="0.5" max="2.0" value="${s.speed}" style="width:64px" onchange="updateSentence('${s.id}', {speed: parseFloat(this.value)})" /></td>
      <td><input type="number" step="0.1" min="0" max="10" value="${s.pause_after}" style="width:64px" onchange="updateSentence('${s.id}', {pause_after: parseFloat(this.value)})" /></td>
      <td class="muted">${(s.start || 0).toFixed(2)}–${(s.end || 0).toFixed(2)}s</td>
      <td>${(s.duration || 0).toFixed(2)}s</td>
      <td><span class="status-badge ${stClass}">${s.status}</span></td>
      <td class="form-row">
        <button class="btn btn-sm" onclick="playSentence('${s.id}')" ${s.audio_file ? "" : "disabled"}>▶</button>
        <button class="btn btn-sm" onclick="regenSentence('${s.id}')">↻</button>
        <button class="btn btn-sm" onclick="toggleLock('${s.id}', ${!s.locked})">${s.locked ? "🔒" : "🔓"}</button>
      </td>`;
    tbody.appendChild(tr);
  }
  document.querySelectorAll(".sent-chk").forEach((el) => {
    el.onchange = () => {
      if (el.checked) state.selectedSentences.add(el.dataset.id);
      else state.selectedSentences.delete(el.dataset.id);
    };
  });
}

window.updateSentence = async (sid, payload) => {
  if (!state.projectId) return;
  state.project = await api(`/api/projects/${encodeURIComponent(state.projectId)}/sentences/${encodeURIComponent(sid)}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  renderSentenceTable();
};

window.playSentence = (sid) => {
  const player = document.getElementById("mainAudioPlayer");
  player.src = `${API_BASE}/api/projects/${encodeURIComponent(state.projectId)}/segments/${encodeURIComponent(sid)}/audio?t=${Date.now()}`;
  player.play();
};

window.regenSentence = async (sid) => {
  await api("/api/queue/start", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      project_id: state.projectId,
      sentence_ids: [sid],
      force_regenerate: true,
      release_vram_on_done: document.getElementById("chkReleaseAfter").checked,
    }),
  });
};

window.toggleLock = async (sid, lockVal) => {
  await window.updateSentence(sid, { locked: lockVal });
};

async function refreshWaveform() {
  if (!state.projectId) return;
  const wf = await api(`/api/projects/${encodeURIComponent(state.projectId)}/waveform?bins=280`);
  const canvas = document.getElementById("waveformCanvas");
  const zoom = parseFloat(document.getElementById("timelineZoom").value || "1");
  canvas.width = Math.round(1100 * zoom);
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  const peaks = wf.peaks || [];
  if (peaks.length > 0) {
    const mid = canvas.height / 2;
    const barW = canvas.width / peaks.length;
    ctx.fillStyle = "#34d399";
    for (let i = 0; i < peaks.length; i++) {
      const h = Math.max(2, peaks[i] * (canvas.height - 12));
      ctx.fillRect(i * barW, mid - h / 2, Math.max(1, barW - 1), h);
    }
  } else {
    ctx.fillStyle = "#64748b";
    ctx.font = "12px sans-serif";
    ctx.fillText("Chưa có narration.wav — hãy tạo các câu và bấm 'Ghép Audio & Xuất Tất cả'.", 16, 58);
  }

  const blocks = document.getElementById("timelineBlocks");
  blocks.innerHTML = "";
  const sentences = state.project?.sentences || [];
  const totalDur = Math.max(0.1, sentences.reduce((acc, s) => acc + (s.duration || 0) + (s.pause_after || 0), 0));
  for (const s of sentences) {
    const wPct = Math.max(4, (((s.duration || 0.5) / totalDur) * 100));
    const div = document.createElement("div");
    div.className = "tl-seg";
    div.style.flex = `0 0 ${wPct * zoom}%`;
    div.title = `#${s.index} [${s.emotion}] (${(s.start || 0).toFixed(2)}s - ${(s.end || 0).toFixed(2)}s): ${s.original_text}`;
    div.textContent = `#${s.index} ${s.original_text}`;
    div.onclick = () => window.playSentence(s.id);
    blocks.appendChild(div);
  }
}

function connectWS() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${proto}://${location.host}${API_BASE}/ws/progress`);
  ws.onmessage = async (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.type === "queue_progress") {
      updateQueueUI(msg.data);
      if (state.projectId) {
        state.project = await api(`/api/projects/${encodeURIComponent(state.projectId)}`);
        renderSentenceTable();
      }
      if (state.wasRunning && !msg.data.running) {
        if (msg.data.failed > 0) {
          notify("warning", "Hàng đợi hoàn tất có lỗi", `Thành công: ${msg.data.completed}/${msg.data.total}, lỗi: ${msg.data.failed}`);
        } else if (msg.data.completed > 0) {
          notify("success", "Tạo giọng đọc hoàn tất", `Đã xong ${msg.data.completed}/${msg.data.total} câu.`);
        }
      }
      state.wasRunning = Boolean(msg.data.running);
      if (!msg.data.running && msg.data.completed > 0) {
        await refreshSystemStatus();
      }
    }
  };
  ws.onclose = () => setTimeout(connectWS, 3000);
  state.ws = ws;
}

function bindEvents() {
  document.getElementById("btnRefreshProjects").onclick = loadProjects;
  document.getElementById("projectSelect").onchange = (e) => openProject(e.target.value);

  document.getElementById("newProjectLanguage").onchange = async (e) => {
    const lang = e.target.value;
    const engSel = document.getElementById("newProjectEngine");
    if (lang.startsWith("en")) {
      engSel.value = "kokoro_en";
    } else {
      engSel.value = "vieneu_v3turbo";
    }
    await loadVoices(engSel.value);
  };
  document.getElementById("newProjectEngine").onchange = async (e) => {
    await loadVoices(e.target.value);
  };

  document.getElementById("btnCreateProject").onclick = async () => {
    const name = document.getElementById("newProjectName").value.trim() || `Project ${Date.now()}`;
    const language = document.getElementById("newProjectLanguage").value || "vi";
    const engine = document.getElementById("newProjectEngine").value;
    const voice = document.getElementById("activeVoiceSelect").value || (language.startsWith("en") ? "af_heart" : "Xuân Vĩnh");
    const proj = await api("/api/projects", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ project_name: name, language, engine, voice_id: voice }),
    });
    state.projectId = proj.project_id;
    logMsg(`Đã tạo project: ${proj.project_name}`);
    notify("success", "Đã tạo Project mới", proj.project_name);
    await loadProjects();
  };

  document.getElementById("btnCloneVoice").onclick = async () => {
    const name = document.getElementById("cloneVoiceName").value.trim();
    const file = document.getElementById("cloneVoiceFile").files[0];
    const consent = document.getElementById("cloneConsent").checked;
    const transcript = document.getElementById("cloneTranscript").value.trim();
    if (!name || !file) return alert("Vui lòng nhập tên và chọn file giọng mẫu.");
    if (!consent) return alert("Bạn phải xác nhận quyền sử dụng giọng nói hợp pháp.");

    const fd = new FormData();
    fd.append("voice_name", name);
    fd.append("consent_confirmed", "true");
    fd.append("transcript", transcript);
    fd.append("file", file);
    const prof = await api("/api/voices/clone", { method: "POST", body: fd });
    logMsg(`Đã tạo hồ sơ giọng clone: ${prof.voice_name}`);
    notify("success", "Đã tạo hồ sơ giọng clone", prof.voice_name);
    await loadVoices();
  };

  document.getElementById("scriptInput").oninput = previewScriptParse;
  document.getElementById("lineModeCheck").onchange = previewScriptParse;

  document.getElementById("btnImportScript").onclick = () => document.getElementById("importScriptFile").click();
  document.getElementById("importScriptFile").onchange = async (e) => {
    const f = e.target.files[0];
    if (!f) return;
    document.getElementById("scriptInput").value = await f.text();
    await previewScriptParse();
    notify("success", "Đã nhập kịch bản", f.name);
  };

  document.getElementById("btnApplyScript").onclick = async () => {
    if (!state.projectId) return alert("Hãy tạo hoặc chọn một project trước.");
    const text = document.getElementById("scriptInput").value;
    const lineMode = document.getElementById("lineModeCheck").checked;
    state.project = await api(`/api/projects/${encodeURIComponent(state.projectId)}/script`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ script_with_emotions: text, line_mode: lineMode }),
    });
    logMsg(`Đã phân tích ${state.project.sentences.length} câu.`);
    notify("success", "Phân tích kịch bản thành công", `${state.project.sentences.length} câu sẵn sàng.`);
    renderSentenceTable();
    await refreshWaveform();
  };

  document.getElementById("btnGenAll").onclick = async () => {
    if (!state.projectId) return;
    await api("/api/queue/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        project_id: state.projectId,
        context_mode: document.getElementById("chkContextMode").checked,
        release_vram_on_done: document.getElementById("chkReleaseAfter").checked,
      }),
    });
    notify("info", "Đã bắt đầu tạo giọng đọc", `Project: ${state.projectId}`);
  };

  document.getElementById("btnGenSelected").onclick = async () => {
    if (!state.projectId || state.selectedSentences.size === 0) return alert("Chưa chọn câu nào.");
    await api("/api/queue/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        project_id: state.projectId,
        sentence_ids: Array.from(state.selectedSentences),
        force_regenerate: true,
        release_vram_on_done: document.getElementById("chkReleaseAfter").checked,
      }),
    });
  };

  document.getElementById("btnRetryFailed").onclick = async () => {
    if (!state.projectId) return;
    await api("/api/queue/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        project_id: state.projectId,
        only_failed_or_pending: true,
        release_vram_on_done: document.getElementById("chkReleaseAfter").checked,
      }),
    });
  };

  document.getElementById("btnPauseQueue").onclick = () => api("/api/queue/pause", { method: "POST" });
  document.getElementById("btnResumeQueue").onclick = () => api("/api/queue/resume", { method: "POST" });
  document.getElementById("btnCancelQueue").onclick = () => api("/api/queue/cancel", { method: "POST" });
  document.getElementById("btnReleaseVram").onclick = async () => {
    await api("/api/system/release-vram", { method: "POST" });
    logMsg("Đã giải phóng model và VRAM.");
    notify("success", "Đã giải phóng VRAM");
    await refreshSystemStatus();
  };

  document.getElementById("btnExportAll").onclick = async () => {
    if (!state.projectId) return;
    try {
      const res = await api(`/api/projects/${encodeURIComponent(state.projectId)}/export`, { method: "POST" });
      logMsg(`Xuất thành công! Thời lượng: ${res.duration}s (${res.total_samples} samples).`);
      notify("success", "Xuất Audio & Timeline thành công", `Thời lượng: ${res.duration}s`);
      const links = document.getElementById("exportLinks");
      const files = [
        "narration.wav", "narration.mp3", "timeline.json",
        "timeline_simple.json", "subtitles.srt", "subtitles.vtt",
      ];
      links.innerHTML = files
        .map((f) => `<a href="${API_BASE}/api/projects/${encodeURIComponent(state.projectId)}/download/${f}" download>${f}</a>`)
        .join("");
      const player = document.getElementById("mainAudioPlayer");
      player.src = `${API_BASE}/api/projects/${encodeURIComponent(state.projectId)}/narration.wav?t=${Date.now()}`;
      await refreshWaveform();
    } catch (e) {
      notify("error", "Xuất file thất bại", e.message);
    }
  };

  document.getElementById("timelineZoom").oninput = refreshWaveform;
  document.getElementById("chkSelectAll").onchange = (e) => {
    const checked = e.target.checked;
    state.selectedSentences.clear();
    if (checked && state.project?.sentences) {
      state.project.sentences.forEach((s) => state.selectedSentences.add(s.id));
    }
    renderSentenceTable();
  };

  initEmotionProfileEditor();
}

let emotionProfilesCache = {};

function fillProfileForm(eid) {
  const p = emotionProfilesCache[eid];
  if (!p) return;
  document.getElementById("epSpeed").value = p.speed ?? 1.0;
  document.getElementById("epPitch").value = p.pitch_semitones ?? 0.0;
  document.getElementById("epVolume").value = p.volume ?? 1.0;
  document.getElementById("epEnergy").value = p.energy ?? 1.0;
  document.getElementById("epSentPause").value = p.sentence_pause ?? 0.24;
  document.getElementById("epPhrasePause").value = p.phrase_pause ?? 0.14;
  document.getElementById("epWhisper").checked = Boolean(p.whisper_mode);
}

async function loadEmotionProfilesUI() {
  try {
    const data = await api("/api/emotion-profiles");
    emotionProfilesCache = data.profiles || {};
    const sel = document.getElementById("epSelect");
    const prevVal = sel.value;
    const keys = (data.core_25 || Object.keys(emotionProfilesCache));
    sel.innerHTML = keys.map((k) => `<option value="${k}">${emotionProfilesCache[k]?.label || k}</option>`).join("");
    if (prevVal && emotionProfilesCache[prevVal]) sel.value = prevVal;
    fillProfileForm(sel.value);
  } catch (e) {
    logMsg(`Không tải được Emotion Profiles: ${e.message}`);
  }
}

function initEmotionProfileEditor() {
  const sel = document.getElementById("epSelect");
  if (!sel) return;
  sel.onchange = () => fillProfileForm(sel.value);

  (async () => {
    try {
      const ns = await api("/api/narration-settings");
      document.getElementById("chkEmotionEngine").checked = Boolean(ns.emotion_engine_enabled);
      document.getElementById("nsDefaultSpeed").value = ns.default_speed;
      document.getElementById("nsPauseScale").value = ns.pause_scale;
    } catch (e) {
      logMsg(`Không tải được narration settings: ${e.message}`);
    }
  })();
  document.getElementById("btnSaveNarration").onclick = async () => {
    try {
      const ns = await api("/api/narration-settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          emotion_engine_enabled: document.getElementById("chkEmotionEngine").checked,
          default_speed: parseFloat(document.getElementById("nsDefaultSpeed").value),
          pause_scale: parseFloat(document.getElementById("nsPauseScale").value),
        }),
      });
      document.getElementById("nsDefaultSpeed").value = ns.default_speed;
      document.getElementById("nsPauseScale").value = ns.pause_scale;
      notify("success", "Đã lưu cài đặt narration", ns.emotion_engine_enabled ? "Emotion Engine: BẬT" : `Emotion Engine: TẮT — tốc độ ${ns.default_speed}x`);
    } catch (e) {
      notify("error", "Lưu cài đặt thất bại", e.message);
    }
  };

  document.getElementById("btnSaveProfile").onclick = async () => {
    const eid = sel.value;
    try {
      const res = await api(`/api/emotion-profiles/${encodeURIComponent(eid)}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          speed: parseFloat(document.getElementById("epSpeed").value),
          pitch_semitones: parseFloat(document.getElementById("epPitch").value),
          volume: parseFloat(document.getElementById("epVolume").value),
          energy: parseFloat(document.getElementById("epEnergy").value),
          sentence_pause: parseFloat(document.getElementById("epSentPause").value),
          phrase_pause: parseFloat(document.getElementById("epPhrasePause").value),
          whisper_mode: document.getElementById("epWhisper").checked,
        }),
      });
      emotionProfilesCache = res.profiles || emotionProfilesCache;
      notify("success", `Đã lưu Emotion Profile [${eid}]`);
    } catch (e) {
      notify("error", "Lưu profile thất bại", e.message);
    }
  };

  document.getElementById("btnResetProfiles").onclick = async () => {
    try {
      const res = await api("/api/emotion-profiles/reset", { method: "POST" });
      emotionProfilesCache = res.profiles || {};
      fillProfileForm(sel.value);
      notify("info", "Đã khôi phục Emotion Profiles mặc định");
    } catch (e) {
      notify("error", "Khôi phục thất bại", e.message);
    }
  };

  document.getElementById("btnExportProfiles").onclick = () => {
    window.open(`${API_BASE}/api/emotion-profiles/export`, "_blank");
  };

  document.getElementById("fileImportProfiles").onchange = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const parsed = JSON.parse(await file.text());
      const res = await api("/api/emotion-profiles/import", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ profiles: parsed.profiles || parsed }),
      });
      emotionProfilesCache = res.profiles || {};
      fillProfileForm(sel.value);
      notify("success", "Đã import Emotion Profiles");
    } catch (err) {
      notify("error", "Import thất bại", err.message);
    }
  };

  document.getElementById("btnVoicePreview").onclick = async () => {
    const box = document.getElementById("previewResults");
    box.innerHTML = "<span>⏳ Đang tạo audio nghe thử...</span>";
    try {
      const engSel = document.getElementById("engineSelect")?.value || "kokoro_en";
      const voiceSel = document.getElementById("voiceSelect")?.value || null;
      const res = await api("/api/voice-preview", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text: document.getElementById("previewText").value,
          emotion: sel.value,
          engine_id: engSel,
          voice_id: voiceSel,
          speed: parseFloat(document.getElementById("epSpeed").value),
          pitch_semitones: parseFloat(document.getElementById("epPitch").value),
          volume: parseFloat(document.getElementById("epVolume").value),
          compare_neutral: document.getElementById("chkCompareNeutral").checked,
        }),
      });
      const p = res.preview;
      const b = res.baseline;
      const warnHtml = (p.warnings || []).length ? `<div style="font-size:12px;color:#fbbf24">${p.warnings[0]}</div>` : "";
      box.innerHTML = `
        <div>
          <strong>[${p.requested_emotion}] (${p.emotion_method}, ${p.duration}s)</strong><br/>
          <audio controls src="${API_BASE}/${p.url}?t=${Date.now()}"></audio>
          ${warnHtml}
        </div>
        ${b ? `<div><strong>[neutral - Giọng gốc] (${b.duration}s)</strong><br/><audio controls src="${API_BASE}/${b.url}?t=${Date.now()}"></audio></div>` : ""}
      `;
    } catch (err) {
      box.innerHTML = `<span style="color:#f87171">Lỗi nghe thử: ${err.message}</span>`;
    }
  };

  loadEmotionProfilesUI();
}

(async function init() {
  renderTagToolbar();
  bindEvents();
  await loadVoices();
  await loadProjects();
  await refreshSystemStatus();
  connectWS();
  setInterval(refreshSystemStatus, 4000);
})();
