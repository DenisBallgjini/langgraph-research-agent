const form = document.getElementById("research-form");
const questionInput = document.getElementById("research-question");
const researchButton = document.getElementById("research-button");
const downloadButton = document.getElementById("download-button");

const activityLog = document.getElementById("activity-log");
const reportContent = document.getElementById("report-content");
const sourceList = document.getElementById("source-list");

const sourceCount = document.getElementById("source-count");
const roundCount = document.getElementById("round-count");
const executionTime = document.getElementById("execution-time");
const evidenceStatus = document.getElementById("evidence-status");

let currentReport = "";
let currentSources = [];


// Add live activity
function addActivity(message, elapsed = 0, isError = false) {
    const item = document.createElement("div");
    item.className = "activity-item";

    const icon = document.createElement("span");
    icon.className = "activity-icon";
    icon.textContent = isError ? "✕" : "✓";

    if (isError) {
        icon.style.color = "#f87171";
    }

    const text = document.createElement("span");
    text.textContent = message;

    const time = document.createElement("span");
    time.className = "activity-time";
    time.textContent = `${elapsed.toFixed(1)}s`;

    item.append(icon, text, time);
    activityLog.appendChild(item);

    activityLog.scrollTop = activityLog.scrollHeight;
}


// Reset dashboard
function resetDashboard() {
    activityLog.replaceChildren();
    sourceList.replaceChildren();

    sourceCount.textContent = "—";
    roundCount.textContent = "—";
    executionTime.textContent = "—";
    evidenceStatus.textContent = "—";
    evidenceStatus.style.color = "";

    reportContent.textContent = "Research in progress...";
    reportContent.classList.add("loading");

    downloadButton.disabled = true;

    currentReport = "";
    currentSources = [];
}


// Render basic Markdown safely
function renderReport(report) {
    reportContent.replaceChildren();

    const lines = report.split("\n");
    let list = null;

    for (const rawLine of lines) {
        const line = rawLine.trim();

        if (!line) {
            list = null;
            continue;
        }

        if (line.startsWith("# ")) {
            list = null;
            const heading = document.createElement("h1");
            heading.textContent = line.slice(2);
            reportContent.appendChild(heading);

        } else if (line.startsWith("## ")) {
            list = null;
            const heading = document.createElement("h2");
            heading.textContent = line.slice(3);
            reportContent.appendChild(heading);

        } else if (line.startsWith("### ")) {
            list = null;
            const heading = document.createElement("h3");
            heading.textContent = line.slice(4);
            reportContent.appendChild(heading);

        } else if (/^[-*]\s/.test(line)) {
            if (!list) {
                list = document.createElement("ul");
                reportContent.appendChild(list);
            }

            const item = document.createElement("li");
            item.textContent = line.slice(2);
            list.appendChild(item);

        } else {
            list = null;
            const paragraph = document.createElement("p");
            paragraph.textContent = line;
            reportContent.appendChild(paragraph);
        }
    }
}


// Display source references
function renderSources(sources) {
    sourceList.replaceChildren();

    if (!sources.length) {
        sourceList.textContent = "No sources collected.";
        return;
    }

    sources.forEach((source, index) => {
        const item = document.createElement("div");
        item.className = "source-item";

        const title = document.createElement("h3");
        title.textContent = `[${index + 1}] ${source.title}`;

        const link = document.createElement("a");
        link.textContent = source.url;

        try {
            const url = new URL(source.url);

            if (["http:", "https:"].includes(url.protocol)) {
                link.href = url.href;
                link.target = "_blank";
                link.rel = "noopener noreferrer";
            }
        } catch {
            // Invalid URLs remain non-clickable.
        }

        const snippet = document.createElement("p");
        snippet.textContent = (source.origin || "Search snippet") + " · " + source.snippet;

        item.append(title, link, snippet);
        sourceList.appendChild(item);
    });
}


// Display final research results
function renderResult(data) {
    currentReport = data.report;

    // Match the source IDs supplied to the report writer.
    currentSources = data.sources.slice(0, 10);

    sourceCount.textContent = currentSources.length;
    roundCount.textContent = data.iterations;
    executionTime.textContent = `${data.elapsed.toFixed(1)}s`;

    evidenceStatus.textContent = data.sufficient
        ? "Sufficient"
        : "Limited";

    evidenceStatus.style.color = data.sufficient
        ? "#34d399"
        : "#fbbf24";

    reportContent.classList.remove("loading");

    renderReport(data.report);
    renderSources(currentSources);

    downloadButton.disabled = false;

    addActivity("Investigation completed.", data.elapsed);
}


// Process streamed server events
function processEvent(event) {
    if (event.type === "activity") {
        addActivity(event.message, event.elapsed || 0);

    } else if (event.type === "result") {
        renderResult(event);

    } else if (event.type === "error") {
        throw new Error(event.message);
    }
}


// Start research
form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const question = questionInput.value.trim();

    if (!question) {
        return;
    }

    resetDashboard();

    researchButton.disabled = true;
    researchButton.textContent = "Researching...";
    questionInput.disabled = true;

    const start = performance.now();

    const timer = setInterval(() => {
        const elapsed = (performance.now() - start) / 1000;
        executionTime.textContent = `${elapsed.toFixed(1)}s`;
    }, 100);

    let completed = false;

    try {
        const response = await fetch("/research", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ question })
        });

        if (!response.ok) {
            const data = await response.json();
            throw new Error(data.error || "Research failed.");
        }

        if (!response.body) {
            throw new Error("Streaming is unavailable.");
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();

        let buffer = "";

        while (true) {
            const { value, done } = await reader.read();

            if (done) {
                buffer += decoder.decode();
                break;
            }

            buffer += decoder.decode(value, { stream: true });

            const lines = buffer.split("\n");
            buffer = lines.pop();

            for (const line of lines) {
                if (!line.trim()) continue;

                const data = JSON.parse(line);

                processEvent(data);

                if (data.type === "result") {
                    completed = true;
                    clearInterval(timer);
                }
            }
        }

        if (buffer.trim()) {
            const data = JSON.parse(buffer);
            processEvent(data);

            if (data.type === "result") {
                completed = true;
            }
        }

        if (!completed) {
            throw new Error("Research ended without a final report.");
        }

    } catch (error) {
        addActivity(
            error.message,
            (performance.now() - start) / 1000,
            true
        );

        reportContent.textContent = error.message;
        evidenceStatus.textContent = "Failed";
        evidenceStatus.style.color = "#f87171";

    } finally {
        clearInterval(timer);

        researchButton.disabled = false;
        researchButton.textContent = "Start Research";
        questionInput.disabled = false;

        reportContent.classList.remove("loading");
    }
});


// Download research report
downloadButton.addEventListener("click", () => {
    if (!currentReport) return;

    const references = currentSources.map((source, index) =>
        `[${index + 1}] ${source.title} (${source.origin || "Search snippet"})\n${source.url}`
    ).join("\n\n");

    const content =
        currentReport +
        "\n\n## Source References\n\n" +
        references;

    const blob = new Blob([content], {
        type: "text/markdown;charset=utf-8"
    });

    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download = "researchai-report.md";

    document.body.appendChild(link);
    link.click();
    link.remove();

    setTimeout(() => URL.revokeObjectURL(url), 1000);
});