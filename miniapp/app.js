"use strict";

const webApp = window.Telegram?.WebApp;
const $ = (id) => document.getElementById(id);
const hours = $("hours");
const minutes = $("minutes");
const sound = $("sound");
const bell = $("bell");
const MAX_MINUTES = 240;
const steppers = [...document.querySelectorAll("[data-step]")];
const presets = [...document.querySelectorAll("[data-minutes]")];
let timer = null;
let offset = 0;
let busy = false;
let ready = false;
let lastChime = null;
let lastPoll = 0;
let soundEnabled = true;
let audioContext;
let audioBuffer;
let bellBlocked = false;
try { soundEnabled = localStorage.getItem("timer-sound") !== "off"; } catch {}

const bellData = fetch("/bell.mp3").then((response) => response.arrayBuffer()).catch(() => null);
function enableAudio() {
  if (!soundEnabled) return;
  try {
    const AudioEngine = window.AudioContext || window.webkitAudioContext;
    audioContext ??= new AudioEngine();
    audioContext.resume().then(updateSound).catch(() => {});
    if (!audioBuffer) {
      bellData.then(async (data) => {
        if (data) audioBuffer = await audioContext.decodeAudioData(data.slice(0));
      }).catch(() => {});
    }
  } catch {}
}
function playBell() {
  if (!soundEnabled) return;
  if (audioContext?.state === "running" && audioBuffer) {
    const source = audioContext.createBufferSource();
    source.buffer = audioBuffer;
    source.connect(audioContext.destination);
    source.start();
    bellBlocked = false;
    updateSound();
    return;
  }
  bell.currentTime = 0;
  bell.play().then(() => {
    bellBlocked = false;
    updateSound();
  }).catch(() => {
    bellBlocked = true;
    updateSound();
  });
}
function updateSound() {
  const running = timer?.status === "running" && remaining() > 0;
  if (soundEnabled && bellBlocked) {
    sound.textContent = "Проиграть сигнал";
  } else if (soundEnabled && running && audioContext?.state !== "running") {
    sound.textContent = "Активировать звук";
  } else {
    sound.textContent = soundEnabled ? "Звук включён" : "Звук выключен";
  }
  sound.setAttribute("aria-pressed", String(soundEnabled));
}
function duration() {
  return Number(hours.value) * 60 + Number(minutes.value);
}
function isValidDuration() {
  return hours.validity.valid && minutes.validity.valid && duration() >= 1 && duration() <= MAX_MINUTES;
}
function updateDuration() {
  minutes.max = Number(hours.value) === 4 ? "0" : "59";
  $("start").disabled = !ready || busy || !isValidDuration();
  for (const button of steppers) {
    const field = $(button.dataset.field);
    const next = Number(field.value) + Number(button.dataset.step);
    button.disabled = next < Number(field.min) || next > Number(field.max);
  }
  for (const preset of presets) {
    preset.setAttribute("aria-pressed", String(Number(preset.dataset.minutes) === duration()));
  }
}
function updateSelection() {
  updateDuration();
  const valid = isValidDuration();
  status(valid ? "" : "Выбери от 1 минуты до 4 часов.", !valid);
}
function status(text, error = false) {
  if ($("status").textContent !== text) $("status").textContent = text;
  $("status").toggleAttribute("data-error", error);
}
async function request(route, body = {}) {
  const response = await fetch("/api/" + route, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ initData: webApp.initData, ...body }),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error);
  offset = result.now - Date.now();
  return result.timer;
}
function remaining() {
  return Math.max(0, timer.endsAt - (Date.now() + offset));
}
function timeLabel(ms) {
  const seconds = Math.ceil(ms / 1000);
  const values = [Math.floor(seconds / 60) % 60, seconds % 60].map((value) => String(value).padStart(2, "0"));
  if (seconds >= 3600) values.unshift(String(Math.floor(seconds / 3600)));
  return values.join(":");
}
function draw() {
  const running = timer?.status === "running";
  const completed = timer?.status === "completed";
  const left = running ? remaining() : 0;
  $("duration").hidden = $("presets").hidden = $("start").hidden = running || completed;
  $("countdown").hidden = !running && !completed;
  $("cancel").hidden = !running || left === 0;
  $("cancel").disabled = busy;
  $("again").hidden = !completed;
  $("clock").textContent = timeLabel(left);
  $("dial-label").textContent = completed ? "завершено" : "осталось";
  const progress = completed ? 100 : running ? 100 * (1 - left / (timer.minutes * 60000)) : 0;
  $("dial").style.setProperty("--progress", Math.min(100, Math.max(0, progress)) + "%");
  if (completed) status("Медитация завершена. Бот добавит время и опубликует сообщение в обоих чатах.");
  else if (running && left === 0) status("Сохраняем практику…");
  else if (running && !busy && !$("status").hasAttribute("data-error")) status("Время добавится после завершения таймера.");
  updateDuration();
  updateSound();
}
function chimeIfDue() {
  if (busy || timer?.status !== "running" || remaining() || lastChime === timer.id) return;
  lastChime = timer.id;
  playBell();
}
function adoptTimer(next) {
  if (next?.status === "completed" && next.id === timer?.id && lastChime !== next.id) {
    lastChime = next.id;
    playBell();
  }
  timer = next;
}
async function sync() {
  if (busy || !webApp?.initData) return;
  busy = true;
  try {
    adoptTimer(await request("timer"));
    ready = true;
    if (!timer || timer.status === "cancelled") status("");
  } catch (error) {
    status(error.message || "Не удалось связаться с ботом.", true);
  } finally {
    busy = false;
    draw();
  }
}
for (const button of steppers) {
  button.addEventListener("click", () => {
    const field = $(button.dataset.field);
    field.value = Number(field.value) + Number(button.dataset.step);
    if (Number(hours.value) === 4) minutes.value = 0;
    updateSelection();
  });
}
for (const preset of presets) {
  preset.addEventListener("click", () => {
    hours.value = 0;
    minutes.value = preset.dataset.minutes;
    updateSelection();
  });
}
$("duration").addEventListener("input", updateSelection);
$("duration").addEventListener("submit", async (event) => {
  event.preventDefault();
  if ($("start").disabled) return;
  bellBlocked = false;
  enableAudio();
  busy = true;
  status("Запускаем таймер…");
  draw();
  try {
    timer = await request("start", { minutes: duration() });
    status("");
  } catch (error) {
    status(error.message || "Не удалось запустить таймер.", true);
  } finally {
    busy = false;
    draw();
    if (timer?.status === "running" && !$("cancel").hidden) $("cancel").focus();
  }
});
$("cancel").addEventListener("click", async () => {
  if (busy || !remaining()) return;
  busy = true;
  draw();
  try {
    adoptTimer(await request("cancel", { id: timer.id }));
    status(timer?.status === "cancelled" ? "Таймер отменён." : "Время уже истекло.");
  } catch (error) {
    status(error.message || "Не удалось отменить таймер.", true);
  } finally {
    busy = false;
    draw();
    if (timer?.status === "cancelled") $("start").focus();
  }
});
$("again").addEventListener("click", () => {
  timer = null;
  bellBlocked = false;
  status("");
  draw();
  hours.focus();
});
sound.addEventListener("click", () => {
  if (soundEnabled && bellBlocked) {
    playBell();
    return;
  }
  if (soundEnabled && timer?.status === "running" && remaining() > 0 && audioContext?.state !== "running") {
    enableAudio();
    return;
  }
  soundEnabled = !soundEnabled;
  try { localStorage.setItem("timer-sound", soundEnabled ? "on" : "off"); } catch {}
  enableAudio();
  updateSound();
});
document.addEventListener("visibilitychange", () => {
  if (!document.hidden && (!ready || timer?.status === "running")) sync();
});
updateSound();
if (webApp?.initData) {
  webApp.ready();
  webApp.expand();
  sync();
} else {
  status("Открой таймер через команду /timer в Telegram.", true);
}
setInterval(() => {
  chimeIfDue();
  if ((!ready || (timer?.status === "running" && !remaining())) && Date.now() - lastPoll > 3000) {
    lastPoll = Date.now();
    sync();
  }
  if (timer?.status === "running") draw();
}, 250);
