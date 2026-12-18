(() => {
  const STORAGE_KEY = "claimsaathi_case_id";
  let caseId = localStorage.getItem(STORAGE_KEY) || null;

  const $ = (id) => document.getElementById(id);

  function esc(val) {
    if (val === null || val === undefined) return "";
    return String(val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatDateIN(val) {
    if (!val) return "?";
    const m = String(val).trim().match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (m) return `${m[3]}-${m[2]}-${m[1]}`;
    return String(val);
  }

  function formatSeverityHi(sev) {
    if (sev === "minor") return "मामूली";
    if (sev === "serious") return "गंभीर";
    if (sev === "death") return "मृत्यु";
    return "अस्पष्ट";
  }

  function showError(msg) {
    const box = $("global-error");
    if (!msg) {
      box.classList.add("hidden");
      box.textContent = "";
      return;
    }
    box.textContent = msg;
    box.classList.remove("hidden");
  }

  async function apiJson(url, options = {}) {
    const resp = await fetch(url, options);
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      throw new Error(data.detail || `Request failed (${resp.status})`);
    }
    return data;
  }

  async function ensureCase() {
    if (caseId) {
      try {
        return await apiJson(`/api/cases/${caseId}`);
      } catch {
        caseId = null;
        localStorage.removeItem(STORAGE_KEY);
      }
    }
    const created = await apiJson("/api/cases", { method: "POST" });
    caseId = created.case_id;
    localStorage.setItem(STORAGE_KEY, caseId);
    return created;
  }

  function updateStepper(record) {
    const pills = document.querySelectorAll(".step-pill");
    const done = {
      1: Boolean(record.policy),
      2: Boolean(record.intake),
      3: Boolean(record.checks),
      4: Boolean(record.claim_file),
    };
    let activeStep = 1;
    if (done[1]) activeStep = 2;
    if (done[2]) activeStep = 3;
    if (done[3]) activeStep = 4;

    pills.forEach((pill) => {
      const s = Number(pill.dataset.step);
      pill.classList.remove("active", "done");
      if (done[s]) pill.classList.add("done");
      if (s === activeStep) pill.classList.add("active");
    });
  }

  function renderQuoteBadge(clause) {
    if (!clause) return "";
    if (clause.verified) {
      return `<span class="badge badge-ok">✓ सत्यापित (Page ${esc(clause.page)})</span>`;
    }
    if (clause.verification_status === "unverified_scanned_page") {
      return `<span class="badge badge-warn">⚠ Scanned page (Page ${esc(clause.page)}) — ब्रोकर से जांचें</span>`;
    }
    return `<span class="badge badge-danger">⚠ असत्यापित / Unverified (Page ${esc(clause.page)})</span>`;
  }

  function renderPolicy(policy) {
    const el = $("policy-result");
    if (!policy) {
      el.classList.add("hidden");
      return;
    }
    const exclsHtml = (policy.exclusions || [])
      .map(
        (ex) => `
        <div class="quote-card">
          <div><strong>${esc(ex.label || "Exclusion")}</strong> ${renderQuoteBadge(ex)}</div>
          <div>“${esc(ex.quote)}”</div>
        </div>`
      )
      .join("");

    const noticeHtml = policy.claim_notice_clause
      ? `<div class="quote-card">
           <div><strong>Claim Notice (${esc(policy.claim_notice_days ?? "?")} days)</strong> ${renderQuoteBadge(policy.claim_notice_clause)}</div>
           <div>“${esc(policy.claim_notice_clause.quote)}”</div>
         </div>`
      : "";

    el.innerHTML = `
      <div class="kv-grid">
        <div class="kv"><span class="k">बीमा कंपनी (Insurer)</span>${esc(policy.insurer_name || "[to be filled]")}</div>
        <div class="kv"><span class="k">पॉलिसी नंबर</span>${esc(policy.policy_number || "[to be filled]")}</div>
        <div class="kv"><span class="k">अवधि (Period)</span>${esc(formatDateIN(policy.period_from))} → ${esc(formatDateIN(policy.period_to))}</div>
        <div class="kv"><span class="k">कुल कर्मचारी</span>${esc(policy.employees_covered ?? "?")}</div>
      </div>
      <div><strong>पता (Address):</strong> ${esc(policy.insured_address || "[to be filled]")}</div>
      <div class="mt-sm"><strong>एक्सटेंशन:</strong> ${esc((policy.extensions || []).join(", ") || "None")}</div>
      <div class="mt-sm"><strong>क्लेम संपर्क:</strong> ${esc(policy.claim_contact || "[to be filled]")}</div>
      ${noticeHtml}
      <details class="mt-sm">
        <summary><strong>अपवाद / Exclusions (${(policy.exclusions || []).length}, Unverified: ${esc(policy.unverified_count)})</strong></summary>
        ${exclsHtml}
      </details>
    `;
    el.classList.remove("hidden");
  }

  function renderIntake(intake) {
    const el = $("intake-result");
    if (!intake) {
      el.classList.add("hidden");
      return;
    }
    const questions = intake.questions_hi || [];
    const qsHtml = questions
      .map(
        (q, idx) => `
        <div class="followup-item">
          <label class="followup-label" for="fq-${idx}">${esc(q)}</label>
          <input
            id="fq-${idx}"
            class="followup-input"
            type="text"
            data-question="${esc(q)}"
            placeholder="यहाँ छोटा जवाब लिखें…"
          />
        </div>`
      )
      .join("");

    el.innerHTML = `
      <div class="kv-grid">
        <div class="kv"><span class="k">दिनांक (Date)</span>${esc(intake.accident_date ? formatDateIN(intake.accident_date) : "अज्ञात")}</div>
        <div class="kv"><span class="k">भूमिका (Role)</span>${esc(intake.job_role || "अज्ञात")}</div>
        <div class="kv"><span class="k">गंभीरता (Severity)</span>${esc(formatSeverityHi(intake.severity))}</div>
        <div class="kv"><span class="k">अनुमानित छुट्टी</span>${esc(intake.expected_days_off ?? "अज्ञात")} दिन</div>
        <div class="kv"><span class="k">ESI कवर</span>${intake.esi_covered === true ? "हाँ (ESIC)" : intake.esi_covered === false ? "नहीं" : "स्पष्ट नहीं"}</div>
        <div class="kv"><span class="k">परिसर में (On premises)</span>${intake.on_premises === true ? "हाँ" : intake.on_premises === false ? "बाहर" : "स्पष्ट नहीं"}</div>
      </div>
      ${
        questions.length
          ? `<div class="alert alert-warn">
               <strong>कृपया नीचे छोटे जवाब लिखें (कहानी दोबारा लिखने की ज़रूरत नहीं):</strong>
               <div class="followup-list">${qsHtml}</div>
               <button id="btn-submit-followups" class="btn-primary btn-full mt-sm" type="button">
                 जवाब भेजें
               </button>
             </div>`
          : `<div class="alert alert-ok">मुख्य जानकारी मिल गई है। अब Step 3 में नियम जांचें।</div>`
      }
    `;
    el.classList.remove("hidden");

    const submitFollowupsBtn = $("btn-submit-followups");
    if (submitFollowupsBtn) {
      submitFollowupsBtn.onclick = () =>
        withBusy("btn-submit-followups", "intake-loading", async () => {
          const inputs = el.querySelectorAll(".followup-input");
          const pairs = [];
          inputs.forEach((inp) => {
            const ans = inp.value.trim();
            if (ans) {
              pairs.push(`${inp.dataset.question}: ${ans}`);
            }
          });
          if (!pairs.length) {
            throw new Error("कृपया कम से कम एक जवाब लिखें।");
          }
          await ensureCase();
          const rec = await apiJson(`/api/cases/${caseId}/intake`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: pairs.join("\n") }),
          });
          renderAll(rec);
        });
    }
  }

  function verdictStyle(cov) {
    if (cov === "likely_covered") return { cls: "alert-ok", label: "संभवतः कवर है (Likely Covered)" };
    if (cov === "esic_route") return { cls: "alert-esic", label: "ESIC क्लेम मार्ग (ESIC Route — WC नहीं)" };
    if (cov === "likely_excluded") return { cls: "alert-danger", label: "संभवतः बाहर है (Likely Excluded)" };
    return { cls: "alert-warn", label: "स्पष्ट नहीं / जांच ज़रूरी (Unclear)" };
  }

  function renderNearestDeadlineBanner(deadlines) {
    const dated = (deadlines || []).filter((d) => d.due_date);
    if (!dated.length) return "";
    const pool = dated.some((d) => d.urgent) ? dated.filter((d) => d.urgent) : dated;
    const sorted = [...pool].sort((a, b) => a.due_date.localeCompare(b.due_date));
    const nearestDate = sorted[0].due_date;
    const count = dated.filter((d) => d.due_date === nearestDate).length;
    const noun = count === 1 ? "सूचना ज़रूरी" : "सूचनाएं ज़रूरी";
    return `<div class="deadline-alert-banner" role="alert">⏰ ${esc(formatDateIN(nearestDate))} तक ${count} ${noun}</div>`;
  }

  function renderCitedBadge(c) {
    const isLaw =
      c.kind === "law" ||
      /code on social security|ss code|s\.73|s\.74|s\.82|धारा/i.test(c.clause || "");
    if (isLaw) {
      return '<span class="badge badge-law">📘 कानून</span>';
    }
    if (c.kind === "policy_schedule") {
      return '<span class="badge badge-ok">✓ शेड्यूल</span>';
    }
    return c.verified
      ? '<span class="badge badge-ok">✓ सत्यापित</span>'
      : '<span class="badge badge-danger">⚠ असत्यापित</span>';
  }

  function renderChecks(checks) {
    const el = $("check-result");
    if (!checks) {
      el.classList.add("hidden");
      return;
    }
    const st = verdictStyle(checks.coverage);
    const nearestBanner = renderNearestDeadlineBanner(checks.deadlines);

    const stopBanner = checks.stop_wc_flow
      ? `<div class="alert alert-esic"><strong>🛑 रुकें: यह ESIC क्लेम है!</strong> कर्मचारी ESIC में कवर है, इसलिए WC पॉलिसी में नहीं, बल्कि ESIC पोर्टल/शाखा में Form 12 जमा करें (Code on Social Security, 2020, s.73(3))।</div>`
      : "";

    const deadlinesHtml = (checks.deadlines || [])
      .map((d) => {
        const due = d.due_date
          ? `अंतिम तिथि: <strong>${esc(formatDateIN(d.due_date))}</strong> (${esc(d.days_remaining)} दिन शेष)`
          : "तारीख अज्ञात (दुर्घटना की तारीख भरें)";
        return `
          <div class="deadline-item">
            <div><strong>${esc(d.label_hi)}</strong> ${d.urgent ? '<span class="badge badge-danger">ज़रूरी</span>' : ""}</div>
            <div>${due}</div>
            <span class="source-tag">स्रोत: ${esc(d.source)}</span>
          </div>`;
      })
      .join("");

    const flagsHtml = (checks.flags || [])
      .map(
        (f) => `
        <div class="flag-item">
          <div>${esc(f.message_hi)}</div>
          <span class="source-tag">स्रोत: ${esc(f.source)}</span>
        </div>`
      )
      .join("");

    const proofHtml = (checks.proof_needed_hi || []).length
      ? `<div class="alert alert-warn"><strong>आवश्यक प्रमाण:</strong> ${esc(checks.proof_needed_hi.join(" | "))}</div>`
      : "";

    const citedHtml = (checks.cited_clauses || [])
      .map(
        (c) =>
          `<li>${esc(c.clause)} ${c.page ? `(p.${esc(c.page)})` : ""} ${renderCitedBadge(c)}</li>`
      )
      .join("");

    el.innerHTML = `
      ${nearestBanner}
      <div class="verdict-banner ${st.cls}">
        <div style="font-size:16px;font-weight:700;">${esc(st.label)}</div>
        <div style="margin-top:4px;">${esc(checks.headline_hi)}</div>
      </div>
      ${stopBanner}
      <p style="font-size:14px;">${esc(checks.reasoning_hi)}</p>
      ${proofHtml}
      <div class="mt-sm"><strong>समय-सीमा (Deadlines):</strong>${deadlinesHtml}</div>
      <div class="mt-sm"><strong>नियम जांच (Statutory Flags):</strong>${flagsHtml}</div>
      ${citedHtml ? `<div class="mt-sm"><strong>पॉलिसी क्लॉज़ व कानून:</strong><ul>${citedHtml}</ul></div>` : ""}
      <div class="alert alert-warn">${esc(checks.disclaimer_hi)}</div>
    `;
    el.classList.remove("hidden");
  }

  function highlightTbf(letter) {
    const normalized = String(letter || "").replace(/\\n/g, "\n");
    return esc(normalized).replace(
      /\[to be filled\]/gi,
      '<span class="tbf-mark">[to be filled]</span>'
    );
  }

  function renderDraft(pack) {
    const el = $("draft-result");
    if (!pack) {
      el.classList.add("hidden");
      return;
    }
    const summaryLines = (pack.owner_summary_hi || [])
      .map((line) => `<li>${esc(line)}</li>`)
      .join("");

    const checklistItems = (pack.document_checklist || [])
      .map(
        (item, idx) => `
        <li>
          <input type="checkbox" id="doc-${idx}" />
          <label for="doc-${idx}"><strong>${esc(item.doc_hi)}</strong><br/><span class="hint">${esc(item.doc_en)}</span></label>
        </li>`
      )
      .join("");

    el.innerHTML = `
      <div class="alert alert-warn"><strong>${esc(pack.banner_hi)}</strong><br/><span class="hint">${esc(pack.banner_en)}</span></div>

      <h3 class="mt-sm">मालिक के लिए 5-लाइन सारांश (Hindi Summary)</h3>
      <ol style="padding-left:20px;font-size:14px;">${summaryLines}</ol>

      <div class="btn-row no-print mt-sm">
        <button id="btn-copy-letter" class="btn-secondary" type="button">📋 पत्र कॉपी करें (Copy Letter)</button>
        <button id="btn-print-pack" class="btn-primary" type="button">🖨 प्रिंट / PDF सेव करें</button>
      </div>

      <h3 class="mt-sm">बीमा कंपनी को सूचना पत्र (Draft Intimation Letter)</h3>
      <div class="letter-box">${highlightTbf(pack.intimation_letter_en)}</div>

      <h3 class="mt-sm">दस्तावेज़ चेकलिस्ट (Document Checklist)</h3>
      <ul class="checklist">${checklistItems}</ul>
    `;
    el.classList.remove("hidden");

    $("btn-copy-letter").onclick = async () => {
      try {
        await navigator.clipboard.writeText(String(pack.intimation_letter_en || "").replace(/\\n/g, "\n"));
        $("btn-copy-letter").textContent = "✓ कॉपी हो गया!";
      } catch {
        showError("क्लिपबोर्ड कॉपी उपलब्ध नहीं है; कृपया टेक्स्ट चुनकर कॉपी करें।");
      }
    };
    $("btn-print-pack").onclick = () => window.print();
  }

  function renderAll(record) {
    updateStepper(record);
    renderPolicy(record.policy);
    renderIntake(record.intake);
    renderChecks(record.checks);
    renderDraft(record.claim_file);
  }

  async function withBusy(btnId, loadingId, fn) {
    showError("");
    const btn = $(btnId);
    const loader = $(loadingId);
    if (btn) btn.disabled = true;
    if (loader) loader.classList.remove("hidden");
    try {
      await fn();
    } catch (err) {
      showError(err.message || "कुछ त्रुटि हुई। कृपया पुनः प्रयास करें।");
    } finally {
      if (btn) btn.disabled = false;
      if (loader) loader.classList.add("hidden");
    }
  }

  $("btn-upload-policy").onclick = () =>
    withBusy("btn-upload-policy", "policy-loading", async () => {
      const input = $("policy-file");
      if (!input.files || !input.files[0]) {
        throw new Error("कृपया पहले PDF फाइल चुनें।");
      }
      await ensureCase();
      const fd = new FormData();
      fd.append("file", input.files[0]);
      const rec = await apiJson(`/api/cases/${caseId}/policy`, { method: "POST", body: fd });
      renderAll(rec);
    });

  $("btn-load-sample").onclick = () =>
    withBusy("btn-load-sample", "policy-loading", async () => {
      await ensureCase();
      const rec = await apiJson(`/api/cases/${caseId}/policy/sample`, { method: "POST" });
      renderAll(rec);
    });

  $("btn-submit-intake").onclick = () =>
    withBusy("btn-submit-intake", "intake-loading", async () => {
      const msg = $("intake-text").value.trim();
      if (!msg) throw new Error("कृपया दुर्घटना का विवरण लिखें।");
      await ensureCase();
      const rec = await apiJson(`/api/cases/${caseId}/intake`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: msg }),
      });
      renderAll(rec);
    });

  $("btn-run-check").onclick = () =>
    withBusy("btn-run-check", "check-loading", async () => {
      await ensureCase();
      const rec = await apiJson(`/api/cases/${caseId}/check`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      renderAll(rec);
    });

  $("btn-generate-draft").onclick = () =>
    withBusy("btn-generate-draft", "draft-loading", async () => {
      await ensureCase();
      const rec = await apiJson(`/api/cases/${caseId}/draft`, { method: "POST" });
      renderAll(rec);
    });

  // Extras: quick-tap chips
  document.querySelectorAll(".chip[data-append]").forEach((chip) => {
    chip.onclick = () => {
      const ta = $("intake-text");
      ta.value = (ta.value.trim() + " " + chip.dataset.append.trim()).trim();
      ta.focus();
    };
  });

  // Extras: Web Speech API (hi-IN)
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (SpeechRecognition) {
    const micBtn = $("btn-voice");
    micBtn.classList.remove("hidden");
    const recognition = new SpeechRecognition();
    recognition.lang = "hi-IN";
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    let listening = false;

    micBtn.onclick = () => {
      if (listening) {
        recognition.stop();
        return;
      }
      listening = true;
      micBtn.textContent = "⏹ सुन रहा है…";
      recognition.start();
    };
    recognition.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript || "";
      if (transcript) {
        const ta = $("intake-text");
        ta.value = (ta.value.trim() + " " + transcript).trim();
      }
    };
    recognition.onend = () => {
      listening = false;
      micBtn.textContent = "🎤 बोलकर लिखें (Hindi)";
    };
    recognition.onerror = () => {
      listening = false;
      micBtn.textContent = "🎤 बोलकर लिखें (Hindi)";
    };
  }

  // Extras: Delete Demo Session
  $("btn-delete-session").onclick = async () => {
    showError("");
    if (caseId) {
      await fetch(`/api/cases/${caseId}`, { method: "DELETE" }).catch(() => {});
      localStorage.removeItem(STORAGE_KEY);
      caseId = null;
    }
    $("policy-file").value = "";
    $("intake-text").value = "";
    renderAll({});
  };

  // Restore existing session on page reload
  if (caseId) {
    ensureCase().then(renderAll).catch(() => {});
  }
})();
