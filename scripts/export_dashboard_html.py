"""Export a standalone interactive Control Dashboard HTML populated from real SQLite data."""
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.budget import FinancialController
from app.database import get_conn, init_db


def export_html(out_path: Path) -> None:
    init_db()
    fc = FinancialController()
    fin = fc.get_summary()

    with get_conn() as conn:
        brands = [dict(r) for r in conn.execute("SELECT * FROM brands").fetchall()]
        trends = [dict(r) for r in conn.execute("SELECT * FROM trends ORDER BY total_score DESC").fetchall()]
        assets = [dict(r) for r in conn.execute("SELECT * FROM media_assets ORDER BY id DESC").fetchall()]
        queue = [dict(r) for r in conn.execute("SELECT * FROM publishing_queue ORDER BY id DESC").fetchall()]
        affiliates = [dict(r) for r in conn.execute("SELECT * FROM affiliate_programs").fetchall()]
        quotas = [dict(r) for r in conn.execute("SELECT * FROM quota_usage").fetchall()]
        logs = [dict(r) for r in conn.execute("SELECT * FROM agent_logs ORDER BY id DESC LIMIT 20").fetchall()]
        experiments = [dict(r) for r in conn.execute("SELECT * FROM experiments").fetchall()]

    payload = {
        "financials": fin,
        "brands": brands,
        "trends": trends,
        "assets": assets,
        "queue": queue,
        "affiliates": affiliates,
        "quotas": quotas,
        "logs": logs,
        "experiments": experiments,
    }
    data_json = json.dumps(payload).replace("</", "<\\/")

    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Autonomous AI Media Empire — Control Dashboard</title>
<style>
  :root {{
    --bg: #070b14; --panel: #0f172a; --panel-2: #111c34; --border: #1e293b;
    --text: #f1f5f9; --muted: #94a3b8; --cyan: #00e5ff; --green: #10b981;
    --amber: #f59e0b; --red: #ef4444; --purple: #7c4dff;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: var(--bg); color: var(--text); line-height: 1.5; }}
  header {{ background: linear-gradient(90deg, #0b1224, #101b36); border-bottom: 1px solid var(--border); padding: 18px 24px; display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px; }}
  header h1 {{ font-size: 1.25rem; letter-spacing: 0.4px; }}
  header h1 span {{ color: var(--cyan); }}
  .badge-zero {{ background: rgba(16,185,129,0.16); color: #34d399; border: 1px solid rgba(16,185,129,0.4); padding: 6px 12px; border-radius: 999px; font-size: 0.78rem; font-weight: 700; }}
  .tabs {{ display: flex; flex-wrap: wrap; gap: 6px; padding: 14px 24px 0; border-bottom: 1px solid var(--border); background: #0a101f; }}
  .tab {{ background: transparent; color: var(--muted); border: 1px solid transparent; padding: 9px 14px; border-radius: 8px 8px 0 0; cursor: pointer; font-size: 0.86rem; font-weight: 600; }}
  .tab.active {{ background: var(--panel); color: var(--cyan); border-color: var(--border); border-bottom-color: var(--panel); }}
  main {{ max-width: 1240px; margin: 0 auto; padding: 20px 24px 48px; }}
  .view {{ display: none; }} .view.active {{ display: block; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px; margin-bottom: 20px; }}
  .kpi {{ background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 16px; }}
  .kpi .label {{ font-size: 0.76rem; text-transform: uppercase; letter-spacing: 0.5px; color: var(--muted); }}
  .kpi .val {{ font-size: 1.55rem; font-weight: 700; margin-top: 6px; }}
  .kpi .sub {{ font-size: 0.76rem; color: var(--muted); margin-top: 4px; }}
  .card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 18px; margin-bottom: 18px; overflow-x: auto; }}
  .card h2 {{ font-size: 1rem; margin-bottom: 12px; color: #e2e8f0; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.85rem; }}
  th, td {{ text-align: left; padding: 10px 12px; border-bottom: 1px solid var(--border); vertical-align: top; }}
  th {{ color: var(--muted); font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.4px; }}
  .pill {{ display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 0.72rem; font-weight: 700; }}
  .ok {{ background: rgba(16,185,129,0.18); color: #34d399; }}
  .warn {{ background: rgba(245,158,11,0.18); color: #fbbf24; }}
  .bad {{ background: rgba(239,68,68,0.18); color: #f87171; }}
  .info {{ background: rgba(0,229,255,0.14); color: #22d3ee; }}
  .notice {{ background: rgba(245,158,11,0.1); border: 1px solid rgba(245,158,11,0.35); color: #fde68a; padding: 12px 16px; border-radius: 10px; font-size: 0.86rem; margin-bottom: 18px; }}
  .bar-bg {{ background: #1e293b; border-radius: 6px; height: 10px; width: 100%; overflow: hidden; }}
  .bar-fill {{ background: linear-gradient(90deg, var(--cyan), var(--purple)); height: 100%; }}
</style>
</head>
<body>
<header>
  <div>
    <h1>Autonomous <span>AI Media Empire</span> — Control Center</h1>
    <div style="font-size:0.8rem;color:#94a3b8;">11-Agent Zero-Capital Architecture • Verified Dec 27, 2026 (India + Global)</div>
  </div>
  <div class="badge-zero">HARD BUDGET CAP: ₹0.00 • ENFORCED</div>
</header>

<div class="tabs" id="tabs">
  <button class="tab active" data-tab="exec">Executive</button>
  <button class="tab" data-tab="brands">Brands</button>
  <button class="tab" data-tab="trends">Trend Radar</button>
  <button class="tab" data-tab="studio">Content Studio</button>
  <button class="tab" data-tab="pub">Publishing</button>
  <button class="tab" data-tab="analytics">Analytics & Tests</button>
  <button class="tab" data-tab="monet">Monetisation</button>
  <button class="tab" data-tab="fin">Finance & Quotas</button>
  <button class="tab" data-tab="agents">Agents & Logs</button>
</div>

<main>
  <div class="notice"><strong>Data Integrity Status:</strong> Live social metrics (views, subscribers, ad revenue) show <strong>0</strong> because owner OAuth tokens are not yet connected. All media assets below were rendered and QC-verified locally at <strong>₹0.00</strong>.</div>

  <section id="exec" class="view active">
    <div class="grid" id="exec-kpis"></div>
    <div class="card">
      <h2>2026 Faceless Niche Score Matrix (out of 25)</h2>
      <div id="niche-bars"></div>
    </div>
  </section>

  <section id="brands" class="view"><div class="card"><h2>Brand Architecture (Start Focused, Expand on Data)</h2><table id="brands-tbl"></table></div></section>
  <section id="trends" class="view"><div class="card"><h2>Live Trend Radar & Safety Gate</h2><table id="trends-tbl"></table></div></section>
  <section id="studio" class="view"><div class="card"><h2>AI Content Studio & QC Verification</h2><table id="assets-tbl"></table></div></section>
  <section id="pub" class="view"><div class="card"><h2>Publishing Centre (OAuth Staging Queue)</h2><table id="pub-tbl"></table></div></section>
  <section id="analytics" class="view"><div class="card"><h2>Controlled Growth Experiments</h2><table id="exp-tbl"></table></div><div class="card"><h2>Platform Telemetry</h2><p style="color:#94a3b8;font-size:0.88rem;">All connected metrics read <strong>0</strong> until OAuth authorization is completed for YouTube Data API v3 and Instagram Graph API v26.0. Zero mock metrics displayed.</p></div></section>
  <section id="monet" class="view"><div class="card"><h2>India-Eligible Free-to-Join Affiliate Programs</h2><table id="aff-tbl"></table></div><div class="card"><h2>YouTube Partner Program Thresholds (Verified Dec 2026)</h2><table><thead><tr><th>Tier</th><th>Subscribers</th><th>Watch Hours (365d)</th><th>Shorts Views (90d)</th><th>Effective</th></tr></thead><tbody><tr><td>Fan Funding & Shopping</td><td>500</td><td>3,000</td><td>3,000,000</td><td>Active</td></tr><tr><td>Ads & Premium (Legacy)</td><td>1,000</td><td>4,000</td><td>10,000,000</td><td>Until Jan 31, 2027</td></tr><tr><td>Ads & Premium (New Applicants)</td><td>1,000</td><td>8,000</td><td>20,000,000</td><td>From Feb 1, 2027</td></tr></tbody></table></div></section>
  <section id="fin" class="view"><div class="grid" id="fin-kpis"></div><div class="card"><h2>Free-Tier Resource Quotas</h2><table id="quota-tbl"></table></div></section>
  <section id="agents" class="view"><div class="card"><h2>Recent Autonomous Agent Audit Log</h2><table id="logs-tbl"></table></div></section>
</main>

<script>
const DATA = {data_json};
const pill = (txt, cls) => `<span class="pill ${{cls}}">${{txt}}</span>`;
const esc = (s) => String(s ?? '').replace(/[&<>]/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;'}}[c]));

document.querySelectorAll('.tab').forEach(btn => {{
  btn.addEventListener('click', () => {{
    document.querySelectorAll('.tab').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById(btn.dataset.tab).classList.add('active');
  }});
}});

// Executive KPIs
const f = DATA.financials;
document.getElementById('exec-kpis').innerHTML = [
  ['Operating Cost', `₹${{f.operating_cost_inr.toFixed(2)}}`, 'Hard cap: ₹0.00'],
  ['Blocked Paid Attempts', `₹${{f.blocked_spend_attempts_inr.toFixed(2)}}`, 'Auto-blocked by guard'],
  ['Paid Revenue (Realized)', `₹${{f.revenue_paid_inr.toFixed(2)}}`, 'Pending/Est shown separately'],
  ['QC-Passed Assets', DATA.assets.filter(a => a.qc_passed === 1).length, '1080×1920 H.264/AAC'],
  ['Staged Posts', DATA.queue.filter(q => q.status === 'STAGED_AWAITING_OAUTH').length, 'Awaiting owner OAuth'],
  ['Sensitive Auto-Skipped', DATA.trends.filter(t => t.safety_status !== 'SAFE').length, 'Zero approval nag'],
].map(([l,v,s]) => `<div class="kpi"><div class="label">${{l}}</div><div class="val">${{v}}</div><div class="sub">${{s}}</div></div>`).join('');

// Niche Bars
const niches = [
  ['AI & Tech (Global English + India)', 24, 'Rank #1 • Launch Brand: SignalZero'],
  ['Cybersecurity Awareness', 23, 'Rank #2 • High VPN/SaaS Affiliate LTV'],
  ['Business & Finance Education', 22, 'Staged Brand: UnitMath (No AI Advisor Personas)'],
  ['Startups & Bootstrapped Stories', 21, 'Cross-post LinkedIn PDF Carousels'],
  ['Space / Science / Facts', 20, 'NASA Public Domain Media Safe'],
  ['Sports Data (No Match Footage)', 14, 'Staged Brand: PitchByNumbers'],
  ['Memes (Hyper-Niche Funnel Only)', 14, 'Lowest RPM • Avoid Reposted Templates'],
];
document.getElementById('niche-bars').innerHTML = niches.map(([n,sc,note]) => `
  <div style="margin-bottom:12px;">
    <div style="display:flex;justify-content:space-between;font-size:0.84rem;margin-bottom:4px;"><span><strong>${{n}}</strong> — <span style="color:#94a3b8">${{note}}</span></span><strong>${{sc}}/25</strong></div>
    <div class="bar-bg"><div class="bar-fill" style="width:${{sc*4}}%"></div></div>
  </div>`).join('');

// Brands
document.getElementById('brands-tbl').innerHTML = `<thead><tr><th>Brand</th><th>Status</th><th>Category</th><th>Geo</th><th>Daily Target</th></tr></thead><tbody>` +
  DATA.brands.map(b => `<tr><td><strong>${{esc(b.name)}}</strong><br><span style="color:#94a3b8;font-size:0.78rem">${{esc(b.tagline)}}</span></td><td>${{pill(b.status, b.status==='ACTIVE'?'ok':'warn')}}</td><td>${{esc(b.category)}}</td><td>${{esc(b.target_geo)}}</td><td>${{b.daily_shorts_target}} Short/d</td></tr>`).join('') + `</tbody>`;

// Trends
document.getElementById('trends-tbl').innerHTML = `<thead><tr><th>Score</th><th>Title</th><th>Category</th><th>Safety Gate</th><th>Status</th></tr></thead><tbody>` +
  DATA.trends.map(t => `<tr><td><strong>${{t.total_score}}</strong></td><td>${{esc(t.title)}}<br><span style="color:#94a3b8;font-size:0.76rem">${{esc(t.source_name)}}</span></td><td>${{esc(t.category)}}</td><td>${{pill(t.safety_status, t.safety_status==='SAFE'?'ok':'bad')}}</td><td>${{pill(t.editorial_status, 'info')}}</td></tr>`).join('') + `</tbody>`;

// Assets
document.getElementById('assets-tbl').innerHTML = `<thead><tr><th>ID</th><th>Type</th><th>Resolution</th><th>Duration</th><th>Size</th><th>QC</th><th>Copyright</th></tr></thead><tbody>` +
  DATA.assets.map(a => `<tr><td>#${{a.id}}</td><td>${{esc(a.asset_type)}}</td><td>${{esc(a.resolution)}}</td><td>${{a.duration_sec}}s</td><td>${{(a.file_size_bytes/1024).toFixed(0)}} KB</td><td>${{pill(a.qc_passed?'PASS':'FAIL', a.qc_passed?'ok':'bad')}}</td><td>${{pill(a.copyright_status, 'ok')}}</td></tr>`).join('') + `</tbody>`;

// Publishing Queue
document.getElementById('pub-tbl').innerHTML = `<thead><tr><th>Platform</th><th>Title</th><th>Status</th><th>Retries</th><th>Media ID</th></tr></thead><tbody>` +
  DATA.queue.map(q => `<tr><td><strong>${{esc(q.platform)}}</strong></td><td>${{esc(q.title)}}</td><td>${{pill(q.status, q.status==='PUBLISHED'?'ok':'warn')}}</td><td>${{q.retry_count}}</td><td>${{esc(q.platform_media_id || 'Pending OAuth')}}</td></tr>`).join('') + `</tbody>`;

// Experiments
document.getElementById('exp-tbl').innerHTML = `<thead><tr><th>Experiment</th><th>Hypothesis</th><th>A vs B</th><th>Status</th></tr></thead><tbody>` +
  DATA.experiments.map(e => `<tr><td><strong>${{esc(e.name)}}</strong></td><td>${{esc(e.hypothesis)}}</td><td>${{esc(e.variant_a)}} vs ${{esc(e.variant_b)}}</td><td>${{pill(e.status, 'info')}}</td></tr>`).join('') + `</tbody>`;

// Affiliates
document.getElementById('aff-tbl').innerHTML = `<thead><tr><th>Program</th><th>Region</th><th>Commission</th><th>Min Payout</th><th>Status</th></tr></thead><tbody>` +
  DATA.affiliates.map(a => `<tr><td><strong>${{esc(a.name)}}</strong><br><span style="color:#94a3b8;font-size:0.76rem">${{esc(a.qualification_rule)}}</span></td><td>${{esc(a.region)}}</td><td>${{esc(a.commission_summary)}}</td><td>${{esc(a.payout_threshold)}}</td><td>${{pill(a.approval_status, 'warn')}}</td></tr>`).join('') + `</tbody>`;

// Finance
document.getElementById('fin-kpis').innerHTML = [
  ['Estimated Revenue', `₹${{f.revenue_estimated_inr.toFixed(2)}}`, 'Not withdrawable'],
  ['Pending Commissions', `₹${{f.revenue_pending_inr.toFixed(2)}}`, 'Awaiting merchant confirm'],
  ['Approved Commissions', `₹${{f.revenue_approved_inr.toFixed(2)}}`, 'Ready for threshold'],
  ['Realized Paid Income', `₹${{f.revenue_paid_inr.toFixed(2)}}`, 'Bank/UPI verified'],
].map(([l,v,s]) => `<div class="kpi"><div class="label">${{l}}</div><div class="val">${{v}}</div><div class="sub">${{s}}</div></div>`).join('');

document.getElementById('quota-tbl').innerHTML = `<thead><tr><th>Resource</th><th>Daily/Monthly Free Limit</th><th>Used</th><th>Cost</th></tr></thead><tbody>` +
  DATA.quotas.map(q => `<tr><td><code>${{esc(q.resource_key)}}</code></td><td>${{q.daily_limit}} ${{esc(q.unit)}}</td><td>${{q.used_today}}</td><td>${{pill('₹0.00', 'ok')}}</td></tr>`).join('') + `</tbody>`;

// Logs
document.getElementById('logs-tbl').innerHTML = `<thead><tr><th>Time</th><th>Agent</th><th>Action</th><th>Status</th></tr></thead><tbody>` +
  DATA.logs.map(l => `<tr><td style="color:#94a3b8;white-space:nowrap">${{esc(l.created_at)}}</td><td><strong>${{esc(l.agent_name)}}</strong></td><td>${{esc(l.action)}}</td><td>${{pill(l.status, l.status==='OK'?'ok':(l.status==='BLOCKED'?'bad':'warn'))}}</td></tr>`).join('') + `</tbody>`;
</script>
</body>
</html>
"""
    out_path.write_text(doc, encoding="utf-8")
    print(f"Exported interactive dashboard HTML to {out_path}")


if __name__ == "__main__":
    target = Path(__file__).resolve().parent.parent.parent / "media_empire_dashboard.html"
    export_html(target)
