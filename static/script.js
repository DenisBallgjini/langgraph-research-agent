"use strict";
const el = id => document.getElementById(id);
const show = (id, on) => {
    el(id).hidden = !on;
};
const text = (id, value) => {
    el(id).textContent = value;
};

function add(parent, tag, value, cls) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    node.textContent = value;
    parent.appendChild(node);
    return node;
}
let saved = [],
    current = null,
    parentId = null,
    busy = false,
    job = null,
    stopping = false,
    view = 0;

function error(message) {
    text("error", message);
    show("error", true);
}
async function api(url, settings) {
    const r = await fetch(url, settings);
    if (!r.ok) throw Error((await r.json().catch(() => ({}))).error || "Request failed. Refresh the page and try again.");
    return r;
}

function rail(on) {
    document.body.classList.toggle("open", on);
    el("menu").setAttribute("aria-expanded", String(on));
}
el("menu").onclick = () => rail(!document.body.classList.contains("open"));

function drawHistory() {
    const list = el("history");
    list.replaceChildren();
    const filtered = saved.filter(row => row.question.toLowerCase().includes(el("filter").value.toLowerCase()));
    if (!filtered.length) add(list, "p", saved.length ? "No matching reports." : "Completed reports appear here.");
    for (const row of filtered) {
        const button = add(list, "button", row.question);
        button.title = row.created + " UTC";
        button.disabled = busy;
        button.classList.toggle("active", row.id === current?.id);
        button.onclick = async () => {
            const request = ++view;
            try {
                const item = await (await api("/history/" + row.id)).json();
                if (request === view) render(item);
            } catch (e) {
                error(e.message);
            }
        };
    }
}
async function refresh() {
    try {
        saved = (await (await api("/history")).json()).reports;
        drawHistory();
    } catch (e) {
        error("Unable to load saved research.");
    }
}
el("filter").oninput = drawHistory;

function compose(parent = null) {
    if (busy) return;
    view++;
    current = null;
    parentId = parent?.id || null;
    rail(false);
    for (const id of ["output", "error", "progress"]) show(id, false);
    for (const id of ["research-form", "start", "examples"]) show(id, true);
    show("context", !!parent);
    text("location", parent ? "Follow-up" : "New research");
    text("previous", parent ? "Previous question: " + parent.question : "");
    el("research-question").value = "";
    el("research-question").focus();
    drawHistory();
    window.scrollTo(0, 0);
}
el("new").onclick = () => compose();
el("unlink").onclick = () => {
    parentId = null;
    show("context", false);
    text("location", "New research");
};
el("follow").onclick = () => compose(current);
document.querySelectorAll(".suggestions button").forEach(button => {
    button.onclick = () => {
        el("research-question").value = button.lastChild.textContent;
        el("research-question").focus();
    };
});

function render(item) {
    current = item;
    parentId = null;
    rail(false);
    for (const id of ["progress", "examples", "start", "research-form", "error"]) show(id, false);
    show("output", true);
    text("location", "Saved report");
    text("subject", item.question);
    text("topic", item.context ? "Follow-up to: " + item.context : "");
    for (const format of ["pdf", "md"]) el(format).href = "/history/" + item.id + "?format=" + format;
    const metrics = el("metrics");
    metrics.replaceChildren();
    for (const [label, value] of [
            ["Sources", item.sources.length],
            ["Rounds", item.iterations],
            ["Time", item.elapsed + "s"],
            ["Coverage", item.sufficient ? "Sufficient" : "Limited"],
            ["Model", item.model]
        ]) {
        const cell = add(metrics, "div", "");
        add(cell, "small", label);
        add(cell, "b", value);
    }
    show("warning", item.conflict);
    text("warning", "Possible disagreement between sources. Compare the passages below.");
    const sources = el("sources");
    sources.replaceChildren();
    if (!item.sources.length) add(sources, "p", "No sources found.");
    item.sources.forEach((s, i) => {
        const details = add(sources, "details", "");
        details.id = "source-" + (i + 1);
        const title = add(details, "summary", "[" + (i + 1) + "] " + s.title);
        add(title, "small", [s.host, s.origin].filter(Boolean).join(" · "));
        add(details, "p", [s.affiliation, s.published ? "Published " + s.published : "Date unknown", s.page ? "Page " + s.page : ""].filter(Boolean).join(" · "));
        if (s.origin === "Search snippet") {
            add(details, "p", "Preview only. Check the original page for missing context.");
        }
        add(details, "p", s.snippet);
        try {
            const url = new URL(s.url);
            if (["https:", "http:"].includes(url.protocol)) {
                if (s.page) url.hash = "page=" + s.page;
                const link = add(details, "a", "Open source ↗");
                link.href = url.href;
                link.target = "_blank";
                link.rel = "noopener noreferrer";
            }
        } catch {}
    });
    const report = el("report");
    report.replaceChildren();
    if (!item.findings.length) {
        const [notice, heading, ...excerpts] = item.report.split("\n\n");
        add(report, "p", notice, "finding");
        if (heading) add(report, "h2", heading.replace(/^## /, ""));
        for (const excerpt of excerpts) add(report, "p", excerpt, "finding");
    }
    item.findings.forEach(([claim, index, quote], i) => {
        if (i < 2) add(report, "h2", i ? "Key findings" : "Executive summary");
        const section = add(report, "section", "", "finding");
        add(section, "p", claim);
        add(section, "blockquote", "“" + quote + "”");
        const button = add(section, "button", "[" + index + "] " + item.sources[index - 1].origin + " ↗");
        button.onclick = () => {
            const source = el("source-" + index);
            source.open = true;
            source.scrollIntoView({
                block: "center"
            });
            source.querySelector("summary").focus({
                preventScroll: true
            });
        };
    });
    if (item.removed) add(report, "p", item.removed + " proposed finding(s) withheld during review.");
    if (!item.sufficient && item.feedback) add(report, "p", "Review note: " + item.feedback);
    drawHistory();
    window.scrollTo(0, 0);
}
el("delete").onclick = async () => {
    if (!current || !confirm("Delete this saved report from this computer?")) return;
    const item = current;
    try {
        await api("/history/" + item.id, {
            method: "DELETE"
        });
        if (current === item) compose();
        await refresh();
    } catch (e) {
        error(e.message);
    }
};
async function stop() {
    stopping = true;
    text("stage", "Stopping after the current operation…");
    el("cancel").disabled = true;
    if (job) try {
        await api("/cancel/" + job, {
            method: "POST"
        });
    } catch (e) {
        error(e.message);
    }
}
el("cancel").onclick = stop;

function setBusy(on) {
    busy = on;
    for (const id of ["new", "depth", "model", "research-question", "unlink"]) el(id).disabled = on;
    show("cancel", on);
    show("research-button", !on);
    el("cancel").disabled = false;
    drawHistory();
}
el("research-form").onsubmit = async event => {
    event.preventDefault();
    const question = el("research-question").value.trim();
    if (busy || !question) return;
    view++;
    job = null;
    stopping = false;
    setBusy(true);
    for (const id of ["examples", "start", "error", "output"]) show(id, false);
    show("progress", true);
    el("steps").replaceChildren();
    text("stage", "Preparing research");
    text("clock", "0s");
    const started = Date.now();
    const timer = setInterval(() => text("clock", Math.floor((Date.now() - started) / 1000) + "s"), 1000);
    let complete = false;
    try {
        const response = await api("/research", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                question,
                depth: el("depth").value,
                model: el("model").value,
                parent: parentId
            })
        });
        const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
        let buffer = "";
        while (true) {
            const {
                value,
                done
            } = await reader.read();
            if (done) break;
            const lines = (buffer + value).split("\n");
            buffer = lines.pop();
            for (const line of lines) {
                if (!line.trim()) continue;
                const entry = JSON.parse(line);
                if (entry.type === "error") throw Error(entry.message);
                if (entry.type === "activity") {
                    if (!job) {
                        job = entry.id;
                        if (stopping) await stop();
                    }
                    if (!stopping) text("stage", entry.message);
                    add(el("steps"), "li", entry.message + " · " + entry.elapsed + "s");
                }
                if (entry.type === "result") {
                    complete = true;
                    render(entry);
                }
            }
        }
        if (!complete) throw Error("Research ended before a report was saved.");
    } catch (e) {
        error(e.message);
    } finally {
        clearInterval(timer);
        show("progress", false);
        setBusy(false);
        job = null;
        if (complete) await refresh();
    }
};
refresh();
