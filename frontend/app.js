(() => {
  const I18N = {
    en: {
      subtitle: "Agentic Indian Motor Insurance Claims & Governance",
      sign_in_title: "Sign in to ClaimPilot",
      sign_in_hint: "Use demo credentials below to explore Customer FNOL, Handler Workbench, or Admin Workflow Builder.",
      email: "Email",
      password: "Password",
      sign_in_btn: "Sign In",
      quick_demo: "Quick Demo Accounts",
      tab_claims: "Claims",
      tab_new_claim: "File FNOL Claim",
      tab_workflows: "No-Code Workflows",
      claims_queue: "Claims",
      file_claim_title: "File Motor Accident Claim (FNOL)",
    },
    hi: {
      subtitle: "एजेंटिक भारतीय मोटर बीमा क्लेम और गवर्नेंस प्लेटफ़ॉर्म",
      sign_in_title: "ClaimPilot में साइन इन करें",
      sign_in_hint: "कस्टमर FNOL, हैंडलर वर्कबेंच, या एडमिन वर्कफ़्लो बिल्डर देखने के लिए डेमो खातों का उपयोग करें।",
      email: "ईमेल",
      password: "पासवर्ड",
      sign_in_btn: "साइन इन करें",
      quick_demo: "डेमो खाते",
      tab_claims: "दावे (Claims)",
      tab_new_claim: "नया दावा दर्ज करें (FNOL)",
      tab_workflows: "नो-कोड वर्कफ़्लो",
      claims_queue: "दावे",
      file_claim_title: "मोटर दुर्घटना दावा दर्ज करें (FNOL)",
    },
  };

  const state = {
    token: localStorage.getItem("cp_token") || null,
    user: null,
    lang: localStorage.getItem("cp_lang") || "en",
    claims: [],
    selectedClaimId: null,
  };

  const $ = (id) => document.getElementById(id);

  function showToast(msg, isError = false) {
    const el = $("globalToast");
    el.textContent = msg;
    el.className = `alert ${isError ? "alert-error" : "alert-ok"}`;
    el.classList.remove("hidden");
    setTimeout(() => el.classList.add("hidden"), 5000);
  }

  function applyLang() {
    $("langToggle").value = state.lang;
    const dict = I18N[state.lang] || I18N.en;
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (dict[key]) el.textContent = dict[key];
    });
  }

  async function api(path, options = {}) {
    const headers = Object.assign({}, options.headers || {});
    if (state.token) headers["Authorization"] = `Bearer ${state.token}`;
    if (options.json !== undefined) {
      headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(options.json);
    }
    const resp = await fetch(path, { ...options, headers });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      const errMsg = data?.error?.message || `Request failed (${resp.status})`;
      throw new Error(errMsg);
    }
    return data;
  }

  function setLoggedInUI(user) {
    state.user = user;
    $("authSection").classList.add("hidden");
    $("appSection").classList.remove("hidden");
    $("userBadge").classList.remove("hidden");
    $("userName").textContent = user.full_name;
    $("userRole").textContent = user.role;
    $("tabWorkflows").classList.toggle("hidden", user.role !== "ADMIN" && user.role !== "HANDLER");
    $("incidentDate").value = new Date().toISOString().slice(0, 10);
    loadPolicies();
    loadClaims();
    if (user.role === "ADMIN" || user.role === "HANDLER") loadWorkflows();
  }

  function logout() {
    state.token = null;
    state.user = null;
    state.selectedClaimId = null;
    localStorage.removeItem("cp_token");
    $("authSection").classList.remove("hidden");
    $("appSection").classList.add("hidden");
    $("userBadge").classList.add("hidden");
  }

  async function loadPolicies() {
    try {
      const data = await api("/api/v1/policies");
      const sel = $("policySelect");
      sel.innerHTML = "";
      (data.policies || []).forEach((p) => {
        const opt = document.createElement("option");
        opt.value = p.id;
        opt.textContent = `${p.policy_number} — ${p.vehicle_make} ${p.vehicle_model} (${p.vehicle_reg_no}) [${p.coverage_type}${p.zero_dep_addon ? ", Zero-Dep" : ""}]`;
        sel.appendChild(opt);
      });
    } catch (e) {
      showToast(e.message, true);
    }
  }

  async function loadClaims() {
    try {
      const data = await api("/api/v1/claims");
      state.claims = data.claims || [];
      const list = $("claimsList");
      list.innerHTML = "";
      if (!state.claims.length) {
        list.innerHTML = `<p class="muted">No claims filed yet. Switch to "File FNOL Claim" to submit one.</p>`;
        return;
      }
      state.claims.forEach((c) => {
        const div = document.createElement("div");
        div.className = `list-item ${c.id === state.selectedClaimId ? "active" : ""}`;
        div.innerHTML = `
          <div class="card-header">
            <strong>${c.claim_number}</strong>
            <span class="pill pill-${c.status}">${c.status}</span>
          </div>
          <div class="muted">${c.incident_location} • ${c.incident_date}</div>
          <div class="muted">Est. Payable: ${c.estimated_settlement ? "₹" + c.estimated_settlement : "Pending"}</div>
        `;
        div.onclick = () => selectClaim(c.id);
        list.appendChild(div);
      });
      if (state.selectedClaimId) {
        const exists = state.claims.some((c) => c.id === state.selectedClaimId);
        if (exists) await selectClaim(state.selectedClaimId, false);
      }
    } catch (e) {
      showToast(e.message, true);
    }
  }

  async function selectClaim(claimId, rerenderList = true) {
    state.selectedClaimId = claimId;
    if (rerenderList) {
      document.querySelectorAll("#claimsList .list-item").forEach((el, idx) => {
        el.classList.toggle("active", state.claims[idx]?.id === claimId);
      });
    }
    try {
      const bundle = await api(`/api/v1/claims/${claimId}`);
      renderClaimDetail(bundle);
    } catch (e) {
      showToast(e.message, true);
    }
  }

  function renderClaimDetail(bundle) {
    const { claim, policy, messages, documents, workflow_runs, audit_events } = bundle;
    $("claimEmptyState").classList.add("hidden");
    $("claimDetailContent").classList.remove("hidden");
    $("detailClaimNumber").textContent = claim.claim_number;
    $("detailMeta").textContent = `${policy?.vehicle_make || ""} ${policy?.vehicle_model || ""} (${policy?.vehicle_reg_no || ""}) • ${claim.incident_location} • ${claim.incident_date}`;
    $("detailStatus").textContent = claim.status;
    $("detailStatus").className = `pill pill-${claim.status}`;

    // Settlement
    const sb = claim.settlement_breakdown || {};
    const sBox = $("settlementBox");
    if (sb.net_payable_estimate !== undefined) {
      const rows = [
        ["Gross Parts", `₹${sb.gross_parts_total}`],
        ["Depreciation", `- ₹${sb.depreciation_total}`],
        ["Labor + GST (18%)", `₹${sb.labor_total} + ₹${sb.gst_total}`],
        ["Compulsory Deductible", `- ₹${sb.compulsory_deductible}`],
        ["Voluntary Deductible", `- ₹${sb.voluntary_deductible}`],
        ["Net Payable Estimate", `₹${sb.net_payable_estimate}`],
      ];
      sBox.innerHTML = rows.map(([k, v]) => `<div class="kv-row"><span>${k}</span><strong>${v}</strong></div>`).join("");
    } else {
      sBox.innerHTML = `<span class="muted">No settlement computed yet.</span>`;
    }

    // Checker
    const ch = claim.checker_report || {};
    const cBox = $("checkerBox");
    if (ch.verdict) {
      const findingsHtml = (ch.findings || []).map((f) => `<li><strong>[${f.severity}]</strong> ${f.message}</li>`).join("");
      cBox.innerHTML = `
        <span class="pill pill-${ch.verdict}">${ch.verdict}</span>
        <p class="muted">${ch.summary || ""}</p>
        <ul>${findingsHtml || "<li>All checks passed</li>"}</ul>
      `;
    } else {
      cBox.innerHTML = `<span class="muted">Checker has not executed yet.</span>`;
    }

    // Handler/Admin actions
    const isStaff = state.user && (state.user.role === "HANDLER" || state.user.role === "ADMIN");
    const isFinal = claim.status === "APPROVED" || claim.status === "REJECTED";
    $("handlerActionsBox").classList.toggle("hidden", !isStaff || isFinal);
    $("overrideWrap").classList.toggle("hidden", !(state.user?.role === "ADMIN" && ch.verdict === "BLOCK"));

    // Documents
    const missing = claim.missing_docs || [];
    $("missingDocsNotice").textContent = missing.length ? `Missing required documents: ${missing.join(", ")}` : "All required documents received.";
    $("documentsList").innerHTML = (documents || []).length
      ? documents.map((d) => `<li><span><strong>${d.doc_type}</strong> — ${d.original_filename}</span><span class="muted">${(d.size_bytes / 1024).toFixed(1)} KB</span></li>`).join("")
      : `<li class="muted">No documents uploaded yet.</li>`;

    // Chat
    const chatBox = $("chatMessages");
    chatBox.innerHTML = (messages || []).map((m) => `<div class="msg msg-${m.sender_role}"><strong>${m.sender_role}</strong> (${m.language})<br/>${escapeHtml(m.content)}</div>`).join("");
    chatBox.scrollTop = chatBox.scrollHeight;

    // Workflow Runs
    const runsBox = $("workflowRunsBox");
    runsBox.innerHTML = (workflow_runs || []).map((r) => {
      const steps = (r.steps || []).map((s) => `
        <div class="dag-step">
          <span><strong>${s.step_id}</strong> (${s.tool_name}) • attempts: ${s.attempt_count}</span>
          <span class="pill pill-${s.status}">${s.status}</span>
        </div>
      `).join("");
      return `<div style="margin-bottom:10px;"><div><strong>Run ${r.id}</strong> <span class="pill pill-${r.status}">${r.status}</span></div>${steps}</div>`;
    }).join("") || `<span class="muted">No runs recorded.</span>`;

    // Audit Log
    $("auditLogBox").innerHTML = (audit_events || []).map((a) => `
      <div><code>${a.created_at}</code> <strong>${a.event_type}</strong> (${a.actor_role})</div>
    `).join("");
  }

  function escapeHtml(str) {
    return String(str).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  async function loadWorkflows() {
    try {
      const data = await api("/api/v1/workflows");
      const box = $("workflowsList");
      box.innerHTML = (data.workflows || []).map((w) => {
        const steps = (w.spec?.steps || []).map((s) => `${s.id}→${s.tool}`).join(" | ");
        return `
          <div class="subcard">
            <div class="card-header">
              <strong>${w.name} (v${w.version})</strong>
              <span class="pill ${w.is_active ? "pill-APPROVED" : ""}">${w.is_active ? "ACTIVE" : "INACTIVE"}</span>
            </div>
            <p class="muted">${escapeHtml(w.description_nl)}</p>
            <div class="muted" style="font-size:0.78rem;">Threshold: ₹${w.spec?.manual_review_threshold_inr} • Steps: ${steps}</div>
            ${(!w.is_active && state.user?.role === "ADMIN") ? `<button class="btn btn-outline activate-wf" data-id="${w.id}" style="margin-top:8px;">Activate Version</button>` : ""}
          </div>
        `;
      }).join("");
      box.querySelectorAll(".activate-wf").forEach((btn) => {
        btn.onclick = async () => {
          try {
            await api("/api/v1/workflows/activate", { method: "POST", json: { workflow_id: btn.dataset.id } });
            showToast("Workflow activated.");
            loadWorkflows();
          } catch (e) { showToast(e.message, true); }
        };
      });
    } catch (e) {
      showToast(e.message, true);
    }
  }

  // Event Bindings
  $("langToggle").onchange = (e) => {
    state.lang = e.target.value;
    localStorage.setItem("cp_lang", state.lang);
    applyLang();
  };

  $("logoutBtn").onclick = logout;

  document.querySelectorAll(".demo-login").forEach((btn) => {
    btn.onclick = () => {
      $("loginEmail").value = btn.dataset.email;
      $("loginPassword").value = btn.dataset.pass;
      $("loginForm").requestSubmit();
    };
  });

  $("loginForm").onsubmit = async (e) => {
    e.preventDefault();
    $("authError").classList.add("hidden");
    try {
      const data = await api("/api/v1/auth/login", {
        method: "POST",
        json: { email: $("loginEmail").value, password: $("loginPassword").value },
      });
      state.token = data.access_token;
      localStorage.setItem("cp_token", state.token);
      setLoggedInUI(data.user);
    } catch (err) {
      $("authError").textContent = err.message;
      $("authError").classList.remove("hidden");
    }
  };

  document.querySelectorAll("#mainTabs .tab").forEach((tab) => {
    tab.onclick = () => {
      document.querySelectorAll("#mainTabs .tab").forEach((t) => t.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.add("hidden"));
      tab.classList.add("active");
      $(tab.dataset.tab).classList.remove("hidden");
    };
  });

  $("refreshClaimsBtn").onclick = loadClaims;
  $("refreshWorkflowsBtn").onclick = loadWorkflows;

  $("newClaimForm").onsubmit = async (e) => {
    e.preventDefault();
    try {
      const bundle = await api("/api/v1/claims", {
        method: "POST",
        headers: { "Idempotency-Key": `ui-${Date.now()}` },
        json: {
          policy_id: $("policySelect").value,
          incident_date: $("incidentDate").value,
          incident_location: $("incidentLocation").value,
          incident_description: $("incidentDescription").value,
          third_party_involved: $("thirdPartyInvolved").checked,
          drivable: $("vehicleDrivable").checked,
          language: state.lang,
        },
      });
      showToast(`Claim ${bundle.claim.claim_number} submitted and processed.`);
      $("incidentDescription").value = "";
      document.querySelector('[data-tab="claimsTab"]').click();
      await loadClaims();
      await selectClaim(bundle.claim.id);
    } catch (err) {
      showToast(err.message, true);
    }
  };

  $("uploadDocForm").onsubmit = async (e) => {
    e.preventDefault();
    if (!state.selectedClaimId) return;
    const file = $("uploadFileInput").files[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("doc_type", $("uploadDocType").value);
    fd.append("damage_zone", $("uploadDamageZone").value);
    fd.append("file", file);
    try {
      const res = await api(`/api/v1/claims/${state.selectedClaimId}/documents`, { method: "POST", body: fd });
      showToast(`Uploaded ${res.document.original_filename} and re-ran workflow.`);
      $("uploadFileInput").value = "";
      renderClaimDetail(res);
      loadClaims();
    } catch (err) {
      showToast(err.message, true);
    }
  };

  $("chatForm").onsubmit = async (e) => {
    e.preventDefault();
    if (!state.selectedClaimId) return;
    const msg = $("chatInput").value.trim();
    if (!msg) return;
    try {
      await api(`/api/v1/claims/${state.selectedClaimId}/messages`, {
        method: "POST",
        json: { message: msg, language: state.lang },
      });
      $("chatInput").value = "";
      await selectClaim(state.selectedClaimId, false);
    } catch (err) {
      showToast(err.message, true);
    }
  };

  async function submitDecision(decision) {
    if (!state.selectedClaimId) return;
    const reason = $("decisionReason").value.trim();
    if (reason.length < 5) {
      showToast("Please provide a decision reason (at least 5 characters).", true);
      return;
    }
    try {
      const bundle = await api(`/api/v1/claims/${state.selectedClaimId}/decision`, {
        method: "POST",
        json: {
          decision,
          reason,
          override_checker_block: $("overrideCheckerBlock").checked,
        },
      });
      showToast(`Claim ${bundle.claim.claim_number} marked ${bundle.claim.status}.`);
      $("decisionReason").value = "";
      renderClaimDetail(bundle);
      loadClaims();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  $("approveBtn").onclick = () => submitDecision("APPROVE");
  $("rejectBtn").onclick = () => submitDecision("REJECT");

  $("retryWorkflowBtn").onclick = async () => {
    if (!state.selectedClaimId) return;
    try {
      const bundle = await api(`/api/v1/claims/${state.selectedClaimId}/retry`, {
        method: "POST",
        json: { resume_from_failed: true, clear_simulated_failures: true },
      });
      showToast("Workflow retried and completed.");
      renderClaimDetail(bundle);
      loadClaims();
    } catch (err) {
      showToast(err.message, true);
    }
  };

  $("compileWorkflowForm").onsubmit = async (e) => {
    e.preventDefault();
    try {
      const res = await api("/api/v1/workflows/compile", {
        method: "POST",
        json: {
          name: $("wfName").value,
          description_nl: $("wfDescription").value,
          activate: $("wfActivate").checked,
        },
      });
      showToast(`Compiled workflow ${res.workflow.name} v${res.workflow.version}.`);
      loadWorkflows();
    } catch (err) {
      showToast(err.message, true);
    }
  };

  // Boot
  applyLang();
  if (state.token) {
    api("/api/v1/auth/me")
      .then((d) => setLoggedInUI(d.user))
      .catch(() => logout());
  }
})();
