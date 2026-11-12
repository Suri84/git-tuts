#!/usr/bin/env node
// Renders ig-team/ready/<post>/post.json into 1080x1350 PNG slides.
// Usage: node ig-team/render/render.js ig-team/ready/2026-11-13-gita [more dirs...]
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const THEMES = {
  gita: { bg: '#FBF3E4', ink: '#3B2A1A', muted: '#7A6450', accent: '#C2571A', soft: '#F3E0C2',
          head: "'Bitstream Charter', 'DejaVu Serif', serif", body: "'Inter', sans-serif" },
  brand: { bg: '#0F1E36', ink: '#F4F6FA', muted: '#A9B6CC', accent: '#4FB3BF', soft: '#18304F',
           head: "'Inter Display', 'Inter', sans-serif", body: "'Inter', sans-serif" },
  pbi: { bg: '#16181D', ink: '#F5F5F2', muted: '#A3A6AE', accent: '#F2C811', soft: '#22252C',
         head: "'Inter Display', 'Inter', sans-serif", body: "'Inter', sans-serif" },
};

const esc = (s = '') => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const md = (s = '') => esc(s).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/\n/g, '<br>');

function slideBody(s) {
  switch (s.type) {
    case 'hook':
      return `<div class="center"><div class="hook">${md(s.title)}</div>
              ${s.sub ? `<div class="sub">${md(s.sub)}</div>` : ''}
              <div class="swipe">Swipe →</div></div>`;
    case 'code':
      return `<div class="center"><div class="kicker">${md(s.kicker)}</div><div class="title">${md(s.title)}</div>
              <pre class="code">${esc(s.code)}</pre>${s.body ? `<div class="body">${md(s.body)}</div>` : ''}</div>`;
    case 'quote':
      return `<div class="center"><div class="kicker">${md(s.kicker)}</div>
              <div class="quote">${md(s.title)}</div>
              ${s.body ? `<div class="body small">${md(s.body)}</div>` : ''}</div>`;
    case 'dashboard': {
      const tiles = s.tiles.map(t => `<div class="tile"><div class="tl">${esc(t.label)}</div>
        <div class="tv">${esc(t.value)}</div><div class="td">${esc(t.delta)}</div></div>`).join('');
      const max = Math.max(...s.bars.map(b => b.v));
      const bars = s.bars.map(b => `<div class="bar"><div class="bv">${b.v}%</div>
        <div class="bf" style="height:${(b.v / max) * 230}px"></div><div class="bl">${esc(b.l)}</div></div>`).join('');
      return `<div class="kicker">${md(s.kicker)}</div><div class="title">${md(s.title)}</div>
              <div class="dash"><div class="tiles">${tiles}</div>
              <div class="chart"><div class="ct">${esc(s.chartTitle)}</div><div class="bars">${bars}</div></div></div>
              <div class="demo">Demo data</div>`;
    }
    case 'cta':
      return `<div class="center"><div class="title big">${md(s.title)}</div>
              <div class="body">${md(s.body)}</div></div>`;
    default:
      return `<div class="center"><div class="kicker">${md(s.kicker)}</div><div class="title">${md(s.title)}</div>
              ${s.body ? `<div class="body">${md(s.body)}</div>` : ''}</div>`;
  }
}

function html(post, s, i, n) {
  const t = THEMES[post.account];
  return `<!doctype html><html><head><meta charset="utf-8"><style>
  *{box-sizing:border-box;margin:0;padding:0}
  body{width:1080px;height:1350px;background:${t.bg};color:${t.ink};font-family:${t.body};
       padding:110px 100px;display:flex;flex-direction:column;position:relative;overflow:hidden}
  body::before{content:"";position:absolute;right:-180px;top:-180px;width:520px;height:520px;border-radius:50%;background:${t.soft}}
  .wrap{position:relative;flex:1;display:flex;flex-direction:column}
  .center{flex:1;display:flex;flex-direction:column;justify-content:center}
  .kicker{font-size:30px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:${t.accent};margin-bottom:34px}
  .title{font-family:${t.head};font-size:76px;line-height:1.1;font-weight:700;margin-bottom:44px}
  .title.big{font-size:88px}
  .hook{font-family:${t.head};font-size:100px;line-height:1.05;font-weight:700}
  .sub{font-size:40px;line-height:1.4;color:${t.muted};margin-top:48px}
  .swipe{margin-top:80px;font-size:32px;font-weight:600;color:${t.accent}}
  .body{font-size:44px;line-height:1.45;color:${t.ink}}
  .body.small{font-size:36px;color:${t.muted};margin-top:40px}
  .body b,.sub b{color:${t.accent}}
  .quote{font-family:${t.head};font-size:68px;line-height:1.25;font-style:${post.account==='gita'?'italic':'normal'}}
  .code{font-family:'JetBrains Mono',monospace;font-size:30px;line-height:1.5;background:${t.soft};
        border-left:8px solid ${t.accent};padding:36px 40px;border-radius:12px;white-space:pre-wrap;margin-bottom:40px}
  .dash{background:${t.soft};border-radius:20px;padding:36px}
  .tiles{display:flex;gap:24px;margin-bottom:36px}
  .tile{flex:1;background:${t.bg};border-radius:14px;padding:26px}
  .tl{font-size:22px;color:${t.muted}} .tv{font-size:58px;font-weight:700;margin:10px 0} .td{font-size:22px;color:${t.accent}}
  .ct{font-size:24px;color:${t.muted};margin-bottom:20px}
  .bars{display:flex;align-items:flex-end;gap:28px;height:300px}
  .bar{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:flex-end}
  .bf{width:100%;background:${t.accent};border-radius:8px 8px 0 0} .bv{font-size:24px;margin-bottom:8px} .bl{font-size:24px;color:${t.muted};margin-top:10px}
  .demo{margin-top:18px;font-size:22px;color:${t.muted}}
  .foot{position:relative;display:flex;justify-content:space-between;font-size:26px;color:${t.muted};margin-top:30px}
  </style></head><body><div class="wrap">${slideBody(s)}</div>
  <div class="foot"><span>${esc(post.handle || '')}</span><span>${i + 1} / ${n}</span></div></body></html>`;
}

(async () => {
  const dirs = process.argv.slice(2);
  if (!dirs.length) { console.error('usage: render.js <post-dir>...'); process.exit(1); }
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1350 }, deviceScaleFactor: 1 });
  for (const dir of dirs) {
    const post = JSON.parse(fs.readFileSync(path.join(dir, 'post.json'), 'utf8'));
    for (const [i, s] of post.slides.entries()) {
      await page.setContent(html(post, s, i, post.slides.length));
      const file = path.join(dir, `slide-${String(i + 1).padStart(2, '0')}.png`);
      await page.screenshot({ path: file });
    }
    fs.writeFileSync(path.join(dir, 'caption.txt'), post.caption.trim() + '\n');
    console.log(`${dir}: ${post.slides.length} slides`);
  }
  await browser.close();
})();
