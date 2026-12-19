"use strict";
const $ = (id) => document.getElementById(id),
  held = new Map(),
  active = new Set();
let generation = 0,
  state,
  qrKey = "",
  signature = "",
  mode = false,
  stopped = false,
  dirty = false;
const size = (n) => {
  let i = 0;
  while (n >= 1024 && i < 4) {
    n /= 1024;
    i++;
  }
  return +n.toFixed(2) + " " + ["B", "KiB", "MiB", "GiB", "TiB"][i];
};
function el(tag, text, parent) {
  const e = document.createElement(tag);
  e.textContent = text;
  parent.append(e);
  return e;
}
function error(e) {
  $("error").textContent = e.message || e;
}
async function api(path, body, headers = {}) {
  const c = new AbortController(),
    timer = setTimeout(() => c.abort(), 30000);
  try {
    const opts =
      body === undefined
        ? {}
        : {
            method: "POST",
            body: body instanceof Blob ? body : JSON.stringify(body),
          };
    const r = await fetch("/" + path, {
      ...opts,
      signal: c.signal,
      headers: { "X-Nexus": "1", ...headers },
    });
    const result = await r.json();
    if (!r.ok) {
      if (r.status === 401) {
        stopped = true;
        held.clear();
        $("media").replaceChildren();
        document.querySelector("dialog").close();
        $("desk").hidden = true;
        $("status").textContent = "Disconnected";
      }
      throw Error(result);
    }
    return result;
  } finally {
    clearTimeout(timer);
  }
}
function showQR() {
  const key = state.qr + $("ip").value;
  if (key !== qrKey) {
    $("qr").src = "/qr/" + $("ip").value + "?v=" + Date.now();
    qrKey = key;
  }
  $("ttl").textContent = "One use · " + Math.max(0, state.ttl) + "s remaining";
}
$("ip").onchange = showQR;
function render() {
  const { pc, paired, online, ips, files, note } = state;
  $("capacity").textContent = size(state.free) + " available on PC";
  $("role").textContent = pc ? "DESKTOP  /  HOST" : "MOBILE  /  GUEST";
  $("status").textContent = paired
    ? online
      ? "Connected"
      : "Phone idle"
    : "Waiting for phone";
  $("pair").hidden = paired || !pc;
  $("desk").hidden = !paired;
  if (!paired) {
    $("receipt").textContent = "";
    $("msg").value = "";
    dirty = false;
    signature = "";
    $("list").replaceChildren();
    $("media").replaceChildren();
    document.querySelector("dialog").close();
    if (!$("ip").length) ips.forEach((ip) => $("ip").add(new Option(ip, ip)));
    showQR();
    return;
  }
  $("tag").textContent = pc ? "DESKTOP  /  PHONE" : "PHONE  /  DESKTOP";
  $("live").hidden = pc;
  $("prompt").textContent = pc
    ? "Drop files here to share with your phone"
    : "Choose how to share";
  $("hint").textContent = pc
    ? "A copy stays in Nexus Inbox on this PC."
    : "Share live keeps files on your phone. Send files saves a copy on the PC.";
  $("tips").textContent = pc
    ? "Live files need the phone tab open. Disconnect clears the list. Saved files stay in Nexus Inbox in your home folder."
    : "Keep this tab open for live access. Tap Save to download a PC file. Removing a file only stops sharing.";
  if (!dirty && document.activeElement !== $("msg")) $("msg").value = note;
  const sig = JSON.stringify([files, $("search").value]);
  if (sig === signature) return;
  signature = sig;
  $("list").replaceChildren();
  const matches = files
    .filter(
      (x) =>
        x.ready &&
        x.name.toLowerCase().includes($("search").value.toLowerCase()),
    )
    .reverse();
  $("count").textContent = matches.length;
  if (!matches.length)
    el(
      "p",
      files.length
        ? "No matching files yet."
        : "Shared files will appear here.",
      $("list"),
    );
  for (const x of matches) {
    const row = el("div", "", $("list"));
    row.className = "row";
    const info = el("div", "", row);
    el("b", x.name, info);
    el(
      "p",
      (x.live ? "Live · Phone" : x.pc ? "From PC" : "From phone · Saved") +
        "   /   " +
        size(x.size),
      info,
    );
    if (pc || !x.live) {
      if (/\.(jpg|jpeg|png|webp|mp3|wav|mp4|webm)$/i.test(x.name)) {
        el("button", "Preview", row).onclick = () => {
          const tag = /\.(mp4|webm)$/i.test(x.name)
            ? "video"
            : /\.(mp3|wav)$/i.test(x.name)
              ? "audio"
              : "img";
          const media = el(tag, "", $("media"));
          media.controls = true;
          media.src = "/view/" + x.id;
          media.onerror = () =>
            error("Preview unavailable. Keep the phone awake or try Save.");
          document.querySelector("dialog").showModal();
        };
      }
      const a = el("a", "Save ↓", row);
      a.href = "/get/" + x.id;
      a.download = x.name;
    }
    if (pc || !x.pc)
      el("button", "Unshare", row).onclick = () =>
        api("remove", { id: x.id })
          .then(() => held.delete(x.id))
          .catch(error);
  }
}
async function answer(j) {
  if (active.has(j.id) || !held.has(j.file)) return;
  active.add(j.id);
  try {
    await api("answer", held.get(j.file).slice(j.start, j.start + j.length), {
      "X-Id": j.id,
    });
  } catch (e) {
    if (!stopped) error(e);
  } finally {
    active.delete(j.id);
  }
}
async function poll() {
  try {
    const tick = generation;
    state = await api("state");
    if (tick !== generation) {
      setTimeout(poll, 100);
      return;
    }
    if ($("status").textContent === "Reconnecting…")
      $("error").textContent = "";
    render();
    for (const j of state.jobs) answer(j);
    for (const id of held.keys())
      if (!state.files.some((x) => x.id === id) && !active.has(id))
        held.delete(id);
  } catch (e) {
    $("status").textContent = "Reconnecting…";
    error(e);
  }
  if (!stopped) setTimeout(poll, held.size ? 100 : 1100);
}
// CRCs detect accidental block changes. They are not authentication.
const crcTable = Uint32Array.from({ length: 256 }, (_, v) => {
  for (let i = 0; i < 8; i++) v = (v >>> 1) ^ (v & 1 ? 0xedb88320 : 0);
  return v >>> 0;
});
function checksum(bytes) {
  let crc = 0xffffffff;
  for (let i = 0; i < bytes.length; i++)
    crc = crcTable[(crc ^ bytes[i]) & 255] ^ (crc >>> 8);
  return ~crc >>> 0;
}
function stored(k, v) {
  try {
    if (v === null) localStorage.removeItem(k);
    else if (v !== undefined) localStorage.setItem(k, v);
    return localStorage.getItem(k);
  } catch {
    return null;
  }
}
function upload(file, live) {
  const row = el("div", "", $("queue"));
  row.className = "row";
  const box = el("div", "", row);
  el("b", file.name, box);
  const meter = el("progress", "", box);
  meter.max = file.size || 1;
  const status = el("p", "Waiting…", box),
    pause = el("button", "Pause", row),
    cancel = el("button", "Cancel", row);
  let paused = false,
    cancelled = false,
    id,
    offset = 0;
  pause.onclick = () => {
    paused = !paused;
    pause.textContent = paused ? "Resume" : "Pause";
  };
  cancel.onclick = () => {
    cancelled = true;
  };
  return async () => {
    if (cancelled) {
      row.remove();
      return;
    }
    try {
      const recover = !live && !state.pc;
      const key = "nexus.v2." + JSON.stringify([file.name, file.size]);
      const entry = await api("new", {
        name: file.name,
        size: file.size,
        live,
        recover,
        ticket: recover ? stored(key) : null,
      });
      id = entry.id;
      if (recover) stored(key, entry.ticket);
      let reused = 0;
      const forget = () => {
        if (recover && stored(key) === entry.ticket) stored(key, null);
      };

      if (live) {
        generation++;
        held.set(id, file);
        row.remove();
        return;
      }
      let failures = 0;
      while (!cancelled && !stopped) {
        if (paused) {
          status.textContent = "Paused";
          await new Promise((r) => setTimeout(r, 200));
          continue;
        }
        const t = performance.now();
        try {
          const slice = file.slice(offset, offset + 4194304);
          const crc = checksum(new Uint8Array(await slice.arrayBuffer()));
          const headers = { "X-Id": id, "X-Offset": offset };
          let r;
          if (slice.size && offset + slice.size <= entry.cached) {
            status.textContent = "Checking saved blocks…";
            r = await api("reuse", { crc }, headers);
            if (r.offset > offset) reused += r.offset - offset;
          }
          if (!r || r.offset === offset)
            r = await api("block", slice, { ...headers, "X-CRC32": crc });
          const rate =
            ((r.offset - offset) * 1000) / Math.max(1, performance.now() - t);
          offset = r.offset;
          meter.value = offset;
          failures = 0;
          status.textContent =
            size(offset) +
            " / " +
            size(file.size) +
            " · " +
            size(rate) +
            "/s" +
            (reused ? " · " + size(reused) + " reused" : "") +
            " · " +
            Math.ceil((file.size - offset) / Math.max(1, rate)) +
            "s left";
          if (r.ready) {
            $("error").textContent="";
            forget();
            $("receipt").textContent =
              file.name +
              " • Saved on PC" +
              (reused ? " • " + size(reused) + " reused" : "");

            row.remove();
            return;
          }
        } catch (e) {
          if (state && !state.paired) {
            row.remove();
            return;
          }
          if (++failures > 3) {
            paused = true;
            pause.textContent = "Resume";
            error(e);
          }
          status.textContent = "Retrying…";
          await new Promise((r) => setTimeout(r, 900));
        }
      }
      if (cancelled) {
        await api("remove", { id });
        forget();
      }
      row.remove();
    } catch (e) {
      row.remove();
      error(e);
    }
  };
}
let chain = Promise.resolve();
function enqueue(files, live) {
  for (const file of files) chain = chain.then(upload(file, live));
}
$("picker").onchange = (e) => {
  enqueue([...e.target.files], mode);
  e.target.value = "";
};
$("send").onclick = () => {
  mode = false;
  $("picker").click();
};
$("live").onclick = () => {
  mode = true;
  $("picker").click();
};
$("drop").ondragover = (e) => e.preventDefault();
$("drop").ondrop = (e) => {
  e.preventDefault();
  enqueue(e.dataTransfer.files, false);
};
$("search").oninput = render;
$("msg").oninput = () => (dirty = true);
$("share").onclick = () =>
  api("note", { text: $("msg").value })
    .then(() => {
      dirty = false;
      $("feedback").textContent = "Text shared";
    })
    .catch(error);
$("copy").onclick = () => {
  $("msg").select();
  $("feedback").textContent = document.execCommand("copy")
    ? "Copied"
    : "Select and copy manually";
};
$("refresh").onclick = $("end").onclick = () =>
  api("end", {})
    .then(() => location.reload())
    .catch(error);
$("close").onclick = () => document.querySelector("dialog").close();
document.querySelector("dialog").onclose = () => $("media").replaceChildren();
const code = location.hash.slice(1);
history.replaceState(null, "", "/");
(code ? api("join", { code }) : Promise.resolve()).then(poll).catch(error);
