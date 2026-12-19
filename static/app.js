"use strict";
const $ = (sel) => document.querySelector(sel);
const app = $("#app");
const esc = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const icon = (name, size = 19) =>
  `<svg aria-hidden="true" class="icon" width="${size}" height="${size}"><use href="/static/icons.svg#${name}"/></svg>`;
const mira = '<img class="mira" src="/static/mira.svg" alt="">';
const levels = ["", "Beginner", "Intermediate", "Advanced"];
const pages = [
  ["practice", "clapperboard", "Practice"],
  ["coach", "messages-square", "My coach"],
  ["words", "bookmark", "Wordbook"],
  ["progress", "chart-no-axes-column", "Progress"],
];
let playerAudio, utterance;
let state,
  current,
  result,
  timer,
  capture,
  epoch = 0,
  filter = "All",
  speaking,
  wordFilter = "All",
  busy = false;
const scene = (id) => state.scenes.find((s) => s.id === id);
const labelMode = () => (state.profile.remote && state.ai ? "AI" : "Guided");
const csrf = $("input[name=csrfmiddlewaretoken]").value;
function notify(text) {
  clearTimeout(timer);
  const el = $("#status");
  el.textContent = text;
  el.hidden = false;
  timer = setTimeout(() => (el.hidden = true), 5800);
}
async function api(path, method = "GET", data) {
  const form = data instanceof FormData;
  const res = await fetch("/api/" + path + "/", {
    method,
    headers: {
      "X-CSRFToken": csrf,
      ...(form ? {} : { "Content-Type": "application/json" }),
    },
    body: form ? data : JSON.stringify(data),
    cache: "no-store",
  });
  if (res.status === 204) return;
  if (res.status === 403) {
    location.assign("/login/");
    throw Error("Please sign in again.");
  }
  let json;
  try {
    json = await res.json();
  } catch {
    throw Error("Could not reach the studio. Please try again.");
  }
  if (!res.ok)
    throw Error(
      json.detail || Object.values(json).flat()[0] || "Please try again.",
    );
  return json;
}
const listen = (text) =>
  `<button type="button" class="listen smallbtn" data-say="${esc(text)}" title="Listen" aria-label="Listen to this text">${icon("volume-2", 18)}</button>`;
function quiet() {
  utterance = null;
  playerAudio?.pause();
  playerAudio = null;
  window.speechSynthesis?.cancel();
  if (speaking) {
    speaking.classList.remove("active");
    speaking = null;
  }
}
function backupSpeech(text, btn) {
  const clip = state.scenes.find((s) => s.prompt === text);
  if (!clip) {
    if (btn)
      notify(
        "No voice was found. Enable English text-to-speech on your device.",
      );
    return;
  }
  const audio = new Audio("/static/films/" + clip.id + ".mp3");
  playerAudio = audio;
  audio.playbackRate = Number(state.profile.speed);
  speaking = btn;
  btn?.classList.add("active");
  audio.onended = () => {
    if (playerAudio === audio) quiet();
  };
  audio.play().catch(() => {
    if (playerAudio === audio) {
      quiet();
      notify("Select the speaker button to hear the prompt.");
    }
  });
}
function say(text, btn) {
  const stop = btn && btn === speaking;
  quiet();
  if (stop) return;
  if (!("speechSynthesis" in window)) {
    backupSpeech(text, btn);
    return;
  }
  $("video")?.pause();
  const s = new SpeechSynthesisUtterance(text);
  s.lang = "en-US";
  s.rate = Number(state.profile.speed);
  const voices = speechSynthesis
    .getVoices()
    .filter((v) => v.lang.toLowerCase().startsWith("en"));
  s.voice =
    voices.find((v) =>
      /zira|samantha|female|google us english/i.test(v.name),
    ) ||
    voices[0] ||
    null;
  speaking = btn;
  btn?.classList.add("active");
  utterance = s;
  s.onend = s.onerror = (e) => {
    if (utterance !== s) return;
    if (speaking === btn) {
      speaking = null;
      btn?.classList.remove("active");
    }
    if (e.error && !["interrupted", "canceled"].includes(e.error))
      backupSpeech(text, btn);
  };
  speechSynthesis.speak(s);
}
function autoSpeak(text) {
  if (state.profile.voice) say(text);
}
function chrome(page) {
  const p = state.profile;
  $("nav").innerHTML = pages
    .map(
      ([id, ic, title]) =>
        `<a href="#${id}" ${page === id ? 'aria-current="page"' : ""}>${icon(ic)}${title}</a>`,
    )
    .join("");
  $("#person").innerHTML =
    `<span class="avatar">${esc(p.name.trim().slice(0, 1).toUpperCase())}</span><span class="person-name">${esc(p.name)}</span>${icon("chevron-down", 16)}`;
}
function closeMenu() {
  $("#menu").hidden = true;
  $("#person").setAttribute("aria-expanded", "false");
}
$("#person").onclick = () => {
  const menu = $("#menu");
  menu.hidden = !menu.hidden;
  $("#person").setAttribute("aria-expanded", String(!menu.hidden));
};
document.addEventListener("click", (e) => {
  if (!e.target.closest("#person")) closeMenu();
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    closeMenu();
    quiet();
    if (capture) capture.stop(true);
  }
});
function greeting() {
  const n = state.history.filter((i) => i.date === state.today).length;
  return `<div class="intro"><div><h1>Hello, ${esc(state.profile.name)}<span class="accent">.</span></h1><p>Watch a short scene and describe it in your own words.</p></div>
  <div class="today"><svg width="40" height="40" viewBox="0 0 40 40"><circle cx="20" cy="20" r="17" fill="none" stroke="#e6e3f4" stroke-width="4"/><circle cx="20" cy="20" r="17" fill="none" stroke="#6642ec" stroke-width="4" stroke-linecap="round" stroke-dasharray="${107 * Math.min(1, n / 3)} 108" transform="rotate(-90 20 20)"/><path d="M14 20l4 4 8-9" fill="none" stroke="#6249d5" stroke-width="2.4" stroke-linecap="round"/></svg>
  <div><b>Daily goal</b><small>${n} / 3 retellings</small></div></div></div>`;
}
const chip = (s) =>
  `<span class="difficulty lvl${s.level}">${levels[s.level]}</span>`;
function library() {
  const scenes = state.scenes.filter(
    (s) => s.id !== current.id && (filter === "All" || s.category === filter),
  );
  return (
    scenes
      .map(
        (
          s,
        ) => `<a class="tile" href="#practice/${s.id}"><div class="still"><img alt="" src="/static/films/${s.id}.webp"><span class="time">0:30</span>${state.history.some((a) => a.scene === s.id) ? '<span class="done">' + icon("circle-check", 16) + " Practised</span>" : ""}</div>
  <div class="tile-title">${esc(s.title)} ${icon("arrow-right", 17)}</div><div class="row muted">${chip(s)}<span class="dot"></span>${s.category}</div></a>`,
      )
      .join("") || "<p>Choose another category to see more scenes.</p>"
  );
}
function compose(isChat = false) {
  return `<form class="composer ${isChat ? "chat-form" : ""}" id="response">
  <div id="typing" ${isChat ? "" : "hidden"}><textarea aria-label="${isChat ? "Message Mira" : "Your answer"}" maxlength="${isChat ? 1000 : 1800}" rows="${isChat ? 2 : 4}" id="draft" placeholder="${isChat ? "Ask Mira or try a sentence…" : "I noticed that…"}"></textarea></div>
  <div class="controls">
  <button type="button" id="mic" class="${isChat ? "secondary" : "primary wide"}" aria-label="Start recording">${icon("mic")}${isChat ? "" : "Record answer"}</button>
  <button type="submit" id="send" class="primary" ${isChat ? "" : "hidden"}>${isChat ? "Send" : "Get feedback"} ${icon(isChat ? "arrow-up" : "arrow-right", 18)}</button></div>
  ${isChat ? "" : '<button type="button" id="type" class="plain">' + icon("keyboard", 18) + " Type instead</button>"}
  <div id="recstatus" role="status"></div></form>`;
}
function practice(id) {
  current = scene(id) || scene(state.suggested);
  const s = current;
  filter = "All";
  result = null;
  app.innerHTML =
    greeting() +
    `
  <section class="stage"><div class="player">
  <video id="film" playsinline preload="metadata" poster="/static/films/${s.id}.webp" aria-label="${esc(s.title)}">
  <source src="/static/films/${s.id}.mp4" type="video/mp4"><track kind="captions" src="/static/films/${s.id}.vtt" srclang="en" label="English" default></video>
  <button class="cover" id="play" aria-label="Play ${esc(s.title)}"><span class="scene-tag">${s.id === state.suggested ? "Recommended" : s.category}</span>
  <span class="time">${icon("clock-3", 15)} 0:30</span>
  <span class="play">${icon("play", 29)}</span>
  <span class="hero-meta"><strong>${esc(s.title)}</strong><span class="row">${levels[s.level]} <span class="dot"></span> ${esc(s.category)}</span></span></button>
  </div>
  <aside class="guide"><div class="coach-head">${mira}<div><strong>Mira</strong><small>Your English coach</small></div>${listen(s.prompt)}</div>
  <div class="question"><div class="eyebrow">Your prompt</div><h2>${esc(s.prompt)}</h2></div>
  ${compose()}</aside></section>
  <div class="extras"><details><summary>${icon("align-left", 16)} Scene transcript ${icon("chevron-down", 15)}</summary><div class="transcript">${s.dialogue.map((d, i) => `<p><button data-seek="${5 * i}">0:${String(5 * i).padStart(2, "0")}</button> ${esc(d)}</p>`).join("")}</div></details>
  <button class="plain" id="auto">${icon(state.profile.voice ? "volume-2" : "volume-x", 17)} Voice ${state.profile.voice ? "on" : "off"}</button></div>
  <section><div class="section-title"><h2>More scenes</h2><div class="filters">${["All", ...new Set(state.scenes.filter((item) => item.id !== s.id).map((item) => item.category))].map((f) => `<button data-filter="${f}" class="${filter === f ? "selected" : ""}">${f}</button>`).join("")}</div></div>
  <div class="tiles" id="tiles">${library()}</div></section>
  <p class="privacy">${state.whisper ? "Server dictation uses local Whisper." : "Browser dictation may send audio to your browser’s speech provider."} Review your transcript before sending. <a href="#settings">Voice settings</a></p>`;
  const v = $("#film");
  v.onplay = () => {
    quiet();
    if (capture) capture.stop(true);
    $("#play").hidden = true;
    v.controls = true;
  };
  v.onended = () => {
    v.controls = false;
    $("#play").hidden = false;
    $("#play .play").innerHTML = icon("rotate-ccw", 26);
    autoSpeak(s.prompt);
  };
  $("#play").onclick = () =>
    v
      .play()
      .catch(() =>
        notify("Video unavailable. Open the transcript below to practise."),
      );
  $("#type").onclick = () => showDraft();
  $("#auto").onclick = async () => {
    try {
      quiet();
      state = await api("me", "PUT", {
        ...state.profile,
        voice: !state.profile.voice,
      });
      $("#auto").innerHTML =
        icon(state.profile.voice ? "volume-2" : "volume-x", 17) +
        " Voice " +
        (state.profile.voice ? "on" : "off");
    } catch (e) {
      notify(e.message);
    }
  };
  setupComposer(false);
}
function showDraft(focus = true) {
  $("#typing").hidden = false;
  $("#send").hidden = false;
  if ($("#type")) {
    $("#type").hidden = true;
    $("#mic").className = "secondary";
    $("#mic").innerHTML = icon("mic");
    $(".guide").classList.add("editing");
  }
  if (focus) $("#draft").focus();
}
function micStatus(text) {
  if ($("#recstatus")) $("#recstatus").textContent = text;
}
async function record() {
  if (capture) {
    capture.stop(false);
    return;
  }
  const page = epoch,
    draft = $("#draft"),
    mic = $("#mic"),
    original = draft.value.trim();
  quiet();
  $("video")?.pause();
  showDraft(false);
  let last = "",
    stream,
    limit,
    aborted = false;
  const finish = (message) => {
    clearTimeout(limit);
    stream?.getTracks().forEach((t) => t.stop());
    if (page !== epoch || aborted) return;
    capture = null;
    draft.readOnly = false;
    mic.disabled = false;
    $("#send").disabled = false;
    mic.setAttribute("aria-label", "Start recording");
    mic.classList.remove("live");
    mic.innerHTML = icon("mic");
    micStatus(message);
    draft.focus();
  };
  const update = (text) => {
    if (!aborted && epoch === page) {
      last = text;
      draft.value = [original, text]
        .filter(Boolean)
        .join(" ")
        .slice(0, draft.maxLength);
    }
  };
  const start = (stop) => {
    capture = {
      stop: (cancel) => {
        clearTimeout(limit);
        if (cancel) aborted = true;
        stop();
        if (cancel) {
          capture = null;
          aborted = false;
          draft.value = original;
          finish("Recording cancelled.");
          aborted = true;
        }
      },
    };
    draft.readOnly = true;
    $("#send").disabled = true;
    mic.disabled = false;
    mic.classList.add("live");
    mic.setAttribute("aria-label", "Stop recording");
    mic.innerHTML = icon("square", 15) + " Stop";
    micStatus("Listening… Speak in English, then press Stop.");
    limit = setTimeout(() => {
      if (page === epoch && capture) capture.stop(false);
    }, 85000);
  };
  try {
    if (
      state.whisper &&
      navigator.mediaDevices &&
      window.MediaRecorder?.isTypeSupported("audio/webm;codecs=opus")
    ) {
      mic.disabled = true;
      micStatus("Allow microphone access to begin.");
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (epoch !== page) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      const r = new MediaRecorder(stream, {
          mimeType: "audio/webm;codecs=opus",
        }),
        chunks = [];
      r.ondataavailable = (e) => chunks.push(e.data);
      r.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        if (aborted || page !== epoch) return;
        micStatus("Transcribing your recording…");
        mic.disabled = true;
        try {
          const data = new FormData();
          data.append(
            "audio",
            new Blob(chunks, { type: "audio/webm" }),
            "answer.webm",
          );
          const answer = await api("transcribe", "POST", data);
          update(answer.text);
          finish("Check your transcript before sending.");
        } catch (e) {
          finish(e.message);
        }
      };
      r.start();
      start(() => {
        if (r.state !== "inactive") r.stop();
      });
      return;
    }
    if (state.whisper) {
      finish(
        "This browser cannot record WebM. Type your answer or try Chrome.",
      );
      return;
    }
    const Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Rec) {
      finish(
        "No browser dictation found. Type here or use Chrome with microphone permission.",
      );
      return;
    }
    const r = new Rec();
    r.lang = "en-US";
    r.interimResults = true;
    r.continuous = true;
    let error = "";
    r.onresult = (e) =>
      update(
        Array.from(e.results)
          .map((i) => i[0].transcript.trim())
          .join(" "),
      );
    r.onerror = (e) => {
      error =
        {
          "not-allowed": "Allow microphone access or type your answer.",
          network: "Speech service is offline. You can still type.",
          "no-speech": "No speech detected. Try again or type.",
        }[e.error] || "Dictation stopped. You can type instead.";
    };
    r.onend = () =>
      finish(
        error ||
          (last
            ? "Check your transcript before sending."
            : "No speech detected. Try again or type."),
      );
    r.start();
    start(() => r.stop());
  } catch {
    finish(
      "Couldn’t start dictation. Check microphone permission or type instead.",
    );
  }
}
function setupComposer(isChat) {
  $("#mic").onclick = record;
  $("#response").onsubmit = async (e) => {
    e.preventDefault();
    if (capture || busy) return;
    const draft = $("#draft"),
      text = draft.value.trim(),
      page = epoch;
    if (text.length < (isChat ? 1 : 3)) {
      micStatus("Add a few words first.");
      draft.focus();
      return;
    }
    quiet();
    $("video")?.pause();
    busy = true;
    const submit = $("#send");
    submit.disabled = true;
    $("#mic").disabled = true;
    draft.readOnly = true;
    micStatus(isChat ? "Mira is replying…" : "Reviewing your description…");
    try {
      if (isChat) {
        const turn = await api("coach", "POST", {
          question: text,
          attempt: result?.id ?? null,
        });
        if (page !== epoch) return;
        (result?.chat || state.chat).push(turn);
        $("#conversation").insertAdjacentHTML("beforeend", turnHTML(turn));
        draft.value = "";
        micStatus("");
        recentChat();
        autoSpeak(turn.answer);
      } else {
        const a = await api("attempts", "POST", { scene: current.id, text });
        if (page !== epoch) return;
        result = a;
        location.hash = "feedback/" + a.id;
      }
    } catch (e) {
      if (page === epoch) micStatus(e.message);
    } finally {
      busy = false;
      submit.disabled = false;
      draft.readOnly = false;
      if (page === epoch) $("#mic").disabled = false;
    }
  };
  if (isChat)
    $("#draft").onkeydown = (e) => {
      if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
        e.preventDefault();
        $("#response").requestSubmit();
      }
    };
}
function title(text, sub) {
  return `<div class="intro"><div><h1>${esc(text)}</h1><p>${esc(sub)}</p></div></div>`;
}
function wordCard(w, index, practiceMode) {
  const saved = state.words.find((item) => item.term === w.term);
  return `<article class="word card"><div class="row between"><span class="register">${esc(w.register)}</span>
  ${practiceMode ? `<button class="smallbtn ${saved ? "saved" : ""}" aria-label="${saved ? "Remove" : "Save"} ${esc(w.term)}" title="${saved ? "Unsave" : "Save"}" data-bookmark="${index}">${icon(saved ? "bookmark-check" : "bookmark")}</button>` : `<button class="smallbtn" aria-label="Remove ${esc(w.term)}" data-remove="${w.id}">${icon("trash-2", 17)}</button>`}</div>
  <h3>${esc(w.term)} ${listen(w.term + ". " + w.example)}</h3>
  ${practiceMode && w.cue ? `<small>From “${esc(w.cue)}”</small>` : ""}
  <p>${esc(w.meaning)}</p><blockquote>“${esc(w.example)}”</blockquote>
  ${practiceMode ? "" : `<button class="plain" data-review="${w.id}">${icon(w.learned ? "rotate-ccw" : "circle-check", 17)}${w.learned ? "Practise again" : "Mark as learned"}</button>`}</article>`;
}
function feedback() {
  current = scene(result.scene);
  const f = result.feedback;
  app.innerHTML = `<div class="intro"><div><a class="back" href="#practice/${current.id}">${icon("arrow-left", 16)} ${esc(current.title)}</a><h1>Your feedback</h1></div><a class="secondary" href="#practice/${current.id}">${icon("rotate-ccw")} Try again</a></div>
  <section class="two">
  <div class="card detail">
  <div class="row">${mira}<div><h3>Mira’s notes</h3><small>${modeText(f.engine)}</small></div>${listen(f.tip)}</div><p>${esc(f.tip)}</p>
  <h4>Scene details · ${f.hits} of 3 cues found</h4>
  ${f.facts.map((d) => `<div class="row fact ${d.found ? "found" : ""}">${icon(d.found ? "circle-check" : "circle-help", 17)}${esc(d.detail)}</div>`).join("")}
  <small>Keyword matches can miss paraphrases or misunderstand a negative.</small></div>
  <div class="card detail"><h3>Your retelling</h3><p>“${esc(result.text)}”</p>
  <h4>${f.engine === "AI" ? "Suggested phrasing" : "After a grammar check"} ${listen(f.version)}</h4><p>${esc(f.version)}</p>
  ${f.edits.map((e) => `<div class="edit"><b>${esc(e.before)} → ${esc(e.after)}</b><small>${esc(e.why)}</small></div>`).join("") || "<small>No specific edits flagged. This isn’t a full grammar assessment.</small>"}
  <details><summary>Example retelling ${icon("chevron-down", 15)}</summary><p>${esc(f.sample)} ${listen(f.sample)}</p></details></div></section>
  <div class="section-title"><h2>Expressions to try</h2><a href="#words">Wordbook ${icon("arrow-right", 16)}</a></div>
  <div class="word-grid" id="suggestions">${f.words.map((w, i) => wordCard(w, i, true)).join("")}</div>
  <div class="section-title"><h2>Keep the conversation going</h2></div>
  ${chatPanel(f.follow, result.chat)}
  <div class="section-title"><a class="secondary" href="#practice/${current.id}">Replay scene</a><a class="primary" href="#practice">Next practice ${icon("arrow-right")}</a></div>`;
  setupComposer(true);
  recentChat();
}
function modeText(engine) {
  return engine === "AI"
    ? "AI coach"
    : labelMode() === "AI"
      ? "Guided response · AI unavailable"
      : "Guided coach";
}
function coachLine(text, mode) {
  return `<div class="line">${mira}<div class="chat-bubble">${esc(text)} ${listen(text)}<small>${esc(modeText(mode))}</small></div></div>`;
}
function turnHTML(t) {
  return (
    `<div class="line mine"><div class="chat-bubble">${esc(t.question)}</div></div>` +
    coachLine(t.answer, t.engine)
  );
}
function chatPanel(initial, turns) {
  return `<section class="card chatbox"><div id="conversation" aria-live="polite">${coachLine(initial, result?.feedback.engine || labelMode())}${turns.map(turnHTML).join("")}</div>
  <div class="chips">${["Show me a sample answer", "Quiz me", "Teach me an expression"].map((s) => `<button data-ask="${s}">${s}</button>`).join("")}</div>
  ${compose(true)}</section>`;
}
function recentChat() {
  const el = $("#conversation");
  el.scrollTop = el.scrollHeight;
}
function chat() {
  result = null;
  const last = state.history[0],
    next = scene(state.suggested);
  const intro = `Hi, ${state.profile.name}! ${last ? "Your last scene was “" + scene(last.scene).title + "”. Let’s try another version." : "Let’s practise with “" + next.title + "”."} ${scene(last?.scene || next.id).prompt}`;
  app.innerHTML =
    title(
      "My coach",
      labelMode() === "AI"
        ? "Speak or type for a conversation with Mira."
        : "Practise a scene, ask for examples or review your saved words.",
    ) +
    `<section class="coach-layout">${chatPanel(intro, state.chat)}
  <div class="side"><div class="card focus">${mira}<h3>Mira</h3><p>${levels[state.level]} · ${esc(state.profile.goal)}</p><small>${labelMode() === "Guided" ? "Guided mode uses lesson rules and examples. Free-form AI chat is optional." : "AI enabled. Replies may contain mistakes."}</small><a href="#settings">Coach settings ${icon("settings", 16)}</a></div>
  <a class="tile" href="#practice/${next.id}"><div class="still"><img src="/static/films/${next.id}.webp" alt=""><span class="time">0:30</span></div><div class="tile-title">${esc(next.title)} ${icon("arrow-right")}</div></a></div></section>`;
  setupComposer(true);
  recentChat();
}
function words() {
  const list = state.words.filter(
    (w) =>
      wordFilter === "All" ||
      (w.learned ? "Learned" : "Learning") === wordFilter,
  );
  app.innerHTML =
    title(
      "Wordbook",
      "Revisit your saved expressions and listen to them in context.",
    ) +
    `<div class="section-title"><div class="filters">${["All", "Learning", "Learned"].map((f) => `<button data-words="${f}" class="${wordFilter === f ? "selected" : ""}">${f}</button>`).join("")}</div>
  ${state.words.length ? '<a href="#coach">Practise with Mira ' + icon("arrow-right", 16) + "</a>" : ""}</div>
  <div class="word-grid">${list.map((w, i) => wordCard(w, i, false)).join("")}</div>` +
    (list.length
      ? ""
      : empty(
          "No expressions here yet",
          "Choose the bookmark on a feedback card to save a phrase.",
        ));
}
function empty(heading, copy) {
  return `<div class="empty card">${mira}<h2>${heading}</h2><p>${copy}</p><a class="primary" href="#practice">Practise a scene ${icon("arrow-right")}</a></div>`;
}
function progress() {
  const h = state.history;
  const metrics = [
    [state.total, "Retellings"],
    [new Set(h.map((a) => a.scene)).size + " / 5", "Scenes practised"],
    [state.words.length, "Saved expressions"],
    [state.words.filter((w) => w.learned).length, "Learned expressions"],
  ];
  app.innerHTML =
    title(
      "Progress",
      "Reopen a retelling to continue its conversation with Mira.",
    ) +
    `<div class="tiles">${metrics.map(([n, l]) => `<div class="card metric"><b>${n}</b><small>${l}</small></div>`).join("")}</div>
  <div class="section-title"><h2>Recent practice</h2></div>` +
    (h.length
      ? `<div class="card history">${h.map((a) => `<div class="history-item"><a href="#feedback/${a.id}"><img alt="" src="/static/films/${a.scene}.webp"><div><b>${esc(scene(a.scene).title)}</b><small>${esc(a.time)} · ${a.hits}/3 cues</small></div>${icon("arrow-right")}</a><button data-delete="${a.id}" class="smallbtn" aria-label="Delete retelling">${icon("trash-2", 17)}</button></div>`).join("")}</div><p class="privacy">Scene count and recent activity use your latest 100 retellings.</p>`
      : empty(
          "Ready for your first scene?",
          "Submit a retelling to start your practice history.",
        ));
}
function preferences() {
  const p = state.profile;
  const select = (name, label, choices) =>
    `<div class="field"><label for="${name}">${label}</label><select id="${name}" name="${name}">${choices.map(([value, title]) => `<option value="${value}" ${value === p[name] ? "selected" : ""}>${title}</option>`).join("")}</select></div>`;
  app.innerHTML =
    title("Preferences", "Choose how Mira supports your English practice.") +
    `<section class="two"><form class="card detail settings" id="prefs">
    <h3>Personalise your coach</h3><div class="field"><label for="name">First name</label><input id="name" name="name" required maxlength="40" value="${esc(p.name)}"></div>
    ${select("level", "Starting level", [
      [1, "Beginner"],
      [2, "Intermediate"],
      [3, "Advanced"],
    ])}
    ${select("goal", "Focus", [
      ["Everyday", "Everyday conversation"],
      ["Work", "Work and interviews"],
      ["Travel", "Travel"],
    ])}
    ${select("speed", "Speaking speed", [
      [0.8, "Slow"],
      [1, "Normal"],
      [1.2, "Fast"],
    ])}
    <label><input type="checkbox" name="voice" ${p.voice ? "checked" : ""}> Speak prompts and feedback aloud</label>
    <label><input type="checkbox" name="remote" ${p.remote ? "checked" : ""} ${state.ai ? "" : "disabled"}> Use the configured AI model</label>
    <small>${state.ai ? "When enabled, lesson text, your answers, level, goal, relevant vocabulary and recent conversation go to the configured model." : "Guided mode is active. To enable free-form AI, configure a model on the server as explained in the README."}</small>
    <button class="primary">Save preferences</button>
  </form><div><div class="card detail"><h3>Speech and history</h3>
    <p>${state.whisper ? "Recordings are sent to this app’s server for Whisper transcription. The app does not save audio." : "Your browser may send audio to its speech provider for dictation. Type instead to skip microphone use."}</p>
    <p>Submitted text, feedback and vocabulary are stored with your account. Your device provides the spoken replies.</p>
    <p>Clear all retellings, saved words and coach messages. This will keep your account and preferences.</p>
    <button class="secondary danger" id="clear">${icon("trash-2")} Clear learning history</button></div></div></section>`;
  $("#prefs").onsubmit = async (e) => {
    e.preventDefault();
    const data = new FormData(e.target);
    const obj = Object.fromEntries(data);
    for (const name of ["remote", "voice"]) obj[name] = data.has(name);
    obj.speed = Number(obj.speed);
    try {
      state = await api("me", "PUT", obj);
      chrome("settings");
      notify("Preferences saved");
      location.hash = "practice";
    } catch (error) {
      notify(error.message);
    }
  };
}
app.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  const d = b.dataset;
  try {
    if (d.say) {
      if (capture) return notify("Stop recording to listen.");
      say(d.say, b);
    }
    if (d.filter) {
      filter = d.filter;
      document
        .querySelectorAll("[data-filter]")
        .forEach((f) => f.classList.toggle("selected", f === b));
      $("#tiles").innerHTML = library();
    }
    if (d.seek) {
      const v = $("#film");
      v.currentTime = Number(d.seek);
      await v.play();
    }
    if (d.ask) {
      if (capture || busy) return;
      $("#draft").value = d.ask;
      $("#response").requestSubmit();
    }
    if (d.bookmark != null) {
      const previous = result;
      const w = result.feedback.words[Number(d.bookmark)];
      const saved = state.words.find((s) => s.term === w.term);
      b.disabled = true;
      state.words = saved
        ? await api("words/" + saved.id, "DELETE")
        : await api("words", "POST", {
            attempt: result.id,
            index: Number(d.bookmark),
          });
      if (previous === result && $("#suggestions"))
        $("#suggestions").innerHTML = result.feedback.words
          .map((s, i) => wordCard(s, i, true))
          .join("");
      notify(saved ? "Removed from wordbook" : "Saved to wordbook");
    }
    if (d.words) {
      wordFilter = d.words;
      words();
    }
    if (d.review) {
      const w = state.words.find((w) => w.id === Number(d.review));
      state.words = await api("words/" + w.id, "PATCH", {
        learned: !w.learned,
      });
      words();
    }
    if (d.remove && confirm("Remove this expression from your wordbook?")) {
      state.words = await api("words/" + d.remove, "DELETE");
      words();
    }
    if (
      d.delete &&
      confirm("Delete this retelling and its follow-up conversation?")
    ) {
      await api("attempts/" + d.delete, "DELETE");
      await render();
    }
    if (
      b.id === "clear" &&
      confirm(
        "Permanently delete all your retellings, coach chats and saved words?",
      )
    ) {
      await api("history", "DELETE");
      result = null;
      location.hash = "practice";
      notify("History cleared");
    }
  } catch (error) {
    b.disabled = false;
    notify(error.message);
  }
});
async function render() {
  capture?.stop(true);
  quiet();
  closeMenu();
  $("video")?.pause();
  const page = ++epoch;
  const [view, id] = location.hash.slice(1).split("/");
  window.scrollTo(0, 0);
  try {
    const loaded = await api("me");
    if (page !== epoch) return;
    state = loaded;
    chrome(view === "feedback" || !view ? "practice" : view);
    if (view === "feedback" && /^\d+$/.test(id)) {
      const fresh = result?.id === Number(id);
      const data = fresh ? result : await api("attempts/" + id);
      if (page !== epoch) return;
      result = data;
      feedback();
      if (fresh) {
        const info = data.feedback,
          w = info.words[0];
        autoSpeak(
          info.tip +
            " " +
            (info.edits[0]?.why || "") +
            " Try the expression " +
            w.term +
            ". " +
            w.example +
            " " +
            info.follow,
        );
      }
    } else {
      result = null;
      if (view === "words") {
        wordFilter = "All";
        words();
      } else if (view === "coach") chat();
      else if (view === "progress") progress();
      else if (view === "settings") preferences();
      else practice(id);
    }
  } catch (e) {
    app.innerHTML = `<section class="empty card"><h2>Couldn’t open this page</h2><p>${esc(e.message)}</p><a class="primary" href="/">Back to practice</a></section>`;
  }
}
window.addEventListener("hashchange", render);
window.addEventListener("pagehide", () => {
  capture?.stop(true);
  quiet();
});
window.addEventListener("pageshow", (e) => {
  if (e.persisted) location.reload();
});
render();
