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
    const { claim, policy, messages, documents, audit_events } = bundle;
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
    chatBox.innerHTML = (messages || []).map((m) => `<div class="msg msg-${m.sender_role}"><strong>${m.sender_role}</strong> (${m.language})<br/>${escapeHtml(m.content)}</div>`).join("");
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
      showToast(`Claim ${bundle.claim.claim_number} submitted and processed.`);
      $("incidentDescription").value = "";
      document.querySelector('[data-tab="claimsTab"]').click();
      await loadClaims();
      await selectClaim(bundle.claim.id);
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
