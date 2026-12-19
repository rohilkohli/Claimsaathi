(() => {
  const STORAGE_KEY = "claimsaathi_case_id";
  const STORY_KEY = "claimsaathi_story_draft";
  const LANG_KEY = "claimsaathi_lang";
  const FONT_KEY = "claimsaathi_font_scale";
  const CONTRAST_KEY = "claimsaathi_high_contrast";

  const DEMO_CASES = {
    case1: "आज सुबह 10 बजे मशीन ऑपरेटर सुरेश का दायाँ हाथ प्रेस मशीन में आ गया। उसे सिटी हॉस्पिटल ले गए, डॉक्टर ने कहा कम से कम एक महीना काम नहीं कर पाएगा।",
    case2: "Kal shaam helper Ramesh ka haath thoda kat gaya tha, first aid de diya, 2 din ki chhutti pe hai.",
    case3: "Driver Mohan ka factory gate ke bahar truck se accident hua, pair mein fracture hai. Uska ESI card bana hua hai.",
    case4: "रात की शिफ्ट में हेल्पर विनोद शराब पीकर काम पर आया था और सीढ़ी से गिर गया, पैर टूट गया है।",
  };
  const DEMO_CASE_1 = DEMO_CASES.case1;

  const PREVIEW_SCENARIOS = {
    covered: {
      cls: "state-ok",
      offset: 15, // 90% ring filled
      en: {
        title: "Likely Covered",
        days: "7d · s.73",
        sub: "Insurer notice & Competent Authority report due within 7 days of serious on-premises injury.",
        r1k: "Claim Notice Clause",
        r1v: "Clause 5.1 · p.4 ✓",
        r1cls: "pill-verified",
        r2k: "Statutory Route",
        r2v: "SS Code s.73",
        r2cls: "pill-law",
        r3k: "Exclusions Audit",
        r3v: "6/6 Verified ✓",
        r3cls: "pill-verified",
      },
      hi: {
        title: "संभवतः कवर है",
        days: "7 दिन · s.73",
        sub: "गंभीर परिसर दुर्घटना में 7 दिन के भीतर बीमा कंपनी व सक्षम अधिकारी को सूचना ज़रूरी।",
        r1k: "सूचना शर्त",
        r1v: "क्लॉज़ 5.1 · पेज 4 ✓",
        r1cls: "pill-verified",
        r2k: "कानूनी मार्ग",
        r2v: "कानून धारा 73",
        r2cls: "pill-law",
        r3k: "अपवाद ऑडिट",
        r3v: "6/6 सत्यापित ✓",
        r3cls: "pill-verified",
      },
    },
    minor: {
      cls: "state-danger",
      offset: 108, // short ring: excluded
      en: {
        title: "Likely Excluded",
        days: "≤3d · s.74(1)",
        sub: "Disablement of 3 days or less is excluded under waiting-period rule (Code on Social Security, s.74(1)).",
        r1k: "Exclusion Match",
        r1v: "Excl (a) · p.3 ✓",
        r1cls: "pill-verified",
        r2k: "Waiting Period",
        r2v: "SS Code s.74(1)",
        r2cls: "pill-law",
        r3k: "Broker Check",
        r3v: "Keep First-Aid Log",
        r3cls: "pill-unverified",
      },
      hi: {
        title: "संभवतः बाहर है",
        days: "≤3 दिन · s.74(1)",
        sub: "3 दिन या उससे कम की अक्षमता पर मुआवजा देय नहीं है (सामाजिक सुरक्षा संहिता धारा 74(1))।",
        r1k: "अपवाद मिलान",
        r1v: "अपवाद (a) · पेज 3 ✓",
        r1cls: "pill-verified",
        r2k: "प्रतीक्षा अवधि",
        r2v: "कानून धारा 74(1)",
        r2cls: "pill-law",
        r3k: "सुझाव",
        r3v: "फर्स्ट-एड रिकॉर्ड रखें",
        r3cls: "pill-unverified",
      },
    },
    esic: {
      cls: "state-esic",
      offset: 56, // ESIC redirect
      en: {
        title: "ESIC Route (Stop WC)",
        days: "Form 12 · s.73(3)",
        sub: "Worker has ESI coverage. Stop WC filing and submit Form 12 to the ESIC portal or branch.",
        r1k: "Exclusion Match",
        r1v: "Excl (f) · p.3 ✓",
        r1cls: "pill-verified",
        r2k: "Statutory Bar",
        r2v: "SS Code s.73(3)",
        r2cls: "pill-law",
        r3k: "Next Action",
        r3v: "ESIC Branch Only",
        r3cls: "pill-unverified",
      },
      hi: {
        title: "ESIC मार्ग (WC रोकें)",
        days: "Form 12 · s.73(3)",
        sub: "कर्मचारी ESIC में कवर है। WC पॉलिसी में नहीं, ESIC पोर्टल/शाखा में Form 12 जमा करें।",
        r1k: "अपवाद मिलान",
        r1v: "अपवाद (f) · पेज 3 ✓",
        r1cls: "pill-verified",
        r2k: "कानूनी रोक",
        r2v: "कानून धारा 73(3)",
        r2cls: "pill-law",
        r3k: "अगला कदम",
        r3v: "केवल ESIC शाखा",
        r3cls: "pill-unverified",
      },
    },
  };
  let activePreviewScenario = "covered";

  const I18N = {
    en: {
      skip_main: "Skip to main content",
      skip_test: "Jump to product test",
      banner_text: "DRAFT WORKSPACE ONLY — ClaimSaathi never transmits claims or gives legal advice. Always review with your broker.",
      brand_sub: "MSME WC Copilot",
      a11y_btn: "A11y",
      a11y_title: "Accessibility & Screen Reader",
      a11y_read: "Read Active Screen",
      a11y_stop_read: "Stop Reading",
      a11y_text_size: "Text Size",
      a11y_contrast: "High Contrast Mode",
      top_test_btn: "Test Product",
      btn_overview: "Overview",
      btn_delete: "Delete Session",
      step_1_short: "Policy",
      step_2_short: "Incident",
      step_3_short: "Checks",
      step_4_short: "Claim Pack",
      hero_eyebrow: "Code on Social Security, 2020 · Built with Gemini 4",
      hero_title: "Turn workplace injury chaos into a verified WC claim pack in under 2 minutes.",
      hero_desc: "ClaimSaathi helps Indian small-factory owners prepare Workmen's Compensation insurance claims the moment a worker gets hurt. Upload a policy PDF, speak or type what happened in Hindi or Hinglish, and get verbatim-verified policy checks, statutory deadlines, and broker-ready draft documents.",
      hero_cta_demo: "Launch Live Demo (Sample Policy)",
      hero_cta_upload: "Upload Policy PDF",
      kpi_quotes: "Verbatim Quote Check",
      kpi_rules: "SS Code 2020 Rules",
      kpi_time: "Draft Claim Pack",
      prev_label: "Sample Claim Dossier",
      prev_verdict: "Likely Covered",
      prev_sub: "Insurer notice & Competent Authority report due within 7 days of serious on-premises injury.",
      prev_t1: "Covered (7d)",
      prev_t2: "Minor (s.74)",
      prev_t3: "ESIC (s.73(3))",
      prev_r1_k: "Claim Notice Clause",
      prev_r1_v: "Clause 5.1 · p.4 ✓",
      prev_r2_k: "Statutory Route",
      prev_r2_v: "SS Code s.73",
      prev_r3_k: "Exclusions Audit",
      prev_r3_v: "6/6 Verified ✓",
      prev_out_1: "Insurer Letter",
      prev_out_2: "Authority Draft",
      prev_out_3: "Witness Form",
      prev_out_4: "Hindi Audio",
      wf_kicker: "Workflow",
      wf_title: "How ClaimSaathi Works",
      wf_sub: "Four guided steps designed for stressed factory owners on mobile and transparent verification by insurance brokers.",
      wf_1_title: "Policy Reader & Quote Verifier",
      wf_1_body: "Extracts insurer details, coverage dates, wages, and exclusions from any WC policy PDF. Every clause is checked verbatim against its exact page number.",
      wf_2_title: "Hindi / Hinglish Voice Intake",
      wf_2_body: "Speak or type naturally in Hindi or Hinglish. Gemini structures the accident facts and asks only short follow-up questions for missing details.",
      wf_3_title: "Deterministic Law & Wage Checks",
      wf_3_body: "Python rules enforce SS Code 2020 deadlines (s.73, s.73(3), s.74(1), s.82(1)) with zero LLM date math, flag schedule wage mismatches, and export .ics reminders.",
      wf_4_title: "Broker-Ready Claim Pack",
      wf_4_body: "Produces an English insurer letter, conditional s.73 authority report, printable Hindi witness form, 5-line Hindi audio summary, photo checklist, and WhatsApp share.",
      gr_kicker: "Trust & Governance",
      gr_title: "Built with Enterprise-Grade Guardrails",
      gr_1_title: "Zero-Hallucination Dual Engine",
      gr_1_body: "Every policy quote is verified word-for-word against its PDF page number, and statutory deadlines run deterministically in Python from rules.yaml — never LLM date math.",
      gr_2_title: "Privacy & Zero Retention",
      gr_2_body: "Every Gemini call uses store=False. Worker PII is stripped from logs, photos stay strictly in memory, and stored demo files expire within 24 hours.",
      gr_3_title: "Human-in-the-Loop Governance",
      gr_3_body: "Never auto-sends to insurers, never calculates rupee compensation payouts, and never provides final legal advice. Every document carries a mandatory broker review banner.",
      gr_4_title: "Multimodal & Voice First",
      gr_4_body: "Supports Hindi voice dictation (hi-IN), on-tap Gemini 3.8 Flash TTS audio summaries, and in-memory hospital bill / register photo scanning with ID masking.",
      jg_kicker: "Evaluator Walkthrough",
      jg_title: "Test the Full Workflow in 60 Seconds",
      jg_s1: "Click Launch Live Demo (or Test Product in the top bar) to load the sample WC policy PDF.",
      jg_s2: "In Step 2, click Load Sample Case 1 (or paste the copied Hindi incident) and submit.",
      jg_s3: "Run Checks to inspect deadlines, then generate the Claim Pack and review all 4 tabs and audio summary.",
      jg_cta_start: "Start Interactive Test",
      jg_cta_copy: "Copy Sample Hindi Incident",
      s1_heading: "1. Policy Review & Quote Verification",
      s1_sub: "Upload your WC policy PDF or load the built-in sample policy to verify key terms.",
      s1_upload_title: "Select Policy PDF",
      s1_upload_meta: "Maximum 10 MB · PDF files only",
      s1_no_file: "No file selected",
      s1_load_sample: "Load Sample Policy",
      s1_empty: "Select a policy PDF above or click Load Sample Policy to inspect clauses instantly.",
      s2_heading: "2. Incident Intake (Voice or Text)",
      s2_sub: "Describe what happened naturally in Hindi, Hinglish, or English.",
      s2_voice_btn: "Speak Incident Details",
      s2_voice_stop: "Listening… (Tap to Stop)",
      s2_voice_hint: "You can pause while speaking and mix Hindi & English freely.",
      s2_voice_unavail: "Voice dictation is unavailable in this browser. Please type in the box below.",
      s2_text_label: "Or type details below (Hindi / Hinglish / English):",
      s2_placeholder: "Example: Today at 10 AM machine operator Suresh's right hand was injured in the press machine. Taken to City Hospital; doctor advised 1 month off work.",
      s2_chips_label: "Quick-add facts (1 tap):",
      chip_no_esi: "No ESI Card",
      chip_yes_esi: "ESI Covered",
      chip_premises: "Inside Factory",
      chip_20plus: "20+ Days Off",
      chip_demo: "Case 1: Serious (7d)",
      chip_case2: "Case 2: Minor (2d)",
      chip_case3: "Case 3: ESIC Route",
      chip_case4: "Case 4: Proof Needed",
      s2_empty: "Speak or type the incident above, then click Submit Incident below.",
      s3_heading: "3. Statutory & Policy Checks",
      s3_sub: "Deterministic Code on Social Security, 2020 rules cross-checked against your policy clauses.",
      s3_empty: "Click Run Statutory Checks below to calculate deadlines, flags, and preliminary coverage verdict.",
      s4_heading: "4. Draft Claim Pack",
      s4_sub: "5-line Hindi summary with audio, insurer letter, authority report, witness form, and document checklist.",
      s4_empty: "Click Generate Claim Pack below to prepare all draft letters, witness template, and checklist.",
      nav_back: "Back",
      nav_read_policy: "Read Policy PDF",
      nav_to_step2: "Next: Incident Intake",
      nav_submit_intake: "Submit Incident",
      nav_to_step3: "Next: Run Checks →",
      nav_run_checks: "Run Statutory Checks",
      nav_to_step4: "Next: Claim Pack →",
      nav_gen_draft: "Generate Claim Pack",
      nav_print: "Print / Save PDF",
      sidebar_title: "Case Dossier",
      sidebar_live: "Live",
      sidebar_empty: "Load a policy or start the demo to see a live structured summary here.",
      footer_note: "Draft preparation aid only — always review with your insurance broker before filing.",
      err_title: "Something went wrong. Your entered data is safe.",
      retry_btn: "Try Again",
      copied: "Copied!",
      lang_switched: "Language switched to English.",
      sev_minor: "Minor",
      sev_serious: "Serious",
      sev_death: "Fatality",
      sev_unknown: "Unclear",
      v_covered: "✅ Likely Covered",
      v_covered_s: "Likely Covered",
      v_esic: "🟣 ESIC Route (Not WC)",
      v_esic_s: "ESIC Route",
      v_excluded: "⛔ Likely Excluded",
      v_excluded_s: "Likely Excluded",
      v_unclear: "⚠ Unclear / Review Needed",
      v_unclear_s: "Needs Review",
      pol_verified_pill: "✓ Policy Parsed",
      pol_change: "Replace Policy",
      pol_notice_title: (d) => `Insurer Notice Required: ${d} Days`,
      pol_details: "Policy Schedule Details",
      pol_insurer: "Insurer",
      pol_no: "Policy Number",
      pol_period: "Policy Period",
      pol_emp: "Employees Covered",
      pol_addr: "Insured Address",
      pol_ext: "Extensions",
      pol_contact: "Claims Contact",
      pol_excl: (n) => `Exclusions List (${n})`,
      pol_all_ver: "✓ All Verified",
      pol_unver_cnt: (n) => `⚠ ${n} Unverified`,
      pol_call: (p) => `Call ${p}`,
      pol_copy_email: (e) => `Copy Email (${e})`,
      int_parsed: "Structured Incident Facts",
      int_date: "Date",
      int_role: "Role",
      int_sev: "Severity",
      int_days: "Expected Days Off",
      int_esi: "ESI Covered",
      int_prem: "On Premises",
      int_yes: "Yes",
      int_no: "No",
      int_offsite: "Off-site",
      int_unclear: "Unclear",
      int_unknown: "Unknown",
      int_days_unit: "days",
      int_follow_title: "Quick follow-up questions (no need to retype the story):",
      int_follow_ph: "Type a short answer…",
      int_follow_btn: "Submit Answers",
      int_done: "✓ Key facts captured. Click Next: Run Checks → below.",
      chk_deadline_banner: (dt, n) => `${n} notice${n === 1 ? "" : "s"} required by ${dt}`,
      chk_esic_stop: "STOP: This is an ESIC claim. File Form 12 at the ESIC portal/branch instead of this WC policy (SS Code s.73(3)).",
      chk_deadlines: "Statutory & Policy Deadlines",
      chk_days_left: "days left",
      chk_due: (d) => `Due date: ${d}`,
      chk_date_missing: "Enter incident date",
      chk_ics: "📅 Add Reminders (.ics)",
      chk_next: "Recommended Next Steps",
      chk_proof: "Proof Required:",
      chk_flags: "Statutory & Wage Schedule Flags",
      chk_details: "View Detailed Reasoning & Citations",
      chk_src_tag: "Sources & Law",
      dr_summary_title: "5-Line Hindi Owner Summary",
      dr_listen: "Listen",
      dr_copy: "Copy Letter",
      dr_whatsapp: "Share with Broker",
      dr_ics: "Add Reminders",
      dr_print: "Print",
      dr_download: "Download (.txt)",
      dr_ready_lbl: (c, tot) => `Checklist readiness: ${c}/${tot}`,
      dr_ready_done: "All items ready for broker review!",
      offline_banner: "You appear offline — your typed notes stay safely saved on this device.",
      net_back_online: "Connection restored.",
      s2_autosave: "Take your time — your typed notes auto-save safely on this device.",
      btn_shortcuts: "Keyboard Shortcuts (?)",
      del_modal_title: "Delete this session?",
      del_modal_desc: "This permanently removes the uploaded policy, incident details, checks, and draft claim pack from this session.",
      del_cancel: "Cancel",
      del_confirm: "Yes, Delete Session",
      sc_title: "Keyboard Shortcuts",
      sc_steps: "Jump to unlocked workflow step",
      sc_lang: "Toggle English / Hindi",
      sc_a11y: "Toggle Accessibility & Screen Reader panel",
      sc_help: "Open this shortcuts guide",
      sc_esc: "Close open dialog or popover",
      sc_close: "Done",
      mob_nav_home: "Home",
      mob_case_btn: "Case",
      mob_about_show: "How ClaimSaathi Works & Guardrails ▾",
      mob_about_hide: "Hide Overview ▴",
      dr_tab_insurer: "📄 Insurer Letter",
      dr_tab_auth: "🏛 Authority Report",
      dr_tab_witness: "✍ Witness Form",
      dr_tab_register: "📒 Accident Register",
      dr_tab_checklist: "✅ Checklist",
      dr_register_title: "Factory Accident Register Entry (OSH Draft)",
      dr_register_sub: "Printable record for Inspector-cum-Facilitator audits.",
      dr_register_copy: "Copy Register Entry",
      dr_register_print: "Print Register Entry",
      dr_pdf: "Download PDF (.pdf)",
      dr_share_broker: "Share with Broker (24h)",
      s2_record_clip: "Record Audio Clip (Universal Fallback)",
      s2_record_stop: "Stop & Process Audio",
      share_modal_title: "Read-Only Broker Share Link (24h)",
      share_modal_desc: "Share both the link and 4-digit PIN with your insurance broker. They can review the dossier without editing or deleting your case.",
      dr_insurer_title: "Draft Insurer Intimation Letter",
      dr_auth_title: "Competent Authority Report Draft (s.73)",
      dr_auth_copy: "Copy Authority Report",
      dr_witness_title: "Witness Statement Template (Printable Hindi)",
      dr_witness_sub: "Have an eyewitness coworker or supervisor fill and sign this template before submitting to your broker.",
      dr_witness_copy: "Copy Witness Form",
      dr_witness_print: "Print Witness Form",
      dr_check_title: "Document Checklist",
      dr_photo_btn: "Upload Document Photo",
      dr_photo_label: "Choose document photo",
      dr_matched: "✓ Matched from photo",
      dr_scanned_title: "Scanned in memory (never saved to storage):",
      dr_mismatch_title: "⚠ Insurers delay claims on conflicting details — verify before sending:",
      dr_in_incident: "Incident:",
      dr_in_doc: "Document:",
      sb_policy: "Policy",
      sb_incident: "Incident",
      sb_notice: "Notice window",
      src_verified: (p) => `📄 Policy${p ? ` p.${p}` : ""} ✓`,
      src_unverified: (p) => `⚠ Unverified${p ? ` (p.${p})` : ""}`,
      src_law: (s) => `📘 Law ${s}`,
      src_schedule: "📋 Schedule",
      src_owner: "🗣 Owner Stated",
      stages_policy: ["Reading policy PDF…", "Checking exclusions on page 3…", "Verifying verbatim notice clause…"],
      stages_intake: ["Understanding incident details…", "Extracting date, injury & role…", "Preparing follow-up questions…"],
      stages_check: ["Calculating statutory deadlines…", "Applying Code on Social Security, 2020…", "Cross-checking policy exclusions…"],
      stages_draft: ["Drafting insurer intimation letter…", "Preparing 5-line Hindi summary…", "Building witness form & checklist…"],
      stages_photo: ["Reading photo in memory (not saved)…", "Checking date, hospital & injury consistency…"],
    },
    hi: {
      skip_main: "मुख्य सामग्री पर जाएं",
      skip_test: "प्रोडक्ट टेस्ट पर जाएं",
      banner_text: "केवल ड्राफ्ट सहायता — ClaimSaathi कोई क्लेम भेजता नहीं है और न ही कानूनी सलाह देता है। अपने इंश्योरेंस ब्रोकर से जांचें।",
      brand_sub: "MSME WC सहायक",
      a11y_btn: "अभिगम्यता",
      a11y_title: "स्क्रीन रीडर व अभिगम्यता",
      a11y_read: "वर्तमान स्क्रीन सुनें",
      a11y_stop_read: "पढ़ना रोकें",
      a11y_text_size: "फ़ॉन्ट आकार",
      a11y_contrast: "हाई कॉन्ट्रास्ट मोड",
      top_test_btn: "प्रोडक्ट टेस्ट करें",
      btn_overview: "परिचय",
      btn_delete: "डेटा हटाएं",
      step_1_short: "पॉलिसी",
      step_2_short: "घटना",
      step_3_short: "जांच",
      step_4_short: "क्लेम फाइल",
      hero_eyebrow: "सामाजिक सुरक्षा संहिता, 2020 · Gemini 4 से निर्मित",
      hero_title: "मजदूर को चोट लगने पर 2 मिनट में सत्यापित WC क्लेम फाइल तैयार करें।",
      hero_desc: "ClaimSaathi भारतीय छोटे कारखाना मालिकों के लिए वर्कमैन कम्पेन्सेशन (WC) क्लेम सहायक है। पॉलिसी PDF अपलोड करें, हिंदी या Hinglish में बोलकर/लिखकर घटना बताएं, और सत्यापित नियम जांच व ब्रोकर-रेडी ड्राफ्ट पाएं।",
      hero_cta_demo: "डेमो शुरू करें (नमूना पॉलिसी)",
      hero_cta_upload: "अपनी पॉलिसी PDF अपलोड करें",
      kpi_quotes: "शब्दशः उद्धरण जांच",
      kpi_rules: "SS संहिता 2020 नियम",
      kpi_time: "ड्राफ्ट क्लेम फाइल",
      prev_label: "नमूना क्लेम सारांश",
      prev_verdict: "संभवतः कवर है",
      prev_sub: "गंभीर परिसर दुर्घटना में 7 दिन के भीतर बीमा कंपनी व सक्षम अधिकारी को सूचना ज़रूरी।",
      prev_t1: "कवर (7 दिन)",
      prev_t2: "मामूली (s.74)",
      prev_t3: "ESIC (s.73(3))",
      prev_r1_k: "सूचना शर्त",
      prev_r1_v: "क्लॉज़ 5.1 · पेज 4 ✓",
      prev_r2_k: "कानूनी मार्ग",
      prev_r2_v: "कानून धारा 73",
      prev_r3_k: "अपवाद ऑडिट",
      prev_r3_v: "6/6 सत्यापित ✓",
      prev_out_1: "बीमा पत्र",
      prev_out_2: "अधिकारी रिपोर्ट",
      prev_out_3: "गवाह फॉर्म",
      prev_out_4: "हिंदी ऑडियो",
      wf_kicker: "कार्यप्रणाली",
      wf_title: "ClaimSaathi कैसे काम करता है?",
      wf_sub: "चार आसान कदम — फोन पर मालिक के लिए सरल और ब्रोकर द्वारा जांच योग्य।",
      wf_1_title: "1. पॉलिसी रीडर व उद्धरण सत्यापन",
      wf_1_body: "WC पॉलिसी PDF से बीमा कंपनी, तारीख, वेतन और अपवाद निकालता है। हर शर्त और अपवाद को उसके सही पेज नंबर से शब्दशः मिलाया जाता है।",
      wf_2_title: "2. हिंदी / Hinglish वॉयस इनटेक",
      wf_2_body: "हिंदी या Hinglish में बोलकर या लिखकर बताएं। Gemini घटना की जानकारी निकालता है और केवल बाकी छोटे सवाल हिंदी में पूछता है।",
      wf_3_title: "3. कानून व वेतन जांच (Python)",
      wf_3_body: "सामाजिक सुरक्षा संहिता, 2020 के नियम (धारा 73, 73(3), 74(1), 82(1)) सटीक Python कोड से चलते हैं — तारीखें AI नहीं गिनता।",
      wf_4_title: "4. ब्रोकर-रेडी ड्राफ्ट क्लेम फाइल",
      wf_4_body: "अंग्रेज़ी बीमा पत्र, सक्षम अधिकारी रिपोर्ट, प्रिंटेबल हिंदी गवाह का बयान, 5-लाइन हिंदी ऑडियो, फोटो चेकलिस्ट और WhatsApp शेयर।",
      gr_kicker: "भरोसा व सुरक्षा",
      gr_title: "मजबूत सुरक्षा और नियम सीमाएं",
      gr_1_title: "शून्य-भ्रम डुअल इंजन",
      gr_1_body: "हर पॉलिसी उद्धरण PDF पेज से शब्दशः सत्यापित होता है, और कानूनी समय-सीमाएं Python (rules.yaml) से गिनी जाती हैं — AI से नहीं।",
      gr_2_title: "गोपनीयता व शून्य स्टोरेज",
      gr_2_body: "हर Gemini कॉल store=False है। लॉग में व्यक्तिगत जानकारी नहीं जाती, फोटो सिर्फ मेमोरी में जांची जाती है और डेटा 24 घंटे में हट जाता है।",
      gr_3_title: "केवल ड्राफ्ट सहायता",
      gr_3_body: "ऐप अपने आप कुछ नहीं भेजता, रुपये में मुआवजा नहीं गिनता, और कानूनी सलाह नहीं देता। हर फाइल पर DRAFT बैनर रहता है।",
      gr_4_title: "वॉयस व मल्टीमोडल सहायता",
      gr_4_body: "हिंदी वॉयस डिक्टेशन (hi-IN), Gemini 3.8 Flash TTS ऑडियो सारांश और ID मास्किंग के साथ इन-मेमोरी फोटो चेकलिस्ट।",
      jg_kicker: "त्वरित परीक्षण",
      jg_title: "60 सेकंड में पूरा प्रोडक्ट टेस्ट करें",
      jg_s1: "ऊपर 'प्रोडक्ट टेस्ट करें' या 'डेमो शुरू करें' दबाएं और नमूना WC पॉलिसी लोड करें।",
      jg_s2: "चरण 2 में 'डेमो घटना भरें' दबाकर हिंदी घटना भरें और आगे बढ़ें।",
      jg_s3: "नियम जांच चलाकर समय-सीमा देखें और क्लेम फाइल के चारों टैब व ऑडियो सुनें।",
      jg_cta_start: "अभी टेस्ट शुरू करें",
      jg_cta_copy: "नमूना हिंदी घटना कॉपी करें",
      s1_heading: "1. अपनी पॉलिसी जांचें",
      s1_sub: "WC पॉलिसी PDF अपलोड करें या नमूना पॉलिसी लोड करके शर्तें जांचें।",
      s1_upload_title: "पॉलिसी PDF चुनें",
      s1_upload_meta: "अधिकतम 10 MB · केवल PDF",
      s1_no_file: "कोई फाइल नहीं चुनी गई",
      s1_load_sample: "नमूना पॉलिसी लोड करें",
      s1_empty: "ऊपर पॉलिसी PDF चुनें या नमूना पॉलिसी दबाकर तुरंत जांचें।",
      s2_heading: "2. घटना के बारे में बताएं",
      s2_sub: "हिंदी, Hinglish या अंग्रेज़ी में बोलकर या लिखकर बताएं।",
      s2_voice_btn: "बोलकर बताएं",
      s2_voice_stop: "सुन रहा है… (रोकने के लिए दबाएं)",
      s2_voice_hint: "रुक-रुक कर बोल सकते हैं, Hindi-English मिला सकते हैं",
      s2_voice_unavail: "इस ब्राउज़र में माइक उपलब्ध नहीं है — कृपया नीचे बॉक्स में लिखें।",
      s2_text_label: "या नीचे लिखें (हिंदी / Hinglish):",
      s2_placeholder: "उदाहरण: आज सुबह 10 बजे मशीन ऑपरेटर सुरेश का दायाँ हाथ प्रेस मशीन में आ गया। सिटी हॉस्पिटल ले गए, डॉक्टर ने 1 महीना आराम बताया।",
      s2_chips_label: "तेज़ उत्तर जोड़ें (1 टैप):",
      chip_no_esi: "ESI कार्ड नहीं है",
      chip_yes_esi: "ESI कार्ड बना है",
      chip_premises: "फैक्ट्री परिसर में",
      chip_20plus: "20+ दिन छुट्टी",
      chip_demo: "केस 1: गंभीर (7 दिन)",
      chip_case2: "केस 2: मामूली (2 दिन)",
      chip_case3: "केस 3: ESIC मार्ग",
      chip_case4: "केस 4: प्रमाण ज़रूरी",
      s2_empty: "ऊपर बोलकर या लिखकर घटना बताएं, फिर नीचे 'जानकारी दर्ज करें' दबाएं।",
      s3_heading: "3. नियम और कवरेज जांच",
      s3_sub: "Code on Social Security, 2020 और आपकी पॉलिसी की शर्तों के अनुसार जांच।",
      s3_empty: "नियम, समय-सीमा और संभावित कवरेज देखने के लिए नीचे 'नियम और कवरेज जांचें' दबाएं।",
      s4_heading: "4. ड्राफ्ट क्लेम फाइल",
      s4_sub: "5-लाइन सारांश, ऑडियो, बीमा पत्र, अधिकारी रिपोर्ट, गवाह बयान और दस्तावेज़ चेकलिस्ट।",
      s4_empty: "ड्राफ्ट पत्र और चेकलिस्ट तैयार करने के लिए नीचे 'क्लेम फाइल बनाएं' दबाएं।",
      nav_back: "पीछे",
      nav_read_policy: "पॉलिसी पढ़ें",
      nav_to_step2: "आगे: घटना बताएं",
      nav_submit_intake: "जानकारी दर्ज करें",
      nav_to_step3: "नियम जांचें →",
      nav_run_checks: "नियम और कवरेज जांचें",
      nav_to_step4: "क्लेम फाइल देखें →",
      nav_gen_draft: "क्लेम फाइल बनाएं",
      nav_print: "प्रिंट / PDF सेव करें",
      sidebar_title: "केस सारांश",
      sidebar_live: "लाइव",
      sidebar_empty: "पॉलिसी चुनने या डेमो शुरू करने के बाद यहाँ पूरा केस सारांश दिखेगा।",
      footer_note: "केवल ड्राफ्ट सहायता — भेजने से पहले अपने इंश्योरेंस ब्रोकर से जांचें।",
      err_title: "कुछ गड़बड़ हुई। आपकी जानकारी सुरक्षित है।",
      retry_btn: "फिर से कोशिश करें",
      copied: "कॉपी हो गया!",
      lang_switched: "भाषा हिंदी में बदल गई है।",
      sev_minor: "मामूली",
      sev_serious: "गंभीर",
      sev_death: "मृत्यु",
      sev_unknown: "अस्पष्ट",
      v_covered: "✅ संभवतः कवर है",
      v_covered_s: "संभवतः कवर",
      v_esic: "🟣 ESIC में क्लेम",
      v_esic_s: "ESIC मार्ग",
      v_excluded: "⛔ संभवतः बाहर",
      v_excluded_s: "संभवतः बाहर",
      v_unclear: "⚠ अभी साफ़ नहीं",
      v_unclear_s: "जांच ज़रूरी",
      pol_verified_pill: "✓ पॉलिसी पढ़ी गई",
      pol_change: "दूसरी पॉलिसी बदलें",
      pol_notice_title: (d) => `बीमा कंपनी को सूचना: ${d} दिन में`,
      pol_details: "पॉलिसी का मुख्य विवरण",
      pol_insurer: "बीमा कंपनी",
      pol_no: "पॉलिसी नंबर",
      pol_period: "अवधि",
      pol_emp: "कुल कर्मचारी",
      pol_addr: "पता",
      pol_ext: "एक्सटेंशन",
      pol_contact: "क्लेम संपर्क",
      pol_excl: (n) => `अपवाद सूची (${n})`,
      pol_all_ver: "✓ सभी सत्यापित",
      pol_unver_cnt: (n) => `⚠ ${n} असत्यापित`,
      pol_call: (p) => `${p} पर कॉल करें`,
      pol_copy_email: (e) => `ईमेल कॉपी (${e})`,
      int_parsed: "समझी गई जानकारी",
      int_date: "तारीख",
      int_role: "भूमिका",
      int_sev: "गंभीरता",
      int_days: "अनुमानित छुट्टी",
      int_esi: "ESI कवर",
      int_prem: "परिसर में",
      int_yes: "हाँ",
      int_no: "नहीं",
      int_offsite: "बाहर",
      int_unclear: "स्पष्ट नहीं",
      int_unknown: "अज्ञात",
      int_days_unit: "दिन",
      int_follow_title: "ये छोटे सवाल बाकी हैं (कहानी दोबारा न लिखें):",
      int_follow_ph: "यहाँ छोटा जवाब लिखें…",
      int_follow_btn: "जवाब भेजें",
      int_done: "✓ मुख्य जानकारी मिल गई है। अब नीचे 'नियम जांचें →' दबाएं।",
      chk_deadline_banner: (dt, n) => `${dt} तक ${n} ${n === 1 ? "सूचना ज़रूरी" : "सूचनाएं ज़रूरी"}`,
      chk_esic_stop: "रुकें: यह ESIC क्लेम है! WC पॉलिसी में नहीं, ESIC शाखा में Form 12 जमा करें (धारा 73(3))।",
      chk_deadlines: "समय-सीमा (Deadlines)",
      chk_days_left: "दिन बाकी",
      chk_due: (d) => `अंतिम तिथि: ${d}`,
      chk_date_missing: "घटना की तारीख भरें",
      chk_ics: "📅 रिमाइंडर जोड़ें (.ics)",
      chk_next: "अभी क्या करें",
      chk_proof: "आवश्यक प्रमाण:",
      chk_flags: "नियम व वेतन जांच",
      chk_details: "विस्तार से पढ़ें",
      chk_src_tag: "स्रोत व नियम",
      dr_summary_title: "मालिक के लिए 5-लाइन सारांश",
      dr_listen: "सुनें",
      dr_copy: "कॉपी",
      dr_whatsapp: "📲 ब्रोकर को भेजें",
      dr_ics: "📅 रिमाइंडर जोड़ें",
      dr_print: "प्रिंट",
      dr_download: "डाउनलोड (.txt)",
      dr_ready_lbl: (c, tot) => `दस्तावेज़ तैयारी: ${c}/${tot}`,
      dr_ready_done: "सभी दस्तावेज़ ब्रोकर समीक्षा के लिए तैयार!",
      offline_banner: "आप ऑफ़लाइन हैं — आपका लिखा हुआ डेटा इस फ़ोन में सुरक्षित है।",
      net_back_online: "इंटरनेट फिर से जुड़ गया।",
      s2_autosave: "आराम से भरें — आपका लिखा हुआ डेटा अपने आप सुरक्षित रहता है।",
      btn_shortcuts: "कीबोर्ड शॉर्टकट (?)",
      del_modal_title: "क्या सारा डेटा हटाएं?",
      del_modal_desc: "यह इस सत्र की अपलोड पॉलिसी, घटना विवरण, नियम जांच और ड्राफ्ट क्लेम फाइल को हमेशा के लिए हटा देगा।",
      del_cancel: "रद्द करें",
      del_confirm: "हाँ, डेटा हटाएं",
      sc_title: "कीबोर्ड शॉर्टकट",
      sc_steps: "उपलब्ध चरण पर जाएं",
      sc_lang: "English / हिंदी बदलें",
      sc_a11y: "अभिगम्यता व स्क्रीन रीडर पैनल खोलें",
      sc_help: "शॉर्टकट सूची खोलें",
      sc_esc: "खुला डायलॉग बंद करें",
      sc_close: "बंद करें",
      mob_nav_home: "होम",
      mob_case_btn: "केस",
      mob_about_show: "कैसे काम करता है व नियम ▾",
      mob_about_hide: "विवरण छुपाएं ▴",
      dr_tab_insurer: "📄 बीमा पत्र",
      dr_tab_auth: "🏛 सक्षम अधिकारी पत्र",
      dr_tab_witness: "✍ गवाह बयान",
      dr_tab_register: "📒 दुर्घटना रजिस्टर",
      dr_tab_checklist: "✅ चेकलिस्ट",
      dr_register_title: "फैक्ट्री दुर्घटना रजिस्टर (प्रिंटेबल ड्राफ्ट)",
      dr_register_sub: "श्रम निरीक्षण (OSH) रिकॉर्ड के लिए भरकर सुरक्षित रखें।",
      dr_register_copy: "रजिस्टर प्रविष्टि कॉपी करें",
      dr_register_print: "रजिस्टर प्रिंट करें",
      dr_pdf: "PDF डाउनलोड (.pdf)",
      dr_share_broker: "🔗 ब्रोकर लिंक (24h PIN)",
      s2_record_clip: "ऑडियो रिकॉर्ड करें (यूनिवर्सल विकल्प)",
      s2_record_stop: "रिकॉर्डिंग रोकें व भेजें",
      share_modal_title: "ब्रोकर समीक्षा लिंक (24 घंटे · केवल पढ़ने के लिए)",
      share_modal_desc: "अपने ब्रोकर को यह लिंक और 4 अंकों का PIN दोनों भेजें। वे कुछ बदल या मिटा नहीं सकेंगे।",
      dr_insurer_title: "बीमा कंपनी को सूचना पत्र",
      dr_auth_title: "सक्षम अधिकारी (Competent Authority) रिपोर्ट",
      dr_auth_copy: "अधिकारी रिपोर्ट कॉपी करें",
      dr_witness_title: "गवाह का बयान (प्रिंटेबल फॉर्म)",
      dr_witness_sub: "प्रत्यक्षदर्शी सहकर्मी या सुपरवाइजर से भरवाकर हस्ताक्षर कराएं।",
      dr_witness_copy: "गवाह बयान कॉपी करें",
      dr_witness_print: "गवाह बयान प्रिंट करें",
      dr_check_title: "दस्तावेज़ चेकलिस्ट",
      dr_photo_btn: "दस्तावेज़ की फोटो",
      dr_photo_label: "दस्तावेज़ की फोटो चुनें",
      dr_matched: "✓ फोटो से मिलान",
      dr_scanned_title: "स्कैन किए गए दस्तावेज़ (मेमोरी में जांचे गए, सेव नहीं हुए):",
      dr_mismatch_title: "⚠ बीमा कंपनियां अलग-अलग जानकारी पर क्लेम रोकती हैं — भेजने से पहले ठीक करें",
      dr_in_incident: "घटना में:",
      dr_in_doc: "दस्तावेज़ में:",
      sb_policy: "पॉलिसी",
      sb_incident: "घटना",
      sb_notice: "सूचना समय",
      src_verified: (p) => `📄 पॉलिसी${p ? ` पेज ${p}` : ""} ✓`,
      src_unverified: (p) => `⚠ असत्यापित${p ? ` (पेज ${p})` : ""}`,
      src_law: (s) => `📘 कानून ${s}`,
      src_schedule: "📋 शेड्यूल",
      src_owner: "🗣 मालिक ने बताया",
      stages_policy: ["पॉलिसी पढ़ी जा रही है…", "पेज 3 के अपवाद जांचे जा रहे हैं…", "क्लेम सूचना की शर्त सत्यापित हो रही है…"],
      stages_intake: ["घटना की जानकारी समझी जा रही है…", "तारीख, चोट और भूमिका निकाली जा रही है…", "जरूरी सवाल तैयार हो रहे हैं…"],
      stages_check: ["समय-सीमा गिनी जा रही है…", "कानून (Code on Social Security, 2020) जांचा जा रहा है…", "पॉलिसी के अपवाद मिलाए जा रहे हैं…"],
      stages_draft: ["पत्र लिखा जा रहा है…", "5-लाइन हिंदी सारांश बन रहा है…", "गवाह का बयान और चेकलिस्ट तैयार हो रही है…"],
      stages_photo: ["फोटो मेमोरी में पढ़ी जा रही है (सेव नहीं होती)…", "तारीख, अस्पताल और चोट मिलाई जा रही है…"],
    },
    gu: {
      brand_sub: "MSME WC સહાયક",
      top_test_btn: "પ્રોડક્ટ ટેસ્ટ કરો",
      hero_title: "કામકાજની ઈજામાંથી 2 મિનિટમાં ચકાસાયેલ WC ક્લેમ ફાઇલ બનાવો.",
      hero_desc: "પોલિસી PDF અપલોડ કરો, હિન્દી/ગુજરાતી/અંગ્રેજીમાં ઘટના જણાવો અને કાનૂની સમય-મર્યાદા તથા બ્રોકર-તૈયાર ડ્રાફ્ટ મેળવો.",
      hero_cta_demo: "લાઈવ ડેમો શરૂ કરો",
      hero_cta_upload: "પોલિસી PDF અપલોડ કરો",
      step_1_short: "પોલિસી",
      step_2_short: "ઘટના",
      step_3_short: "તપાસ",
      step_4_short: "ક્લેમ ફાઇલ",
      s1_heading: "1. પોલિસી તપાસ અને ક્વોટ ચકાસણી",
      s2_heading: "2. ઘટનાની વિગત (અવાજ અથવા લખાણ)",
      s2_voice_btn: "ઘટના બોલીને જણાવો",
      s2_record_clip: "ઓડિયો ક્લિપ રેકોર્ડ કરો",
      s3_heading: "3. કાનૂની અને પોલિસી તપાસ",
      s4_heading: "4. ડ્રાફ્ટ ક્લેમ ફાઇલ",
      nav_back: "પાછળ",
      nav_read_policy: "પોલિસી PDF વાંચો",
      nav_submit_intake: "ઘટના મોકલો",
      nav_run_checks: "તપાસ ચલાવો",
      nav_gen_draft: "ક્લેમ ફાઇલ બનાવો",
      mob_nav_home: "હોમ",
      mob_case_btn: "કેસ",
      lang_switched: "ભાષા ગુજરાતીમાં બદલાઈ ગઈ.",
    },
    mr: {
      brand_sub: "MSME WC मदतनीस",
      top_test_btn: "प्रॉडक्ट तपासा",
      hero_title: "कामावरील अपघातानंतर 2 मिनिटांत प्रमाणित WC क्लेम फाइल तयार करा.",
      hero_desc: "पॉलिसी PDF अपलोड करा, मराठी/हिंदी/इंग्रजीत घटना सांगा आणि कायदेशीर मुदती व ब्रोकरसाठी ड्राफ्ट मिळवा.",
      hero_cta_demo: "लाईव्ह डेमो सुरू करा",
      hero_cta_upload: "पॉलिसी PDF अपलोड करा",
      step_1_short: "पॉलिसी",
      step_2_short: "घटना",
      step_3_short: "तपासणी",
      step_4_short: "क्लेम फाइल",
      s1_heading: "1. पॉलिसी तपासणी आणि कोट पडताळणी",
      s2_heading: "2. घटनेची माहिती (आवाज किंवा मजकूर)",
      s2_voice_btn: "बोलून घटना सांगा",
      s2_record_clip: "ऑडिओ क्लिप रेकॉर्ड करा",
      s3_heading: "3. कायदेशीर व पॉलिसी तपासणी",
      s4_heading: "4. ड्राफ्ट क्लेम फाइल",
      nav_back: "मागे",
      nav_read_policy: "पॉलिसी PDF वाचा",
      nav_submit_intake: "घटना पाठवा",
      nav_run_checks: "तपासणी करा",
      nav_gen_draft: "क्लेम फाइल तयार करा",
      mob_nav_home: "होम",
      mob_case_btn: "केस",
      lang_switched: "भाषा मराठीत बदलली आहे.",
    },
    ta: {
      brand_sub: "MSME WC உதவியாளர்",
      top_test_btn: "தயாரிப்பைச் சோதிக்கவும்",
      hero_title: "பணியிட விபத்திலிருந்து 2 நிமிடங்களில் சரிபார்க்கப்பட்ட WC கோரிக்கை கோப்பை உருவாக்கவும்.",
      hero_desc: "பாலிசி PDF பதிவேற்றவும், தமிழ்/இந்தி/ஆங்கிலத்தில் விபத்தை விவரிக்கவும், சட்டக் காலக்கெடு மற்றும் வரைவு கடிதங்களைப் பெறவும்.",
      hero_cta_demo: "நேரடி டெமோவைத் தொடங்குக",
      hero_cta_upload: "பாலிசி PDF பதிவேற்றவும்",
      step_1_short: "பாலிசி",
      step_2_short: "விபத்து",
      step_3_short: "சரிபார்ப்பு",
      step_4_short: "கோரிக்கை கோப்பு",
      s1_heading: "1. பாலிசி மதிப்பாய்வு மற்றும் மேற்கோள் சரிபார்ப்பு",
      s2_heading: "2. விபத்து விவரம் (குரல் அல்லது உரை)",
      s2_voice_btn: "பேசி விவரிக்கவும்",
      s2_record_clip: "ஆடியோ பதிவு செய்க",
      s3_heading: "3. சட்ட மற்றும் பாலிசி சரிபார்ப்பு",
      s4_heading: "4. வரைவு கோரிக்கை கோப்பு",
      nav_back: "பின்",
      nav_read_policy: "பாலிசி PDF படிக்கவும்",
      nav_submit_intake: "விபத்தைச் சமர்ப்பி",
      nav_run_checks: "சரிபார்ப்பை இயக்கு",
      nav_gen_draft: "கோப்பை உருவாக்கு",
      mob_nav_home: "முகப்பு",
      mob_case_btn: "வழக்கு",
      lang_switched: "மொழி தமிழுக்கு மாற்றப்பட்டது.",
    },
    pa: {
      brand_sub: "MSME WC ਸਹਾਇਕ",
      top_test_btn: "ਪ੍ਰੋਡਕਟ ਟੈਸਟ ਕਰੋ",
      hero_title: "ਕੰਮ ਦੀ ਸੱਟ ਤੋਂ 2 ਮਿੰਟਾਂ ਵਿੱਚ ਤਸਦੀਕਸ਼ੁਦਾ WC ਕਲੇਮ ਫਾਈਲ ਤਿਆਰ ਕਰੋ।",
      hero_desc: "ਪਾਲਿਸੀ PDF ਅੱਪਲੋਡ ਕਰੋ, ਪੰਜਾਬੀ/ਹਿੰਦੀ/ਅੰਗਰੇਜ਼ੀ ਵਿੱਚ ਘਟਨਾ ਦੱਸੋ ਅਤੇ ਕਾਨੂੰਨੀ ਸਮਾਂ-ਸੀਮਾ ਤੇ ਬ੍ਰੋਕਰ ਡਰਾਫਟ ਪਾਓ।",
      hero_cta_demo: "ਲਾਈਵ ਡੈਮੋ ਸ਼ੁਰੂ ਕਰੋ",
      hero_cta_upload: "ਪਾਲਿਸੀ PDF ਅੱਪਲੋਡ ਕਰੋ",
      step_1_short: "ਪਾਲਿਸੀ",
      step_2_short: "ਘਟਨਾ",
      step_3_short: "ਜਾਂਚ",
      step_4_short: "ਕਲੇਮ ਫਾਈਲ",
      s1_heading: "1. ਪਾਲਿਸੀ ਜਾਂਚ ਅਤੇ ਕੋਟ ਤਸਦੀਕ",
      s2_heading: "2. ਘਟਨਾ ਦਾ ਵੇਰਵਾ (ਆਵਾਜ਼ ਜਾਂ ਲਿਖਤ)",
      s2_voice_btn: "ਬੋਲ ਕੇ ਘਟਨਾ ਦੱਸੋ",
      s2_record_clip: "ਆਡੀਓ ਕਲਿਪ ਰਿਕਾਰਡ ਕਰੋ",
      s3_heading: "3. ਕਾਨੂੰਨੀ ਅਤੇ ਪਾਲਿਸੀ ਜਾਂਚ",
      s4_heading: "4. ਡਰਾਫਟ ਕਲੇਮ ਫਾਈਲ",
      nav_back: "ਪਿੱਛੇ",
      nav_read_policy: "ਪਾਲਿਸੀ PDF ਪੜ੍ਹੋ",
      nav_submit_intake: "ਘਟਨਾ ਭੇਜੋ",
      nav_run_checks: "ਜਾਂਚ ਚਲਾਓ",
      nav_gen_draft: "ਕਲੇਮ ਫਾਈਲ ਬਣਾਓ",
      mob_nav_home: "ਹੋਮ",
      mob_case_btn: "ਕੇਸ",
      lang_switched: "ਭਾਸ਼ਾ ਪੰਜਾਬੀ ਵਿੱਚ ਬਦਲੀ ਗਈ।",
    },
    bn: {
      brand_sub: "MSME WC সহায়ক",
      top_test_btn: "পণ্য পরীক্ষা করুন",
      hero_title: "কর্মক্ষেত্রে দুর্ঘটনার পর ২ মিনিটে যাচাইকৃত WC ক্লেইম ফাইল তৈরি করুন।",
      hero_desc: "পলিসি PDF আপলোড করুন, বাংলা/হিন্দি/ইংরেজিতে ঘটনা জানান এবং আইনি সময়সীমা ও ব্রোকার-রেডি খসড়া পান।",
      hero_cta_demo: "লাইভ ডেমো শুরু করুন",
      hero_cta_upload: "পলিসি PDF আপলোড করুন",
      step_1_short: "পলিসি",
      step_2_short: "ঘটনা",
      step_3_short: "যাচাই",
      step_4_short: "ক্লেইম ফাইল",
      s1_heading: "1. পলিসি পর্যালোচনা ও কোট যাচাই",
      s2_heading: "2. ঘটনার বিবরণ (কণ্ঠস্বর বা লেখা)",
      s2_voice_btn: "কথা বলে ঘটনা জানান",
      s2_record_clip: "অডিও ক্লিপ রেকর্ড করুন",
      s3_heading: "3. আইনি ও পলিসি যাচাই",
      s4_heading: "4. খসড়া ক্লেইম ফাইল",
      nav_back: "পেছনে",
      nav_read_policy: "পলিসি PDF পড়ুন",
      nav_submit_intake: "ঘটনা জমা দিন",
      nav_run_checks: "যাচাই চালান",
      nav_gen_draft: "ক্লেইম ফাইল তৈরি করুন",
      mob_nav_home: "হোম",
      mob_case_btn: "কেস",
      lang_switched: "ভাষা বাংলায় পরিবর্তিত হয়েছে।",
    },
  };

  const SUPPORTED_LANGS = new Set(["en", "hi", "gu", "mr", "ta", "pa", "bn"]);
  const SPEECH_LOCALE = {
    en: "en-IN",
    hi: "hi-IN",
    gu: "gu-IN",
    mr: "mr-IN",
    ta: "ta-IN",
    pa: "pa-IN",
    bn: "bn-IN",
  };
  const savedLang = localStorage.getItem(LANG_KEY);
  let lang = SUPPORTED_LANGS.has(savedLang) ? savedLang : "en";
  let lastHealthPolicyNo = null;
  let fontScale = localStorage.getItem(FONT_KEY) || "md";
  let highContrast = localStorage.getItem(CONTRAST_KEY) === "1";
  let caseId = localStorage.getItem(STORAGE_KEY) || null;
  let currentRecord = {};
  let currentStep = 0;
  let activeDraftTab = "insurer";
  let showPolicyUploadOverride = false;
  let intakeDirty = false;
  let lastFailedAction = null;
  let cachedAudioUrl = null;
  let cachedAudioCaseId = null;
  let draftStoryText = sessionStorage.getItem(STORY_KEY) || "";
  const draftFollowupAnswers = {};
  let isReadingAloud = false;

  const $ = (id) => document.getElementById(id);
  const t = (key, ...args) => {
    const val = I18N[lang][key] ?? I18N.en[key] ?? key;
    return typeof val === "function" ? val(...args) : val;
  };

  function announce(msg) {
    const el = $("sr-announcer");
    if (!el) return;
    el.textContent = "";
    setTimeout(() => { el.textContent = String(msg || ""); }, 40);
  }

  function applyThemeState() {
    document.documentElement.lang = lang;
    if (fontScale === "md") document.documentElement.removeAttribute("data-font-scale");
    else document.documentElement.setAttribute("data-font-scale", fontScale);
    if (highContrast) document.documentElement.setAttribute("data-contrast", "high");
    else document.documentElement.removeAttribute("data-contrast");

    $("lang-en")?.setAttribute("aria-pressed", String(lang === "en"));
    $("lang-hi")?.setAttribute("aria-pressed", String(lang === "hi"));
    const langMore = $("lang-more");
    if (langMore) langMore.value = ["gu", "mr", "ta", "pa", "bn"].includes(lang) ? lang : "";
    $("btn-contrast-toggle")?.setAttribute("aria-pressed", String(highContrast));
  }

  function applyStaticTranslations() {
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const k = el.dataset.i18n;
      const localized = I18N[lang]?.[k];
      const fallback = I18N.en?.[k];
      const val = typeof localized === "string" ? localized : (typeof fallback === "string" ? fallback : null);
      if (val !== null) el.textContent = val;
    });
    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      const k = el.dataset.i18nPlaceholder;
      const val = I18N[lang]?.[k] ?? I18N.en?.[k];
      if (typeof val === "string") el.placeholder = val;
    });
    const readLbl = $("read-page-label");
    if (readLbl) readLbl.textContent = isReadingAloud ? t("a11y_stop_read") : t("a11y_read");
    const pf = $("policy-file")?.files?.[0];
    const pfh = $("policy-file-name");
    if (pfh && !pf) pfh.textContent = t("s1_no_file");
  }

  function showToast(msg) {
    const stack = $("toast-stack");
    if (!stack || !msg) return;
    const item = document.createElement("div");
    item.className = "toast";
    item.textContent = `✓ ${msg}`;
    stack.appendChild(item);
    setTimeout(() => item.remove(), 3000);
  }

  function renderPreviewScenario(key) {
    const data = PREVIEW_SCENARIOS[key] || PREVIEW_SCENARIOS.covered;
    activePreviewScenario = key;
    const copy = data[lang] || data.en;
    const box = $("prev-verdict-box");
    const arc = $("prev-ring-arc");
    if (box) {
      box.classList.remove("state-ok", "state-danger", "state-esic");
      box.classList.add(data.cls);
    }
    if (arc) arc.setAttribute("stroke-dashoffset", String(data.offset));
    if ($("prev-verdict-title")) $("prev-verdict-title").textContent = copy.title;
    if ($("prev-days-pill")) $("prev-days-pill").textContent = copy.days;
    if ($("prev-verdict-sub")) $("prev-verdict-sub").textContent = copy.sub;
    const r1 = $("prev-r1-pill"), r2 = $("prev-r2-pill"), r3 = $("prev-r3-pill");
    if (r1) { r1.textContent = copy.r1v; r1.className = `source-pill font-mono ${copy.r1cls}`; }
    if (r2) { r2.textContent = copy.r2v; r2.className = `source-pill font-mono ${copy.r2cls}`; }
    if (r3) { r3.textContent = copy.r3v; r3.className = `source-pill font-mono ${copy.r3cls}`; }
    const rows = document.querySelectorAll(".hero-preview-card .preview-row-k");
    if (rows[0]) rows[0].textContent = copy.r1k;
    if (rows[1]) rows[1].textContent = copy.r2k;
    if (rows[2]) rows[2].textContent = copy.r3k;
    document.querySelectorAll(".prev-tab").forEach((tb) => {
      tb.setAttribute("aria-selected", String(tb.dataset.scenario === key));
    });
  }

  function setLanguage(newLang) {
    lang = SUPPORTED_LANGS.has(newLang) ? newLang : "en";
    localStorage.setItem(LANG_KEY, lang);
    stopReadAloud();
    applyThemeState();
    applyStaticTranslations();
    renderPreviewScenario(activePreviewScenario);
    renderAll(currentRecord);
    announce(t("lang_switched"));
    showToast(t("lang_switched"));
  }

  function stopReadAloud() {
    if ("speechSynthesis" in window) {
      try { window.speechSynthesis.cancel(); } catch {}
    }
    isReadingAloud = false;
    const btn = $("btn-read-page");
    const lbl = $("read-page-label");
    if (btn) btn.setAttribute("aria-pressed", "false");
    if (lbl) lbl.textContent = t("a11y_read");
  }

  function toggleReadAloud() {
    if (!("speechSynthesis" in window)) {
      announce("Screen speech is not supported in this browser.");
      return;
    }
    if (isReadingAloud) {
      stopReadAloud();
      return;
    }
    const activeSec = $(`step-${currentStep}`);
    if (!activeSec) return;
    const text = (activeSec.innerText || "").replace(/\s+/g, " ").trim().slice(0, 1800);
    if (!text) return;

    try { window.speechSynthesis.cancel(); } catch {}
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = SPEECH_LOCALE[lang] || "en-IN";
    utter.rate = 0.96;
    utter.onend = () => stopReadAloud();
    utter.onerror = () => stopReadAloud();
    isReadingAloud = true;
    $("btn-read-page")?.setAttribute("aria-pressed", "true");
    const lbl = $("read-page-label");
    if (lbl) lbl.textContent = t("a11y_stop_read");
    window.speechSynthesis.speak(utter);
  }

  function clearAudioCache() {
    if (cachedAudioUrl) {
      URL.revokeObjectURL(cachedAudioUrl);
      cachedAudioUrl = null;
      cachedAudioCaseId = null;
    }
  }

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

  function formatSeverity(sev) {
    if (sev === "minor") return t("sev_minor");
    if (sev === "serious") return t("sev_serious");
    if (sev === "death") return t("sev_death");
    return t("sev_unknown");
  }

  function extractLawSection(text) {
    const s = String(text || "");
    const m = s.match(/s\.?\s*(\d+(?:\(\d+\))?)/i) || s.match(/धारा\s*(\d+(?:\(\d+\))?)/i);
    if (!m) return lang === "hi" ? "नियम" : "Rule";
    return lang === "hi" ? `धारा ${m[1]}` : `s.${m[1]}`;
  }

  function renderSourcePill(kind, meta = {}) {
    if (kind === "policy_quote") {
      if (meta.verified) return `<span class="source-pill pill-verified">${esc(t("src_verified", meta.page))}</span>`;
      return `<span class="source-pill pill-unverified">${esc(t("src_unverified", meta.page))}</span>`;
    }
    if (kind === "law") {
      return `<span class="source-pill pill-law">${esc(t("src_law", extractLawSection(meta.source || meta.clause)))}</span>`;
    }
    if (kind === "policy_schedule") {
      return `<span class="source-pill pill-schedule">${esc(t("src_schedule"))}</span>`;
    }
    return `<span class="source-pill pill-owner">${esc(t("src_owner"))}</span>`;
  }

  function renderDeadlineSourcePill(source) {
    const src = String(source || "");
    if (/code on social security|s\.\s*\d+|धारा/i.test(src)) return renderSourcePill("law", { source: src });
    const pm = src.match(/p\.?\s*(\d+)/i);
    if (pm) return renderSourcePill("policy_quote", { verified: true, page: pm[1] });
    if (/schedule|शेड्यूल/i.test(src)) return renderSourcePill("policy_schedule");
    return `<span class="source-pill pill-schedule">📋 ${esc(src)}</span>`;
  }

  function showError(msg, retryFn = null) {
    const box = $("global-error");
    if (!msg) {
      box.classList.add("hidden");
      box.innerHTML = "";
      lastFailedAction = null;
      return;
    }
    lastFailedAction = typeof retryFn === "function" ? retryFn : lastFailedAction;
    box.innerHTML = `
      <div class="error-title"><span aria-hidden="true">⚠</span> ${esc(t("err_title"))}</div>
      <div class="error-detail">${esc(msg)}</div>
      ${
        lastFailedAction
          ? `<div class="mt-12"><button id="btn-retry-error" class="btn-secondary" type="button"><span aria-hidden="true">🔄</span> ${esc(t("retry_btn"))}</button></div>`
          : ""
      }
    `;
    box.classList.remove("hidden");
    announce(`${t("err_title")} ${msg}`);
    const retryBtn = $("btn-retry-error");
    if (retryBtn && lastFailedAction) {
      retryBtn.onclick = () => {
        const fn = lastFailedAction;
        showError("");
        fn();
      };
    }
  }

  async function apiJson(url, options = {}) {
    const resp = await fetch(url, options);
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.detail || `Request failed (${resp.status})`);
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

  function getUnlockedMaxStep(record) {
    if (!record || !record.policy) return 1;
    if (!record.intake) return 2;
    if (!record.checks) return 3;
    return 4;
  }

  function getRecommendedStep(record) {
    if (!record || !record.policy) return 0;
    if (record.claim_file) return 4;
    if (record.checks) return 3;
    if (record.intake) return 2;
    return 1;
  }

  function updateStepperAndBar(record) {
    const showChrome = currentStep > 0;
    $("stepper-nav").classList.toggle("hidden", !showChrome);
    $("stepper-progress")?.classList.toggle("hidden", !showChrome);
    const fill = $("stepper-progress-fill");
    if (fill) fill.style.width = showChrome ? `${Math.min(100, currentStep * 25)}%` : "0%";
    $("bottom-bar").classList.toggle("hidden", !showChrome);
    document.querySelector(".wizard-col")?.classList.toggle("with-bottom-bar", showChrome);

    const done = {
      1: Boolean(record && record.policy),
      2: Boolean(record && record.intake),
      3: Boolean(record && record.checks),
      4: Boolean(record && record.claim_file),
    };
    const maxUnlocked = getUnlockedMaxStep(record);
    const names = { 1: t("step_1_short"), 2: t("step_2_short"), 3: t("step_3_short"), 4: t("step_4_short") };

    document.querySelectorAll(".step-pill").forEach((pill) => {
      const s = Number(pill.dataset.step);
      const isCurrent = s === currentStep;
      const isDone = done[s];
      pill.classList.toggle("active", isCurrent);
      pill.classList.toggle("done", isDone);
      pill.disabled = s > maxUnlocked && !isDone;
      if (isCurrent) pill.setAttribute("aria-current", "step");
      else pill.removeAttribute("aria-current");
      const txtEl = pill.querySelector(".step-text");
      if (txtEl) txtEl.textContent = isDone ? `✓ ${names[s]}` : names[s];
    });

    [
      "btn-upload-policy",
      "btn-goto-step-2",
      "btn-submit-intake",
      "btn-goto-step-3",
      "btn-run-check",
      "btn-goto-step-4",
      "btn-generate-draft",
      "btn-bottom-print",
    ].forEach((id) => $(id)?.classList.add("hidden"));

    if (currentStep === 1) {
      const fileChosen = Boolean($("policy-file")?.files?.[0]);
      if (!done[1] || showPolicyUploadOverride || fileChosen) $("btn-upload-policy").classList.remove("hidden");
      else $("btn-goto-step-2").classList.remove("hidden");
    } else if (currentStep === 2) {
      if (!done[2] || intakeDirty) $("btn-submit-intake").classList.remove("hidden");
      else $("btn-goto-step-3").classList.remove("hidden");
    } else if (currentStep === 3) {
      if (!done[3]) $("btn-run-check").classList.remove("hidden");
      else $("btn-goto-step-4").classList.remove("hidden");
    } else if (currentStep === 4) {
      if (!done[4]) $("btn-generate-draft").classList.remove("hidden");
      else $("btn-bottom-print").classList.remove("hidden");
    }

    updateMobileNav(record, done, maxUnlocked);
  }

  function updateMobileNav(record, doneMap, maxUnlocked) {
    const done = doneMap || {
      1: Boolean(record && record.policy),
      2: Boolean(record && record.intake),
      3: Boolean(record && record.checks),
      4: Boolean(record && record.claim_file),
    };
    const maxStep = maxUnlocked || getUnlockedMaxStep(record);
    document.querySelectorAll("[data-mobile-step]").forEach((btn) => {
      const s = Number(btn.dataset.mobileStep);
      const isCurrent = s === currentStep;
      const isDone = s > 0 && Boolean(done[s]);
      const isLocked = s > 1 && s > maxStep && !isDone;
      btn.classList.toggle("active", isCurrent);
      btn.classList.toggle("done", isDone);
      btn.classList.toggle("locked", isLocked);
      if (isCurrent) btn.setAttribute("aria-current", "page");
      else btn.removeAttribute("aria-current");
    });
    document.querySelectorAll("[data-quick-step]").forEach((tile) => {
      const s = Number(tile.dataset.quickStep);
      const isDone = Boolean(done[s]);
      const isLocked = s > 1 && s > maxStep && !isDone;
      tile.classList.toggle("done", isDone);
      tile.classList.toggle("locked", isLocked);
      const st = tile.querySelector(".mob-tile-status");
      if (st) st.textContent = isDone ? "✓" : isLocked ? "🔒" : "→";
    });
  }

  function renderSummaryChips(record) {
    const box = $("summary-chips");
    if (!box || currentStep === 0 || !record) {
      if (box) { box.classList.add("hidden"); box.innerHTML = ""; }
      return;
    }
    const chips = [];
    if (record.policy && currentStep !== 1) {
      const insurer = (record.policy.insurer_name || t("step_1_short")).split(" ").slice(0, 2).join(" ");
      chips.push(`<button class="summary-chip" type="button" data-jump-step="1">✓ ${esc(insurer)} · ${esc(record.policy.claim_notice_days ?? "?")}d</button>`);
    }
    if (record.intake && currentStep !== 2) {
      const i = record.intake;
      const who = i.worker_name || i.job_role || "Worker";
      chips.push(`<button class="summary-chip" type="button" data-jump-step="2">✓ ${esc(who)} · ${esc(formatSeverity(i.severity))}</button>`);
    }
    if (record.checks && currentStep !== 3) {
      chips.push(`<button class="summary-chip" type="button" data-jump-step="3">✓ ${esc(verdictStyle(record.checks.coverage).shortLabel)}</button>`);
    }
    if (!chips.length) { box.classList.add("hidden"); box.innerHTML = ""; return; }
    box.innerHTML = chips.join("");
    box.classList.remove("hidden");
    box.querySelectorAll("[data-jump-step]").forEach((btn) => {
      btn.onclick = () => goToStep(Number(btn.dataset.jumpStep));
    });
  }

  function renderSidebar(record) {
    const el = $("sidebar-content");
    const mobBody = $("mobile-dossier-body");
    const mobBtn = $("btn-mobile-dossier");
    const hasData = Boolean(record && (record.policy || record.intake || record.checks));
    if (mobBtn) mobBtn.classList.toggle("hidden", !hasData);
    if (!el && !mobBody) return;
    if (!hasData) {
      const emptyHtml = `<p class="empty-hint">${esc(t("sidebar_empty"))}</p>`;
      if (el) el.innerHTML = emptyHtml;
      if (mobBody) mobBody.innerHTML = emptyHtml;
      return;
    }
    const blocks = [];
    if (record.policy) {
      const p = record.policy;
      blocks.push(`
        <div class="sidebar-block">
          <div><strong>${esc(t("sb_policy"))}:</strong> ${esc(p.insurer_name || "[to be filled]")}</div>
          <div>${esc(t("pol_no"))}: ${esc(p.policy_number || "[to be filled]")}</div>
          <div>${esc(t("sb_notice"))}: <strong>${esc(p.claim_notice_days ?? "?")} ${esc(t("int_days_unit"))}</strong></div>
        </div>
      `);
    }
    if (record.intake) {
      const i = record.intake;
      blocks.push(`
        <div class="sidebar-block">
          <div><strong>${esc(t("sb_incident"))}:</strong> ${esc(i.worker_name || i.job_role || "Worker")}</div>
          <div>${esc(t("int_sev"))}: <strong>${esc(formatSeverity(i.severity))}</strong> · ${esc(i.expected_days_off ?? "?")} ${esc(t("int_days_unit"))}</div>
          <div>ESI: ${i.esi_covered === true ? t("int_yes") : i.esi_covered === false ? t("int_no") : t("int_unclear")}</div>
        </div>
      `);
    }
    if (record.checks) {
      const c = record.checks;
      const st = verdictStyle(c.coverage);
      const dHtml = (c.deadlines || [])
        .filter((d) => d.due_date)
        .map((d) => `<div class="mt-4">• ${esc(d.label_hi)}: <strong>${esc(d.days_remaining)}d</strong> (${esc(formatDateIN(d.due_date))})</div>`)
        .join("");
      blocks.push(`
        <div class="sidebar-block ${st.cls}">
          <div><strong>${esc(st.label)}</strong></div>
          <div class="mt-4">${esc(c.headline_hi)}</div>
          ${dHtml}
        </div>
      `);
    }
    const html = blocks.join("");
    if (el) el.innerHTML = html;
    if (mobBody) mobBody.innerHTML = html;
  }

  function goToStep(step, { moveFocus = true } = {}) {
    currentStep = step;
    stopReadAloud();
    $("main-content")?.classList.toggle("landing-mode", step === 0);
    $("btn-top-test")?.classList.toggle("hidden", step !== 0);
    $("btn-back-overview")?.classList.toggle("hidden", step === 0);
    $("btn-delete-session")?.classList.toggle("hidden", step === 0 && !caseId);

    for (let s = 0; s <= 4; s += 1) {
      const sec = $(`step-${s}`);
      if (!sec) continue;
      sec.classList.toggle("hidden", s !== step);
      sec.classList.remove("screen-enter");
      if (s === step && moveFocus) {
        void sec.offsetWidth;
        sec.classList.add("screen-enter");
      }
    }
    updateStepperAndBar(currentRecord);
    renderSummaryChips(currentRecord);

    if (moveFocus) {
      const heading = document.querySelector(`#step-${step} .step-heading`);
      if (heading) {
        heading.focus();
        announce(heading.textContent.trim());
      }
      const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      window.scrollTo({ top: 0, behavior: reduceMotion ? "auto" : "smooth" });
    }
  }

  function extractContacts(contactStr) {
    const raw = String(contactStr || "");
    const phones = Array.from(new Set(raw.match(/(?:\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}|1800[\s-]?\d{3}[\s-]?\d{3,4}/g) || []));
    const emails = Array.from(new Set(raw.match(/[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/g) || []));
    return { phones, emails };
  }

  function renderPolicy(policy) {
    const el = $("policy-result");
    const emptyEl = $("policy-empty");
    const uploadPanel = $("policy-upload-panel");

    if (!policy) {
      el.classList.add("hidden");
      el.innerHTML = "";
      emptyEl?.classList.remove("hidden");
      uploadPanel?.classList.remove("hidden");
      return;
    }
    emptyEl?.classList.add("hidden");
    uploadPanel?.classList.toggle("hidden", !showPolicyUploadOverride);

    const { phones, emails } = extractContacts(policy.claim_contact);
    const contactBtns = [
      ...phones.map((p) => `<a class="btn-link btn-secondary" href="tel:${esc(p.replace(/\s+/g, ""))}">📞 ${esc(t("pol_call", p))}</a>`),
      ...emails.map((em) => `<button class="btn-secondary" type="button" data-copy-email="${esc(em)}">✉ ${esc(t("pol_copy_email", em))}</button>`),
    ].join("");

    const excls = policy.exclusions || [];
    const exclsHtml = excls
      .map(
        (ex) => `
        <div class="excl-item">
          <div class="summary-head-row">
            <strong>${esc(ex.label || "Exclusion")}</strong>
            ${renderSourcePill("policy_quote", ex)}
          </div>
          <div class="mt-4" lang="en">“${esc(ex.quote)}”</div>
        </div>`
      )
      .join("");

    el.innerHTML = `
      ${
        !showPolicyUploadOverride
          ? `<div class="summary-head-row no-print">
               <span class="source-pill pill-verified">${esc(t("pol_verified_pill"))}</span>
               <button id="btn-change-policy" class="btn-ghost" type="button">📄 ${esc(t("pol_change"))}</button>
             </div>`
          : ""
      }

      <div class="sub-card-highlight">
        <div class="summary-head-row">
          <div class="card-title-sm">${esc(t("pol_notice_title", policy.claim_notice_days ?? "?"))}</div>
          ${policy.claim_notice_clause ? renderSourcePill("policy_quote", policy.claim_notice_clause) : renderSourcePill("policy_schedule")}
        </div>
        ${policy.claim_notice_clause ? `<div class="quote-block" lang="en">“${esc(policy.claim_notice_clause.quote)}”</div>` : ""}
      </div>

      <div class="sub-card">
        <div class="summary-head-row">
          <h3 class="card-title-sm">${esc(t("pol_details"))}</h3>
          ${renderSourcePill("policy_schedule")}
        </div>
        <div class="kv-grid mt-8">
          <div class="kv"><span class="k">${esc(t("pol_insurer"))}</span><span class="v" lang="en">${esc(policy.insurer_name || "[to be filled]")}</span></div>
          <div class="kv"><span class="k">${esc(t("pol_no"))}</span><span class="v" lang="en">${esc(policy.policy_number || "[to be filled]")}</span></div>
          <div class="kv"><span class="k">${esc(t("pol_period"))}</span><span class="v">${esc(formatDateIN(policy.period_from))} → ${esc(formatDateIN(policy.period_to))}</span></div>
          <div class="kv"><span class="k">${esc(t("pol_emp"))}</span><span class="v">${esc(policy.employees_covered ?? "?")}</span></div>
        </div>
        <div class="mt-8"><strong>${esc(t("pol_addr"))}:</strong> <span lang="en">${esc(policy.insured_address || "[to be filled]")}</span></div>
        <div class="mt-8"><strong>${esc(t("pol_ext"))}:</strong> <span lang="en">${esc((policy.extensions || []).join(", ") || "None")}</span></div>
      </div>

      <div class="sub-card">
        <div class="summary-head-row">
          <h3 class="card-title-sm">${esc(t("pol_contact"))}</h3>
          ${renderSourcePill("policy_schedule")}
        </div>
        <p class="mt-4" lang="en">${esc(policy.claim_contact || "[to be filled]")}</p>
        ${contactBtns ? `<div class="contact-actions no-print">${contactBtns}</div>` : ""}
      </div>

      <details class="fold-card">
        <summary>
          <span>${esc(t("pol_excl", excls.length))}</span>
          <span class="source-pill ${policy.unverified_count ? "pill-unverified" : "pill-verified"}">
            ${policy.unverified_count ? esc(t("pol_unver_cnt", policy.unverified_count)) : esc(t("pol_all_ver"))}
          </span>
        </summary>
        ${exclsHtml || '<p class="empty-hint">No exclusions listed.</p>'}
      </details>
    `;
    el.classList.remove("hidden");

    const changeBtn = $("btn-change-policy");
    if (changeBtn) {
      changeBtn.onclick = () => {
        showPolicyUploadOverride = true;
        renderPolicy(policy);
        updateStepperAndBar(currentRecord);
      };
    }

    fetchAndRenderPolicyHealth(policy);

    el.querySelectorAll("[data-copy-email]").forEach((btn) => {
      btn.onclick = async () => {
        const email = btn.dataset.copyEmail;
        try {
          await navigator.clipboard.writeText(email);
          btn.textContent = `✓ ${t("copied")}`;
          announce(t("copied"));
        } catch {
          showError("Clipboard copy unavailable.");
        }
      };
    });
  }

  function renderPolicyHealth(report) {
    const card = $("policy-health-card");
    if (!card) return;
    if (!report || !Array.isArray(report.items)) {
      card.classList.add("hidden");
      card.innerHTML = "";
      return;
    }
    const badgeCls =
      report.overall_status === "healthy"
        ? "health-ok"
        : report.overall_status === "action_needed"
          ? "health-urgent"
          : "health-warn";
    const statusLabel =
      report.overall_status === "healthy"
        ? "Healthy"
        : report.overall_status === "action_needed"
          ? "Action Needed"
          : "Review Recommended";
    const itemsHtml = report.items
      .map(
        (it) => `
          <div class="health-item status-${esc(it.status)}">
            <div class="summary-head-row">
              <strong>${it.status === "ok" ? "✓" : it.status === "urgent" ? "⛔" : "⚠"} ${esc(lang === "hi" ? it.title_hi : it.title_en)}</strong>
              <span class="source-pill pill-owner">${esc(it.source)}</span>
            </div>
            <div class="mt-4">${esc(lang === "hi" ? it.detail_hi : it.detail_en)}</div>
          </div>`
      )
      .join("");
    card.innerHTML = `
      <div class="summary-head-row">
        <h3 class="card-title-sm">🩺 ${lang === "hi" ? "पॉलिसी हेल्थ ऑडिट (दुर्घटना-पूर्व जांच)" : "Pre-Accident Policy Health Audit"}</h3>
        <span class="health-score-badge ${badgeCls}">${esc(report.score)}/${esc(report.max_score)} · ${esc(statusLabel)}</span>
      </div>
      <div class="health-list">${itemsHtml}</div>
    `;
    card.classList.remove("hidden");
  }

  async function fetchAndRenderPolicyHealth(policy) {
    const card = $("policy-health-card");
    if (!card || !policy || !caseId) {
      if (card) { card.classList.add("hidden"); card.innerHTML = ""; }
      return;
    }
    const key = `${caseId}:${policy.policy_number || ""}:${policy.unverified_count || 0}`;
    if (lastHealthPolicyNo === key && !card.classList.contains("hidden")) return;
    try {
      const report = await apiJson(`/api/cases/${caseId}/policy/health`);
      lastHealthPolicyNo = key;
      renderPolicyHealth(report);
    } catch {
      card.classList.add("hidden");
    }
  }

  function renderIntake(intake) {
    const el = $("intake-result");
    const emptyEl = $("intake-empty");
    if (!intake) {
      el.classList.add("hidden");
      el.innerHTML = "";
      emptyEl?.classList.remove("hidden");
      return;
    }
    emptyEl?.classList.add("hidden");

    const questions = intake.questions_hi || [];
    const qsHtml = questions
      .map(
        (q, idx) => `
        <div class="followup-item">
          <label class="followup-label" for="fq-${idx}" lang="hi">${esc(q)}</label>
          <input id="fq-${idx}" class="followup-input" type="text" data-question="${esc(q)}" value="${esc(draftFollowupAnswers[q] || "")}" placeholder="${esc(t("int_follow_ph"))}" />
        </div>`
      )
      .join("");

    el.innerHTML = `
      <div class="sub-card">
        <div class="summary-head-row">
          <h3 class="card-title-sm">${esc(t("int_parsed"))}</h3>
          ${renderSourcePill("owner")}
        </div>
        <div class="kv-grid mt-8">
          <div class="kv"><span class="k">${esc(t("int_date"))}</span><span class="v">${esc(intake.accident_date ? formatDateIN(intake.accident_date) : t("int_unknown"))}</span></div>
          <div class="kv"><span class="k">${esc(t("int_role"))}</span><span class="v">${esc(intake.job_role || t("int_unknown"))}</span></div>
          <div class="kv"><span class="k">${esc(t("int_sev"))}</span><span class="v">${esc(formatSeverity(intake.severity))}</span></div>
          <div class="kv"><span class="k">${esc(t("int_days"))}</span><span class="v">${esc(intake.expected_days_off ?? t("int_unknown"))} ${esc(t("int_days_unit"))}</span></div>
          <div class="kv"><span class="k">${esc(t("int_esi"))}</span><span class="v">${intake.esi_covered === true ? `${t("int_yes")} (ESIC)` : intake.esi_covered === false ? t("int_no") : t("int_unclear")}</span></div>
          <div class="kv"><span class="k">${esc(t("int_prem"))}</span><span class="v">${intake.on_premises === true ? t("int_yes") : intake.on_premises === false ? t("int_offsite") : t("int_unclear")}</span></div>
        </div>
      </div>
      ${
        questions.length
          ? `<div class="followup-box">
               <div class="card-title-sm">${esc(t("int_follow_title"))}</div>
               <div class="followup-list">${qsHtml}</div>
               <button id="btn-submit-followups" class="btn-primary btn-full mt-12" type="button">💬 ${esc(t("int_follow_btn"))}</button>
             </div>`
          : `<div class="alert alert-ok">${esc(t("int_done"))}</div>`
      }
    `;
    el.classList.remove("hidden");

    el.querySelectorAll(".followup-input").forEach((inp) => {
      inp.addEventListener("input", () => { draftFollowupAnswers[inp.dataset.question] = inp.value; });
    });

    const submitFollowupsBtn = $("btn-submit-followups");
    if (submitFollowupsBtn) {
      submitFollowupsBtn.onclick = () =>
        withBusy("btn-submit-followups", "intake-loading", t("stages_intake"), async () => {
          const pairs = [];
          el.querySelectorAll(".followup-input").forEach((inp) => {
            const ans = inp.value.trim();
            draftFollowupAnswers[inp.dataset.question] = inp.value;
            if (ans) pairs.push(`${inp.dataset.question}: ${ans}`);
          });
          if (!pairs.length) throw new Error(lang === "hi" ? "कृपया कम से कम एक जवाब लिखें।" : "Please answer at least one follow-up question.");
          await ensureCase();
          const rec = await apiJson(`/api/cases/${caseId}/intake`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: pairs.join("\n") }),
          });
          Object.keys(draftFollowupAnswers).forEach((k) => delete draftFollowupAnswers[k]);
          intakeDirty = false;
          renderAll(rec);
          updateStepperAndBar(currentRecord);
        });
    }
  }

  function verdictStyle(cov) {
    if (cov === "likely_covered") return { cls: "alert-ok", label: t("v_covered"), shortLabel: t("v_covered_s") };
    if (cov === "esic_route") return { cls: "alert-esic", label: t("v_esic"), shortLabel: t("v_esic_s") };
    if (cov === "likely_excluded") return { cls: "alert-danger", label: t("v_excluded"), shortLabel: t("v_excluded_s") };
    return { cls: "alert-warn", label: t("v_unclear"), shortLabel: t("v_unclear_s") };
  }

  function renderNearestDeadlineBanner(deadlines) {
    const dated = (deadlines || []).filter((d) => d.due_date);
    if (!dated.length) return "";
    const pool = dated.some((d) => d.urgent) ? dated.filter((d) => d.urgent) : dated;
    const sorted = [...pool].sort((a, b) => a.due_date.localeCompare(b.due_date));
    const nearestDate = sorted[0].due_date;
    const count = dated.filter((d) => d.due_date === nearestDate).length;
    return `<div class="deadline-alert-banner" role="alert"><span aria-hidden="true">⏰</span><span>${esc(t("chk_deadline_banner", formatDateIN(nearestDate), count))}</span></div>`;
  }

  function buildNextActions(checks) {
    const actions = [];
    if (checks.stop_wc_flow) {
      actions.push(lang === "hi" ? "WC पॉलिसी में नहीं, नजदीकी ESIC शाखा में Form 12 जमा करें।" : "File Form 12 with ESIC instead of this WC policy.");
    } else {
      const dated = (checks.deadlines || []).filter((d) => d.due_date).sort((a, b) => a.due_date.localeCompare(b.due_date));
      if (dated[0]) {
        actions.push(lang === "hi" ? `${formatDateIN(dated[0].due_date)} से पहले पहली सूचना ब्रोकर से जांचकर भेजें।` : `Send first notice before ${formatDateIN(dated[0].due_date)} after broker review.`);
      } else {
        actions.push(lang === "hi" ? "अपने बीमा ब्रोकर को तुरंत घटना की सूचना दें।" : "Notify your insurance broker immediately.");
      }
    }
    if ((checks.proof_needed_hi || []).length) {
      actions.push(checks.proof_needed_hi[0]);
    } else {
      actions.push(lang === "hi" ? "अस्पताल पर्ची, बिल और हाज़िरी रजिस्टर संभालकर रखें।" : "Keep hospital slips, bills, and attendance/wage register ready.");
    }
    actions.push(lang === "hi" ? "अगले कदम में ड्राफ्ट पत्र और गवाह का बयान तैयार करें।" : "Generate the draft Claim Pack and witness statement next.");
    return actions.slice(0, 3);
  }

  function renderChecks(checks) {
    const el = $("check-result");
    const emptyEl = $("check-empty");
    if (!checks) {
      el.classList.add("hidden");
      el.innerHTML = "";
      emptyEl?.classList.remove("hidden");
      return;
    }
    emptyEl?.classList.add("hidden");

    const st = verdictStyle(checks.coverage);
    const deadlinesHtml = (checks.deadlines || [])
      .map((d) => {
        const hasDays = d.days_remaining !== null && d.days_remaining !== undefined && d.due_date;
        const pct = hasDays ? Math.max(0.08, Math.min(1, d.days_remaining <= 7 ? (8 - d.days_remaining) / 8 : d.days_remaining / 730)) : 0.1;
        const dashOffset = (163.36 * (1 - pct)).toFixed(1);
        const arcColor = d.urgent ? "var(--danger-ink)" : "var(--primary)";
        return `
          <div class="deadline-card ${d.urgent ? "urgent" : ""}">
            <div class="deadline-ring-wrap">
              <svg class="svg-ring-meter" width="64" height="64" viewBox="0 0 64 64" aria-hidden="true">
                <circle class="ring-track" cx="32" cy="32" r="26" />
                <circle class="ring-arc" cx="32" cy="32" r="26" style="stroke:${arcColor}" stroke-dasharray="163.36" stroke-dashoffset="${dashOffset}" />
              </svg>
              <div class="deadline-ring-center">
                <span class="days-big-num">${hasDays ? esc(d.days_remaining) : "?"}</span>
                <span class="days-unit">${hasDays ? (lang === "hi" ? "दिन" : "days") : "?"}</span>
              </div>
            </div>
            <div class="deadline-body">
              <div class="deadline-label" lang="hi">${esc(d.label_hi)}</div>
              <div class="deadline-date">${d.due_date ? esc(t("chk_due", formatDateIN(d.due_date))) : esc(t("chk_date_missing"))}</div>
              <div class="mt-4">${renderDeadlineSourcePill(d.source)}</div>
            </div>
          </div>`;
      })
      .join("");

    const flagsHtml = (checks.flags || [])
      .map((f) => {
        const cls = f.level === "danger" ? "flag-danger" : f.level === "warning" ? "flag-warn" : "";
        return `<div class="flag-item ${cls}"><div lang="hi">${esc(f.message_hi)}</div><div class="mt-4">${renderDeadlineSourcePill(f.source)}</div></div>`;
      })
      .join("");

    const citedHtml = (checks.cited_clauses || [])
      .map((c) => {
        const isLaw = c.kind === "law" || /code on social security|ss code|s\.73|s\.74|s\.82|धारा/i.test(c.clause || "");
        const pill = isLaw ? renderSourcePill("law", { clause: c.clause }) : c.kind === "policy_schedule" ? renderSourcePill("policy_schedule") : renderSourcePill("policy_quote", c);
        return `<li>${esc(c.clause)} ${pill}</li>`;
      })
      .join("");

    const hasDatedDeadlines = (checks.deadlines || []).some((d) => Boolean(d.due_date));
    const icsBtnHtml = hasDatedDeadlines && caseId
      ? `<a class="btn-link btn-secondary btn-full no-print" href="/api/cases/${esc(caseId)}/deadlines.ics" download="claimsaathi-deadlines.ics">${esc(t("chk_ics"))}</a>`
      : "";

    el.innerHTML = `
      ${renderNearestDeadlineBanner(checks.deadlines)}
      <div class="verdict-card ${st.cls}">
        <div class="verdict-title">${esc(st.label)}</div>
        <p class="verdict-headline" lang="hi">${esc(checks.headline_hi)}</p>
      </div>
      ${checks.stop_wc_flow ? `<div class="alert alert-esic"><strong>🛑 ${esc(t("chk_esic_stop"))}</strong> ${renderSourcePill("law", { source: "s.73(3)" })}</div>` : ""}
      <div class="sub-card">
        <h3 class="card-title-sm">${esc(t("chk_deadlines"))}</h3>
        <div class="mt-8" style="display:flex;flex-direction:column;gap:8px;">${deadlinesHtml}</div>
        ${icsBtnHtml ? `<div class="mt-12">${icsBtnHtml}</div>` : ""}
      </div>
      <div class="sub-card">
        <h3 class="card-title-sm">${esc(t("chk_next"))}</h3>
        <ol class="next-steps-list">${buildNextActions(checks).map((a) => `<li>${esc(a)}</li>`).join("")}</ol>
      </div>
      ${(checks.proof_needed_hi || []).length ? `<div class="alert alert-warn"><strong>${esc(t("chk_proof"))}</strong> <span lang="hi">${esc(checks.proof_needed_hi.join(" | "))}</span></div>` : ""}
      ${flagsHtml ? `<div style="display:flex;flex-direction:column;gap:8px;"><h3 class="card-title-sm">${esc(t("chk_flags"))}</h3>${flagsHtml}</div>` : ""}
      <details class="fold-card">
        <summary>
          <span>${esc(t("chk_details"))}</span>
          <span class="source-pill pill-law">${esc(t("chk_src_tag"))}</span>
        </summary>
        <p class="mt-12" lang="${lang === "hi" ? "hi" : "en"}">${esc(lang === "hi" ? checks.reasoning_hi : (checks.reasoning_en || checks.reasoning_hi))}</p>
        ${citedHtml ? `<ul class="next-steps-list mt-8">${citedHtml}</ul>` : ""}
        <div class="alert alert-warn mt-12">${esc(lang === "hi" ? checks.disclaimer_hi : (checks.disclaimer_en || checks.disclaimer_hi))}</div>
      </details>
    `;
    el.classList.remove("hidden");
  }

  function highlightTbf(letter) {
    return esc(String(letter || "").replace(/\\n/g, "\n")).replace(/\[to be filled\]/gi, '<span class="tbf-mark">[to be filled]</span>');
  }

  function buildBrokerWhatsAppUrl(pack, checks, policy) {
    const lines = [
      "*ClaimSaathi ड्राफ्ट (Review with broker)*",
      policy && policy.policy_number ? `पॉलिसी नं: ${policy.policy_number}` : "",
      "",
      "सारांश:",
      ...(pack.owner_summary_hi || []).map((l, idx) => `${idx + 1}. ${l}`),
    ];
    const dated = (checks && checks.deadlines ? checks.deadlines : []).filter((d) => d.due_date);
    if (dated.length) {
      lines.push("", "मुख्य समय-सीमा:");
      dated.forEach((d) => lines.push(`• ${d.label_hi}: ${formatDateIN(d.due_date)} (${d.source})`));
    }
    lines.push("", "नोट: यह केवल ड्राफ्ट है — ब्रोकर से जांच के बाद ही आगे भेजें।");
    return `https://wa.me/?text=${encodeURIComponent(lines.join("\n").replace(/\n{3,}/g, "\n\n"))}`;
  }

  function renderDraft(pack, record) {
    const el = $("draft-result");
    const emptyEl = $("draft-empty");
    if (!pack) {
      el.classList.add("hidden");
      el.innerHTML = "";
      emptyEl?.classList.remove("hidden");
      return;
    }
    emptyEl?.classList.add("hidden");

    const auth = pack.authority_report;
    const registerText = pack.accident_register_hi || "";
    const availableTabs = ["insurer"];
    if (auth) availableTabs.push("authority");
    availableTabs.push("witness");
    if (registerText) availableTabs.push("register");
    availableTabs.push("checklist");
    if (!availableTabs.includes(activeDraftTab)) activeDraftTab = "insurer";

    const waUrl = buildBrokerWhatsAppUrl(pack, record && record.checks, record && record.policy);
    const hasDatedDeadlines = Boolean(record && record.checks && (record.checks.deadlines || []).some((d) => d.due_date));
    const icsActionHtml = hasDatedDeadlines && caseId
      ? `<a id="btn-ics-draft" class="btn-link btn-secondary" href="/api/cases/${esc(caseId)}/deadlines.ics" download="claimsaathi-deadlines.ics">${esc(t("dr_ics"))}</a>`
      : `<button id="btn-ics-draft" class="btn-secondary" type="button" disabled>${esc(t("dr_ics"))}</button>`;

    const checklistItems = (pack.document_checklist || [])
      .map(
        (item, idx) => `
        <li class="${item.checked ? "item-checked" : ""}">
          <input type="checkbox" id="doc-${idx}" ${item.checked ? "checked" : ""} />
          <label for="doc-${idx}">
            <strong lang="hi">${esc(item.doc_hi)}</strong>
            ${item.checked ? `<span class="source-pill pill-verified">${esc(t("dr_matched"))}</span>` : ""}
            <br/><span class="hint" lang="en">${esc(item.doc_en)}</span>
          </label>
        </li>`
      )
      .join("");

    const warnings = (record && record.consistency_warnings) || [];
    const warningsHtml = warnings.length
      ? `<div class="alert alert-warn" role="alert">
           <strong>${esc(t("dr_mismatch_title"))}</strong>
           ${warnings.map((w) => `<div class="mismatch-item"><div><strong>${esc(w.field_label_hi)}</strong> (${esc(w.doc_type)})</div><div>${esc(t("dr_in_incident"))} <strong>${esc(formatDateIN(w.incident_value))}</strong> | ${esc(t("dr_in_doc"))} <strong>${esc(formatDateIN(w.document_value))}</strong></div></div>`).join("")}
         </div>`
      : "";

    const scannedDocs = (record && record.scanned_docs) || [];
    const scannedHtml = scannedDocs.length
      ? `<div class="mt-8"><div class="card-title-sm">${esc(t("dr_scanned_title"))}</div>${scannedDocs.map((d) => {
          const bits = [];
          if (d.hospital_name) bits.push(d.hospital_name);
          if (d.document_date) bits.push(formatDateIN(d.document_date));
          if (d.injured_body_part) bits.push(d.injured_body_part);
          if (d.bill_amount) bits.push(d.bill_amount);
          if (d.worker_name) bits.push(d.worker_name);
          if (d.id_last4) bits.push(`ID: ${d.id_last4}`);
          return `<div class="scanned-doc-pill"><strong>${esc(d.doc_type)}</strong>${bits.length ? " — " + esc(bits.join(" | ")) : ""}</div>`;
        }).join("")}</div>`
      : "";

    const witnessText = pack.witness_statement_hi || "";

    el.innerHTML = `
      <div class="summary-card no-print">
        <div class="summary-head-row">
          <h3 class="card-title-sm">${esc(t("dr_summary_title"))}</h3>
          <button id="btn-listen-summary" class="btn-primary" type="button">🔊 ${esc(t("dr_listen"))}</button>
        </div>
        <audio id="summary-audio" class="audio-player hidden" controls></audio>
        <ol class="summary-list" lang="hi">${(pack.owner_summary_hi || []).map((l) => `<li>${esc(l)}</li>`).join("")}</ol>
      </div>

      <div class="action-grid no-print">
        <button id="btn-action-listen" class="btn-secondary" type="button">🔊 ${esc(t("dr_listen"))}</button>
        <button id="btn-copy-letter" class="btn-secondary" type="button">📋 ${esc(t("dr_copy"))}</button>
        <a id="btn-whatsapp-broker" class="btn-link btn-whatsapp" href="${esc(waUrl)}" target="_blank" rel="noopener noreferrer">${esc(t("dr_whatsapp"))}</a>
        ${icsActionHtml}
        <button id="btn-download-pack" class="btn-secondary" type="button">⬇ ${esc(t("dr_download"))}</button>
        ${caseId ? `<a id="btn-download-pdf" class="btn-link btn-secondary" href="/api/cases/${esc(caseId)}/draft.pdf" download="claimsaathi-claim-dossier.pdf">📄 ${esc(t("dr_pdf"))}</a>` : ""}
        <button id="btn-share-broker" class="btn-secondary" type="button">${esc(t("dr_share_broker"))}</button>
        <button id="btn-print-pack" class="btn-secondary" type="button">🖨 ${esc(t("dr_print"))}</button>
      </div>

      <div class="tab-list no-print" role="tablist" aria-label="Claim pack sections">
        <button id="tab-insurer" class="tab-btn" type="button" role="tab" aria-selected="${activeDraftTab === "insurer"}" aria-controls="panel-insurer" data-tab="insurer">${esc(t("dr_tab_insurer"))}</button>
        ${auth ? `<button id="tab-authority" class="tab-btn" type="button" role="tab" aria-selected="${activeDraftTab === "authority"}" aria-controls="panel-authority" data-tab="authority">${esc(t("dr_tab_auth"))}</button>` : ""}
        <button id="tab-witness" class="tab-btn" type="button" role="tab" aria-selected="${activeDraftTab === "witness"}" aria-controls="panel-witness" data-tab="witness">${esc(t("dr_tab_witness"))}</button>
        ${registerText ? `<button id="tab-register" class="tab-btn" type="button" role="tab" aria-selected="${activeDraftTab === "register"}" aria-controls="panel-register" data-tab="register">${esc(t("dr_tab_register"))}</button>` : ""}
        <button id="tab-checklist" class="tab-btn" type="button" role="tab" aria-selected="${activeDraftTab === "checklist"}" aria-controls="panel-checklist" data-tab="checklist">${esc(t("dr_tab_checklist"))}</button>
      </div>

      <div id="panel-insurer" class="tab-panel ${activeDraftTab === "insurer" ? "" : "hidden"}" role="tabpanel" aria-labelledby="tab-insurer">
        <div class="sub-card">
          <div class="summary-head-row">
            <h3 class="card-title-sm">${esc(t("dr_insurer_title"))}</h3>
            <span class="source-pill pill-unverified">DRAFT</span>
          </div>
          <div class="paper-card mt-8" lang="en">${highlightTbf(pack.intimation_letter_en)}</div>
        </div>
      </div>

      ${
        auth
          ? `<div id="panel-authority" class="tab-panel ${activeDraftTab === "authority" ? "" : "hidden"}" role="tabpanel" aria-labelledby="tab-authority">
               <div class="sub-card">
                 <div class="summary-head-row">
                   <h3 class="card-title-sm">${esc(t("dr_auth_title"))}</h3>
                   ${renderSourcePill("law", { source: "s.73" })}
                 </div>
                 <ol class="summary-list" lang="hi">${(auth.hindi_note_3lines || []).map((l) => `<li>${esc(l)}</li>`).join("")}</ol>
                 <div class="mt-12 no-print"><button id="btn-copy-authority" class="btn-secondary btn-full" type="button">📋 ${esc(t("dr_auth_copy"))}</button></div>
                 <div class="paper-card mt-12" lang="en">${highlightTbf(auth.report_letter_en)}</div>
               </div>
             </div>`
          : ""
      }

      <div id="panel-witness" class="tab-panel ${activeDraftTab === "witness" ? "" : "hidden"}" role="tabpanel" aria-labelledby="tab-witness">
        <div id="witness-statement-card" class="sub-card">
          <div class="summary-head-row">
            <h3 class="card-title-sm">${esc(t("dr_witness_title"))}</h3>
            <span class="source-pill pill-owner">DRAFT</span>
          </div>
          <p class="step-sub no-print mt-4">${esc(t("dr_witness_sub"))}</p>
          <div class="contact-actions no-print">
            <button id="btn-copy-witness" class="btn-secondary" type="button">📋 ${esc(t("dr_witness_copy"))}</button>
            <button id="btn-print-witness" class="btn-primary" type="button">🖨 ${esc(t("dr_witness_print"))}</button>
          </div>
          <div class="paper-card mt-12" lang="hi">${highlightTbf(witnessText)}</div>
        </div>
      </div>

      ${
        registerText
          ? `<div id="panel-register" class="tab-panel ${activeDraftTab === "register" ? "" : "hidden"}" role="tabpanel" aria-labelledby="tab-register">
               <div id="accident-register-card" class="sub-card">
                 <div class="summary-head-row">
                   <h3 class="card-title-sm">${esc(t("dr_register_title"))}</h3>
                   <span class="source-pill pill-law">OSH DRAFT</span>
                 </div>
                 <p class="step-sub no-print mt-4">${esc(t("dr_register_sub"))}</p>
                 <div class="contact-actions no-print">
                   <button id="btn-copy-register" class="btn-secondary" type="button">📋 ${esc(t("dr_register_copy"))}</button>
                   <button id="btn-print-register" class="btn-primary" type="button">🖨 ${esc(t("dr_register_print"))}</button>
                 </div>
                 <div class="paper-card mt-12" lang="hi">${highlightTbf(registerText)}</div>
               </div>
             </div>`
          : ""
      }

      <div id="panel-checklist" class="tab-panel ${activeDraftTab === "checklist" ? "" : "hidden"}" role="tabpanel" aria-labelledby="tab-checklist">
        <div class="sub-card">
          <div class="summary-head-row">
            <h3 class="card-title-sm">${esc(t("dr_check_title"))}</h3>
            <button id="btn-doc-photo" class="btn-primary no-print" type="button">📷 ${esc(t("dr_photo_btn"))}</button>
          </div>
          <label for="doc-photo-input" class="sr-only">${esc(t("dr_photo_label"))}</label>
          <input id="doc-photo-input" type="file" accept="image/jpeg,image/png,image/webp" capture="environment" multiple class="sr-only no-print" />
          <div id="photo-loading" class="loading-card hidden no-print" aria-live="polite"></div>
          <div id="readiness-box" class="readiness-box mt-12 no-print">
            <div class="readiness-head">
              <span id="readiness-label"></span>
              <span id="readiness-pct" class="font-mono">0%</span>
            </div>
            <div class="readiness-track"><div id="readiness-fill" class="readiness-fill"></div></div>
          </div>
          ${warningsHtml}
          ${scannedHtml}
          <ul class="checklist mt-12">${checklistItems}</ul>
        </div>
      </div>
    `;
    el.classList.remove("hidden");

    // Live checklist readiness meter
    const updateReadiness = () => {
      const boxes = Array.from(el.querySelectorAll('#panel-checklist input[type="checkbox"]'));
      const total = boxes.length;
      const doneCount = boxes.filter((b) => b.checked).length;
      const pct = total ? Math.round((doneCount / total) * 100) : 0;
      const lbl = $("readiness-label");
      const pctEl = $("readiness-pct");
      const fill = $("readiness-fill");
      if (lbl) lbl.textContent = pct === 100 && total > 0 ? t("dr_ready_done") : t("dr_ready_lbl", doneCount, total);
      if (pctEl) pctEl.textContent = `${pct}%`;
      if (fill) {
        fill.style.width = `${pct}%`;
        fill.classList.toggle("complete", pct === 100 && total > 0);
      }
      boxes.forEach((b) => b.closest("li")?.classList.toggle("item-checked", b.checked));
    };
    el.querySelectorAll('#panel-checklist input[type="checkbox"]').forEach((b) => {
      b.onchange = updateReadiness;
    });
    updateReadiness();

    // Download full draft pack as clean .txt
    const dlBtn = $("btn-download-pack");
    if (dlBtn) {
      dlBtn.onclick = () => {
        const parts = [
          "=== CLAIMSAATHI DRAFT CLAIM PACK ===",
          pack.banner_en || "DRAFT ONLY — Review with your broker.",
          "",
          "--- 5-LINE HINDI SUMMARY ---",
          ...(pack.owner_summary_hi || []).map((l, i) => `${i + 1}. ${l}`),
          "",
          "--- INSURER INTIMATION LETTER (ENGLISH) ---",
          String(pack.intimation_letter_en || "").replace(/\\n/g, "\n"),
        ];
        if (auth) {
          parts.push("", "--- COMPETENT AUTHORITY REPORT DRAFT (s.73) ---", String(auth.report_letter_en || "").replace(/\\n/g, "\n"));
        }
        if (witnessText) {
          parts.push("", "--- WITNESS STATEMENT TEMPLATE (HINDI) ---", String(witnessText).replace(/\\n/g, "\n"));
        }
        parts.push("", "--- DOCUMENT CHECKLIST ---");
        (pack.document_checklist || []).forEach((it) => {
          parts.push(`[${it.checked ? "x" : " "}] ${it.doc_en} / ${it.doc_hi}`);
        });
        const blob = new Blob([parts.join("\n")], { type: "text/plain;charset=utf-8" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `claimsaathi-draft-${(record?.policy?.policy_number || "pack").replace(/[^a-zA-Z0-9_-]/g, "-")}.txt`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        showToast(lang === "hi" ? "ड्राफ्ट डाउनलोड हुआ" : "Draft pack downloaded (.txt)");
      };
    }

    const tabBtns = Array.from(el.querySelectorAll(".tab-btn"));
    tabBtns.forEach((btn, idx) => {
      btn.onclick = () => {
        activeDraftTab = btn.dataset.tab;
        tabBtns.forEach((b) => b.setAttribute("aria-selected", String(b === btn)));
        el.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("hidden", p.id !== `panel-${activeDraftTab}`));
      };
      btn.onkeydown = (e) => {
        if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
          e.preventDefault();
          const next = e.key === "ArrowRight" ? (idx + 1) % tabBtns.length : (idx - 1 + tabBtns.length) % tabBtns.length;
          tabBtns[next].click();
          tabBtns[next].focus();
        }
      };
    });

    const photoBtn = $("btn-doc-photo");
    const photoInput = $("doc-photo-input");
    if (photoBtn && photoInput) {
      photoBtn.onclick = () => photoInput.click();
      photoInput.onchange = () =>
        withBusy("btn-doc-photo", "photo-loading", t("stages_photo"), async () => {
          const files = Array.from(photoInput.files || []);
          if (!files.length) return;
          await ensureCase();
          let latestRec = null;
          for (const f of files) {
            const fd = new FormData();
            fd.append("file", f);
            latestRec = await apiJson(`/api/cases/${caseId}/documents/photo`, { method: "POST", body: fd });
          }
          photoInput.value = "";
          if (latestRec) { activeDraftTab = "checklist"; renderAll(latestRec); }
        });
    }

    const listenBtn = $("btn-listen-summary");
    const listenActionBtn = $("btn-action-listen");
    const audioEl = $("summary-audio");
    if (cachedAudioUrl && cachedAudioCaseId === caseId) {
      audioEl.src = cachedAudioUrl;
      audioEl.classList.remove("hidden");
    }
    async function handleListen() {
      showError("");
      if (cachedAudioUrl && cachedAudioCaseId === caseId) {
        audioEl.classList.remove("hidden");
        audioEl.play().catch(() => {});
        return;
      }
      [listenBtn, listenActionBtn].forEach((b) => {
        if (b) { b.disabled = true; b.innerHTML = `<span class="btn-spinner" aria-hidden="true"></span><span>…</span>`; }
      });
      try {
        const resp = await fetch(`/api/cases/${caseId}/draft/audio`);
        if (!resp.ok) {
          const err = await resp.json().catch(() => ({}));
          throw new Error(err.detail || `Audio failed (${resp.status})`);
        }
        const blob = await resp.blob();
        clearAudioCache();
        cachedAudioUrl = URL.createObjectURL(blob);
        cachedAudioCaseId = caseId;
        audioEl.src = cachedAudioUrl;
        audioEl.classList.remove("hidden");
        await audioEl.play().catch(() => {});
      } catch (err) {
        showError(err.message || "Audio playback failed.", handleListen);
      } finally {
        [listenBtn, listenActionBtn].forEach((b) => {
          if (b) { b.disabled = false; b.textContent = `🔊 ${t("dr_listen")}`; }
        });
      }
    }
    if (listenBtn) listenBtn.onclick = handleListen;
    if (listenActionBtn) listenActionBtn.onclick = handleListen;

    $("btn-copy-letter").onclick = async () => {
      try {
        await navigator.clipboard.writeText(String(pack.intimation_letter_en || "").replace(/\\n/g, "\n"));
        $("btn-copy-letter").textContent = `✓ ${t("copied")}`;
        announce(t("copied"));
      } catch { showError("Clipboard copy unavailable."); }
    };
    $("btn-print-pack").onclick = () => { document.body.classList.remove("print-witness-only"); window.print(); };
    if ($("btn-copy-witness") && witnessText) {
      $("btn-copy-witness").onclick = async () => {
        try {
          await navigator.clipboard.writeText(String(witnessText).replace(/\\n/g, "\n"));
          $("btn-copy-witness").textContent = `✓ ${t("copied")}`;
          announce(t("copied"));
        } catch { showError("Clipboard copy unavailable."); }
      };
    }
    if ($("btn-print-witness") && witnessText) {
      $("btn-print-witness").onclick = () => {
        document.body.classList.add("print-witness-only");
        const cleanup = () => document.body.classList.remove("print-witness-only");
        window.addEventListener("afterprint", cleanup, { once: true });
        window.print();
        setTimeout(cleanup, 1000);
      };
    }
    if ($("btn-copy-authority") && auth) {
      $("btn-copy-authority").onclick = async () => {
        try {
          await navigator.clipboard.writeText(String(auth.report_letter_en || "").replace(/\\n/g, "\n"));
          $("btn-copy-authority").textContent = `✓ ${t("copied")}`;
          announce(t("copied"));
        } catch { showError("Clipboard copy unavailable."); }
      };
    }
    if ($("btn-copy-register") && registerText) {
      $("btn-copy-register").onclick = async () => {
        try {
          await navigator.clipboard.writeText(String(registerText).replace(/\\n/g, "\n"));
          $("btn-copy-register").textContent = `✓ ${t("copied")}`;
          announce(t("copied"));
        } catch { showError("Clipboard copy unavailable."); }
      };
    }
    if ($("btn-print-register") && registerText) {
      $("btn-print-register").onclick = () => {
        document.body.classList.add("print-register-only");
        const cleanup = () => document.body.classList.remove("print-register-only");
        window.addEventListener("afterprint", cleanup, { once: true });
        window.print();
        setTimeout(cleanup, 1000);
      };
    }
    const shareBtn = $("btn-share-broker");
    if (shareBtn && caseId) {
      shareBtn.onclick = async () => {
        shareBtn.disabled = true;
        try {
          const res = await apiJson(`/api/cases/${caseId}/share`, { method: "POST" });
          const modal = $("broker-share-modal");
          if ($("share-url-output")) $("share-url-output").value = res.share_url;
          if ($("share-pin-output")) $("share-pin-output").textContent = res.pin;
          if ($("share-expiry-note")) $("share-expiry-note").textContent = `Expires at: ${new Date(res.expires_at).toLocaleString("en-IN")}`;
          if (modal?.showModal) modal.showModal();
          showToast("Read-only broker link generated");
        } catch (err) {
          showError(err.message || "Could not create share link.");
        } finally {
          shareBtn.disabled = false;
        }
      };
    }
  }

  function renderAll(record) {
    currentRecord = record || {};
    renderPolicy(currentRecord.policy);
    renderIntake(currentRecord.intake);
    renderChecks(currentRecord.checks);
    renderDraft(currentRecord.claim_file, currentRecord);
    renderSidebar(currentRecord);
    renderSummaryChips(currentRecord);
    updateStepperAndBar(currentRecord);
  }

  async function withBusy(btnId, loadingId, stages, fn) {
    showError("");
    const btn = $(btnId);
    const loader = $(loadingId);
    const sec = $(`step-${currentStep}`);
    const origHtml = btn ? btn.innerHTML : "";
    let stageIdx = 0;
    let timer = null;
    if (sec) sec.setAttribute("aria-busy", "true");
    if (btn) {
      btn.disabled = true;
      btn.innerHTML = `<span class="btn-spinner" aria-hidden="true"></span><span>${esc(stages[0] || "…")}</span>`;
    }
    if (loader) {
      const renderStage = (txt) => {
        loader.innerHTML = `<div class="loading-stage-row"><svg class="loader-ring-svg" width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true"><circle cx="12" cy="12" r="9" stroke="currentColor" stroke-opacity="0.22" stroke-width="3"></circle><path d="M12 3a9 9 0 0 1 9 9" stroke="currentColor" stroke-width="3" stroke-linecap="round"></path></svg><span>${esc(txt)}</span></div><div class="skeleton-line long"></div><div class="skeleton-line med"></div><div class="skeleton-line short"></div>`;
      };
      renderStage(stages[0] || "…");
      loader.classList.remove("hidden");
      if (stages.length > 1) {
        timer = setInterval(() => { stageIdx = (stageIdx + 1) % stages.length; renderStage(stages[stageIdx]); }, 2500);
      }
    }
    try {
      await fn();
    } catch (err) {
      showError(err.message || "Request failed.", () => withBusy(btnId, loadingId, stages, fn));
    } finally {
      if (timer) clearInterval(timer);
      if (sec) sec.removeAttribute("aria-busy");
      if (btn) { btn.disabled = false; btn.innerHTML = origHtml; }
      if (loader) { loader.classList.add("hidden"); loader.innerHTML = ""; }
      updateStepperAndBar(currentRecord);
    }
  }

  function runUploadPolicy() {
    return withBusy("btn-upload-policy", "policy-loading", t("stages_policy"), async () => {
      const input = $("policy-file");
      if (!input.files || !input.files[0]) throw new Error(lang === "hi" ? "कृपया पहले पॉलिसी PDF चुनें।" : "Please select a policy PDF first.");
      await ensureCase();
      const fd = new FormData();
      fd.append("file", input.files[0]);
      const rec = await apiJson(`/api/cases/${caseId}/policy`, { method: "POST", body: fd });
      showPolicyUploadOverride = false;
      renderAll(rec);
    });
  }

  function runSamplePolicy() {
    return withBusy("btn-load-sample", "policy-loading", t("stages_policy"), async () => {
      await ensureCase();
      const rec = await apiJson(`/api/cases/${caseId}/policy/sample`, { method: "POST" });
      showPolicyUploadOverride = false;
      renderAll(rec);
    });
  }

  function runSubmitIntake() {
    return withBusy("btn-submit-intake", "intake-loading", t("stages_intake"), async () => {
      const msg = $("intake-text").value.trim();
      if (!msg) throw new Error(lang === "hi" ? "कृपया दुर्घटना का विवरण बताएं।" : "Please speak or type the incident details.");
      draftStoryText = msg;
      sessionStorage.setItem(STORY_KEY, msg);
      await ensureCase();
      const rec = await apiJson(`/api/cases/${caseId}/intake`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: msg }),
      });
      intakeDirty = false;
      renderAll(rec);
    });
  }

  function runChecks() {
    return withBusy("btn-run-check", "check-loading", t("stages_check"), async () => {
      await ensureCase();
      const rec = await apiJson(`/api/cases/${caseId}/check`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      renderAll(rec);
    });
  }

  function runGenerateDraft() {
    return withBusy("btn-generate-draft", "draft-loading", t("stages_draft"), async () => {
      await ensureCase();
      clearAudioCache();
      const rec = await apiJson(`/api/cases/${caseId}/draft`, { method: "POST" });
      renderAll(rec);
    });
  }

  // Language switcher bindings (7 Indian languages)
  $("lang-en").onclick = () => setLanguage("en");
  $("lang-hi").onclick = () => setLanguage("hi");
  $("lang-more")?.addEventListener("change", (e) => {
    const val = e.target.value;
    if (val) setLanguage(val);
  });

  // Broker Share modal bindings
  const shareModal = $("broker-share-modal");
  $("btn-close-share-modal")?.addEventListener("click", () => shareModal?.close?.());
  $("btn-copy-share-url")?.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText($("share-url-output")?.value || "");
      showToast(t("copied"));
    } catch {}
  });
  $("btn-copy-share-pin")?.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText($("share-pin-output")?.textContent || "");
      showToast(t("copied"));
    } catch {}
  });

  // Accessibility popover bindings
  const a11yToggle = $("btn-a11y-toggle");
  const a11yPanel = $("a11y-panel");
  const closeA11y = () => {
    a11yPanel?.classList.add("hidden");
    a11yToggle?.setAttribute("aria-expanded", "false");
  };
  a11yToggle.onclick = (e) => {
    e.stopPropagation();
    const isHidden = a11yPanel.classList.contains("hidden");
    a11yPanel.classList.toggle("hidden", !isHidden);
    a11yToggle.setAttribute("aria-expanded", String(isHidden));
  };
  document.addEventListener("click", (e) => {
    if (!a11yPanel.classList.contains("hidden") && !e.target.closest(".a11y-wrap")) closeA11y();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !a11yPanel.classList.contains("hidden")) {
      closeA11y();
      a11yToggle.focus();
    }
  });
  $("btn-read-page").onclick = toggleReadAloud;
  const scales = ["sm", "md", "lg", "xl"];
  $("btn-font-dec").onclick = () => {
    const i = scales.indexOf(fontScale);
    fontScale = scales[Math.max(0, i - 1)];
    localStorage.setItem(FONT_KEY, fontScale);
    applyThemeState();
    announce(`Text size ${fontScale}`);
  };
  $("btn-font-reset").onclick = () => {
    fontScale = "md";
    localStorage.setItem(FONT_KEY, fontScale);
    applyThemeState();
    announce("Text size reset");
  };
  $("btn-font-inc").onclick = () => {
    const i = scales.indexOf(fontScale);
    fontScale = scales[Math.min(scales.length - 1, i + 1)];
    localStorage.setItem(FONT_KEY, fontScale);
    applyThemeState();
    announce(`Text size ${fontScale}`);
  };
  $("btn-contrast-toggle").onclick = () => {
    highContrast = !highContrast;
    localStorage.setItem(CONTRAST_KEY, highContrast ? "1" : "0");
    applyThemeState();
    announce(highContrast ? "High contrast enabled" : "High contrast disabled");
  };

  // Navigation & Demo CTAs
  $("btn-home").onclick = () => goToStep(0);
  $("btn-back-overview").onclick = () => goToStep(0);
  $("btn-top-test").onclick = () => goToStep(currentRecord && currentRecord.policy ? getRecommendedStep(currentRecord) : 1);
  $("btn-bottom-start-test").onclick = () => { goToStep(1); runSamplePolicy(); };
  $("btn-start-demo").onclick = () => { goToStep(1); runSamplePolicy(); };
  $("btn-start-upload").onclick = () => { goToStep(1); document.querySelector(".upload-zone")?.focus?.(); };
  $("btn-copy-demo-case").onclick = async () => {
    try {
      await navigator.clipboard.writeText(DEMO_CASE_1);
      $("btn-copy-demo-case").textContent = `✓ ${t("copied")}`;
      announce(t("copied"));
      showToast(t("copied"));
    } catch { showError("Clipboard copy unavailable."); }
  };
  function fillDemoStory(caseKey) {
    const text = DEMO_CASES[caseKey] || DEMO_CASE_1;
    const ta = $("intake-text");
    ta.value = text;
    draftStoryText = text;
    sessionStorage.setItem(STORY_KEY, draftStoryText);
    if (currentRecord && currentRecord.intake) { intakeDirty = true; updateStepperAndBar(currentRecord); }
    ta.focus();
    showToast(lang === "hi" ? "डेमो घटना भर गई" : `Loaded ${caseKey}`);
  }
  $("btn-fill-demo-story").onclick = () => fillDemoStory("case1");
  document.querySelectorAll("[data-fill-case]").forEach((btn) => {
    btn.onclick = () => fillDemoStory(btn.dataset.fillCase);
  });

  // Interactive Hero Scenario Switcher
  const prevTabs = Array.from(document.querySelectorAll(".prev-tab"));
  prevTabs.forEach((tb, idx) => {
    tb.onclick = () => renderPreviewScenario(tb.dataset.scenario);
    tb.onkeydown = (e) => {
      if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
        e.preventDefault();
        const next = e.key === "ArrowRight" ? (idx + 1) % prevTabs.length : (idx - 1 + prevTabs.length) % prevTabs.length;
        prevTabs[next].click();
        prevTabs[next].focus();
      }
    };
  });

  document.querySelectorAll(".step-pill").forEach((pill) => {
    pill.onclick = () => {
      const target = Number(pill.dataset.step);
      const key = target === 1 ? "policy" : target === 2 ? "intake" : target === 3 ? "checks" : "claim_file";
      if (target <= getUnlockedMaxStep(currentRecord) || currentRecord[key]) goToStep(target);
    };
  });

  // Mobile bottom nav dock, quick launcher tiles, dossier sheet, and showcase toggle
  const tryJumpMobileStep = (target) => {
    if (target === 0) {
      goToStep(0);
      return;
    }
    const key = target === 1 ? "policy" : target === 2 ? "intake" : target === 3 ? "checks" : "claim_file";
    if (target <= getUnlockedMaxStep(currentRecord) || currentRecord[key]) {
      goToStep(target);
    } else {
      const hint = lang === "hi"
        ? `कृपया पहले चरण ${getUnlockedMaxStep(currentRecord)} पूरा करें।`
        : `Please complete Step ${getUnlockedMaxStep(currentRecord)} first.`;
      showToast(hint);
      announce(hint);
    }
  };
  document.querySelectorAll("[data-mobile-step]").forEach((btn) => {
    btn.onclick = () => tryJumpMobileStep(Number(btn.dataset.mobileStep));
  });
  document.querySelectorAll("[data-quick-step]").forEach((tile) => {
    tile.onclick = () => tryJumpMobileStep(Number(tile.dataset.quickStep));
  });

  const mobAboutBtn = $("btn-mobile-about-toggle");
  if (mobAboutBtn) {
    mobAboutBtn.onclick = () => {
      const s0 = $("step-0");
      const open = s0?.classList.toggle("mobile-about-open") || false;
      mobAboutBtn.setAttribute("aria-expanded", String(open));
      const lbl = $("mob-about-toggle-label");
      if (lbl) lbl.textContent = open ? t("mob_about_hide") : t("mob_about_show");
    };
  }

  const mobSheet = $("mobile-dossier-sheet");
  $("btn-mobile-dossier")?.addEventListener("click", () => {
    if (mobSheet?.showModal) mobSheet.showModal();
  });
  $("btn-close-mobile-dossier")?.addEventListener("click", () => mobSheet?.close?.());
  $("btn-mobile-sheet-delete")?.addEventListener("click", () => {
    mobSheet?.close?.();
    $("btn-delete-session")?.click();
  });

  $("btn-nav-back").onclick = () => { if (currentStep > 0) goToStep(currentStep - 1); };
  $("btn-goto-step-2").onclick = () => goToStep(2);
  $("btn-goto-step-3").onclick = () => goToStep(3);
  $("btn-goto-step-4").onclick = () => goToStep(4);
  $("btn-bottom-print").onclick = () => { document.body.classList.remove("print-witness-only"); window.print(); };

  $("policy-file").addEventListener("change", () => {
    const file = $("policy-file").files?.[0];
    $("policy-file-name").textContent = file ? file.name : t("s1_no_file");
    updateStepperAndBar(currentRecord);
  });
  $("btn-upload-policy").onclick = runUploadPolicy;
  $("btn-load-sample").onclick = runSamplePolicy;
  $("btn-submit-intake").onclick = runSubmitIntake;
  $("btn-run-check").onclick = runChecks;
  $("btn-generate-draft").onclick = runGenerateDraft;

  const intakeTextarea = $("intake-text");
  if (draftStoryText) intakeTextarea.value = draftStoryText;
  intakeTextarea.addEventListener("input", () => {
    draftStoryText = intakeTextarea.value;
    sessionStorage.setItem(STORY_KEY, draftStoryText);
    if (currentRecord && currentRecord.intake) { intakeDirty = true; updateStepperAndBar(currentRecord); }
  });

  document.querySelectorAll(".chip[data-append]").forEach((chip) => {
    chip.onclick = () => {
      intakeTextarea.value = (intakeTextarea.value.trim() + " " + chip.dataset.append.trim()).trim();
      draftStoryText = intakeTextarea.value;
      sessionStorage.setItem(STORY_KEY, draftStoryText);
      if (currentRecord && currentRecord.intake) { intakeDirty = true; updateStepperAndBar(currentRecord); }
      intakeTextarea.focus();
    };
  });

  // Voice input
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const micBtn = $("btn-voice");
  if (SpeechRecognition) {
    const recognition = new SpeechRecognition();
    recognition.continuous = true;
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    let listening = false;
    const eqMarkup = `<svg class="voice-eq-svg" width="28" height="22" viewBox="0 0 28 22" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><line class="eq-bar eb-1" x1="4" y1="8" x2="4" y2="14"></line><line class="eq-bar eb-2" x1="9" y1="5" x2="9" y2="17"></line><line class="eq-bar eb-3" x1="14" y1="3" x2="14" y2="19"></line><line class="eq-bar eb-4" x1="19" y1="6" x2="19" y2="16"></line><line class="eq-bar eb-5" x1="24" y1="9" x2="24" y2="13"></line></svg>`;
    const resetMicUi = () => {
      listening = false;
      micBtn.classList.remove("recording");
      micBtn.setAttribute("aria-pressed", "false");
      micBtn.innerHTML = `${eqMarkup}<span class="voice-label" data-i18n="s2_voice_btn">${esc(t("s2_voice_btn"))}</span>`;
    };
    micBtn.onclick = () => {
      if (listening) { recognition.stop(); return; }
      recognition.lang = SPEECH_LOCALE[lang] || "hi-IN";
      listening = true;
      micBtn.classList.add("recording");
      micBtn.setAttribute("aria-pressed", "true");
      micBtn.innerHTML = `${eqMarkup}<span class="voice-label">${esc(t("s2_voice_stop"))}</span>`;
      try { recognition.start(); } catch { resetMicUi(); }
    };
    recognition.onresult = (event) => {
      let tr = "";
      for (let i = event.resultIndex || 0; i < (event.results?.length || 0); i += 1) {
        if (event.results[i].isFinal && event.results[i][0]?.transcript) tr += " " + event.results[i][0].transcript;
      }
      if (tr.trim()) {
        intakeTextarea.value = (intakeTextarea.value.trim() + " " + tr.trim()).trim();
        draftStoryText = intakeTextarea.value;
        sessionStorage.setItem(STORY_KEY, draftStoryText);
        if (currentRecord && currentRecord.intake) { intakeDirty = true; updateStepperAndBar(currentRecord); }
      }
    };
    recognition.onend = resetMicUi;
    recognition.onerror = resetMicUi;
  } else {
    micBtn.onclick = () => {
      $("voice-hint").textContent = t("s2_voice_unavail");
      $("btn-record-audio")?.focus();
    };
  }

  // Universal MediaRecorder audio clip fallback (strictly in memory -> Gemini 4)
  const recBtn = $("btn-record-audio");
  const recLabel = $("record-audio-label");
  if (recBtn && navigator.mediaDevices?.getUserMedia && typeof window.MediaRecorder !== "undefined") {
    let mediaRecorder = null;
    let audioChunks = [];
    let activeStream = null;
    recBtn.onclick = async () => {
      if (mediaRecorder && mediaRecorder.state === "recording") {
        mediaRecorder.stop();
        return;
      }
      try {
        activeStream = await navigator.mediaDevices.getUserMedia({ audio: true });
        audioChunks = [];
        mediaRecorder = new MediaRecorder(activeStream);
        mediaRecorder.ondataavailable = (ev) => {
          if (ev.data && ev.data.size > 0) audioChunks.push(ev.data);
        };
        mediaRecorder.onstop = () => {
          recBtn.classList.remove("audio-rec-active");
          recBtn.setAttribute("aria-pressed", "false");
          if (recLabel) recLabel.textContent = t("s2_record_clip");
          activeStream?.getTracks().forEach((tr) => tr.stop());
          const mime = mediaRecorder.mimeType || "audio/webm";
          const blob = new Blob(audioChunks, { type: mime });
          if (blob.size < 64) return;
          withBusy("btn-record-audio", "intake-loading", t("stages_intake"), async () => {
            await ensureCase();
            const fd = new FormData();
            const ext = mime.includes("ogg") ? "ogg" : mime.includes("mp4") ? "m4a" : "webm";
            fd.append("file", blob, `intake.${ext}`);
            const rec = await apiJson(`/api/cases/${caseId}/intake/audio`, { method: "POST", body: fd });
            if (rec?.intake?.transcript_text) {
              intakeTextarea.value = rec.intake.transcript_text;
              draftStoryText = rec.intake.transcript_text;
              sessionStorage.setItem(STORY_KEY, draftStoryText);
            }
            intakeDirty = false;
            renderAll(rec);
            showToast(lang === "hi" ? "ऑडियो प्रोसेस हुआ" : "Voice clip processed");
          });
        };
        mediaRecorder.start();
        recBtn.classList.add("audio-rec-active");
        recBtn.setAttribute("aria-pressed", "true");
        if (recLabel) recLabel.textContent = t("s2_record_stop");
      } catch {
        showError(lang === "hi" ? "माइक्रोफ़ोन अनुमति नहीं मिली — कृपया नीचे टाइप करें।" : "Microphone permission denied. Please type details below.");
      }
    };
  } else if (recBtn) {
    recBtn.classList.add("hidden");
  }

  // Safe delete confirmation modal
  const delModal = $("confirm-delete-modal");
  async function performDeleteSession() {
    showError("");
    clearAudioCache();
    stopReadAloud();
    if (caseId) {
      await fetch(`/api/cases/${caseId}`, { method: "DELETE" }).catch(() => {});
      localStorage.removeItem(STORAGE_KEY);
      caseId = null;
    }
    sessionStorage.removeItem(STORY_KEY);
    draftStoryText = "";
    Object.keys(draftFollowupAnswers).forEach((k) => delete draftFollowupAnswers[k]);
    showPolicyUploadOverride = false;
    intakeDirty = false;
    $("policy-file").value = "";
    $("policy-file-name").textContent = t("s1_no_file");
    $("intake-text").value = "";
    renderAll({});
    goToStep(0);
    showToast(lang === "hi" ? "सत्र डेटा हटाया गया" : "Session deleted");
  }
  $("btn-delete-session").onclick = () => {
    if (delModal && typeof delModal.showModal === "function") delModal.showModal();
    else performDeleteSession();
  };
  $("btn-cancel-delete")?.addEventListener("click", () => delModal?.close());
  $("btn-confirm-delete")?.addEventListener("click", async () => {
    delModal?.close();
    await performDeleteSession();
  });

  // Keyboard shortcuts modal + global shortcuts
  const scModal = $("shortcuts-modal");
  $("btn-open-shortcuts")?.addEventListener("click", () => scModal?.showModal?.());
  $("btn-close-shortcuts")?.addEventListener("click", () => scModal?.close?.());
  document.addEventListener("keydown", (e) => {
    const tag = document.activeElement?.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || document.activeElement?.isContentEditable) return;
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    const k = e.key.toLowerCase();
    if (e.key === "?") {
      e.preventDefault();
      if (scModal?.open) scModal.close();
      else scModal?.showModal?.();
    } else if (k === "l") {
      setLanguage(lang === "en" ? "hi" : "en");
    } else if (k === "a") {
      $("btn-a11y-toggle")?.click();
    } else if (["1", "2", "3", "4"].includes(k)) {
      const target = Number(k);
      const key = target === 1 ? "policy" : target === 2 ? "intake" : target === 3 ? "checks" : "claim_file";
      if (target <= getUnlockedMaxStep(currentRecord) || currentRecord[key]) goToStep(target);
    }
  });

  // Offline / online network resilience banner
  const offlineBanner = $("offline-banner");
  const syncNetworkUi = (notifyOnline = false) => {
    const online = navigator.onLine !== false;
    offlineBanner?.classList.toggle("hidden", online);
    if (online && notifyOnline) showToast(t("net_back_online"));
  };
  window.addEventListener("offline", () => syncNetworkUi(false));
  window.addEventListener("online", () => syncNetworkUi(true));
  syncNetworkUi(false);

  // Drag-and-drop PDF upload with instant client-side validation
  const uploadZone = document.querySelector(".upload-zone");
  const policyFileInput = $("policy-file");
  if (uploadZone && policyFileInput) {
    ["dragenter", "dragover"].forEach((ev) => {
      uploadZone.addEventListener(ev, (e) => {
        e.preventDefault();
        uploadZone.classList.add("drag-active");
      });
    });
    ["dragleave", "drop"].forEach((ev) => {
      uploadZone.addEventListener(ev, (e) => {
        e.preventDefault();
        uploadZone.classList.remove("drag-active");
      });
    });
    uploadZone.addEventListener("drop", (e) => {
      const file = e.dataTransfer?.files?.[0];
      if (!file) return;
      if (!file.name.toLowerCase().endsWith(".pdf") && file.type !== "application/pdf") {
        showError(lang === "hi" ? "केवल PDF फाइल स्वीकार्य है।" : "Only PDF files are accepted.");
        return;
      }
      if (file.size > 10 * 1024 * 1024) {
        showError(lang === "hi" ? "PDF फाइल 10 MB से बड़ी नहीं हो सकती।" : "PDF file exceeds 10 MB limit.");
        return;
      }
      try {
        const dt = new DataTransfer();
        dt.items.add(file);
        policyFileInput.files = dt.files;
      } catch {}
      $("policy-file-name").textContent = file.name;
      updateStepperAndBar(currentRecord);
      showToast(lang === "hi" ? "PDF चुना गया" : `Selected ${file.name}`);
    });
  }

  // Subtle scroll-reveal entrance (respects reduced motion)
  const revealEls = document.querySelectorAll(".reveal-on-scroll");
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches || !("IntersectionObserver" in window)) {
    revealEls.forEach((el) => el.classList.add("is-visible"));
  } else {
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.08 }
    );
    revealEls.forEach((el) => observer.observe(el));
  }

  // Non-blocking Google Fonts load (CSP-safe: script-src 'self', zero inline onload)
  const loadFontsAsync = () => {
    if (document.querySelector('link[data-cs-fonts]')) return;
    const fl = document.createElement("link");
    fl.rel = "stylesheet";
    fl.dataset.csFonts = "1";
    fl.href = "https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@500;600&family=Noto+Sans+Devanagari:wght@400;600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@600;700&display=swap";
    document.head.appendChild(fl);
  };
  if (typeof window.requestAnimationFrame === "function") window.requestAnimationFrame(loadFontsAsync);
  else setTimeout(loadFontsAsync, 0);

  // Register offline-first app shell Service Worker
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    });
  }

  // Read-only Broker Share view (?share=<token>)
  const shareTokenParam = new URLSearchParams(window.location.search).get("share");
  function renderBrokerSharedView(data) {
    const box = $("broker-share-content");
    if (!box) return;
    const pol = data.policy || {};
    const chk = data.checks || {};
    const pack = data.claim_file || {};
    const deadlinesHtml = (chk.deadlines || [])
      .map((d) => `<li><strong>${esc(d.label_en)}</strong>: ${esc(d.due_date ? formatDateIN(d.due_date) : "Pending")} (${esc(d.source)})</li>`)
      .join("");
    const flagsHtml = (chk.flags || [])
      .map((f) => `<div class="flag-item ${f.severity === "urgent" ? "flag-danger" : "flag-warn"}">${esc(f.message_en)} <span class="source-pill pill-owner">${esc(f.source)}</span></div>`)
      .join("");
    box.innerHTML = `
      <div class="sub-card">
        <div class="summary-head-row">
          <h3 class="card-title-sm">Policy &amp; Verdict</h3>
          <span class="source-pill pill-verified">Expires ${esc(new Date(data.expires_at).toLocaleString("en-IN"))}</span>
        </div>
        <p class="mt-8"><strong>Insurer:</strong> ${esc(pol.insurer_name || "N/A")} · <strong>Policy No:</strong> ${esc(pol.policy_number || "N/A")}</p>
        <p class="mt-4"><strong>Preliminary Status:</strong> ${esc((chk.coverage || "pending").toUpperCase().replace("_", " "))}</p>
        ${deadlinesHtml ? `<ul class="next-steps-list mt-8">${deadlinesHtml}</ul>` : ""}
      </div>
      ${flagsHtml ? `<div class="sub-card mt-12"><h3 class="card-title-sm">Compliance Flags</h3><div class="mt-8" style="display:flex;flex-direction:column;gap:8px;">${flagsHtml}</div></div>` : ""}
      ${pack.intimation_letter_en ? `<div class="sub-card mt-12"><h3 class="card-title-sm">Draft Insurer Letter</h3><div class="paper-card mt-8" lang="en">${highlightTbf(pack.intimation_letter_en)}</div></div>` : ""}
    `;
    box.classList.remove("hidden");
  }

  // Init
  applyThemeState();
  applyStaticTranslations();
  renderPreviewScenario(activePreviewScenario);
  if (shareTokenParam) {
    for (let s = 0; s <= 4; s += 1) $(`step-${s}`)?.classList.add("hidden");
    $("stepper-nav")?.classList.add("hidden");
    $("bottom-bar")?.classList.add("hidden");
    $("mobile-bottom-nav")?.classList.add("hidden");
    $("btn-top-test")?.classList.add("hidden");
    $("broker-share-view")?.classList.remove("hidden");
    $("broker-pin-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const pin = ($("broker-pin-input")?.value || "").trim();
      const errEl = $("broker-share-error");
      errEl?.classList.add("hidden");
      try {
        const res = await fetch(`/api/share/${encodeURIComponent(shareTokenParam)}?pin=${encodeURIComponent(pin)}`);
        if (!res.ok) {
          const j = await res.json().catch(() => ({}));
          throw new Error(j.detail || "Invalid PIN or expired link.");
        }
        const data = await res.json();
        renderBrokerSharedView(data);
      } catch (err) {
        if (errEl) {
          errEl.textContent = err.message || "Could not unlock dossier.";
          errEl.classList.remove("hidden");
        }
      }
    });
  } else if (caseId) {
    ensureCase()
      .then((rec) => {
        renderAll(rec);
        goToStep(getRecommendedStep(rec), { moveFocus: false });
      })
      .catch(() => {
        renderAll({});
        goToStep(0, { moveFocus: false });
      });
  } else {
    renderAll({});
    goToStep(0, { moveFocus: false });
  }
})();
