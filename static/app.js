const $ = (id) => document.getElementById(id);

let selectedChapter = "";
let latestNotes = "";
let latestTitle = "";

function showMessage(message, error = false) {
  const box = $("message");
  box.textContent = message;
  box.className = "message show" + (error ? " error" : "");
  box.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function escapeHTML(value) {
  return String(value).replace(/[&<>"']/g, char => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;",
    '"': "&quot;", "'": "&#039;"
  })[char]);
}

function normalizeMath(text) {
  return String(text)
    .replace(/\\\\([()[\]])/g, "\\$1")
    .replace(/\\\\_/g, "_")
    .replace(/\\\\\[/g, "\\[")
    .replace(/\\\\\]/g, "\\]");
}

function splitTableRow(line) {
  let clean = line.trim().replace(/\\\|/g, "|");
  clean = clean.replace(/^\|/, "").replace(/\|$/, "");
  return clean.split("|").map(cell => cell.trim());
}

function isTableSeparator(line) {
  return /^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(line);
}

function markdownToHTML(markdown) {
  const lines = normalizeMath(markdown).split(/\r?\n/);
  let output = "";
  let inList = false;
  let listType = "";

  function closeList() {
    if (inList) {
      output += `</${listType}>`;
      inList = false;
      listType = "";
    }
  }

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trim();

    if (!line) {
      closeList();
      continue;
    }

    // Markdown table: header followed by separator row
    if (line.includes("|") && i + 1 < lines.length &&
        isTableSeparator(lines[i + 1])) {
      closeList();

      const headers = splitTableRow(line);
      output += '<div class="table-wrap"><table><thead><tr>';

      headers.forEach(cell => {
        output += `<th>${formatInline(cell)}</th>`;
      });

      output += '</tr></thead><tbody>';
      i += 2;

      while (i < lines.length && lines[i].trim().includes("|")) {
        const cells = splitTableRow(lines[i]);
        output += "<tr>";

        for (let j = 0; j < headers.length; j++) {
          output += `<td>${formatInline(cells[j] || "")}</td>`;
        }

        output += "</tr>";
        i++;
      }

      output += "</tbody></table></div>";
      i--;
      continue;
    }

    if (line.startsWith("### ")) {
      closeList();
      output += `<h3>${formatInline(line.slice(4))}</h3>`;
    } else if (line.startsWith("## ")) {
      closeList();
      output += `<h2>${formatInline(line.slice(3))}</h2>`;
    } else if (line.startsWith("# ")) {
      closeList();
      output += `<h1>${formatInline(line.slice(2))}</h1>`;
    } else if (/^[-*]\s/.test(line)) {
      if (!inList || listType !== "ul") {
        closeList();
        output += "<ul>";
        inList = true;
        listType = "ul";
      }
      output += `<li>${formatInline(line.slice(2))}</li>`;
    } else if (/^\d+\.\s/.test(line)) {
      if (!inList || listType !== "ol") {
        closeList();
        output += "<ol>";
        inList = true;
        listType = "ol";
      }
      output += `<li>${formatInline(line.replace(/^\d+\.\s*/, ""))}</li>`;
    } else {
      closeList();
      output += `<p>${formatInline(line)}</p>`;
    }
  }

  closeList();
  return output;
}

function formatInline(text) {
  return escapeHTML(text)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.+?)\*/g, "<em>$1</em>")
    .replace(/`(.+?)`/g, "<code>$1</code>");
}

function setLoading(button, loading, label) {
  if (loading) {
    button.dataset.originalText = button.innerHTML;
    button.disabled = true;
    button.textContent = label;
  } else {
    button.disabled = false;
    button.innerHTML = button.dataset.originalText || label;
  }
}

async function readResponse(response) {
  const data = await response.json();
  if (!response.ok) {
    throw new Error(
      data.detail || data.error || "Something went wrong."
    );
  }
  return data;
}

$("suggestBtn").addEventListener("click", async () => {
  const klass = $("klass").value;
  const board = $("board").value;
  const subject = $("subject").value;
  const button = $("suggestBtn");

  if (!klass || !subject) {
    showMessage("Pehle class aur subject select karein.", true);
    return;
  }

  setLoading(button, true, "Finding chapters...");

  $("chapterResults").innerHTML = `
    <div class="empty-state">
      <div class="empty-icon">✦</div>
      <b>Loading verified chapters...</b>
      <span>Loading the verified chapter list...</span>
    </div>`;

  try {
    const response = await fetch("/api/chapters", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        klass, board, subject,
        medium: $("medium").value
      })
    });

    const data = await readResponse(response);
    const chapters = data.chapters || [];

    if (!chapters.length) {
      selectedChapter = "";
      $("topic").value = "";

      $("chapterResults").innerHTML = `
        <div class="empty-state">
          <div class="empty-icon">✦</div>
          <b>Verified chapters not available yet</b>
          <span>${escapeHTML(data.notice || "Is selection ki verified chapter list abhi database mein available nahi hai.")}</span>
        </div>`;
      showMessage("Is subject ki chapter list abhi available nahi hai.", true);
      return;
    }

    selectedChapter = "";
    $("topic").value = "";

    $("chapterResults").innerHTML = `
      <div class="chapter-list">
        ${chapters.map((chapter, index) => `
          <button type="button" class="chapter-option"
            data-chapter="${escapeHTML(chapter)}">
            <span>${String(index + 1).padStart(2, "0")}</span>
            ${escapeHTML(chapter)}
          </button>
        `).join("")}
      </div>
      <p style="font-size:11px;color:var(--muted);margin-top:12px">
        ${escapeHTML(data.notice || "Please verify chapter names with your official syllabus.")}
      </p>`;

    document.querySelectorAll(".chapter-option").forEach(btn => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".chapter-option").forEach(item =>
          item.classList.remove("selected")
        );
        btn.classList.add("selected");
        selectedChapter = btn.dataset.chapter;
        $("topic").value = selectedChapter;
      });
    });

    showMessage("Chapter suggestions ready! Ab apna chapter select karein.");
  } catch (error) {
    $("chapterResults").innerHTML = `
      <div class="empty-state">
        <b>Chapter suggestions unavailable</b>
        <span>${escapeHTML(error.message)}</span>
      </div>`;
    showMessage(error.message, true);
  } finally {
    setLoading(button, false, "✦ Suggest chapters");
  }
});

async function generateNotes(mode = "chapter") {
  const button = mode === "video" ? $("videoBtn") : $("generateBtn");

  const topic = $("topic").value.trim();
  const videoUrl = $("videoUrl").value.trim();
  const transcript = $("transcript").value.trim();

  if (mode === "chapter" && !topic) {
    showMessage("Pehle chapter select karein ya topic type karein.", true);
    return;
  }

  if (mode === "video" && !videoUrl) {
    showMessage("YouTube video link paste karein.", true);
    return;
  }

  const style = document.querySelector(
    'input[name="style"]:checked'
  ).value;

  setLoading(button, true, "Creating your notes...");

  $("resultSection").hidden = true;

  try {
    const response = await fetch("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        mode: mode === "video" ? "video" : "chapter",
        video_url: videoUrl,
        transcript,
        topic,
        board: $("board").value,
        medium: $("medium").value,
        klass: $("klass").value,
        subject: $("subject").value,
        language: $("language").value,
        style
      })
    });

    const data = await readResponse(response);

    latestNotes = data.notes || "";
    latestTitle = data.source || topic || "Study Notes";

    if (!latestNotes) {
      throw new Error("AI returned empty notes. Please try again.");
    }

    $("resultTitle").textContent = latestTitle;
    $("resultSource").textContent =
      `${$("klass").value} · ${$("subject").value} · ${$("board").value}`;

    $("notesOutput").innerHTML = markdownToHTML(latestNotes);

    if (window.MathJax && window.MathJax.typesetPromise) {
      await window.MathJax.typesetPromise([$("notesOutput")]);
    }
    $("resultSection").hidden = false;

    $("resultSection").scrollIntoView({
      behavior: "smooth",
      block: "start"
    });

    showMessage("Your study notes are ready!");
  } catch (error) {
    showMessage(error.message, true);
  } finally {
    setLoading(button, false, "✦ Generate my notes");
  }
}

$("generateBtn").addEventListener("click", () => generateNotes("chapter"));
$("videoBtn").addEventListener("click", () => generateNotes("video"));

$("downloadBtn").addEventListener("click", async () => {
  if (!latestNotes) {
    showMessage("Pehle notes generate karein.", true);
    return;
  }

  const button = $("downloadBtn");
  setLoading(button, true, "Preparing PDF...");

  try {
    const response = await fetch("/api/pdf", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title: latestTitle || "Study Notes",
        notes: latestNotes
      })
    });

    if (!response.ok) {
      let message = "PDF download failed.";
      try {
        const data = await response.json();
        message = data.detail || data.error || message;
      } catch (_) {}
      throw new Error(message);
    }

    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download =
      (latestTitle || "study_notes")
        .replace(/[^a-z0-9_-]/gi, "_")
        .slice(0, 60) + ".pdf";

    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);

    showMessage("Your PDF has been downloaded!");
  } catch (error) {
    showMessage(error.message, true);
  } finally {
    setLoading(button, false, "↓ Download PDF");
  }
});

$("themeToggle").addEventListener("click", () => {
  document.body.classList.toggle("dark");
  const dark = document.body.classList.contains("dark");
  $("themeToggle").textContent = dark ? "☀" : "☾";
  try {
    localStorage.setItem("notes-theme", dark ? "dark" : "light");
  } catch (_) {}
});

try {
  if (localStorage.getItem("notes-theme") === "dark") {
    document.body.classList.add("dark");
    $("themeToggle").textContent = "☀";
  }
} catch (_) {}

console.log("NOTES SE PADHO — Created by Adarsh");

