const form = document.getElementById("prompt-form");
const input = document.getElementById("prompt-input");
const resetButton = document.getElementById("reset-button");
const statusLine = document.getElementById("status-line");
const claudeOutput = document.getElementById("claude-output");
const openaiOutput = document.getElementById("openai-output");
const transcriptLog = document.getElementById("transcript-log");
const turnCount = document.getElementById("turn-count");

const source = new EventSource("/api/events");

hydrateSession();

source.addEventListener("user_turn", (event) => {
  const turn = JSON.parse(event.data);
  appendTurn(turn);
  claudeOutput.textContent = "Streaming...";
  openaiOutput.textContent = "Streaming...";
  statusLine.textContent = "Streaming responses...";
});

source.addEventListener("provider_delta", (event) => {
  const payload = JSON.parse(event.data);
  const target = payload.provider === "claude" ? claudeOutput : openaiOutput;
  target.textContent += payload.delta;
});

source.addEventListener("turn_resolved", (event) => {
  const payload = JSON.parse(event.data);
  hydrateProviderPanes(payload.turns);
  payload.turns.forEach(appendTurn);
  statusLine.textContent = `Saved to ${payload.json_path}`;
});

source.addEventListener("session_reset", () => {
  claudeOutput.textContent = "Waiting for response...";
  openaiOutput.textContent = "Waiting for response...";
  transcriptLog.innerHTML = "";
  statusLine.textContent = "New session started.";
  updateTurnCount();
});

form.addEventListener("submit", async (submitEvent) => {
  submitEvent.preventDefault();
  const content = input.value.trim();
  if (!content) {
    return;
  }

  statusLine.textContent = "Submitting...";
  await fetch("/api/turn", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ content }),
  });
  input.value = "";
});

resetButton.addEventListener("click", async () => {
  await fetch("/api/reset", { method: "POST" });
});

function appendTurn(turn) {
  const block = document.createElement("div");
  block.className = `turn turn-${turn.speaker}`;

  const meta = document.createElement("div");
  meta.className = "turn-meta";

  const speaker = document.createElement("div");
  speaker.className = "turn-speaker";
  speaker.textContent = `Turn ${turn.turn_order} · ${formatSpeaker(turn.speaker)}`;

  const status = document.createElement("div");
  status.className = "turn-status";
  status.textContent = turn.status;

  const body = document.createElement("div");
  body.className = "turn-body";
  body.textContent = turn.content || JSON.stringify(turn.error || {}, null, 2);

  meta.appendChild(speaker);
  meta.appendChild(status);
  block.appendChild(meta);
  block.appendChild(body);
  transcriptLog.appendChild(block);
  updateTurnCount();
}

function hydrateProviderPanes(turns) {
  turns.forEach((turn) => {
    if (turn.speaker !== "claude" && turn.speaker !== "openai") {
      return;
    }
    const target = turn.speaker === "claude" ? claudeOutput : openaiOutput;
    if (turn.status === "completed") {
      target.textContent = turn.content;
      return;
    }
    target.textContent = JSON.stringify(turn.error || { status: turn.status }, null, 2);
  });
}

async function hydrateSession() {
  const response = await fetch("/api/session");
  const session = await response.json();
  hydrateProviderPanes(session.turns);
  session.turns.forEach(appendTurn);
}

function formatSpeaker(speaker) {
  if (speaker === "user") {
    return "User";
  }
  if (speaker === "claude") {
    return "Claude";
  }
  if (speaker === "openai") {
    return "OpenAI";
  }
  return speaker;
}

function updateTurnCount() {
  const totalTurns = transcriptLog.children.length;
  turnCount.textContent = `${totalTurns} ${totalTurns === 1 ? "turn" : "turns"}`;
}
