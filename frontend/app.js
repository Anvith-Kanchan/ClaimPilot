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
      demo_customer: "File and track your own claim.",
      demo_customer_hi: "Customer flow in Hindi.",
      demo_handler: "Review claims and record decisions.",
      demo_admin: "Handle escalations and manage workflows.",
      dark_mode: "Dark mode",
      light_mode: "Light mode",
      switch_to_dark_mode: "Switch to dark mode",
      switch_to_light_mode: "Switch to light mode",
      tab_claims: "Claims",
      tab_new_claim: "File FNOL Claim",
      tab_workflows: "No-Code Workflows",
      claims_queue: "Claims",
      file_claim_title: "File Motor Accident Claim (FNOL)",
      tab_my_claims: "My claims",
      tab_claims_queue: "Claims queue",
      tab_file_claim: "File a claim",
      tab_view_workflows: "View workflows",
      tab_manage_workflows: "Manage workflows",
      no_customer_claims: "No claims yet. Start by filing your first claim.",
      no_staff_claims: "No claims are awaiting review. New customer claims will appear here.",
      empty_customer_claim: "Select one of your claims to check its status, estimate, and document requests.",
      empty_staff_claim: "Select a claim to review its documents, workflow checks, and settlement.",
      workflow_read_only: "Workflows are view-only for handlers. An admin creates and activates workflow versions.",
      incident_location_hint: "Enter the accident location (at least 2 characters).",
      incident_description_hint: "Describe what happened and the damage (at least 10 characters).",
      incident_location_validation: "Enter a location with at least 2 non-space characters.",
      incident_description_validation: "Describe the incident using at least 10 non-space characters.",
      chat_hint: "Ask about claim status, missing documents, the estimated amount, or next steps. Replies follow the selected language; Hindi-script messages are detected automatically.",
      role_guides: {
        CUSTOMER: {
          label: "CUSTOMER FLOW",
          title: "Your claim, step by step",
          intro: "You provide the claim details and documents, then follow progress and requests for more information.",
          steps: [
            "File a claim using the policy for the damaged vehicle.",
            "Upload requested documents: RC, driving license, damage photos, and an FIR when required.",
            "Track the review and reply to follow-up messages. A human reviewer makes the final decision.",
          ],
          primary: "File a claim",
          secondary: "View my claims",
        },
        HANDLER: {
          label: "CLAIMS HANDLER FLOW",
          title: "Review claims and record decisions",
          intro: "Your job is to check the evidence and record an auditable decision, not to change workflow rules.",
          steps: [
            "Open a claim from the queue and review its documents, settlement estimate, and checker findings.",
            "If processing failed or documents changed, use Retry / Resume Workflow.",
            "Approve or reject with a reason. Escalate high-value or checker-BLOCK cases to an admin.",
          ],
          primary: "Open claims queue",
          secondary: "View workflows",
        },
        ADMIN: {
          label: "ADMIN FLOW",
          title: "Handle escalations and workflow governance",
          intro: "You handle decisions outside handler authority and maintain the rules that drive claim processing.",
          steps: [
            "Review escalated claims, including high-value cases and checker-BLOCK findings.",
            "Record a reason for decisions. Override a checker BLOCK only when justified.",
            "Create and activate versioned workflows. Handlers can view workflows but cannot change them.",
          ],
          primary: "Open claims queue",
          secondary: "Manage workflows",
        },
      },
    },
    hi: {
      subtitle: "एजेंटिक भारतीय मोटर बीमा क्लेम और गवर्नेंस प्लेटफ़ॉर्म",
      sign_in_title: "ClaimPilot में साइन इन करें",
      sign_in_hint: "कस्टमर FNOL, हैंडलर वर्कबेंच, या एडमिन वर्कफ़्लो बिल्डर देखने के लिए डेमो खातों का उपयोग करें।",
      email: "ईमेल",
      password: "पासवर्ड",
      sign_in_btn: "साइन इन करें",
      quick_demo: "डेमो खाते",
      demo_customer: "अपना दावा दर्ज करें और उसकी स्थिति देखें।",
      demo_customer_hi: "हिंदी में ग्राहक का दावा प्रवाह।",
      demo_handler: "दावों की समीक्षा करें और निर्णय दर्ज करें।",
      demo_admin: "एस्केलेशन संभालें और वर्कफ़्लो प्रबंधित करें।",
      dark_mode: "डार्क मोड",
      light_mode: "लाइट मोड",
      switch_to_dark_mode: "डार्क मोड पर जाएं",
      switch_to_light_mode: "लाइट मोड पर जाएं",
      tab_claims: "दावे (Claims)",
      tab_new_claim: "नया दावा दर्ज करें (FNOL)",
      tab_workflows: "नो-कोड वर्कफ़्लो",
      claims_queue: "दावे",
      file_claim_title: "मोटर दुर्घटना दावा दर्ज करें (FNOL)",
      tab_my_claims: "मेरे दावे",
      tab_claims_queue: "दावों की कतार",
      tab_file_claim: "दावा दर्ज करें",
      tab_view_workflows: "वर्कफ़्लो देखें",
      tab_manage_workflows: "वर्कफ़्लो प्रबंधित करें",
      no_customer_claims: "अभी कोई दावा नहीं है। पहला दावा दर्ज करें।",
      no_staff_claims: "समीक्षा के लिए कोई दावा नहीं है। नए ग्राहक दावे यहां दिखेंगे।",
      empty_customer_claim: "स्थिति, अनुमान और मांगे गए दस्तावेज़ देखने के लिए अपना दावा चुनें।",
      empty_staff_claim: "दस्तावेज़, वर्कफ़्लो जांच और सेटलमेंट देखने के लिए दावा चुनें।",
      workflow_read_only: "हैंडलर वर्कफ़्लो केवल देख सकते हैं। एडमिन वर्कफ़्लो संस्करण बनाते और सक्रिय करते हैं।",
      incident_location_hint: "दुर्घटना का स्थान दर्ज करें (कम से कम 2 अक्षर)।",
      incident_description_hint: "घटना और क्षति का वर्णन करें (कम से कम 10 अक्षर)।",
      incident_location_validation: "कम से कम 2 गैर-रिक्त अक्षरों वाला स्थान दर्ज करें।",
      incident_description_validation: "घटना का वर्णन कम से कम 10 गैर-रिक्त अक्षरों में करें।",
      chat_hint: "दावे की स्थिति, लंबित दस्तावेज़, अनुमानित राशि या अगले कदम पूछें। जवाब चुनी गई भाषा में होगा; हिंदी लिपि का संदेश अपने आप पहचाना जाता है।",
      role_guides: {
        CUSTOMER: {
          label: "ग्राहक का दावा प्रवाह",
          title: "आपका दावा, चरण-दर-चरण",
          intro: "दावे की जानकारी और दस्तावेज़ दें, फिर स्थिति और अतिरिक्त जानकारी के अनुरोध देखें।",
          steps: [
            "क्षतिग्रस्त वाहन की पॉलिसी चुनकर दावा दर्ज करें।",
            "मांगे गए दस्तावेज़ अपलोड करें: RC, ड्राइविंग लाइसेंस, क्षति की तस्वीरें और जरूरत होने पर FIR।",
            "समीक्षा की स्थिति देखें और आगे की जानकारी के अनुरोधों का जवाब दें। अंतिम निर्णय मानव समीक्षक करता है।",
          ],
          primary: "दावा दर्ज करें",
          secondary: "मेरे दावे देखें",
        },
        HANDLER: {
          label: "क्लेम हैंडलर प्रवाह",
          title: "दावों की समीक्षा करें और निर्णय दर्ज करें",
          intro: "आपका काम साक्ष्यों की जांच और ऑडिट योग्य निर्णय दर्ज करना है, वर्कफ़्लो नियम बदलना नहीं।",
          steps: [
            "कतार से दावा खोलें और दस्तावेज़, सेटलमेंट अनुमान तथा चेकर निष्कर्ष जांचें।",
            "प्रक्रिया विफल हो या दस्तावेज़ बदलें तो Retry / Resume Workflow चुनें।",
            "कारण सहित मंजूर या अस्वीकार करें। अधिक राशि या checker-BLOCK मामले एडमिन को भेजें।",
          ],
          primary: "दावों की कतार खोलें",
          secondary: "वर्कफ़्लो देखें",
        },
        ADMIN: {
          label: "एडमिन प्रवाह",
          title: "एस्केलेशन और वर्कफ़्लो नियंत्रण",
          intro: "आप हैंडलर की सीमा से बाहर के निर्णय और दावा प्रक्रिया के नियम संभालते हैं।",
          steps: [
            "एस्केलेट किए गए दावे, अधिक राशि वाले मामले और checker-BLOCK निष्कर्ष जांचें।",
            "हर निर्णय का कारण दर्ज करें। checker BLOCK को केवल उचित कारण होने पर ही ओवरराइड करें।",
            "संस्करणित वर्कफ़्लो बनाएं और सक्रिय करें। हैंडलर उन्हें देख सकते हैं, बदल नहीं सकते।",
          ],
          primary: "दावों की कतार खोलें",
          secondary: "वर्कफ़्लो प्रबंधित करें",
        },
      },
    },
  };

  const state = {
    token: localStorage.getItem("cp_token") || null,
    user: null,
    lang: localStorage.getItem("cp_lang") || "en",
    theme: document.documentElement.dataset.theme === "dark" ? "dark" : "light",
    claims: [],
    selectedClaimId: null,
    documentPreviewUrl: null,
    workflowSpec: null,
    workflowTools: [],
    workflowToolCatalogFields: [],
    workflowSelectedStepId: null,
    workflowInvalidStepIds: [],
    workflowSimulation: null,
    workflowDragActive: false,
    workflowVersions: [],
    workflowJobPolling: null,
  };

  const $ = (id) => document.getElementById(id);

  function applyTheme() {
    const isDark = state.theme === "dark";
    const dict = I18N[state.lang] || I18N.en;
    const toggle = $("themeToggle");
    document.documentElement.dataset.theme = state.theme;
    toggle.textContent = isDark ? dict.light_mode : dict.dark_mode;
    toggle.setAttribute("aria-label", isDark ? dict.switch_to_light_mode : dict.switch_to_dark_mode);
    toggle.setAttribute("aria-pressed", String(isDark));
  }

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
    applyTheme();
    if (state.user) renderRoleUI();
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
    renderRoleUI();
    showTab("claimsTab");
    $("incidentDate").value = new Date().toISOString().slice(0, 10);
    loadPolicies();
    loadClaims();
    if (user.role === "ADMIN" || user.role === "HANDLER") loadWorkflows();
    if (user.role === "ADMIN") loadWorkflowToolCatalog();
  }

  function renderRoleUI() {
    if (!state.user) {
      $("roleGuide").classList.add("hidden");
      return;
    }

    const dict = I18N[state.lang] || I18N.en;
    const role = state.user.role;
    const guide = dict.role_guides[role];
    const isCustomer = role === "CUSTOMER";
    const isHandler = role === "HANDLER";
    const isAdmin = role === "ADMIN";

    $("roleGuide").classList.remove("hidden");
    $("roleGuideLabel").textContent = guide.label;
    $("roleGuideTitle").textContent = guide.title;
    $("roleGuideIntro").textContent = guide.intro;
    $("roleGuideSteps").innerHTML = "";
    guide.steps.forEach((step) => {
      const item = document.createElement("li");
      item.textContent = step;
      $("roleGuideSteps").appendChild(item);
    });

    $("roleGuidePrimaryAction").textContent = guide.primary;
    $("roleGuidePrimaryAction").dataset.tab = isCustomer ? "newClaimTab" : "claimsTab";
    $("roleGuideSecondaryAction").textContent = guide.secondary;
    $("roleGuideSecondaryAction").dataset.tab = isCustomer ? "claimsTab" : "workflowsTab";
    $("tabClaims").textContent = isCustomer ? dict.tab_my_claims : dict.tab_claims_queue;
    $("claimsHeading").textContent = isCustomer ? dict.tab_my_claims : dict.tab_claims_queue;
    $("tabNewClaim").textContent = dict.tab_file_claim;
    $("tabWorkflows").textContent = isAdmin ? dict.tab_manage_workflows : dict.tab_view_workflows;
    $("tabNewClaim").classList.toggle("hidden", !isCustomer);
    $("tabWorkflows").classList.toggle("hidden", isCustomer);
    $("workflowBuilderPanel").classList.toggle("hidden", !isAdmin);
    $("workflowReadOnlyNotice").classList.toggle("hidden", !isHandler);
    $("workflowReadOnlyNotice").textContent = dict.workflow_read_only;
    $("workflowLayout").classList.toggle("read-only", isHandler);
    $("claimEmptyState").textContent = isCustomer ? dict.empty_customer_claim : dict.empty_staff_claim;
  }

  function showTab(tabId) {
    const tab = document.querySelector(`#mainTabs .tab[data-tab="${tabId}"]`);
    if (!tab || tab.classList.contains("hidden")) return;
    document.querySelectorAll("#mainTabs .tab").forEach((item) => item.classList.toggle("active", item === tab));
    document.querySelectorAll(".tab-panel").forEach((panel) => panel.classList.toggle("hidden", panel.id !== tabId));
  }

  function logout() {
    state.token = null;
    state.user = null;
    state.selectedClaimId = null;
    if (state.workflowJobPolling?.timer) window.clearTimeout(state.workflowJobPolling.timer);
    state.workflowJobPolling = null;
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

  function updateWorkflowRunStatus(message, status) {
    const element = $("workflowRunStatus");
    if (!element) return;
    element.textContent = message;
    element.className = "workflow-run-status workflow-run-" + (status || "working");
    element.classList.remove("hidden");
  }

  function workflowStatusLabel(value) {
    return String(value || "UNKNOWN").replaceAll("_", " ").toLowerCase();
  }

  function monitorWorkflowJob(job, claimId) {
    if (!job || !job.id) return;
    if (state.workflowJobPolling && state.workflowJobPolling.timer) window.clearTimeout(state.workflowJobPolling.timer);
    const monitor = { jobId: job.id, claimId: claimId, attempt: 0, timer: null, status: job.status || "QUEUED", claimStatus: "PROCESSING" };
    state.workflowJobPolling = monitor;
    updateWorkflowRunStatus("Background workflow queued · job " + monitor.jobId + ". This claim will update as processing progresses.", "queued");
    async function poll() {
      if (state.workflowJobPolling !== monitor || !state.token) return;
      monitor.attempt += 1;
      try {
        const results = await Promise.all([
          api("/api/v1/jobs/" + encodeURIComponent(monitor.jobId)),
          api("/api/v1/claims/" + encodeURIComponent(claimId) + "/events"),
        ]);
        const jobResponse = results[0];
        const eventResponse = results[1];
        monitor.status = (jobResponse.job && jobResponse.job.status) || monitor.status;
        monitor.claimStatus = jobResponse.claim_status;
        const latestRun = (eventResponse.workflow_runs || [])[0];
        const runSuffix = latestRun && latestRun.status ? " · run " + workflowStatusLabel(latestRun.status) : "";
        const message = "Background workflow " + workflowStatusLabel(monitor.status) + " · claim " + workflowStatusLabel(monitor.claimStatus) + runSuffix + " · job " + monitor.jobId;
        if (state.selectedClaimId === claimId) {
          const bundle = await api("/api/v1/claims/" + encodeURIComponent(claimId));
          if (state.workflowJobPolling === monitor && state.selectedClaimId === claimId) {
            renderClaimDetail(bundle);
            updateWorkflowRunStatus(message, monitor.status === "COMPLETED" ? "complete" : "working");
          }
        }
        if (["COMPLETED", "DEAD_LETTER", "FAILED", "CANCELLED"].includes(monitor.status)) {
          state.workflowJobPolling = null;
          await loadClaims();
          if (state.selectedClaimId === claimId) await selectClaim(claimId, false);
          const failed = monitor.status !== "COMPLETED";
          if (state.selectedClaimId === claimId) updateWorkflowRunStatus(failed ? "Background workflow ended in " + workflowStatusLabel(monitor.status) + ". The claim is available for human review or a permitted retry." : "Workflow completed · claim status " + workflowStatusLabel(monitor.claimStatus) + ".", failed ? "failed" : "complete");
          showToast(failed ? "Background workflow " + workflowStatusLabel(monitor.status) + "." : "Background workflow completed.", failed);
          return;
        }
      } catch (error) {
        if (state.selectedClaimId === claimId) updateWorkflowRunStatus("Workflow status temporarily unavailable; polling will retry. " + error.message, "working");
      }
      if (monitor.attempt >= 180) {
        state.workflowJobPolling = null;
        if (state.selectedClaimId === claimId) updateWorkflowRunStatus("Automatic status refresh paused after 6 minutes. Refresh the claim to see its latest state.", "paused");
        return;
      }
      monitor.timer = window.setTimeout(poll, 2000);
    }
    monitor.timer = window.setTimeout(poll, 500);
  }
  async function loadClaims() {
    try {
      const data = await api("/api/v1/claims");
      state.claims = data.claims || [];
      const list = $("claimsList");
      list.innerHTML = "";
      if (!state.claims.length) {
        const dict = I18N[state.lang] || I18N.en;
        const emptyMessage = state.user?.role === "CUSTOMER" ? dict.no_customer_claims : dict.no_staff_claims;
        list.textContent = "";
        const emptyState = document.createElement("p");
        emptyState.className = "muted";
        emptyState.textContent = emptyMessage;
        list.appendChild(emptyState);
        return;
      }
      state.claims.forEach((c) => {
        const div = document.createElement("div");
        div.className = `list-item ${c.id === state.selectedClaimId ? "active" : ""}`;
        div.innerHTML = `
          <div class="card-header">
            <strong>${escapeHtml(c.claim_number)}</strong>
            <span class="pill pill-${escapeHtml(c.status)}">${escapeHtml(c.status)}</span>
          </div>
          <div class="muted">${escapeHtml(c.incident_location)} • ${escapeHtml(c.incident_date)}</div>
          <div class="muted">Est. Payable: ${c.estimated_settlement ? "₹" + escapeHtml(c.estimated_settlement) : "Pending"}</div>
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
    const { claim, policy, messages, documents, audit_events } = bundle;
    $("claimEmptyState").classList.add("hidden");
    $("claimDetailContent").classList.remove("hidden");
    $("detailClaimNumber").textContent = claim.claim_number;
    $("detailMeta").textContent = `${policy?.vehicle_make || ""} ${policy?.vehicle_model || ""} (${policy?.vehicle_reg_no || ""}) • ${claim.incident_location} • ${claim.incident_date}`;
    $("detailStatus").textContent = claim.status;
    $("detailStatus").className = `pill pill-${claim.status}`;
    const activeMonitor = state.workflowJobPolling;
    if (activeMonitor && activeMonitor.claimId === claim.id) {
      updateWorkflowRunStatus("Background workflow " + workflowStatusLabel(activeMonitor.status) + " · job " + activeMonitor.jobId, activeMonitor.status === "QUEUED" ? "queued" : "working");
    } else {
      $("workflowRunStatus").classList.add("hidden");
    }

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
      const findingsHtml = (ch.findings || []).map((f) => `<li><strong>[${escapeHtml(f.severity)}]</strong> ${escapeHtml(f.message)}</li>`).join("");
      cBox.innerHTML = `
        <span class="pill pill-${escapeHtml(ch.verdict)}">${escapeHtml(ch.verdict)}</span>
        <p class="muted">${escapeHtml(ch.summary || "")}</p>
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
      ? documents.map((d) => {
        const canPreview = (d.mime_type || "").startsWith("image/");
        return `
          <li>
            <span><strong>${escapeHtml(d.doc_type)}</strong> — ${escapeHtml(d.original_filename)} <span class="muted">(${(d.size_bytes / 1024).toFixed(1)} KB)</span></span>
            <div class="doc-actions">
              ${canPreview ? `<button type="button" class="btn btn-outline view-document" data-document-id="${escapeHtml(d.id)}" data-filename="${escapeHtml(d.original_filename)}">View</button>` : ""}
              <button type="button" class="btn btn-outline download-document" data-document-id="${escapeHtml(d.id)}" data-filename="${escapeHtml(d.original_filename)}">Download</button>
            </div>
          </li>
        `;
      }).join("")
      : `<li class="muted">No documents uploaded yet.</li>`;
    $("documentsList").querySelectorAll(".view-document").forEach((button) => {
      button.onclick = () => previewDocument(button.dataset.documentId, button.dataset.filename);
    });
    $("documentsList").querySelectorAll(".download-document").forEach((button) => {
      button.onclick = () => downloadDocument(button.dataset.documentId, button.dataset.filename);
    });

    // Chat
    const chatBox = $("chatMessages");
    chatBox.innerHTML = (messages || []).map((m) => `<div class="msg msg-${escapeHtml(m.sender_role)}"><strong>${escapeHtml(m.sender_role)}</strong> (${escapeHtml(m.language)})<br/>${escapeHtml(m.content)}</div>`).join("");
    chatBox.scrollTop = chatBox.scrollHeight;

    // Audit Log
    $("auditLogBox").innerHTML = (audit_events || []).map((a) => `
      <div class="audit-event">
        <div><code>${escapeHtml(a.created_at)}</code> <strong>${escapeHtml(a.event_type)}</strong> (${escapeHtml(a.actor_role)})</div>
        ${a.payload?.reason ? `<p class="audit-reason"><strong>Review comment:</strong> ${escapeHtml(a.payload.reason)}</p>` : ""}
      </div>
    `).join("");
  }

  function escapeHtml(str) {
    return String(str).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  async function fetchDocumentFile(documentId) {
    const response = await fetch(
      `/api/v1/claims/${encodeURIComponent(state.selectedClaimId)}/documents/${encodeURIComponent(documentId)}`,
      { headers: { Authorization: `Bearer ${state.token}` } },
    );
    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      throw new Error(data?.error?.message || `Unable to retrieve document (${response.status})`);
    }
    return response.blob();
  }

  async function previewDocument(documentId, filename) {
    if (!state.selectedClaimId || !state.token) return;
    try {
      const blob = await fetchDocumentFile(documentId);
      if (state.documentPreviewUrl) URL.revokeObjectURL(state.documentPreviewUrl);
      state.documentPreviewUrl = URL.createObjectURL(blob);
      $("documentViewerTitle").textContent = filename;
      $("documentViewerFrame").src = state.documentPreviewUrl;
      $("documentViewer").showModal();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function downloadDocument(documentId, filename) {
    if (!state.selectedClaimId || !state.token) return;
    try {
      const url = URL.createObjectURL(await fetchDocumentFile(documentId));
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function loadWorkflows() {
    try {
      const data = await api("/api/v1/workflows");
      state.workflowVersions = data.workflows || [];
      const box = $("workflowsList");
      box.innerHTML = state.workflowVersions.map((w) => {
        const steps = (w.spec?.steps || []).map((s) => `${escapeHtml(s.id)}→${escapeHtml(s.tool)}`).join(" | ");
        return `
          <div class="subcard">
            <div class="card-header">
              <strong>${escapeHtml(w.name)} (v${escapeHtml(String(w.version))})</strong>
              <span class="pill ${w.is_active ? "pill-APPROVED" : ""}">${w.is_active ? "ACTIVE" : "INACTIVE"}</span>
            </div>
            <p class="muted">${escapeHtml(w.description_nl || "")}</p>
            <div class="muted" style="font-size:0.78rem;">Threshold: ₹${escapeHtml(String(w.spec?.manual_review_threshold_inr ?? ""))} • Steps: ${steps}</div>
            ${(!w.is_active && state.user?.role === "ADMIN") ? `<button class="btn btn-outline activate-wf" data-id="${escapeHtml(w.id)}" style="margin-top:8px;">Activate Version</button>` : ""}
          </div>
        `;
      }).join("");
      if (state.user?.role === "ADMIN") {
        state.workflowVersions.forEach((workflow, index) => {
          const card = box.children[index];
          if (!card) return;
          const openButton = document.createElement("button");
          openButton.type = "button";
          openButton.className = "btn btn-outline open-wf-editor";
          openButton.textContent = "Open in editor";
          openButton.dataset.id = workflow.id;
          openButton.style.marginTop = "8px";
          openButton.onclick = () => openSavedWorkflowInEditor(workflow.id);
          card.appendChild(openButton);
        });
      }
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


  // --- Visual workflow DAG studio (vanilla DOM/SVG; no build dependency) ---
  const workflowScenarios = {
    collision: {
      intake: { incident_type: "collision", detected_zones: ["front_bumper"], language: "en" },
      policy_check: { eligible: true },
      doc_extraction: { missing_docs: [], repair_estimate_amount: "25000" },
      evidence: { near_duplicate_photo_detected: false },
      assessment: { settlement: { net_payable_estimate: "25000.00" }, confidence: 0.91 },
      routing: { next_status: "AWAITING_REVIEW" },
    },
    engine: {
      intake: { incident_type: "collision", detected_zones: ["engine_bay"], language: "en" },
      policy_check: { eligible: true },
      doc_extraction: { missing_docs: [], repair_estimate_amount: "120000" },
      evidence: { near_duplicate_photo_detected: false },
      assessment: { settlement: { net_payable_estimate: "120000.00" }, confidence: 0.88 },
      routing: { next_status: "AWAITING_REVIEW" },
    },
    theft: {
      intake: { incident_type: "theft", detected_zones: [], language: "en" },
      policy_check: { eligible: true },
      doc_extraction: { missing_docs: ["FIR"], repair_estimate_amount: null },
      evidence: { near_duplicate_photo_detected: false },
      assessment: { settlement: { net_payable_estimate: "0.00" }, confidence: 0.84 },
      routing: { next_status: "DOCS_REQUIRED" },
    },
    expired: {
      intake: { incident_type: "collision", detected_zones: ["front_bumper"], language: "en" },
      policy_check: { eligible: false, reason: "Policy expired at incident date." },
      doc_extraction: { missing_docs: [], repair_estimate_amount: "25000" },
      evidence: { near_duplicate_photo_detected: false },
      assessment: { settlement: { net_payable_estimate: "0.00" }, confidence: 0.95 },
      routing: { next_status: "AWAITING_REVIEW" },
    },
  };

  function workflowSpecFromServer(value) {
    const copy = JSON.parse(JSON.stringify(value || {}));
    (copy.steps || []).forEach((step) => {
      step.branch_mode = step.branch_mode || "ALL_DEPS_SUCCEED";
      step.params = step.params || {};
      step.depends_on = step.depends_on || [];
      step.retry_policy = step.retry_policy || { max_attempts: 3, backoff_multiplier: 2 };
    });
    return copy;
  }

  function workflowNodePositions() {
    const spec = state.workflowSpec;
    const positions = new Map();
    if (!spec) return positions;
    const byId = new Map(spec.steps.map((step) => [step.id, step]));
    const depth = new Map();
    function findDepth(step, stack) {
      if (depth.has(step.id)) return depth.get(step.id);
      if (stack.has(step.id)) return 0;
      stack.add(step.id);
      const parentDepths = (step.depends_on || []).map((id) => findDepth(byId.get(id) || { id: id, depends_on: [] }, stack));
      const value = parentDepths.length ? Math.max.apply(null, parentDepths) + 1 : 0;
      stack.delete(step.id);
      depth.set(step.id, value);
      return value;
    }
    spec.steps.forEach((step) => findDepth(step, new Set()));
    const rows = new Map();
    spec.steps.forEach((step) => {
      const wave = depth.get(step.id) || 0;
      const row = rows.get(wave) || 0;
      rows.set(wave, row + 1);
      const saved = step.ui_position || {};
      positions.set(step.id, {
        x: Number.isFinite(saved.x) ? saved.x : 36 + wave * 245,
        y: Number.isFinite(saved.y) ? saved.y : 34 + row * 142,
      });
    });
    return positions;
  }

  function setWorkflowBanner(message, kind) {
    const banner = $("workflowValidationBanner");
    banner.textContent = message;
    banner.className = "workflow-validation workflow-validation-" + (kind || "neutral");
  }

  function openSavedWorkflowInEditor(workflowId) {
    const workflow = state.workflowVersions.find((item) => item.id === workflowId);
    if (!workflow) return;
    state.workflowSpec = workflowSpecFromServer(workflow.spec);
    state.workflowSelectedStepId = state.workflowSpec.steps[0]?.id || null;
    state.workflowInvalidStepIds = [];
    state.workflowSimulation = null;
    $("wfName").value = workflow.name;
    $("wfDescription").value = workflow.description_nl || "";
    $("wfActivate").checked = Boolean(workflow.is_active);
    $("workflowSimulationSummary").textContent = "Saved version loaded. Validate or simulate, then save edits as a new version.";
    showTab("workflowsTab");
    renderWorkflowStudio();
    validateWorkflowStudio();
  }

  function syncWorkflowJsonEditor() {
    const editor = $("workflowJsonEditor");
    if (editor && state.workflowSpec) editor.value = JSON.stringify(state.workflowSpec, null, 2);
  }

  async function applyWorkflowJsonEditor() {
    try {
      const parsed = JSON.parse($("workflowJsonEditor").value);
      if (!parsed || !Array.isArray(parsed.steps)) throw new Error("JSON must contain a steps array.");
      state.workflowSpec = workflowSpecFromServer(parsed);
      state.workflowSelectedStepId = state.workflowSpec.steps[0]?.id || null;
      state.workflowInvalidStepIds = [];
      state.workflowSimulation = null;
      renderWorkflowStudio();
      await validateWorkflowStudio();
    } catch (error) {
      setWorkflowBanner("Invalid workflow JSON: " + error.message, "error");
    }
  }

  function renderWorkflowCanvas() {
    const spec = state.workflowSpec;
    if (!spec) return;
    const positions = workflowNodePositions();
    const values = Array.from(positions.values());
    const width = Math.max(950, ...values.map((p) => p.x + 230)) + 40;
    const height = Math.max(500, ...values.map((p) => p.y + 130)) + 40;
    $("workflowCanvas").style.width = width + "px";
    $("workflowCanvas").style.height = height + "px";
    const svg = $("workflowEdges");
    svg.setAttribute("width", String(width));
    svg.setAttribute("height", String(height));
    const paths = [];
    const byId = new Map(spec.steps.map((step) => [step.id, step]));
    const waveDepth = new Map();
    function getWave(step, stack) {
      if (waveDepth.has(step.id)) return waveDepth.get(step.id);
      if (stack.has(step.id)) return 0;
      stack.add(step.id);
      const parents = (step.depends_on || []).map((id) => getWave(byId.get(id) || { id: id, depends_on: [] }, stack));
      const result = parents.length ? Math.max.apply(null, parents) + 1 : 0;
      stack.delete(step.id);
      waveDepth.set(step.id, result);
      return result;
    }
    const groupedWaves = new Map();
    spec.steps.forEach((step) => {
      const wave = getWave(step, new Set());
      const p = positions.get(step.id);
      const group = groupedWaves.get(wave) || { minX: p.x, minY: p.y, maxX: p.x + 190, maxY: p.y + 96 };
      group.minX = Math.min(group.minX, p.x);
      group.minY = Math.min(group.minY, p.y);
      group.maxX = Math.max(group.maxX, p.x + 190);
      group.maxY = Math.max(group.maxY, p.y + 96);
      groupedWaves.set(wave, group);
    });
    Array.from(groupedWaves.entries()).sort((a, b) => a[0] - b[0]).forEach(([wave, group]) => {
      const x = group.minX - 16;
      const y = group.minY - 18;
      const w = group.maxX - group.minX + 32;
      const h = group.maxY - group.minY + 34;
      paths.push('<rect class="workflow-wave-box" x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '"></rect>');
      paths.push('<text class="workflow-wave-label" x="' + (x + 9) + '" y="' + (y + 13) + '">WAVE ' + (wave + 1) + "</text>");
    });
    spec.steps.forEach((step) => {
      (step.depends_on || []).forEach((dependency) => {
        const from = positions.get(dependency);
        const to = positions.get(step.id);
        if (!from || !to) return;
        const x1 = from.x + 190;
        const y1 = from.y + 48;
        const x2 = to.x;
        const y2 = to.y + 48;
        const curve = Math.max(48, (x2 - x1) * .45);
        paths.push('<path class="workflow-edge" d="M ' + x1 + " " + y1 + " C " +
          (x1 + curve) + " " + y1 + ", " + (x2 - curve) + " " + y2 + ", " + x2 + " " + y2 + '"></path>');
        if (step.condition) {
          paths.push('<text class="workflow-edge-label" x="' + ((x1 + x2) / 2) + '" y="' + ((y1 + y2) / 2 - 8) + '">IF</text>');
        }
      });
    });
    svg.innerHTML = paths.join("");
    $("workflowNodes").innerHTML = spec.steps.map((step) => {
      const position = positions.get(step.id);
      const selected = state.workflowSelectedStepId === step.id;
      const invalid = state.workflowInvalidStepIds.includes(step.id);
      const simulation = state.workflowSimulation && state.workflowSimulation[step.id];
      const className = [
        "workflow-node",
        selected ? "is-selected" : "",
        invalid ? "has-error" : "",
        simulation === "WOULD_RUN" ? "node-would-run" : "",
        simulation === "WOULD_SKIP" ? "node-would-skip" : "",
      ].filter(Boolean).join(" ");
      const gate = step.condition ? "CONDITIONAL" : "UNCONDITIONAL";
      const node = '<button type="button" class="' + className + '" data-step-id="' + escapeHtml(step.id) +
        '" style="left:' + position.x + "px;top:" + position.y + 'px" aria-pressed="' + String(selected) + '">' +
        '<span class="workflow-node-topline"><span class="workflow-node-kind">' + escapeHtml(step.tool) +
        '</span><span class="workflow-node-retry">×' + (step.retry_policy?.max_attempts || 3) + '</span></span>' +
        '<strong>' + escapeHtml(step.name) + '</strong><span class="workflow-node-id">' + escapeHtml(step.id) +
        '</span><span class="workflow-node-gate">' + gate + " · " +
        (step.branch_mode === "ANY_DEP_SUCCEEDS" ? "ANY JOIN" : "ALL JOIN") + "</span>" +
        (invalid ? '<span class="workflow-node-error">Validation issue</span>' : "") +
        (simulation ? '<span class="workflow-node-simulation">' + simulation.replace("WOULD_", "") + "</span>" : "") +
        "</button>";
      return node;
    }).join("");
    $("workflowNodes").querySelectorAll(".workflow-node").forEach((node) => {
      node.addEventListener("click", () => {
        if (state.workflowDragActive) return;
        state.workflowSelectedStepId = node.dataset.stepId;
        renderWorkflowCanvas();
        renderWorkflowInspector();
      });
      node.addEventListener("pointerdown", (event) => startWorkflowNodeDrag(event, node));
    });
    $("workflowStepCount").textContent = spec.steps.length + " / 25 steps";
    syncWorkflowJsonEditor();
  }

  function startWorkflowNodeDrag(event, node) {
    if (event.button !== 0) return;
    const stepId = node.dataset.stepId;
    const startX = event.clientX;
    const startY = event.clientY;
    const originalX = parseFloat(node.style.left) || 0;
    const originalY = parseFloat(node.style.top) || 0;
    let moved = false;
    const move = (moveEvent) => {
      const deltaX = moveEvent.clientX - startX;
      const deltaY = moveEvent.clientY - startY;
      if (!moved && Math.hypot(deltaX, deltaY) < 4) return;
      moved = true;
      state.workflowDragActive = true;
      const x = Math.max(12, originalX + deltaX);
      const y = Math.max(12, originalY + deltaY);
      node.style.left = x + "px";
      node.style.top = y + "px";
      const step = state.workflowSpec.steps.find((item) => item.id === stepId);
      if (step) step.ui_position = { x: x, y: y };
      renderWorkflowEdgesOnly();
    };
    const up = () => {
      document.removeEventListener("pointermove", move);
      document.removeEventListener("pointerup", up);
      if (moved) {
        state.workflowDragActive = false;
        renderWorkflowCanvas();
        renderWorkflowInspector();
      }
    };
    document.addEventListener("pointermove", move);
    document.addEventListener("pointerup", up, { once: true });
  }

  function renderWorkflowEdgesOnly() {
    const svg = $("workflowEdges");
    const output = [];
    state.workflowSpec.steps.forEach((step) => {
      (step.depends_on || []).forEach((dependency) => {
        const from = $("workflowNodes").querySelector('[data-step-id="' + CSS.escape(dependency) + '"]');
        const to = $("workflowNodes").querySelector('[data-step-id="' + CSS.escape(step.id) + '"]');
        if (!from || !to) return;
        const x1 = (parseFloat(from.style.left) || 0) + 190;
        const y1 = (parseFloat(from.style.top) || 0) + 48;
        const x2 = parseFloat(to.style.left) || 0;
        const y2 = (parseFloat(to.style.top) || 0) + 48;
        const curve = Math.max(48, (x2 - x1) * .45);
        output.push('<path class="workflow-edge" d="M ' + x1 + " " + y1 + " C " +
          (x1 + curve) + " " + y1 + ", " + (x2 - curve) + " " + y2 + ", " + x2 + " " + y2 + '"></path>');
      });
    });
    svg.innerHTML = output.join("");
  }

  function conditionRules(condition) {
    if (!condition) return { mode: "all", rows: [] };
    const hasCompoundChild = (node) => Boolean(node && (node.all || node.any || node.not));
    if (condition.all) {
      if (condition.all.some(hasCompoundChild)) return { mode: "advanced", rows: [] };
      return { mode: "all", rows: condition.all.slice() };
    }
    if (condition.any) {
      if (condition.any.some(hasCompoundChild)) return { mode: "advanced", rows: [] };
      return { mode: "any", rows: condition.any.slice() };
    }
    if (condition.not) {
      if (hasCompoundChild(condition.not)) return { mode: "advanced", rows: [] };
      return { mode: "not", rows: [condition.not] };
    }
    if (condition.field) return { mode: "all", rows: [condition] };
    return { mode: "advanced", rows: [] };
  }

  function renderConditionRows(rows) {
    const options = (state.workflowToolCatalogFields || []).map((field) =>
      '<option value="' + escapeHtml(field) + '"></option>'
    ).join("");
    $("wfConditionRows").innerHTML = rows.map((rule, index) => {
      const operators = [">", ">=", "<", "<=", "==", "!=", "contains", "regex", "exists", "not_exists", "in", "not_in"];
      return '<div class="workflow-condition-row">' +
        '<input class="wf-condition-field" list="wfConditionFieldOptions" aria-label="Condition field" placeholder="output.field" value="' + escapeHtml(rule.field || "") + '">' +
        '<select class="wf-condition-operator" aria-label="Condition operator">' +
        operators.map((operator) => '<option value="' + operator + '" ' + (rule.operator === operator ? "selected" : "") + '>' + operator + "</option>").join("") +
        '</select><input class="wf-condition-value" aria-label="Condition value" placeholder="JSON value" value="' +
        escapeHtml(rule.value === undefined ? "" : JSON.stringify(rule.value)) + '">' +
        '<button type="button" class="btn btn-ghost btn-small wf-remove-condition" aria-label="Remove rule">×</button></div>';
    }).join("") + '<datalist id="wfConditionFieldOptions">' + options + "</datalist>";
    $("wfConditionRows").querySelectorAll(".wf-remove-condition").forEach((button) => {
      button.onclick = () => { button.closest(".workflow-condition-row").remove(); updateWorkflowConditionFromInspector(); };
    });
    $("wfConditionRows").querySelectorAll("input,select").forEach((control) => {
      control.addEventListener("change", updateWorkflowConditionFromInspector);
    });
  }

  function renderWorkflowInspector() {
    const step = state.workflowSpec && state.workflowSpec.steps.find((item) => item.id === state.workflowSelectedStepId);
    $("workflowInspectorEmpty").classList.toggle("hidden", Boolean(step));
    $("workflowInspector").classList.toggle("hidden", !step);
    $("workflowDeleteNodeBtn").disabled = !step || ["intake", "policy_check", "assessment", "checker", "notify"].includes(step.id);
    if (!step) return;
    $("wfNodeId").value = step.id;
    $("wfNodeName").value = step.name;
    $("wfNodeTool").innerHTML = state.workflowTools.map((tool) =>
      '<option value="' + escapeHtml(tool.name) + '">' + escapeHtml(tool.name) + " — " + escapeHtml(tool.description) + "</option>"
    ).join("");
    $("wfNodeTool").value = step.tool;
    $("wfNodeBranchMode").value = step.branch_mode || "ALL_DEPS_SUCCEED";
    $("wfNodeRetries").value = step.retry_policy?.max_attempts || 3;
    $("wfNodeFailure").value = step.on_failure || "FAIL_WORKFLOW";
    $("wfNodeDependencies").innerHTML = state.workflowSpec.steps.filter((item) => item.id !== step.id).map((item) =>
      '<label class="workflow-dep-option"><input type="checkbox" value="' + escapeHtml(item.id) + '" ' +
      ((step.depends_on || []).includes(item.id) ? "checked" : "") + '><span>' +
      escapeHtml(item.id) + " · " + escapeHtml(item.name) + "</span></label>"
    ).join("");
    $("wfNodeParams").value = JSON.stringify(step.params || {}, null, 2);
    const condition = conditionRules(step.condition);
    const advancedCondition = condition.mode === "advanced";
    $("wfConditionMode").disabled = advancedCondition;
    $("workflowAddConditionBtn").disabled = advancedCondition;
    if (advancedCondition) {
      $("wfConditionRows").innerHTML = '<p class="workflow-advanced-condition-note">This node contains nested ALL / ANY / NOT groups. The complete condition is preserved. Edit nested groups in the Workflow JSON source view, or clear the condition to create a new visual rule.</p>';
    } else {
      $("wfConditionMode").value = condition.mode;
      renderConditionRows(condition.rows);
    }
    const p = step.ui_position || workflowNodePositions().get(step.id) || { x: 0, y: 0 };
    $("wfNodePosition").textContent = "Canvas position: x " + Math.round(p.x) + ", y " + Math.round(p.y);
  }

  function updateWorkflowConditionFromInspector() {
    const step = state.workflowSpec && state.workflowSpec.steps.find((item) => item.id === state.workflowSelectedStepId);
    if (!step) return;
    const mode = $("wfConditionMode").value;
    const rows = Array.from($("wfConditionRows").querySelectorAll(".workflow-condition-row")).map((row) => {
      const field = row.querySelector(".wf-condition-field").value.trim();
      const operator = row.querySelector(".wf-condition-operator").value;
      const raw = row.querySelector(".wf-condition-value").value.trim();
      let value = raw;
      if (raw) {
        try { value = JSON.parse(raw); } catch (_) { /* string value remains a valid literal */ }
      }
      return { field: field, operator: operator, value: value };
    }).filter((item) => item.field);
    if (!rows.length) step.condition = null;
    else if (mode === "not") step.condition = { not: rows[0] };
    else step.condition = { [mode]: rows };
    renderWorkflowCanvas();
    validateWorkflowStudio();
  }

  function dependsTransitively(targetId, candidateDependency) {
    const lookup = new Map(state.workflowSpec.steps.map((step) => [step.id, step]));
    const pending = [...(lookup.get(candidateDependency)?.depends_on || [])];
    const seen = new Set();
    while (pending.length) {
      const current = pending.pop();
      if (current === targetId) return true;
      if (seen.has(current)) continue;
      seen.add(current);
      pending.push(...(lookup.get(current)?.depends_on || []));
    }
    return false;
  }

  function renderWorkflowPalette() {
    $("workflowToolPalette").innerHTML = state.workflowTools.map((tool) =>
      '<button type="button" class="workflow-tool-option" data-tool="' + escapeHtml(tool.name) + '">' +
      '<span class="workflow-tool-category">' + escapeHtml(tool.category) + '</span><strong>' +
      escapeHtml(tool.name) + '</strong><small>' + escapeHtml(tool.description) +
      '</small><span class="workflow-tool-add">＋ Add node</span></button>'
    ).join("");
    $("workflowToolPalette").querySelectorAll("[data-tool]").forEach((button) => {
      button.onclick = () => addWorkflowNode(button.dataset.tool);
    });
  }

  function renderWorkflowStudio() {
    renderWorkflowPalette();
    renderWorkflowCanvas();
    renderWorkflowInspector();
  }

  function addWorkflowNode(toolName) {
    if (!state.workflowSpec || state.workflowSpec.steps.length >= 25) {
      showToast("A workflow can contain at most 25 steps.", true);
      return;
    }
    const tool = state.workflowTools.find((item) => item.name === toolName);
    if (!tool) return;
    const base = toolName.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
    let id = base;
    let suffix = 2;
    while (state.workflowSpec.steps.some((step) => step.id === id)) id = base + "_" + suffix++;
    const intake = state.workflowSpec.steps.find((step) => step.tool === "intake_extract");
    state.workflowSpec.steps.push({
      id: id, name: toolName.replaceAll("_", " ").replace(/\b\w/g, (char) => char.toUpperCase()),
      tool: toolName, depends_on: intake ? [intake.id] : [],
      branch_mode: "ALL_DEPS_SUCCEED",
      retry_policy: { max_attempts: 3, backoff_multiplier: 2 },
      on_failure: "ROUTE_MANUAL_REVIEW", params: {},
    });
    state.workflowSelectedStepId = id;
    renderWorkflowStudio();
    validateWorkflowStudio();
  }

  async function loadWorkflowToolCatalog() {
    if (state.user?.role !== "ADMIN") return;
    try {
      const data = await api("/api/v1/workflows/tools");
      state.workflowTools = data.tools || [];
      state.workflowToolCatalogFields = data.condition_fields || [];
      renderWorkflowPalette();
      if (state.workflowSpec) renderWorkflowInspector();
    } catch (error) { showToast(error.message, true); }
  }

  async function validateWorkflowStudio() {
    if (!state.workflowSpec) return null;
    try {
      const result = await api("/api/v1/workflows/validate", { method: "POST", json: { spec: state.workflowSpec } });
      state.workflowInvalidStepIds = result.offending_step_ids || [];
      if (result.valid) setWorkflowBanner("Valid DAG · " + result.waves.length + " execution waves · safety invariants passed.", "success");
      else setWorkflowBanner(result.diagnostics.map((item) => item.message).join(" · "), "error");
      renderWorkflowCanvas();
      return result;
    } catch (error) {
      setWorkflowBanner(error.message, "error");
      return null;
    }
  }

  async function generateWorkflowStudio() {
    const description = $("wfDescription").value.trim();
    if (description.length < 15) return showToast("Describe the workflow policy in at least 15 characters.", true);
    try {
      const result = await api("/api/v1/workflows/generate", { method: "POST", json: { description_nl: description } });
      state.workflowSpec = workflowSpecFromServer(result.spec);
      state.workflowSelectedStepId = state.workflowSpec.steps[0]?.id || null;
      state.workflowSimulation = null;
      setWorkflowBanner("Generated proposal. Review the graph and inspect its safety checks before saving.", "neutral");
      renderWorkflowStudio();
      await validateWorkflowStudio();
    } catch (error) { setWorkflowBanner(error.message, "error"); }
  }

  async function saveWorkflowStudio() {
    if (!state.workflowSpec) return showToast("Generate or load a workflow before saving.", true);
    const validation = await validateWorkflowStudio();
    if (!validation?.valid) return showToast("Fix validation errors before saving.", true);
    try {
      const result = await api("/api/v1/workflows/save", { method: "POST", json: {
        name: $("wfName").value.trim(),
        description_nl: $("wfDescription").value.trim() || "Saved from visual workflow editor",
        spec: state.workflowSpec, activate: $("wfActivate").checked,
      }});
      showToast("Saved " + result.workflow.name + " version " + result.workflow.version + ".");
      await loadWorkflows();
    } catch (error) { showToast(error.message, true); }
  }

  async function simulateWorkflowStudio() {
    if (!state.workflowSpec) return showToast("Generate or load a workflow before simulation.", true);
    const key = $("workflowScenario").value;
    try {
      const result = await api("/api/v1/workflows/simulate", { method: "POST", json: {
        spec: state.workflowSpec, sample_context: workflowScenarios[key] || {},
      }});
      state.workflowSimulation = Object.fromEntries(result.steps.map((step) => [step.step_id, step.status]));
      $("workflowSimulationSummary").textContent =
        result.executed_step_ids.length + " steps would run · " + result.skipped_step_ids.length +
        " would skip · no tools executed and no claim data changed.";
      $("workflowSimulationTrace").innerHTML = result.steps.map((step) =>
        '<div class="workflow-simulation-row ' + (step.status === "WOULD_RUN" ? "will-run" : "will-skip") +
        '"><strong>' + escapeHtml(step.step_id) + '</strong><span>' + escapeHtml(step.status) +
        '</span><small>' + escapeHtml(step.reason || ("Wave " + (step.wave + 1))) + "</small></div>"
      ).join("");
      renderWorkflowCanvas();
    } catch (error) { showToast(error.message, true); }
  }

  // Event Bindings
  $("langToggle").onchange = (e) => {
    state.lang = e.target.value;
    localStorage.setItem("cp_lang", state.lang);
    applyLang();
  };

  $("themeToggle").onclick = () => {
    state.theme = state.theme === "dark" ? "light" : "dark";
    localStorage.setItem("cp_theme", state.theme);
    applyTheme();
  };

  $("logoutBtn").onclick = logout;
  $("closeDocumentViewer").onclick = () => $("documentViewer").close();
  $("documentViewer").addEventListener("close", () => {
    $("documentViewerFrame").src = "about:blank";
    if (state.documentPreviewUrl) URL.revokeObjectURL(state.documentPreviewUrl);
    state.documentPreviewUrl = null;
  });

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
    tab.onclick = () => showTab(tab.dataset.tab);
  });

  $("roleGuidePrimaryAction").onclick = (e) => showTab(e.currentTarget.dataset.tab);
  $("roleGuideSecondaryAction").onclick = (e) => showTab(e.currentTarget.dataset.tab);
  $("refreshClaimsBtn").onclick = loadClaims;
  $("refreshWorkflowsBtn").onclick = loadWorkflows;

  $("newClaimForm").onsubmit = async (e) => {
    e.preventDefault();
    const dict = I18N[state.lang] || I18N.en;
    const locationInput = $("incidentLocation");
    const descriptionInput = $("incidentDescription");
    const location = locationInput.value.trim();
    const description = descriptionInput.value.trim();
    if (Array.from(location).length < 2) {
      locationInput.setCustomValidity(dict.incident_location_validation);
      locationInput.reportValidity();
      return;
    }
    if (Array.from(description).length < 10) {
      descriptionInput.setCustomValidity(dict.incident_description_validation);
      descriptionInput.reportValidity();
      return;
    }
    try {
      const bundle = await api("/api/v1/claims", {
        method: "POST",
        headers: { "Idempotency-Key": `ui-${Date.now()}` },
        json: {
          policy_id: $("policySelect").value,
          incident_date: $("incidentDate").value,
          incident_location: location,
          incident_description: description,
          third_party_involved: $("thirdPartyInvolved").checked,
          drivable: $("vehicleDrivable").checked,
          language: state.lang,
        },
      });
      const claimId = bundle.claim.id;
      const queued = bundle.run_status === "QUEUED" && bundle.job;
      showToast(queued ? "Claim " + bundle.claim.claim_number + " submitted; workflow queued for background processing." : "Claim " + bundle.claim.claim_number + " submitted and processed.");
      $("incidentDescription").value = "";
      document.querySelector('[data-tab="claimsTab"]').click();
      await loadClaims();
      await selectClaim(claimId);
      if (queued) monitorWorkflowJob(bundle.job, claimId);
    } catch (err) {
      showToast(err.message, true);
    }
  };

  $("incidentLocation").addEventListener("input", (e) => e.currentTarget.setCustomValidity(""));
  $("incidentDescription").addEventListener("input", (e) => e.currentTarget.setCustomValidity(""));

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
      const queued = res.run_status === "QUEUED" && res.job;
      showToast(queued ? "Uploaded " + res.document.original_filename + "; workflow queued for background processing." : "Uploaded " + res.document.original_filename + " and re-ran workflow.");
      $("uploadFileInput").value = "";
      renderClaimDetail(res);
      await loadClaims();
      if (queued) monitorWorkflowJob(res.job, state.selectedClaimId);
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
      const claimId = state.selectedClaimId;
      const queued = bundle.run_status === "QUEUED" && bundle.job;
      showToast(queued ? "Workflow retry queued for background processing." : "Workflow retry completed.");
      renderClaimDetail(bundle);
      await loadClaims();
      if (queued) monitorWorkflowJob(bundle.job, claimId);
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
      await loadWorkflows();
      state.workflowSpec = workflowSpecFromServer(res.workflow.spec);
      state.workflowSelectedStepId = state.workflowSpec.steps[0]?.id || null;
      renderWorkflowStudio();
    } catch (err) {
      showToast(err.message, true);
    }
  };

  $("workflowGenerateBtn").onclick = generateWorkflowStudio;
  $("workflowSaveBtn").onclick = saveWorkflowStudio;
  $("workflowApplyJsonBtn").onclick = applyWorkflowJsonEditor;

  $("workflowRefreshToolsBtn").onclick = loadWorkflowToolCatalog;
  $("workflowValidateBtn").onclick = validateWorkflowStudio;
  $("workflowAutoLayoutBtn").onclick = () => {
    if (!state.workflowSpec) return;
    state.workflowSpec.steps.forEach((step) => { delete step.ui_position; });
    renderWorkflowCanvas();
    renderWorkflowInspector();
  };
  $("workflowSimulateBtn").onclick = simulateWorkflowStudio;
  $("workflowScenario").onchange = () => {
    state.workflowSimulation = null;
    $("workflowSimulationSummary").textContent = "Scenario changed. Run simulation to refresh the preview.";
    $("workflowSimulationTrace").innerHTML = "";
    renderWorkflowCanvas();
  };
  $("workflowAddConditionBtn").onclick = () => {
    const row = document.createElement("div");
    row.className = "workflow-condition-row";
    row.innerHTML = '<input class="wf-condition-field" list="wfConditionFieldOptions" aria-label="Condition field" placeholder="output.field">' +
      '<select class="wf-condition-operator" aria-label="Condition operator"><option>==</option><option>!=</option><option>&gt;</option><option>&gt;=</option><option>&lt;</option><option>&lt;=</option><option>contains</option><option>exists</option><option>not_exists</option><option>regex</option><option>in</option><option>not_in</option></select>' +
      '<input class="wf-condition-value" aria-label="Condition value" placeholder="JSON value">' +
      '<button type="button" class="btn btn-ghost btn-small wf-remove-condition" aria-label="Remove rule">×</button>';
    $("wfConditionRows").appendChild(row);
    row.querySelector(".wf-remove-condition").onclick = () => { row.remove(); updateWorkflowConditionFromInspector(); };
    updateWorkflowConditionFromInspector();
  };
  $("workflowClearConditionBtn").onclick = () => {
    const step = state.workflowSpec && state.workflowSpec.steps.find((item) => item.id === state.workflowSelectedStepId);
    if (step) step.condition = null;
    renderWorkflowInspector();
    renderWorkflowCanvas();
  };
  $("wfConditionMode").onchange = updateWorkflowConditionFromInspector;
  ["wfNodeName", "wfNodeTool", "wfNodeBranchMode", "wfNodeRetries", "wfNodeFailure", "wfNodeParams"].forEach((id) => {
    $(id).addEventListener("change", () => {
      const step = state.workflowSpec && state.workflowSpec.steps.find((item) => item.id === state.workflowSelectedStepId);
      if (!step) return;
      if (id === "wfNodeName") step.name = $("wfNodeName").value;
      if (id === "wfNodeTool") step.tool = $("wfNodeTool").value;
      if (id === "wfNodeBranchMode") step.branch_mode = $("wfNodeBranchMode").value;
      if (id === "wfNodeRetries") step.retry_policy.max_attempts = Number($("wfNodeRetries").value);
      if (id === "wfNodeFailure") step.on_failure = $("wfNodeFailure").value;
      if (id === "wfNodeParams") {
        try { step.params = JSON.parse($("wfNodeParams").value || "{}"); }
        catch (_) { return setWorkflowBanner("Tool parameters must be valid JSON.", "error"); }
      }
      renderWorkflowCanvas();
      renderWorkflowInspector();
      validateWorkflowStudio();
    });
  });
  $("wfNodeDependencies").addEventListener("change", () => {
    const step = state.workflowSpec && state.workflowSpec.steps.find((item) => item.id === state.workflowSelectedStepId);
    if (!step) return;
    step.depends_on = Array.from($("wfNodeDependencies").querySelectorAll("input:checked")).map((input) => input.value);
    renderWorkflowCanvas();
    renderWorkflowInspector();
    validateWorkflowStudio();
  });
  $("workflowDeleteNodeBtn").onclick = () => {
    const id = state.workflowSelectedStepId;
    if (!id || ["intake", "policy_check", "assessment", "checker", "notify"].includes(id)) return;
    state.workflowSpec.steps = state.workflowSpec.steps.filter((step) => step.id !== id)
      .map((step) => ({ ...step, depends_on: step.depends_on.filter((dependency) => dependency !== id) }));
    state.workflowSelectedStepId = null;
    renderWorkflowStudio();
    validateWorkflowStudio();
  };

  // Boot
  applyLang();
  if (state.token) {
    api("/api/v1/auth/me")
      .then((d) => setLoggedInUI(d.user))
      .catch(() => logout());
  }
})();
