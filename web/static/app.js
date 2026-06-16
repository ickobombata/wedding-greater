let ui = {};

let busy = false;

let recognition = null;

let mediaRecorder = null;

let mediaChunks = [];

let currentAudio = null;



const SILENCE_MS = 1800;

const EMPTY_CAPTURE_MS = 8000;



let speechMode = "idle"; // idle | capturing | processing

let captureParts = [];

let silenceTimer = null;

let emptyCaptureTimer = null;

let wakeMatchers = [];

let wakeStripPatterns = [];

let speechEnabled = false;

let wakeReplyPool = null;

let wakeReplyPoolPromise = null;



const eventName = document.getElementById("event-name");

const instructions = document.getElementById("instructions");

const listenBtn = document.getElementById("listen-btn");

const typeLabel = document.getElementById("type-label");

const guestInput = document.getElementById("guest-input");

const welcomeBtn = document.getElementById("welcome-btn");

const statusEl = document.getElementById("status");

const logTitle = document.getElementById("log-title");

const logEl = document.getElementById("log");

const reloadBtn = document.getElementById("reload-btn");

const testBtn = document.getElementById("test-btn");



function setStatus(text) {

  statusEl.textContent = text || "";

}



function appendLog(text) {

  logEl.textContent += `${text}\n`;

  logEl.scrollTop = logEl.scrollHeight;

}



function setBusy(value) {

  busy = value;

  welcomeBtn.disabled = value;

  guestInput.disabled = value;

  reloadBtn.disabled = value;

  testBtn.disabled = value;

  updateListenUi();

}



function normalizeSpeech(text) {

  return text

    .toLowerCase()

    .replace(/[^\p{L}\p{N}\s]/gu, " ")

    .replace(/\s+/g, " ")

    .trim();

}



function buildWakeConfig(phrase) {

  const normalized = normalizeSpeech(phrase);

  wakeMatchers = [

    normalized,

    "zdravo zivo",

    "zdravo zhivo",

    "zdravo zivi",

    "zdravo zhivi",

  ];

  if (normalized.includes("живо")) {

    wakeMatchers.push(normalized.replace("живо", "живи"));

  }

  if (normalized.includes("живи")) {

    wakeMatchers.push(normalized.replace("живи", "живо"));

  }



  wakeStripPatterns = [

    new RegExp(escapeRegex(phrase), "giu"),

    /здраво\s+живо/giu,

    /здраво\s+живи/giu,

    /zdravo\s+zivo/giu,

    /zdravo\s+zhivo/giu,

    /zdravo\s+zivi/giu,

    /zdravo\s+zhivi/giu,

  ];

}



function escapeRegex(text) {

  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

}



function containsWakePhrase(text) {

  const normalized = normalizeSpeech(text);

  return wakeMatchers.some((phrase) => normalized.includes(phrase));

}



function stripWakePhrase(text) {

  let cleaned = text.trim();

  for (const pattern of wakeStripPatterns) {

    cleaned = cleaned.replace(pattern, " ");

  }

  return cleaned.replace(/\s+/g, " ").trim();

}



function clearTimers() {

  if (silenceTimer) {

    clearTimeout(silenceTimer);

    silenceTimer = null;

  }

  if (emptyCaptureTimer) {

    clearTimeout(emptyCaptureTimer);

    emptyCaptureTimer = null;

  }

}



function capturedText() {

  return captureParts.join(" ").replace(/\s+/g, " ").trim();

}



function updateListenUi() {

  listenBtn.classList.remove("idle", "capturing", "processing", "listening");



  if (speechMode === "capturing") {

    listenBtn.textContent = ui.finished_speaking || "Готов сум";

    listenBtn.classList.add("capturing");

    listenBtn.disabled = busy;

    return;

  }



  if (speechMode === "prompting") {

    listenBtn.textContent = ui.listening || "Слушам…";

    listenBtn.classList.add("processing");

    listenBtn.disabled = true;

    return;

  }



  if (speechMode === "processing" || busy) {

    listenBtn.textContent = ui.status_processing || "...";

    listenBtn.classList.add("processing");

    listenBtn.disabled = true;

    return;

  }



  listenBtn.textContent = ui.wake_phrase_hint || ui.hold_to_listen || "...";

  listenBtn.classList.add("idle");

  listenBtn.disabled = true;

}



function applyUi(data) {

  ui = data;

  buildWakeConfig(data.wake_phrase || "Здраво живо");

  document.title = data.app_title;

  eventName.textContent = data.event_name;

  instructions.textContent = data.instructions;

  typeLabel.textContent = data.type_guest_label;

  welcomeBtn.textContent = data.welcome_guest;

  logTitle.textContent = data.session_log;

  reloadBtn.textContent = data.reload_config;

  testBtn.textContent = data.test_speakers;

  updateListenUi();

  if (speechMode === "idle" && !busy) {

    setStatus(data.status_wake_listening || data.status_ready);

  }

}



async function apiPost(path, body) {

  const options = {

    method: "POST",

    headers: {},

  };



  if (body instanceof FormData) {

    options.body = body;

  } else {

    options.headers["Content-Type"] = "application/json";

    options.body = JSON.stringify(body);

  }



  const response = await fetch(path, options);

  const payload = await response.json();

  if (!response.ok) {

    throw new Error(payload.detail || ui.status_error || "Error");

  }

  return payload;

}



function playBase64Audio(base64) {

  return new Promise((resolve, reject) => {

    if (currentAudio) {

      currentAudio.pause();

      currentAudio = null;

    }



    const audio = new Audio(`data:audio/mp3;base64,${base64}`);

    audio.playsInline = true;

    audio.setAttribute("playsinline", "");

    currentAudio = audio;

    audio.onended = () => resolve();

    audio.onerror = () => reject(new Error("Audio playback failed"));

    audio.play().catch(reject);

  });

}



function formatMatched(data) {

  return ui.log_matched

    .replace("{name}", data.guest_name || "")

    .replace("{table}", data.table ?? "")

    .replace("{table_name}", data.table_name || "");

}



function formatUnknown(transcript) {

  return ui.log_unknown.replace("{transcript!r}", JSON.stringify(transcript));

}



function formatMatchedMulti(data) {

  const names = (data.guests || []).map((g) => g.guest_name).join(", ");

  const first = data.guests[0];

  return ui.log_matched_multi

    .replace("{names}", names)

    .replace("{table}", first?.table ?? data.table ?? "")

    .replace("{table_name}", first?.table_name || data.table_name || "");

}



function logMatchedGuests(data) {

  const guests = data.guests || [];

  if (guests.length > 1) {

    const tables = new Set(guests.map((g) => g.table));

    if (tables.size === 1) {

      appendLog(formatMatchedMulti(data));

    } else {

      for (const guest of guests) {

        appendLog(

          ui.log_matched

            .replace("{name}", guest.guest_name)

            .replace("{table}", guest.table)

            .replace("{table_name}", guest.table_name)

        );

      }

    }

    return;

  }

  if (guests.length === 1) {

    appendLog(formatMatched({ ...data, ...guests[0] }));

    return;

  }

  if (data.guest_name) {

    appendLog(formatMatched(data));

  }

}



function logResult(data, prefix) {

  appendLog(`${prefix}: ${data.transcript || ui.log_empty || "(empty)"}`);

  if (data.status === "matched" || data.status === "partial") {

    logMatchedGuests(data);

    if (data.status === "partial") {

      appendLog(ui.log_partial);

    }

  } else if (data.status === "unknown") {

    appendLog(formatUnknown(data.transcript));

  } else if (data.status !== "test") {

    appendLog(ui.log_unclear);

  }

  appendLog(ui.log_says.replace("{text}", data.spoken_text));

  appendLog("-".repeat(40));

}



async function handleWelcomeResponse(data, prefix) {

  logResult(data, prefix);

  setStatus(ui.status_speaking || "...");

  await playBase64Audio(data.audio_base64);

}



function pauseListening() {

  speechEnabled = false;

  clearTimers();

  if (recognition) {

    try {

      recognition.stop();

    } catch {

      // ignore

    }

  }

}



function resumeListening(keepCapturing = false) {

  if (!recognition || busy) {

    return;

  }

  if (!keepCapturing) {

    speechMode = "idle";

    captureParts = [];

    setStatus(ui.status_wake_listening || ui.status_ready);

  } else if (speechMode === "capturing") {

    setStatus(ui.status_capturing || ui.status_listening);

  }

  speechEnabled = true;

  updateListenUi();

  setStatus(ui.status_wake_listening || ui.status_ready);

  try {

    recognition.start();

  } catch {

    // already running

  }

}



function resetSilenceTimer() {

  if (silenceTimer) {

    clearTimeout(silenceTimer);

  }

  if (speechMode !== "capturing") {

    silenceTimer = null;

    return;

  }

  if (!capturedText()) {

    silenceTimer = null;

    return;

  }

  silenceTimer = setTimeout(() => finishCapture("auto"), SILENCE_MS);

}



function cancelCapturing() {

  clearTimers();

  speechMode = "idle";

  captureParts = [];

  updateListenUi();

  setStatus(ui.status_wake_listening || ui.status_ready);

}



function enterCapturing(initialTranscript) {

  speechMode = "capturing";

  captureParts = [];

  clearTimers();



  const remainder = stripWakePhrase(initialTranscript);

  if (remainder) {

    captureParts.push(remainder);

  }



  updateListenUi();

  setStatus(ui.status_capturing || ui.status_listening);

  resetSilenceTimer();



  emptyCaptureTimer = setTimeout(() => {

    if (speechMode === "capturing" && !capturedText()) {

      cancelCapturing();

      setStatus(ui.status_wake_no_speech);

    }

  }, EMPTY_CAPTURE_MS);

}



async function ensureWakeReplyPool() {

  if (wakeReplyPool && wakeReplyPool.length > 0) {

    return wakeReplyPool;

  }

  if (!wakeReplyPoolPromise) {

    wakeReplyPoolPromise = fetch("/api/wake-reply-pool")

      .then((response) => {

        if (!response.ok) {

          throw new Error("Failed to load wake replies");

        }

        return response.json();

      })

      .then((data) => {

        wakeReplyPool = data.pool || [];

        return wakeReplyPool;

      })

      .catch((error) => {

        wakeReplyPoolPromise = null;

        throw error;

      });

  }

  return wakeReplyPoolPromise;

}



async function playWakeReply() {

  const pool = await ensureWakeReplyPool();

  let item;

  if (pool.length > 0) {

    item = pool[Math.floor(Math.random() * pool.length)];

  } else {

    item = await apiPost("/api/wake-reply", {});

  }

  appendLog(ui.log_says.replace("{text}", item.spoken_text));

  await playBase64Audio(item.audio_base64);

}



async function handleWakePhrase(transcript) {

  if (speechMode !== "idle") {

    return;

  }



  speechMode = "prompting";

  updateListenUi();



  const remainder = stripWakePhrase(transcript);

  pauseListening();



  setStatus(ui.status_wake_reply || ui.status_speaking);

  try {

    await playWakeReply();

  } catch (error) {

    setStatus(ui.status_error);

    appendLog(String(error.message || error));

  }



  enterCapturing(remainder);

  resumeListening(true);

}



function appendCapturePart(transcript) {

  const cleaned = stripWakePhrase(transcript);

  if (!cleaned) {

    return;

  }

  const current = capturedText();

  if (current === cleaned || current.includes(cleaned)) {

    resetSilenceTimer();

    return;

  }

  if (cleaned.includes(current)) {

    captureParts = [cleaned];

  } else if (!current.includes(cleaned)) {

    captureParts.push(cleaned);

  }

  resetSilenceTimer();

}



async function finishCapture(_reason) {

  if (speechMode !== "capturing") {

    return;

  }



  clearTimers();

  const text = capturedText();

  speechMode = "processing";

  updateListenUi();



  if (!text) {

    speechMode = "idle";

    captureParts = [];

    updateListenUi();

    setStatus(ui.status_wake_no_speech);

    resumeListening();

    return;

  }



  pauseListening();

  setBusy(true);

  setStatus(ui.status_processing);

  try {

    const data = await apiPost("/api/welcome", { text });

    await handleWelcomeResponse(data, ui.log_guest_said);

  } catch (error) {

    setStatus(ui.status_error);

    appendLog(String(error.message || error));

  } finally {

    setBusy(false);

    resumeListening();

  }

}



async function welcomeText(text) {

  const trimmed = text.trim();

  if (!trimmed) {

    setStatus(ui.status_type_first);

    return;

  }



  pauseListening();

  setBusy(true);

  setStatus(ui.status_processing);

  try {

    const data = await apiPost("/api/welcome", { text: trimmed });

    guestInput.value = "";

    await handleWelcomeResponse(data, ui.log_typed);

  } catch (error) {

    setStatus(ui.status_error);

    appendLog(String(error.message || error));

  } finally {

    setBusy(false);

    resumeListening();

  }

}



function handleRecognitionResult(event) {

  for (let i = event.resultIndex; i < event.results.length; i += 1) {

    const result = event.results[i];

    const transcript = result[0].transcript.trim();

    if (!transcript) {

      continue;

    }



    if (speechMode === "idle") {

      if (result.isFinal && containsWakePhrase(transcript)) {

        handleWakePhrase(transcript);

      }

      continue;

    }



    if (speechMode === "prompting") {

      continue;

    }



    if (speechMode === "capturing" && result.isFinal) {

      appendCapturePart(transcript);

    }

  }

}



function setupSpeechRecognition() {

  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;

  if (!SpeechRecognition) {

    return false;

  }



  recognition = new SpeechRecognition();

  recognition.lang = ui.speech_language || "mk-MK";

  recognition.continuous = true;

  recognition.interimResults = true;

  recognition.maxAlternatives = 1;



  recognition.onstart = () => {

    if (speechMode === "idle") {

      setStatus(ui.status_wake_listening || ui.status_ready);

    }

  };



  recognition.onresult = handleRecognitionResult;



  recognition.onerror = (event) => {

    if (event.error === "no-speech" || event.error === "aborted") {

      return;

    }

    appendLog(`Speech error: ${event.error}`);

    if (speechMode === "capturing") {

      cancelCapturing();

    }

    if (event.error === "not-allowed") {

      setStatus(ui.status_error);

    }

  };



  recognition.onend = () => {

    if (speechEnabled && !busy && speechMode !== "processing" && speechMode !== "prompting") {

      try {

        recognition.start();

      } catch {

        // ignore restart races

      }

    }

  };



  return true;

}



async function setupMediaRecorderFallback() {

  if (!navigator.mediaDevices?.getUserMedia) {

    return false;

  }



  listenBtn.disabled = false;

  listenBtn.classList.remove("idle");

  listenBtn.textContent = ui.finished_speaking || "Готов сум";

  listenBtn.addEventListener("click", startRecordingFallback);

  setStatus(ui.status_error);

  appendLog("Wake phrase needs Chrome. Tap the button after you speak, or type names below.");

  return true;

}



async function startRecordingFallback() {

  if (busy) {

    return;

  }



  try {

    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });

    mediaChunks = [];

    mediaRecorder = new MediaRecorder(stream);

    mediaRecorder.ondataavailable = (e) => {

      if (e.data.size > 0) {

        mediaChunks.push(e.data);

      }

    };

    mediaRecorder.onstop = async () => {

      stream.getTracks().forEach((track) => track.stop());

      const blob = new Blob(mediaChunks, { type: mediaRecorder.mimeType || "audio/webm" });

      await uploadAudio(blob);

    };

    mediaRecorder.start();

    listenBtn.classList.add("listening");

    setStatus(ui.status_capturing || ui.listening);



    setTimeout(() => {

      if (mediaRecorder && mediaRecorder.state !== "inactive") {

        mediaRecorder.stop();

        listenBtn.classList.remove("listening");

      }

    }, 8000);

  } catch (error) {

    setStatus(ui.status_error);

    appendLog(String(error.message || error));

  }

}



async function uploadAudio(blob) {

  pauseListening();

  setBusy(true);

  setStatus(ui.status_processing);

  try {

    const form = new FormData();

    form.append("audio", blob, "speech.wav");

    const data = await apiPost("/api/welcome/audio", form);

    await handleWelcomeResponse(data, ui.log_guest_said);

  } catch (error) {

    setStatus(ui.status_error);

    appendLog(String(error.message || error));

  } finally {

    setBusy(false);

    resumeListening();

  }

}



function startWakeWordListening() {

  if (!recognition) {

    return;

  }

  speechEnabled = true;

  speechMode = "idle";

  captureParts = [];

  updateListenUi();

  setStatus(ui.status_wake_listening || ui.status_ready);

  try {

    recognition.start();

  } catch (error) {

    setStatus(ui.status_error);

    appendLog(String(error.message || error));

  }

}



function bindEvents() {

  welcomeBtn.addEventListener("click", () => welcomeText(guestInput.value));

  guestInput.addEventListener("keydown", (event) => {

    if (event.key === "Enter") {

      welcomeText(guestInput.value);

    }

  });



  listenBtn.addEventListener("click", () => {

    if (speechMode === "capturing" && !busy) {

      finishCapture("manual");

    }

  });



  reloadBtn.addEventListener("click", async () => {

    pauseListening();

    setBusy(true);

    try {

      const data = await apiPost("/api/reload-config", {});

      applyUi(data.ui);

      appendLog(ui.log_reloaded || "Config reloaded");

      setStatus(ui.status_config_reloaded);

    } catch (error) {

      setStatus(ui.status_error);

      appendLog(String(error.message || error));

    } finally {

      setBusy(false);

      resumeListening();

    }

  });



  testBtn.addEventListener("click", async () => {

    pauseListening();

    setBusy(true);

    setStatus(ui.status_testing_speakers);

    try {

      const data = await apiPost("/api/test-audio", {});

      await playBase64Audio(data.audio_base64);

      appendLog(ui.log_says.replace("{text}", data.spoken_text));

      setStatus(ui.status_speaker_test_done || ui.status_ready);

    } catch (error) {

      setStatus(ui.status_error);

      appendLog(String(error.message || error));

    } finally {

      setBusy(false);

      resumeListening();

    }

  });



  if (setupSpeechRecognition()) {

    startWakeWordListening();

  } else {

    setupMediaRecorderFallback();

  }

}



async function init() {

  const response = await fetch("/api/ui");

  applyUi(await response.json());

  bindEvents();

  ensureWakeReplyPool().catch(() => {

    // loaded on first wake phrase if preload fails

  });

}



init().catch((error) => {

  setStatus("Failed to load app");

  appendLog(String(error.message || error));

});


