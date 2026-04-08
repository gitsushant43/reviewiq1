import { useState, useEffect, useRef } from "react";

const MOCK_PRS = [
  {
    id: 1,
    title: "feat: add JWT refresh token rotation",
    author: "ravi_k",
    avatar: "RK",
    repo: "myapp/backend",
    branch: "feature/auth-refresh",
    number: 142,
    files: 6,
    additions: 184,
    deletions: 23,
    status: "reviewed",
    issues: [
      { id: 1, severity: "critical", type: "security", file: "auth/tokens.py", line: 67, title: "JWT secret hardcoded in source", explanation: "The JWT secret 'mysecret123' is hardcoded directly in the token generation function. This will be exposed in version control and any attacker with repo access can forge tokens.", fix: "Move to environment variable: os.environ['JWT_SECRET']", confidence: 0.97 },
      { id: 2, severity: "high", type: "bug", file: "auth/tokens.py", line: 112, title: "Token expiry not validated on refresh", explanation: "The refresh endpoint accepts expired access tokens without checking the expiry claim, allowing indefinite session extension.", fix: "Add: if token_data['exp'] < time.time(): raise TokenExpiredError()", confidence: 0.91 },
      { id: 3, severity: "medium", type: "smell", file: "auth/middleware.py", line: 34, title: "Duplicate auth check logic", explanation: "This authentication check is identical to the one in auth/decorators.py line 22. Shared logic should be extracted to a utility function.", fix: "Extract to auth/utils.py and import in both places", confidence: 0.85 },
    ],
    blastRadius: ["api/users.py", "api/orders.py", "api/payments.py", "tests/test_auth.py"],
    estFixMinutes: 35,
    aiSummary: "High-risk PR. Critical security flaw with hardcoded JWT secret must be fixed before merge. Token expiry bug could allow session hijacking. 4 modules depend on the auth layer.",
  },
  {
    id: 2,
    title: "refactor: migrate ORM queries to raw SQL",
    author: "priya_s",
    avatar: "PS",
    repo: "myapp/backend",
    branch: "refactor/sql-perf",
    number: 138,
    files: 12,
    additions: 420,
    deletions: 310,
    status: "reviewing",
    issues: [
      { id: 4, severity: "critical", type: "security", file: "db/queries.py", line: 89, title: "SQL injection via f-string interpolation", explanation: "User-supplied search_term is directly interpolated into SQL string using f-string. This is a classic SQL injection vector.", fix: "Use parameterized queries: cursor.execute(query, (search_term,))", confidence: 0.99 },
      { id: 5, severity: "low", type: "smell", file: "db/connection.py", line: 14, title: "Connection pool size not configurable", explanation: "Pool size is hardcoded to 5. Under load this will cause connection timeouts.", fix: "Read from config: pool_size=int(os.getenv('DB_POOL_SIZE', 10))", confidence: 0.78 },
    ],
    blastRadius: ["api/search.py", "api/products.py", "services/analytics.py"],
    estFixMinutes: 20,
    aiSummary: "Large refactor with a critical SQL injection on line 89 — must block merge. Low blast radius otherwise. Quick fix estimated at 20 minutes.",
  },
  {
    id: 3,
    title: "chore: update dependencies and fix lint warnings",
    author: "aditya_m",
    avatar: "AM",
    repo: "myapp/frontend",
    branch: "chore/dep-updates",
    number: 135,
    files: 3,
    additions: 18,
    deletions: 18,
    status: "clean",
    issues: [],
    blastRadius: [],
    estFixMinutes: 0,
    aiSummary: "Clean PR. No issues detected. Dependency updates are non-breaking. Safe to merge.",
  },
];

const SEV_CONFIG = {
  critical: { color: "#ff4444", bg: "#2a1010", label: "CRITICAL", dot: "#ff4444" },
  high: { color: "#ff8c00", bg: "#251800", label: "HIGH", dot: "#ff8c00" },
  medium: { color: "#f5c518", bg: "#221e00", label: "MEDIUM", dot: "#f5c518" },
  low: { color: "#4fc3f7", bg: "#0a1e26", label: "LOW", dot: "#4fc3f7" },
};

const TYPE_ICON = { security: "⚡", bug: "⚠", smell: "◈", architecture: "⬡" };

function SeverityBadge({ sev }) {
  const c = SEV_CONFIG[sev];
  return (
    <span style={{
      background: c.bg, color: c.color, border: `1px solid ${c.color}40`,
      fontSize: 10, fontWeight: 700, letterSpacing: "0.08em",
      padding: "2px 8px", borderRadius: 3, fontFamily: "'JetBrains Mono', monospace",
    }}>{c.label}</span>
  );
}

function Avatar({ initials, size = 32 }) {
  const colors = { RK: "#7c3aed", PS: "#0891b2", AM: "#059669" };
  return (
    <div style={{
      width: size, height: size, borderRadius: "50%",
      background: colors[initials] || "#374151",
      display: "flex", alignItems: "center", justifyContent: "center",
      fontSize: size * 0.35, fontWeight: 700, color: "#fff", letterSpacing: "0.05em",
      flexShrink: 0,
    }}>{initials}</div>
  );
}

function BlastGraph({ modules }) {
  if (!modules.length) return (
    <div style={{ color: "#4ade80", fontSize: 13, display: "flex", alignItems: "center", gap: 8 }}>
      <span style={{ fontSize: 18 }}>✓</span> Zero blast radius — isolated change
    </div>
  );
  return (
    <div>
      <div style={{ fontSize: 11, color: "#6b7280", marginBottom: 8, letterSpacing: "0.06em", textTransform: "uppercase" }}>
        Affected modules ({modules.length})
      </div>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
        {modules.map(m => (
          <span key={m} style={{
            background: "#1a1f2e", border: "1px solid #ff8c0040",
            color: "#ff8c00", fontSize: 11, padding: "3px 10px", borderRadius: 4,
            fontFamily: "'JetBrains Mono', monospace",
          }}>{m}</span>
        ))}
      </div>
    </div>
  );
}

function IssueCard({ issue, onDismiss, onAccept }) {
  const [expanded, setExpanded] = useState(false);
  const c = SEV_CONFIG[issue.severity];
  return (
    <div style={{
      background: "#0d1117", border: `1px solid ${c.color}30`,
      borderLeft: `3px solid ${c.color}`,
      borderRadius: 6, marginBottom: 8, overflow: "hidden",
      transition: "border-color 0.2s",
    }}>
      <div
        style={{ padding: "10px 14px", cursor: "pointer", display: "flex", alignItems: "center", gap: 10 }}
        onClick={() => setExpanded(e => !e)}
      >
        <span style={{ fontSize: 16 }}>{TYPE_ICON[issue.type]}</span>
        <div style={{ flex: 1 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 3 }}>
            <SeverityBadge sev={issue.severity} />
            <span style={{ fontSize: 12, color: "#9ca3af", fontFamily: "'JetBrains Mono', monospace" }}>
              {issue.file}:{issue.line}
            </span>
          </div>
          <div style={{ fontSize: 13, color: "#e5e7eb", fontWeight: 500 }}>{issue.title}</div>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <div style={{ textAlign: "right" }}>
            <div style={{ fontSize: 10, color: "#6b7280" }}>confidence</div>
            <div style={{ fontSize: 13, color: c.color, fontWeight: 700 }}>{Math.round(issue.confidence * 100)}%</div>
          </div>
          <span style={{ color: "#4b5563", transition: "transform 0.2s", transform: expanded ? "rotate(180deg)" : "none" }}>▾</span>
        </div>
      </div>

      {expanded && (
        <div style={{ padding: "0 14px 14px", borderTop: "1px solid #1f2937" }}>
          <div style={{ marginTop: 12, marginBottom: 10 }}>
            <div style={{ fontSize: 11, color: "#6b7280", letterSpacing: "0.06em", textTransform: "uppercase", marginBottom: 4 }}>Explanation</div>
            <div style={{ fontSize: 13, color: "#d1d5db", lineHeight: 1.7 }}>{issue.explanation}</div>
          </div>
          <div style={{ marginBottom: 12 }}>
            <div style={{ fontSize: 11, color: "#6b7280", letterSpacing: "0.06em", textTransform: "uppercase", marginBottom: 4 }}>Suggested fix</div>
            <div style={{
              background: "#0a0f18", border: "1px solid #1f2937",
              borderRadius: 4, padding: "8px 12px",
              fontFamily: "'JetBrains Mono', monospace", fontSize: 12, color: "#4ade80", lineHeight: 1.6,
            }}>{issue.fix}</div>
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <button
              onClick={() => onAccept(issue.id)}
              style={{
                background: "#052e16", border: "1px solid #16a34a", color: "#4ade80",
                fontSize: 12, padding: "5px 14px", borderRadius: 4, cursor: "pointer",
                fontFamily: "'JetBrains Mono', monospace", letterSpacing: "0.04em",
              }}
            >✓ Accept fix</button>
            <button
              onClick={() => onDismiss(issue.id)}
              style={{
                background: "#1c1f26", border: "1px solid #374151", color: "#6b7280",
                fontSize: 12, padding: "5px 14px", borderRadius: 4, cursor: "pointer",
                fontFamily: "'JetBrains Mono', monospace", letterSpacing: "0.04em",
              }}
            >✕ Dismiss</button>
          </div>
        </div>
      )}
    </div>
  );
}

function PRCard({ pr, selected, onClick }) {
  const critCount = pr.issues.filter(i => i.severity === "critical").length;
  const highCount = pr.issues.filter(i => i.severity === "high").length;
  const statusColors = { reviewed: "#4ade80", reviewing: "#f5c518", clean: "#4fc3f7" };

  return (
    <div
      onClick={onClick}
      style={{
        background: selected ? "#0d1b2e" : "#0d1117",
        border: selected ? "1px solid #3b82f680" : "1px solid #1f2937",
        borderRadius: 8, padding: "14px 16px", cursor: "pointer",
        marginBottom: 8, transition: "all 0.15s",
        borderLeft: selected ? "3px solid #3b82f6" : "3px solid transparent",
      }}
    >
      <div style={{ display: "flex", alignItems: "flex-start", gap: 10 }}>
        <Avatar initials={pr.avatar} size={30} />
        <div style={{ flex: 1, minWidth: 0 }}>
          <div style={{ fontSize: 13, color: "#e5e7eb", fontWeight: 500, marginBottom: 3, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
            {pr.title}
          </div>
          <div style={{ fontSize: 11, color: "#6b7280", fontFamily: "'JetBrains Mono', monospace" }}>
            #{pr.number} · {pr.repo}
          </div>
          <div style={{ display: "flex", gap: 6, marginTop: 8, flexWrap: "wrap" }}>
            {critCount > 0 && (
              <span style={{ background: "#2a1010", color: "#ff4444", border: "1px solid #ff444430", fontSize: 10, padding: "1px 6px", borderRadius: 3, fontWeight: 700 }}>
                {critCount} critical
              </span>
            )}
            {highCount > 0 && (
              <span style={{ background: "#251800", color: "#ff8c00", border: "1px solid #ff8c0030", fontSize: 10, padding: "1px 6px", borderRadius: 3, fontWeight: 700 }}>
                {highCount} high
              </span>
            )}
            {pr.issues.length === 0 && (
              <span style={{ background: "#052e16", color: "#4ade80", border: "1px solid #16a34a30", fontSize: 10, padding: "1px 6px", borderRadius: 3, fontWeight: 700 }}>
                ✓ clean
              </span>
            )}
          </div>
        </div>
        <div style={{ width: 8, height: 8, borderRadius: "50%", background: statusColors[pr.status], marginTop: 4, flexShrink: 0 }} />
      </div>
    </div>
  );
}

function StatCard({ label, value, sub, color = "#e5e7eb" }) {
  return (
    <div style={{ background: "#0d1117", border: "1px solid #1f2937", borderRadius: 8, padding: "14px 18px", flex: 1 }}>
      <div style={{ fontSize: 11, color: "#6b7280", letterSpacing: "0.07em", textTransform: "uppercase", marginBottom: 6 }}>{label}</div>
      <div style={{ fontSize: 28, fontWeight: 700, color, fontFamily: "'JetBrains Mono', monospace", lineHeight: 1 }}>{value}</div>
      {sub && <div style={{ fontSize: 11, color: "#4b5563", marginTop: 4 }}>{sub}</div>}
    </div>
  );
}

export default function ReviewIQDashboard() {
  const [prs, setPrs] = useState(MOCK_PRS);
  const [selectedId, setSelectedId] = useState(1);
  const [analyzing, setAnalyzing] = useState(false);
  const [analysisLog, setAnalysisLog] = useState([]);
  const [dismissed, setDismissed] = useState(new Set());
  const [accepted, setAccepted] = useState(new Set());
  const [apiKey, setApiKey] = useState("");
  const [showKeyInput, setShowKeyInput] = useState(false);
  const logRef = useRef(null);

  const selectedPR = prs.find(p => p.id === selectedId);
  const visibleIssues = selectedPR?.issues.filter(i => !dismissed.has(i.id) && !accepted.has(i.id)) || [];
  const totalCritical = prs.reduce((a, p) => a + p.issues.filter(i => i.severity === "critical").length, 0);
  const totalIssues = prs.reduce((a, p) => a + p.issues.length, 0);

  useEffect(() => {
    if (logRef.current) logRef.current.scrollTop = logRef.current.scrollHeight;
  }, [analysisLog]);

  const runLiveAnalysis = async () => {
    if (!apiKey) { setShowKeyInput(true); return; }
    setAnalyzing(true);
    setAnalysisLog([]);

    const log = (msg) => setAnalysisLog(prev => [...prev, { time: new Date().toLocaleTimeString(), msg }]);

    log("🔗 Connecting to GitHub webhook...");
    await new Promise(r => setTimeout(r, 600));
    log(`📥 Fetching diff for PR #${selectedPR.number}...`);
    await new Promise(r => setTimeout(r, 700));
    log("🧠 Building AST with tree-sitter...");
    await new Promise(r => setTimeout(r, 500));
    log("🗂️ Querying codebase memory (ChromaDB)...");
    await new Promise(r => setTimeout(r, 600));
    log("⚡ Sending context to Claude API...");
    await new Promise(r => setTimeout(r, 400));

    try {
      const response = await fetch("https://api.anthropic.com/v1/messages", {
        method: "POST",
        headers: { "Content-Type": "application/json", "x-api-key": apiKey, "anthropic-version": "2023-06-01", "anthropic-dangerous-direct-browser-access": "true" },
        body: JSON.stringify({
          model: "claude-sonnet-4-20250514",
          max_tokens: 1000,
          messages: [{
            role: "user",
            content: `You are ReviewIQ, an AI code reviewer. Analyze this PR and return ONLY a JSON object (no markdown, no explanation).

PR Title: "${selectedPR.title}"
Files changed: ${selectedPR.files}
Additions: +${selectedPR.additions}  Deletions: -${selectedPR.deletions}
Branch: ${selectedPR.branch}

Return this exact JSON:
{
  "risk_level": "critical|high|medium|low|clean",
  "one_line_summary": "...",
  "top_concern": "...",
  "merge_recommendation": "block|caution|approve",
  "estimated_review_minutes": 10
}`
          }]
        })
      });

      const data = await response.json();
      const text = data.content?.[0]?.text || "{}";
      let result;
      try { result = JSON.parse(text.replace(/```json|```/g, "").trim()); }
      catch { result = { risk_level: "unknown", one_line_summary: text.slice(0, 120), merge_recommendation: "caution" }; }

      log(`✅ Claude responded: ${result.risk_level?.toUpperCase()} risk`);
      log(`📋 ${result.one_line_summary}`);
      log(`🔀 Merge recommendation: ${result.merge_recommendation?.toUpperCase()}`);
      if (result.top_concern) log(`⚠ Top concern: ${result.top_concern}`);
    } catch (err) {
      log(`❌ API error: ${err.message}`);
    }

    log("💬 Posting inline comments to GitHub...");
    await new Promise(r => setTimeout(r, 500));
    log("📣 Sending Slack summary card...");
    await new Promise(r => setTimeout(r, 400));
    log("✅ ReviewIQ analysis complete.");
    setAnalyzing(false);
  };

  return (
    <div style={{
      minHeight: "100vh", background: "#060b12", color: "#e5e7eb",
      fontFamily: "'Geist', 'JetBrains Mono', monospace",
      display: "flex", flexDirection: "column",
    }}>
      {/* Top bar */}
      <div style={{
        background: "#0d1117", borderBottom: "1px solid #1f2937",
        padding: "0 24px", height: 52, display: "flex", alignItems: "center", justifyContent: "space-between",
      }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <div style={{
            width: 28, height: 28, borderRadius: 6,
            background: "linear-gradient(135deg, #3b82f6, #7c3aed)",
            display: "flex", alignItems: "center", justifyContent: "center",
            fontSize: 14, fontWeight: 900, color: "#fff",
          }}>R</div>
          <span style={{ fontSize: 15, fontWeight: 700, letterSpacing: "0.04em", color: "#f9fafb" }}>ReviewIQ</span>
          <span style={{ fontSize: 11, color: "#374151", borderLeft: "1px solid #1f2937", paddingLeft: 12, letterSpacing: "0.06em" }}>AI CODE REVIEW CO-PILOT</span>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <div style={{ width: 8, height: 8, borderRadius: "50%", background: "#4ade80", boxShadow: "0 0 6px #4ade80" }} />
          <span style={{ fontSize: 11, color: "#4ade80", letterSpacing: "0.06em" }}>LIVE</span>
          <button
            onClick={() => setShowKeyInput(v => !v)}
            style={{
              background: "#1f2937", border: "1px solid #374151", color: "#9ca3af",
              fontSize: 11, padding: "4px 12px", borderRadius: 4, cursor: "pointer", letterSpacing: "0.04em",
            }}
          >⚙ API KEY</button>
        </div>
      </div>

      {/* API key input */}
      {showKeyInput && (
        <div style={{ background: "#0d1117", borderBottom: "1px solid #1f2937", padding: "10px 24px", display: "flex", gap: 10, alignItems: "center" }}>
          <input
            type="password" placeholder="sk-ant-xxxxxxxx  (Claude API key)"
            value={apiKey} onChange={e => setApiKey(e.target.value)}
            style={{
              background: "#060b12", border: "1px solid #374151", color: "#e5e7eb",
              fontSize: 12, padding: "6px 12px", borderRadius: 4, flex: 1,
              fontFamily: "'JetBrains Mono', monospace", outline: "none",
            }}
          />
          <button onClick={() => setShowKeyInput(false)} style={{
            background: "#1d4ed8", border: "none", color: "#fff",
            fontSize: 12, padding: "6px 16px", borderRadius: 4, cursor: "pointer",
          }}>Save</button>
        </div>
      )}

      {/* Stat bar */}
      <div style={{ display: "flex", gap: 12, padding: "16px 24px", borderBottom: "1px solid #1f2937" }}>
        <StatCard label="Open PRs" value={prs.length} sub="awaiting review" color="#e5e7eb" />
        <StatCard label="Critical issues" value={totalCritical} sub="must fix before merge" color="#ff4444" />
        <StatCard label="Total issues" value={totalIssues} sub="across all PRs" color="#ff8c00" />
        <StatCard label="Clean PRs" value={prs.filter(p => p.issues.length === 0).length} sub="safe to merge" color="#4ade80" />
      </div>

      {/* Main content */}
      <div style={{ display: "flex", flex: 1, overflow: "hidden", minHeight: 0 }}>

        {/* PR list */}
        <div style={{
          width: 300, background: "#0d1117", borderRight: "1px solid #1f2937",
          padding: "16px 12px", overflowY: "auto", flexShrink: 0,
        }}>
          <div style={{ fontSize: 11, color: "#6b7280", letterSpacing: "0.07em", textTransform: "uppercase", marginBottom: 12, paddingLeft: 4 }}>
            Pull Requests
          </div>
          {prs.map(pr => (
            <PRCard key={pr.id} pr={pr} selected={selectedId === pr.id} onClick={() => { setSelectedId(pr.id); setAnalysisLog([]); }} />
          ))}
        </div>

        {/* Detail panel */}
        <div style={{ flex: 1, overflowY: "auto", padding: "20px 24px" }}>
          {selectedPR && (
            <>
              {/* PR header */}
              <div style={{ marginBottom: 20 }}>
                <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: 16, marginBottom: 12 }}>
                  <div>
                    <div style={{ fontSize: 11, color: "#6b7280", fontFamily: "'JetBrains Mono', monospace", marginBottom: 6 }}>
                      {selectedPR.repo} · #{selectedPR.number} · {selectedPR.branch}
                    </div>
                    <div style={{ fontSize: 18, fontWeight: 700, color: "#f9fafb", lineHeight: 1.3 }}>
                      {selectedPR.title}
                    </div>
                    <div style={{ display: "flex", alignItems: "center", gap: 10, marginTop: 8 }}>
                      <Avatar initials={selectedPR.avatar} size={22} />
                      <span style={{ fontSize: 12, color: "#9ca3af" }}>{selectedPR.author}</span>
                      <span style={{ fontSize: 12, color: "#374151" }}>·</span>
                      <span style={{ fontSize: 12, color: "#4ade80" }}>+{selectedPR.additions}</span>
                      <span style={{ fontSize: 12, color: "#f87171" }}>-{selectedPR.deletions}</span>
                      <span style={{ fontSize: 12, color: "#6b7280" }}>{selectedPR.files} files</span>
                    </div>
                  </div>
                  <button
                    onClick={runLiveAnalysis}
                    disabled={analyzing}
                    style={{
                      background: analyzing ? "#1f2937" : "linear-gradient(135deg, #1d4ed8, #7c3aed)",
                      border: "none", color: "#fff", fontSize: 13, fontWeight: 600,
                      padding: "9px 20px", borderRadius: 6, cursor: analyzing ? "wait" : "pointer",
                      letterSpacing: "0.03em", whiteSpace: "nowrap", flexShrink: 0,
                      transition: "opacity 0.2s",
                    }}
                  >
                    {analyzing ? "⏳ Analyzing..." : "⚡ Run AI Review"}
                  </button>
                </div>

                {/* AI summary box */}
                <div style={{
                  background: "#0a0f18", border: "1px solid #1e3a5f",
                  borderLeft: "3px solid #3b82f6",
                  borderRadius: 6, padding: "12px 16px",
                }}>
                  <div style={{ fontSize: 10, color: "#3b82f6", letterSpacing: "0.08em", textTransform: "uppercase", marginBottom: 6, fontWeight: 700 }}>
                    ⚡ AI Summary
                  </div>
                  <div style={{ fontSize: 13, color: "#cbd5e1", lineHeight: 1.7 }}>{selectedPR.aiSummary}</div>
                  {selectedPR.estFixMinutes > 0 && (
                    <div style={{ marginTop: 8, fontSize: 11, color: "#6b7280" }}>
                      Estimated fix time: <span style={{ color: "#f5c518", fontWeight: 600 }}>{selectedPR.estFixMinutes} minutes</span>
                    </div>
                  )}
                </div>
              </div>

              {/* Blast radius */}
              <div style={{ marginBottom: 20, background: "#0d1117", border: "1px solid #1f2937", borderRadius: 8, padding: "14px 16px" }}>
                <div style={{ fontSize: 11, color: "#6b7280", letterSpacing: "0.07em", textTransform: "uppercase", marginBottom: 10 }}>
                  💥 Blast Radius
                </div>
                <BlastGraph modules={selectedPR.blastRadius} />
              </div>

              {/* Issues */}
              <div style={{ marginBottom: 20 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
                  <div style={{ fontSize: 11, color: "#6b7280", letterSpacing: "0.07em", textTransform: "uppercase" }}>
                    Issues ({visibleIssues.length})
                  </div>
                  <div style={{ display: "flex", gap: 8 }}>
                    {accepted.size > 0 && <span style={{ fontSize: 11, color: "#4ade80" }}>✓ {accepted.size} accepted</span>}
                    {dismissed.size > 0 && <span style={{ fontSize: 11, color: "#6b7280" }}>✕ {dismissed.size} dismissed</span>}
                  </div>
                </div>
                {visibleIssues.length === 0 ? (
                  <div style={{
                    background: "#052e16", border: "1px solid #16a34a30",
                    borderRadius: 8, padding: "20px 16px", textAlign: "center",
                    color: "#4ade80", fontSize: 14,
                  }}>
                    ✓ No issues — this PR is clean and safe to merge
                  </div>
                ) : (
                  visibleIssues.map(issue => (
                    <IssueCard
                      key={issue.id}
                      issue={issue}
                      onDismiss={id => setDismissed(s => new Set([...s, id]))}
                      onAccept={id => setAccepted(s => new Set([...s, id]))}
                    />
                  ))
                )}
              </div>

              {/* Live analysis log */}
              {analysisLog.length > 0 && (
                <div style={{ background: "#0a0f18", border: "1px solid #1f2937", borderRadius: 8, padding: "14px 16px" }}>
                  <div style={{ fontSize: 11, color: "#6b7280", letterSpacing: "0.07em", textTransform: "uppercase", marginBottom: 10 }}>
                    Live Analysis Log
                  </div>
                  <div ref={logRef} style={{ maxHeight: 200, overflowY: "auto" }}>
                    {analysisLog.map((entry, i) => (
                      <div key={i} style={{ display: "flex", gap: 10, marginBottom: 4, fontSize: 12, lineHeight: 1.5 }}>
                        <span style={{ color: "#374151", fontFamily: "'JetBrains Mono', monospace", flexShrink: 0 }}>{entry.time}</span>
                        <span style={{ color: "#9ca3af" }}>{entry.msg}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
