"""The HTML report's style sheet (``docs/developer/design/html-report.md`` section 8).

Copied from MorphoCoverage ``8019a9ca3560b205012bf63bd69a80ba2e32f32d``,
``src/morphocoverage/workflows/_html_style.py`` (MIT, CellMigrationLab), with its class names
and its light and dark variables unchanged, so the two reports look like one suite. Left out:
the glossary drawer and the embedding panels, which this report does not have. The long tables
fold only when the page's script runs (``.js``), so the page stays whole without JavaScript.
The additions at the end are this report's own.
"""

from __future__ import annotations

CSS = """
:root {
  color-scheme: light;
  --bg: #f6f6f4; --surface: #fcfcfb; --surface-2: #f0efec; --border: #dddcd7;
  --text: #0b0b0b; --text-2: #52514e; --text-3: #6f6e69; --link: #1c5cab;
  --ok: #0a7d0a; --ok-bg: #e3f3e3; --caution: #8a5a00; --caution-bg: #fdf1d6;
  --problem: #b02a2a; --problem-bg: #fbe3e3; --na: #52514e; --na-bg: #ebeae6;
  --grid: #e6e5e1;
}
@media (prefers-color-scheme: dark) {
  :root:where(:not([data-theme="light"])) {
    color-scheme: dark;
    --bg: #121211; --surface: #1a1a19; --surface-2: #232321; --border: #383835;
    --text: #ffffff; --text-2: #c3c2b7; --text-3: #9b9a92; --link: #86b6ef;
    --ok: #5fd35f; --ok-bg: #173117; --caution: #f5c04a; --caution-bg: #3a2e12;
    --problem: #f08a8a; --problem-bg: #3d1a1a; --na: #c3c2b7; --na-bg: #2b2b29;
    --grid: #2e2e2c;
  }
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --bg: #121211; --surface: #1a1a19; --surface-2: #232321; --border: #383835;
  --text: #ffffff; --text-2: #c3c2b7; --text-3: #9b9a92; --link: #86b6ef;
  --ok: #5fd35f; --ok-bg: #173117; --caution: #f5c04a; --caution-bg: #3a2e12;
  --problem: #f08a8a; --problem-bg: #3d1a1a; --na: #c3c2b7; --na-bg: #2b2b29;
  --grid: #2e2e2c;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body { margin: 0; background: var(--bg); color: var(--text);
  font: 15px/1.55 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
a { color: var(--link); }
.layout { display: grid; grid-template-columns: 270px minmax(0, 1fr); max-width: 2200px;
  margin: 0 auto; gap: 28px; padding: 24px 20px 64px; }
nav.toc { position: sticky; top: 16px; align-self: start; max-height: calc(100vh - 32px);
  overflow: auto; font-size: 13.5px; }
nav.toc h2 { font-size: 12px; text-transform: uppercase; letter-spacing: .06em;
  color: var(--text-3); margin: 0 0 8px; }
nav.toc a { display: flex; gap: 8px; align-items: baseline; padding: 5px 8px;
  border-radius: 6px; color: var(--text); text-decoration: none; }
nav.toc a:hover { background: var(--surface-2); }
nav.toc .icon { width: 1.3em; flex: none; }
header.top { margin-bottom: 18px; }
header.top h1 { font-size: 26px; margin: 0 0 4px; letter-spacing: -.01em; }
header.top .sub { color: var(--text-2); margin: 0; }
header.top .meta { color: var(--text-3); font-size: 13px; margin-top: 6px; }
.theme-toggle { float: right; border: 1px solid var(--border); background: var(--surface);
  color: var(--text-2); border-radius: 8px; padding: 6px 10px; font: inherit; font-size: 13px;
  cursor: pointer; }
section.card { background: var(--surface); border: 1px solid var(--border); border-radius: 12px;
  padding: 18px 22px; margin: 0 0 18px; scroll-margin-top: 16px; }
section.card > h2 { font-size: 18px; margin: 0 0 10px; display: flex; gap: 10px;
  align-items: center; flex-wrap: wrap; }
.chip { display: inline-flex; gap: 4px; align-items: center; font-size: 12px; font-weight: 600;
  padding: 2px 8px; border-radius: 999px; white-space: nowrap; }
.chip.ok { color: var(--ok); background: var(--ok-bg); }
.chip.caution { color: var(--caution); background: var(--caution-bg); }
.chip.problem { color: var(--problem); background: var(--problem-bg); }
.chip.na { color: var(--na); background: var(--na-bg); }
p { margin: 6px 0; }
p.status-line { padding-left: 1.6em; text-indent: -1.6em; }
.key { color: var(--text-3); font-size: 13px; margin: 0 0 8px; }
.table-wrap { overflow: auto; max-height: 60vh; margin: 8px 0 12px; }
.table-wrap th { position: sticky; top: 0; background: var(--surface); }
p, li, .meta { overflow-wrap: anywhere; }
table { border-collapse: collapse; font-size: 13.5px; min-width: 50%; }
th, td { text-align: left; padding: 5px 12px 5px 0; border-bottom: 1px solid var(--grid);
  vertical-align: top; white-space: nowrap; }
th { color: var(--text-2); font-weight: 600; white-space: normal;
  vertical-align: bottom; cursor: pointer; user-select: none; }
th[aria-sort="ascending"]::after { content: " ▲"; font-size: 10px; }
th[aria-sort="descending"]::after { content: " ▼"; font-size: 10px; }
th.num { text-align: right; }
td.num { font-variant-numeric: tabular-nums; text-align: right; }
td:not(.num) { white-space: normal; overflow-wrap: break-word; min-width: 8ch; }
td.long { overflow-wrap: anywhere; min-width: 18ch; }
td:first-child:not(.num) { min-width: 12ch; }
pre { background: var(--surface-2); padding: 10px 12px; border-radius: 8px; overflow-x: auto;
  white-space: pre-wrap; overflow-wrap: anywhere;
  font-size: 12.5px; }
details { margin-top: 12px; border-top: 1px solid var(--grid); padding-top: 10px; }
details > summary { cursor: pointer; color: var(--link); font-weight: 600; font-size: 14px; }
.figures { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 14px; margin-top: 10px; }
figure { margin: 0; background: #ffffff; border: 1px solid var(--border); border-radius: 10px;
  padding: 8px; }
figure img { width: 100%; height: auto; display: block; }
figcaption { font-size: 12.5px; color: #52514e; padding: 6px 4px 2px; }
figcaption a { color: #1c5cab; }
.swatch { width: 10px; height: 10px; border-radius: 50%; display: inline-block; }
.note { color: var(--text-3); font-size: 13px; }
.answer { background: var(--surface-2); border-radius: 8px; padding: 8px 12px 8px 30px;
  margin: 8px 0 12px; }
.answer li { margin: 3px 0; }
ul.checked { margin: 6px 0 4px; padding-left: 1.2em; }
ul.checked li { margin: 3px 0; }
figure img { cursor: zoom-in; }
.lightbox { position: fixed; inset: 0; z-index: 60; background: rgba(0,0,0,.8);
  display: none; align-items: center; justify-content: center;
  cursor: zoom-out; }
.lightbox.open { display: flex; }
.lightbox .frame { background: #ffffff; border-radius: 10px; padding: 8px; max-width: 97vw;
  max-height: 97vh; overflow: auto; }
/* As large as the window allows; --ratio is the picture's width by its height. */
.lightbox .whole { display: block; width: min(95vw, calc(90vh * var(--ratio))); height: auto; }
.lightbox .view img { width: 100%; height: auto; display: block; }
.lightbox .wide { background: var(--surface); width: 97vw; cursor: default; }
.lightbox .wide svg { display: block; height: auto; margin: 0 auto; }
.lightbox .cap { color: #52514e; font-size: 13px; margin: 6px 2px 0; }
.lightbox .close { position: fixed; top: 12px; right: 18px; font-size: 28px; line-height: 1;
  border: 0; background: none; color: #ffffff; cursor: pointer; }
.card > p, ul.checked li, .card > details > p { max-width: 130ch; }
.feature { background: var(--surface); border: 1px solid var(--border); border-radius: 10px;
  padding: 12px 16px; min-width: 0; }
.feature.figure-block { max-width: 900px; }
.tab-panel > .feature { margin-top: 14px; }
.pl-plot { width: 100%; min-height: 360px; }
.pl-room { overflow-x: auto; }
details.legend { border: 0; border-left: 3px solid var(--link); background: var(--surface-2);
  padding: 6px 14px; margin: 8px 0; max-width: 130ch; font-size: 13.5px; }
details.legend > summary { font-size: 13.5px; }
details.legend > summary span { color: var(--text-2); font-weight: 400; }
details.legend h4 { font-size: 13.5px; margin: 8px 0 0; }
details.legend p { margin: 4px 0; }
.tools { margin: 4px 0; }
figcaption .tools { display: block; }
.dl { border: 1px solid var(--border); background: var(--surface); color: var(--link);
  border-radius: 6px; padding: 1px 8px; font: inherit; font-size: 12px; cursor: pointer; }
a.dl { text-decoration: none; }
.dl:hover { background: var(--surface-2); }
.tabs { display: flex; flex-wrap: wrap; gap: 4px; margin: 14px 0 0; border-bottom: 1px solid
  var(--border); }
.tabs [role="tab"] { border: 1px solid var(--border); border-bottom: 0;
  background: var(--surface); color: var(--text-2); padding: 6px 12px;
  border-radius: 8px 8px 0 0; cursor: pointer; font: inherit; }
.tabs [role="tab"][aria-selected="true"] { background: var(--surface-2); color: var(--text);
  font-weight: 600; }
.tab-panel { border: 1px solid var(--border); border-top: 0; border-radius: 0 0 8px 8px;
  padding: 10px 14px; }
.picker .pick { display: flex; flex-direction: column; gap: 6px; max-width: 520px;
  margin: 14px 0 0; }
.picker input[type="search"], .picker select { padding: 6px 10px; border-radius: 8px;
  border: 1px solid var(--border); background: var(--bg); color: var(--text); font: inherit;
  font-size: 14px; }
.picker .panel-name { margin: 2px 0 6px; font-size: 16px; }
.picker .tab-panel { border-top: 1px solid var(--border); border-radius: 8px; margin-top: 10px; }
.summary { background: var(--surface-2); border-radius: 8px; padding: 8px 14px;
  margin: 4px 0 10px; }
table.fields td, .tab-panel td:last-child { white-space: normal; }
table.fields td:first-child { white-space: nowrap; }
section.card h3 { font-size: 15px; margin: 18px 0 6px; }
footer { color: var(--text-3); font-size: 13px; margin-top: 24px; }
@media (max-width: 900px) {
  .layout { grid-template-columns: minmax(0, 1fr); padding: 16px; gap: 12px; }
  nav.toc { position: static; max-height: none; }
    section.card { padding: 14px 16px; }
}
@media print {
  nav.toc, .theme-toggle, .lightbox { display: none; }
  .layout { display: block; }
  details { display: block; }
  .table-wrap { max-height: none; }
  details::details-content { content-visibility: visible; display: block; }
  section.card { break-inside: avoid-page; }
}
/* Preprocessing additions (not in MorphoCoverage): the figure blocks and the count lines. */
.needs-js { color: var(--text-3); font-size: 13px; padding: 12px 0; }
.js .needs-js, .js .tabs ~ .tab-panel > .panel-name { display: none; }
.counts { display: flex; flex-wrap: wrap; gap: 6px 18px; color: var(--text-2); font-size: 13.5px;
  margin: 4px 0 10px; }
.counts b { color: var(--text); font-variant-numeric: tabular-nums; }
/* The sections, their plots and pictures. */
nav.toc .group { font-weight: 600; color: var(--text-2); margin: 12px 8px 2px; }
.assumes { color: var(--text-2); font-size: 13.5px; }
:root { --hot: #f47230; --calm: #9aa3ad; --blank: #ececea;
  --q0: #eef4fb; --q1: #cce3fd; --q2: #9dc8f7; --q3: #6aabf1; --q4: #2370cd; --q5: #0f4a96;
  --d0: #1757ac; --d1: #519ced; --d2: #b6d5f8; --d3: #e4e4e2; --d4: #f7c1bd; --d5: #ee7f7d;
  --d6: #c22f33; --on-dark: #ffffff; }
@media (prefers-color-scheme: dark) {
  :root:where(:not([data-theme="light"])) { --hot: #e76624; --calm: #69727c; --blank: #262626;
    --q0: #1c2733; --q1: #0e3d7e; --q2: #1757ac; --q3: #2370cd; --q4: #6aabf1; --q5: #b6d5f8;
    --d0: #84b9f3; --d1: #338ced; --d2: #1f4a80; --d3: #3a3a3a; --d4: #7a3433; --d5: #c94a4b;
    --d6: #f59a97; --on-dark: #111111; }
}
:root[data-theme="dark"] { --hot: #e76624; --calm: #69727c; --blank: #262626;
  --q0: #1c2733; --q1: #0e3d7e; --q2: #1757ac; --q3: #2370cd; --q4: #6aabf1; --q5: #b6d5f8;
  --d0: #84b9f3; --d1: #338ced; --d2: #1f4a80; --d3: #3a3a3a; --d4: #7a3433; --d5: #c94a4b;
  --d6: #f59a97; --on-dark: #111111; }
.layout main > section.card { max-width: 912px; box-sizing: border-box; }
.do { border-left: 4px solid var(--link); padding: 2px 0 2px 14px; margin: 14px 0; }
.do h3 { margin: 0 0 4px !important; }
.do ul { margin: 0; padding-left: 20px; }
.plot { overflow-x: auto; margin-top: 6px; }
.plot, .table-wrap { background: linear-gradient(90deg, var(--surface) 30%, transparent) 0 0,
  linear-gradient(270deg, var(--surface) 30%, transparent) 100% 0,
  linear-gradient(90deg, var(--text-3), transparent) 0 0,
  linear-gradient(270deg, var(--text-3), transparent) 100% 0;
  background-repeat: no-repeat; background-size: 40px 100%, 40px 100%, 8px 100%, 8px 100%;
  background-attachment: local, local, scroll, scroll; } /* a shaded edge where more is hidden */
.plot svg { display: block; max-width: none; }
svg text { fill: var(--text); font-size: 12.5px; }
.soft { fill: var(--text-3); font-size: 11.5px; }
text.strong { font-weight: 700; }
text.on-q4, text.on-q5, text.on-d0, text.on-d6 { fill: var(--on-dark); }
.rule { stroke: var(--grid); }
.mean { stroke: var(--text); stroke-width: 2.5; }
svg circle { stroke: var(--surface); stroke-width: 1; }
.hot { fill: var(--hot); } .calm { fill: var(--calm); } .blank { fill: var(--blank); }
.q0 { fill: var(--q0); background: var(--q0); } .q1 { fill: var(--q1); background: var(--q1); }
.q2 { fill: var(--q2); background: var(--q2); } .q3 { fill: var(--q3); background: var(--q3); }
.q4 { fill: var(--q4); background: var(--q4); } .q5 { fill: var(--q5); background: var(--q5); }
.d0 { fill: var(--d0); background: var(--d0); } .d1 { fill: var(--d1); background: var(--d1); }
.d2 { fill: var(--d2); background: var(--d2); } .d3 { fill: var(--d3); background: var(--d3); }
.d4 { fill: var(--d4); background: var(--d4); } .d5 { fill: var(--d5); background: var(--d5); }
.d6 { fill: var(--d6); background: var(--d6); }
rect.named, circle.named { stroke: var(--text); stroke-width: 2; }
.plot-key { display: flex; flex-wrap: wrap; gap: 4px 16px; align-items: center; margin: 8px 0 0;
  color: var(--text-2); font-size: 13.5px; }
.plot-key .dot { display: inline-block; width: 10px; height: 10px; border-radius: 50%;
  margin-right: 6px; }
.plot-key .dot.hot { background: var(--hot); } .plot-key .dot.calm { background: var(--calm); }
.plot-key .swatch { display: inline-block; width: 15px; height: 15px; border-radius: 3px;
  margin-right: 3px; vertical-align: -3px; }
.plot-key .swatch.named { outline: 2px solid var(--text); margin-right: 8px; }
.pictures { display: grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr));
  gap: 12px; margin-top: 8px; }
.pictures.small { grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); }
.pictures.two { grid-template-columns: 1fr 1fr; }
.units { display: grid; grid-auto-flow: dense; grid-template-columns: 1fr 1fr;
  gap: 14px; margin-top: 8px; }
.unit { border: 1px solid var(--grid); border-radius: 8px; padding: 6px; min-width: 0; }
.unit.first, .unit:has(.small > :nth-child(3)) { grid-column: 1 / -1; }
.unit .pictures { margin: 0; }
.unit .pictures.small { grid-template-columns: 1fr 1fr; }
.unit .pictures.small:has(> :nth-child(3)), .unit.first .pictures.small {
  grid-template-columns: repeat(4, 1fr); }
.unit.first .pictures.small { margin-top: 12px; }
@media (max-width: 700px) { .units { grid-template-columns: minmax(0, 1fr); }
  .unit .pictures.small:has(> :nth-child(3)), .unit.first .pictures.small {
    grid-template-columns: 1fr 1fr; } }
.pictures.large { grid-template-columns: repeat(auto-fill, minmax(min(100%, 380px), 1fr)); }
.pictures:not(.two, .large) .more { display: none; }
.view { position: relative; display: block; }
.view svg { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }
.view polygon { fill: none; stroke: #ffd23f; stroke-width: 2; vector-effect: non-scaling-stroke; }
.view.light { width: 320px; max-width: 100%; }
.plot-key .ramp { display: inline-block; width: 120px; height: 12px; vertical-align: -1px;
  background: linear-gradient(90deg, #000, #fff); border: 1px solid var(--grid); }
.channel { position: absolute; left: 0; top: 0; max-width: 100%; box-sizing: border-box;
  padding: 3px 8px; background: rgba(0, 0, 0, .65); color: #ffffff; font-size: 12.5px;
  line-height: 1.25; overflow-wrap: anywhere; }
.number { position: absolute; transform: translate(-50%, -50%); padding: 0 4px; font-size: 13px;
  font-weight: 700; line-height: 1.3; border-radius: 3px; background: rgba(0, 0, 0, .7);
  color: #ffffff; }
.corner { transform: none; } .corner.low { background: #b34700; }
.corner.top { top: 4px; } .corner.bottom { bottom: 4px; }
.corner.left { left: 4px; } .corner.right { right: 4px; }
/* White with a dark edge: seen on a dark and on a bright image. */
.scale { position: absolute; right: 3%; bottom: 3%; padding-top: 6px; color: #ffffff;
  font-size: 12.5px; line-height: 1.25; white-space: nowrap;
  display: flex; justify-content: flex-end;
  text-shadow: 1.5px 0 1px #000000, -1.5px 0 1px #000000, 0 1.5px 1px #000000, 0 -1.5px 1px #000000,
    1px 1px 1px #000000, -1px -1px 1px #000000, 0 0 3px #000000; }
.scale::before { content: ""; position: absolute; top: 0; left: 0; width: 100%; height: 4px;
  background: #ffffff; outline: 1.5px solid #000000; }
.note.aside { margin: 6px 0 0; text-align: right; }
code.line { background: var(--surface-2); border-radius: 4px; padding: 1px 5px;
  overflow-wrap: anywhere; }
figure.shown { background: none; border: 2px solid transparent; border-radius: 8px;
  min-width: 0; padding: 0; }
figure.shown.hot { border-color: var(--hot); }
figure.shown figcaption { color: var(--text-2); font-size: 12.5px;
  overflow-wrap: anywhere; padding: 4px 2px; }
.pairs { display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr));
  gap: 18px; margin-top: 14px; }
.pair p { margin: 0; font-size: 13.5px; overflow-wrap: anywhere; }
#tip { position: fixed; pointer-events: none; z-index: 70; max-width: 340px; white-space: pre-line;
  background: var(--text); color: var(--surface); font-size: 12.5px; padding: 6px 9px;
  border-radius: 6px; overflow-wrap: anywhere; }
@media (max-width: 560px) { .pairs { grid-template-columns: minmax(0, 1fr); } }
code { font-size: 12.5px; background: var(--surface-2); padding: 1px 5px; border-radius: 4px;
  overflow-wrap: anywhere; }
"""

__all__ = ["CSS"]
