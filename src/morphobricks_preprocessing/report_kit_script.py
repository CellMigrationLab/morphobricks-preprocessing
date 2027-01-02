"""The HTML report's scripts (``docs/developer/design/html-report.md`` section 8).

``SCRIPT`` is copied from MorphoCoverage ``8019a9ca3560b205012bf63bd69a80ba2e32f32d``,
``src/morphocoverage/workflows/_html_script.py`` (MIT, CellMigrationLab): sortable tables, tabs
with the arrow keys, the searchable picker, the light and
dark switch and figures enlarged on a click. Changed: the page marks itself ``js`` so its
fallbacks without JavaScript are hidden, tabs and pickers hide their other panels here rather
than in the markup (every panel is readable without JavaScript), the theme is kept under
``mb-theme``, plots are enlarged too, the glossary drawer, which this report has not, is left out,
and the downloads are made by :mod:`.report_kit_save`.

``PLOTLY_SCRIPT`` follows MorphoCoverage's ``_html_plotly_script.py`` (theme colours from the
page's CSS variables, escaped hover text, the condition colours, the enlarge button): it draws
the strip figures whose specifications :mod:`.report_page_plots` built in Python, and computes
nothing. A figure is drawn the first time its panel is shown.
"""

from __future__ import annotations

SCRIPT = r"""
(function () {
  document.documentElement.classList.add('js');
  window.mbShown = window.mbShown || function () {};
  // Sortable tables: click a header to sort by it.
  document.querySelectorAll('table.sortable').forEach(function (table) {
    table.querySelectorAll('th').forEach(function (th, column) {
      th.addEventListener('click', function () {
        var body = table.tBodies[0], rows = Array.from(body.rows);
        var down = th.getAttribute('aria-sort') !== 'descending';
        table.querySelectorAll('th').forEach(function (h) { h.removeAttribute('aria-sort'); });
        th.setAttribute('aria-sort', down ? 'descending' : 'ascending');
        function key(row) {
          var text = row.cells[column].textContent.trim();
          // A number, with or without a sign, a unit or words after it; a date or a name is text.
          var found = /^[<>≤≥+]?\s*([-−]?[\d,]*\.?\d+(?:e[-+]?\d+)?)(?![\w.-])/i.exec(text);
          if (/^less than /.test(text)) return 0;
          return found ? parseFloat(found[1].replace(/,/g, '').replace('−', '-')) :
            text.toLowerCase();
        }
        rows.sort(function (a, b) {
          var x = key(a), y = key(b);
          if (typeof x !== typeof y) return typeof x === 'number' ? -1 : 1;
          if (x < y) return down ? 1 : -1;
          if (x > y) return down ? -1 : 1;
          return 0;
        });
        rows.forEach(function (row) { body.appendChild(row); });
      });
    });
  });
  // Tabs: one panel at a time; the arrow keys move between them.
  document.querySelectorAll('.tabs').forEach(function (tabs) {
    var buttons = Array.from(tabs.querySelectorAll('[role="tab"]'));
    var panels = Array.from(tabs.parentNode.querySelectorAll(':scope > .tab-panel'));
    function show(index) {
      buttons.forEach(function (b, i) {
        b.setAttribute('aria-selected', String(i === index));
        b.tabIndex = i === index ? 0 : -1;
      });
      panels.forEach(function (p, i) { p.hidden = i !== index; });
      window.mbShown(panels[index]);
    }
    buttons.forEach(function (button, index) {
      button.addEventListener('click', function () { show(index); });
      button.addEventListener('keydown', function (event) {
        var step = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0;
        if (!step) return;
        var next = (index + step + buttons.length) % buttons.length;
        show(next);
        buttons[next].focus();
      });
    });
    show(buttons.findIndex(function (b) { return b.getAttribute('aria-selected') === 'true'; }));
  });
  // Many entries: the search box filters the list, the one picked is shown.
  document.querySelectorAll('.picker').forEach(function (picker) {
    var find = picker.querySelector('input[type="search"]');
    var pick = picker.querySelector('select');
    var panels = Array.from(picker.querySelectorAll(':scope > .tab-panel'));
    function show() {
      panels.forEach(function (p, i) { p.hidden = String(i) !== pick.value; });
      window.mbShown(panels[Number(pick.value)]);
    }
    pick.addEventListener('change', show);
    find.addEventListener('input', function () {
      var word = find.value.trim().toLowerCase(), first = null;
      Array.from(pick.options).forEach(function (option) {
        option.hidden = word !== '' && option.textContent.toLowerCase().indexOf(word) < 0;
        if (!option.hidden && first === null) first = option;
      });
      if (first && pick.selectedOptions[0] && pick.selectedOptions[0].hidden) {
        pick.value = first.value; show();
      }
    });
    show();
  });
  // Folded sections: their figures are drawn when opened; a link to one opens it.
  document.querySelectorAll('details').forEach(function (fold) {
    fold.addEventListener('toggle', function () { if (fold.open) window.mbShown(fold); });
  });
  // A plot or table wider than the page says so, and long file names break after / _ and -.
  var wide = document.querySelectorAll('.plot, .pl-room, .table-wrap');
  wide.forEach(function (box) {
    var line = document.createElement('p');
    line.className = 'note aside'; line.hidden = true;
    line.textContent = 'Scroll sideways to see the rest →';
    box.before(line);
    new ResizeObserver(function () {
      line.hidden = box.scrollWidth <= box.clientWidth + 2;
    }).observe(box);
  });
  document.querySelectorAll('td.long').forEach(function (cell) {
    if (cell.children.length) return;
    var parts = cell.textContent.split(/(?<=[/_-])/);
    cell.textContent = '';
    parts.forEach(function (part) { cell.append(part, document.createElement('wbr')); });
  });
  // Printing: every folded part is opened, and closed again afterwards.
  var closed = [];
  window.addEventListener('beforeprint', function () {
    closed = Array.prototype.slice.call(document.querySelectorAll('details:not([open])'));
    closed.forEach(function (fold) { fold.open = true; });
  });
  window.addEventListener('afterprint', function () {
    closed.forEach(function (fold) { fold.open = false; });
  });
  function openTarget() {
    var target = location.hash.length > 1 && document.getElementById(location.hash.slice(1));
    if (target && target.tagName === 'DETAILS') { target.open = true; target.scrollIntoView(); }
  }
  window.addEventListener('hashchange', openTarget);
  openTarget();
  // The name and value of a mark of a plot, beside the pointer.
  var tip = document.createElement('div');
  tip.id = 'tip'; tip.hidden = true; document.body.appendChild(tip);
  document.addEventListener('pointermove', function (event) {
    var mark = event.target.closest && event.target.closest('[data-tip]');
    tip.hidden = !mark;
    if (!mark) return;
    tip.textContent = mark.getAttribute('data-tip').split('|').join('\n');
    tip.style.left = Math.min(event.clientX + 14, innerWidth - tip.offsetWidth - 8) + 'px';
    tip.style.top = Math.min(event.clientY + 14, innerHeight - tip.offsetHeight - 8) + 'px';
  });
  // Light and dark: the viewer's choice wins over the system's.
  var toggle = document.querySelector('.theme-toggle');
  if (toggle) toggle.addEventListener('click', function () {
    var root = document.documentElement;
    var dark = root.getAttribute('data-theme') === 'dark' ||
      (!root.getAttribute('data-theme') && matchMedia('(prefers-color-scheme: dark)').matches);
    root.setAttribute('data-theme', dark ? 'light' : 'dark');
    try { localStorage.setItem('mb-theme', dark ? 'light' : 'dark'); } catch (e) {}
    if (window.mbRedraw) window.mbRedraw();
  });
  try {
    var saved = localStorage.getItem('mb-theme');
    if (saved) document.documentElement.setAttribute('data-theme', saved);
  } catch (e) {}
  // Figures enlarged on a click (or Enter); a click anywhere or Escape closes.
  var lightbox = document.createElement('div');
  lightbox.className = 'lightbox';
  lightbox.setAttribute('role', 'dialog');
  lightbox.setAttribute('aria-modal', 'true');
  lightbox.setAttribute('aria-label', 'Enlarged figure');
  lightbox.innerHTML = '<button type="button" class="close" aria-label="Close">×</button>' +
    '<div class="frame"></div>';
  document.body.appendChild(lightbox);
  var opener = null;
  function enlarge(node) {
    var frame = lightbox.querySelector('.frame');
    var image = node.tagName === 'IMG';
    var copy = (image && node.closest('.view') || node).cloneNode(true);
    (copy.querySelector('img') || copy).removeAttribute('tabindex');
    frame.className = image ? 'frame' : 'frame wide';
    if (image) {  // with the channel and the scale bar over it
      copy.classList.add('whole');
      copy.style.setProperty('--ratio', node.naturalWidth / node.naturalHeight);
    }
    frame.innerHTML = '';
    frame.appendChild(copy);
    var text = node.getAttribute('alt') || '', figure = node.closest('figure');
    var more = figure && figure.querySelector('.more');
    if (more) text += more.textContent;
    if (text) {
      var caption = document.createElement('p');
      caption.className = 'cap'; caption.textContent = text;
      frame.appendChild(caption);
    }
    opener = node;
    lightbox.classList.add('open');
    lightbox.querySelector('.close').focus();
  }
  // A figure: its pictures as one (`sheet`), its drawing larger, or drawn again at this size.
  window.mbEnlarge = function (block, sheet) {
    var svg = block.querySelector('.plot svg');
    enlarge(sheet || svg || document.createElement('div'));
    var copy = lightbox.querySelector('.frame').firstChild;
    if (svg) {  // all of it in the window, but never smaller than on the page
      var box = svg.viewBox.baseVal, room = copy.parentNode.clientWidth - 16;
      var fit = Math.min(room, 0.9 * innerHeight * box.width / box.height);
      copy.style.width = Math.max(fit, Math.min(room, box.width)) + 'px';
    } else if (!sheet) window.mbDraw(block, copy);
    opener = block.querySelector('.tools button:last-child');
  };
  function shut() {
    if (!lightbox.classList.contains('open')) return;
    lightbox.classList.remove('open');
    if (opener) opener.focus();
  }
  lightbox.addEventListener('click', function (event) {
    if (!event.target.closest('.wide')) shut();
  });
  var zoomable = 'figure img';
  document.querySelectorAll(zoomable).forEach(function (node) {
    node.setAttribute('tabindex', '0');
    node.setAttribute('title', 'Click to enlarge');
  });
  document.addEventListener('click', function (event) {
    var node = event.target.closest(zoomable);
    if (node && !lightbox.contains(node)) enlarge(node);
  });
  document.addEventListener('keydown', function (event) {
    if (event.key === 'Escape') shut();
    var node = event.target.closest && event.target.closest(zoomable);
    if (node && event.key === 'Enter' && !lightbox.contains(node)) enlarge(node);
  });
})();
"""

UNPACK_SCRIPT = r"""
Promise.all(['figure-data', 'plotly-code'].map(async function (id) {
  // Compressed in Python (report_kit.packed), opened by the browser itself.
  var text = atob(document.getElementById(id).textContent);
  var bytes = Uint8Array.from(text, function (c) { return c.charCodeAt(0); });
  return new Response(
    new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
})).then(function (parts) {
  window.mbFigures = JSON.parse(parts[0]);
  var code = document.createElement('script');
  code.textContent = parts[1]; document.body.append(code);
}).catch(function () {
  document.querySelectorAll('.pl-plot').forEach(function (plot) { plot.textContent = %s; });
})"""
"""Opens the figures' data and plotly.js, or says where the graphs would be that it cannot."""

PLOTLY_SCRIPT = r"""
(function () {
  if (typeof Plotly === 'undefined') return;
  var FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif';
  function css(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  }
  function theme() {
    return { text: css('--text'), muted: css('--text-3'), grid: css('--grid'),
      problem: css('--problem'), caution: css('--caution'),
      surface: css('--surface') };
  }
  function base(t) {
    return { font: { family: FONT, size: 14, color: t.text }, paper_bgcolor: 'rgba(0,0,0,0)',
      modebar: { orientation: 'v', bgcolor: 'rgba(0,0,0,0)', color: t.muted,
        activecolor: t.text },
      plot_bgcolor: 'rgba(0,0,0,0)', hoverlabel: { font: { family: FONT, size: 13 } } };
  }
  var config = { responsive: true, displaylogo: false,
    modeBarButtonsToRemove: ['toImage', 'autoScale2d', 'select2d', 'lasso2d'] };
  // Plotly reads its strings as HTML, so & < > are escaped (as MorphoCoverage does).
  function escape(text) {
    return String(text).replace(/[&<>]/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c];
    });
  }
  function merge(a, b) { for (var k in b) a[k] = b[k]; return a; }
  var data = window.mbFigures;
  var byId = {}, drawn = {};
  data.figures.forEach(function (spec) {
    byId[spec.id] = spec;
    if (spec.points) spec.points = merge({ note: [], flag: [], block: [] }, spec.points);
  });
  // Each returns what plotly draws, for a plot this many pixels wide.
  function curves(spec) {
    var t = theme();
    var traces = spec.curves.map(function (c) {
      var k = spec.conditions[c.condition];
      return { type: 'scatter', mode: 'lines', x: c.x, y: c.y, showlegend: false,
        legendgroup: String(Math.min(c.condition, 12)),
        line: { color: k.colour, width: 1.6, dash: c.dash ? 'dash' : 'solid', shape: 'hv' },
        hovertemplate: '<b>' + escape(k.name) + '</b> · ' + escape(c.name) +
          (c.dash ? ' (a repeat named as different)' : '') +
          '<br>%{x}: %{y:.3f}<extra></extra>' };
    });
    // One solid line for each colour in the key, whatever is dashed.
    spec.conditions.slice(0, 13).forEach(function (k, i) {
      traces.push({ type: 'scatter', mode: 'lines', x: [null], y: [null], legendgroup: String(i),
        name: i > 11 ? 'other conditions' : escape(k.name), line: { color: k.colour, width: 2 } });
    });
    var layout = merge(base(t), {
      height: 360, margin: { l: 70, r: 40, t: 20, b: 50 }, hovermode: 'closest',
      showlegend: true, legend: { orientation: 'h', x: 0, y: 1.02, yanchor: 'bottom' },
      xaxis: { title: { text: escape(spec.xlabel) }, separatethousands: true,
        exponentformat: 'none', gridcolor: t.grid, zeroline: false },
      yaxis: { title: { text: 'share of pixels at or below' }, range: [0, 1],
        gridcolor: t.grid, zeroline: false }
    });
    return { data: traces, layout: layout, config: config };
  }
  // How wide a plot must be for its names: under this it is scrolled sideways.
  function least(spec) {
    if (spec.kind === 'curves') return 0;
    var xs = spec.clusters.map(function (k) { return k.x; });
    return 110 + 18 * (Math.max.apply(null, xs) - Math.min.apply(null, xs) + 1.4);
  }
  function figure(block, width) {
    var spec = byId[block.dataset.spec];
    if (spec.kind === 'curves') return curves(spec);
    var t = theme(), traces = [], p = spec.points, flagged = { x: [], y: [], text: [] };
    spec.conditions.forEach(function (c, ci) {
      var x = [], y = [], text = [];
      p.cluster.forEach(function (k, i) {
        var label = escape(data.names[p.name[i]]) + (p.note[i] ? '<br>' + escape(p.note[i]) : '');
        if (p.flag[i]) { flagged.x.push(p.x[i]); flagged.y.push(p.y[i]); flagged.text.push(label); }
        if (spec.clusters[k].condition !== ci) return;
        x.push(p.x[i]); y.push(p.y[i]); text.push(label);
      });
      traces.push({ type: 'scatter', mode: 'markers', x: x, y: y, text: text, name: c.name,
        cliponaxis: false, marker: { color: c.colour, size: 7, opacity: 0.6 },
        hovertemplate: '<b>' + escape(c.name) + '</b> · %{text}<br>' + escape(spec.ylabel) +
          ' %{y}<extra></extra>' });
    });
    // Too many points: for each repeat its range, its middle half and its middle value.
    [[0, 4, 1.5, 0], [1, 3, 9, 0], [2, 2, 2.5, 0.3]].forEach(function (part) {
      spec.conditions.forEach(function (c, ci) {
        var x = [], y = [], text = [];
        spec.clusters.forEach(function (k) {
          var s = k.summary || [];
          if (k.condition !== ci || !s.length) return;
          var said = escape(k.repeat) + '<br>lowest ' + s[0] + ', middle half ' + s[1] + ' to ' +
            s[3] + ', middle ' + s[2] + ', highest ' + s[4];
          x.push(k.x - part[3], k.x + part[3], null);
          y.push(s[part[0]], s[part[1]], null); text.push(said, said, '');
        });
        if (x.length) traces.push({ type: 'scatter', mode: 'lines', x: x, y: y, text: text,
          name: c.name, cliponaxis: false, opacity: part[2] === 9 ? 0.45 : 1,
          line: { color: part[3] ? t.text : c.colour, width: part[2] },
          hovertemplate: '<b>' + escape(c.name) + '</b> · %{text}<extra></extra>' });
      });
    });
    if (flagged.x.length) {
      traces.push({ type: 'scatter', mode: 'markers', x: flagged.x, y: flagged.y,
        text: flagged.text, name: 'flagged', cliponaxis: false, marker: { symbol: 'circle-open',
          color: t.problem, size: 13, line: { width: 2.5, color: t.problem } },
        hovertemplate: '%{text}<extra>flagged</extra>' });
    }
    if (p.label) {  // what a point says of itself, beside it
      var said = p.label.map(function (s) { return s && '\u00a0\u00a0\u00a0' + escape(s); });
      traces.push({ type: 'scatter', mode: 'text', x: p.x, y: p.y, text: said,
        textposition: 'middle right', textfont: { size: 12, color: t.text }, cliponaxis: false,
        hoverinfo: 'skip' });
    }
    var xs = spec.clusters.map(function (k) { return k.x; });
    var limit = spec.limit;
    if (limit) {  // the line at which a check names: a trace, so that the axis always holds it
      traces.push({ type: 'scatter', mode: 'lines', hoverinfo: 'skip', name: limit.text,
        x: [Math.min.apply(null, xs) - 0.7, Math.max.apply(null, xs) + 0.7],
        y: [limit.y, limit.y], line: { color: t.text, width: 1.5, dash: 'dash' } });
    }
    (spec.middles || []).forEach(function (value, ci) {  // what a check of conditions judges
      if (value === null) return;
      var mine = spec.clusters.filter(function (k) { return k.condition === ci; })
        .map(function (k) { return k.x; });
      traces.push({ type: 'scatter', mode: 'lines', y: [value, value], cliponaxis: false,
        x: [Math.min.apply(null, mine) - 0.45, Math.max.apply(null, mine) + 0.45],
        line: { color: t.text, width: 3 },
        hovertemplate: escape(spec.conditions[ci].name) + ', median: ' + value +
          '<extra></extra>' });
    });
    // A log axis: 1, 2 and 5 of each power, written in full (Plotly alone writes 9 8 7 ...).
    var ticks = [];
    var ys = p.y.concat(limit ? [limit.y] : []);
    spec.clusters.forEach(function (k) { ys = ys.concat(k.summary || []); });
    if (spec.log && ys.length) {
      var low = Math.min.apply(null, ys), high = Math.max.apply(null, ys);
      [[1, 2, 5], [1, 2, 3, 4, 5, 6, 7, 8, 9]].forEach(function (digits) {
        if (ticks.length > 2) return;  // every digit only where 1, 2 and 5 are too few
        ticks = [];
        for (var e = Math.floor(Math.log10(low)); e <= Math.log10(high); e++) {
          digits.forEach(function (d) { ticks.push(Number(d + 'e' + e)); });
        }
        ticks = ticks.filter(function (v) { return v >= low / 1.1 && v <= high * 1.1; });
      });
      if (ticks.length < 2) ticks = low === high ? [low] : [low, high];
    }
    // The names of the repeats: slanted where they do not fit side by side, and long ones cut.
    var names = spec.clusters.map(function (k) {
      var name = k.repeat.length > 28 ? k.repeat.slice(0, 27) + '…' : k.repeat;
      return name + (k.marked ? ' ⚠' : '');
    });
    var longest = Math.max.apply(null, names.map(function (n) { return n.length; })) +
      (spec.clusters.some(function (k) { return k.marked; }) ? 1 : 0);
    var room = (width - 110) /
      (Math.max.apply(null, xs) - Math.min.apply(null, xs) + 1.4);
    var slant = longest * 7 + 6 > room ? (room < 30 ? -90 : -40) : 0, up = slant === -90;
    var above = up ? 30 + 7 * longest : slant ? 30 + 4.7 * longest : 40;
    var widest = Math.max.apply(null, spec.conditions.map(function (c) { return c.name.length; }));
    var each = (width - 110) / spec.conditions.length;
    var tilt = widest * 8 > each ? (each < 44 ? -90 : -30) : 0;
    var layout = merge(base(t), {
      height: 320 + above,
      margin: { l: 70, r: slant && !up ? 34 + 5.4 * longest : 40, t: above, b: 50 },
      hovermode: 'closest', showlegend: false, dragmode: 'zoom',
      xaxis: { tickvals: spec.conditions.map(function (c) { return c.centre; }),
        ticktext: spec.conditions.map(function (c) { return escape(c.name); }),
        tickangle: tilt, showgrid: false, zeroline: false,
        ticks: 'outside', ticklen: 7, tickcolor: 'rgba(0,0,0,0)',  // the names under the dots at 0
        automargin: true,
        range: [Math.min.apply(null, xs) - 0.7, Math.max.apply(null, xs) + 0.7] },
      yaxis: { title: { text: escape(spec.ylabel), standoff: 8 }, separatethousands: true,
        automargin: true,
        tickvals: ticks.length ? ticks : undefined,
        ticktext: ticks.length ? ticks.map(String) : undefined,
        exponentformat: 'none', gridcolor: t.grid, zeroline: false,
        type: spec.log ? 'log' : 'linear', rangemode: 'tozero' },
      annotations: spec.clusters.map(function (k, i) {
        return { x: k.x, y: 1, yref: 'paper', yanchor: 'bottom', showarrow: false,
          xanchor: slant && !up ? 'left' : 'center', textangle: slant, text: escape(names[i]),
          font: { size: 12, color: k.marked ? t.caution : t.muted } };
      }).concat(limit ? [{ x: 1, xref: 'paper', xanchor: 'right', yanchor: 'bottom',
        showarrow: false, y: spec.log ? Math.log10(limit.y) : limit.y, text: escape(limit.text),
        bgcolor: t.surface, font: { size: 12, color: t.text } }] : [])
    });
    return { data: traces, layout: layout, config: config };
  }
  function draw(block) {
    var plot = block.querySelector('.pl-plot');
    if (!plot || !byId[block.dataset.spec]) return;
    plot.style.minWidth = least(byId[block.dataset.spec]) + 'px';
    Plotly.react(plot, figure(block, plot.clientWidth));
    drawn[block.dataset.spec] = block;
  }
  window.mbDraw = function (block, place) {
    place.style.minWidth = least(byId[block.dataset.spec]) + 'px';
    var made = figure(block, place.clientWidth);
    made.layout.height = Math.round(innerHeight * 0.9);
    Plotly.newPlot(place, made);
  };
  // The plot as a file (SVG text, or a PNG's address, 3 dots for each pixel), on white.
  window.mbPlot = function (block, format) {
    var wide = Math.max(900, Math.ceil(least(byId[block.dataset.spec])));
    var made = figure(block, wide), size = { width: wide, height: made.layout.height };
    made.layout.paper_bgcolor = '#ffffff';
    return Plotly.toImage(made, merge({ format: format, scale: 3 }, size)).then(function (url) {
      return format === 'svg' ? decodeURIComponent(url.split(',').slice(1).join(',')) : url;
    });
  };
  // The values a plot draws, as rows of text.
  window.mbData = function (block) {
    var spec = byId[block.dataset.spec], p = spec.points;
    if (spec.clusters && spec.clusters.some(function (k) { return k.summary; })) {
      return [['condition', 'biological repeat', 'lowest', 'lower quarter', 'middle',
        'upper quarter', 'highest']].concat(spec.clusters.map(function (k) {
        return [spec.conditions[k.condition].name, k.repeat].concat((k.summary || []).map(String));
      }));
    }
    if (spec.kind === 'curves') {
      return spec.curves.reduce(function (rows, c) {
        return rows.concat(c.x.map(function (x, i) {
          return [spec.conditions[c.condition].name, c.name, String(x), String(c.y[i])];
        }));
      }, [['condition', 'biological repeat', spec.xlabel, 'share of pixels at or below']]);
    }
    // Only the columns that say something of this plot.
    var marked = spec.clusters.some(function (k) { return k.marked; });
    function row(repeat, name, place, value, flag, mark) {
      return [repeat, name].concat(p.note.length ? [place] : [], [value],
        p.flag.length ? [flag] : [], marked ? [mark] : []);
    }
    return [['condition'].concat(row('biological repeat', 'name',
      p.flag.length ? 'warnings' : 'plane', spec.ylabel,
      'image flagged', 'repeat named as different'))].concat(
      p.cluster.map(function (k, i) {
        var at = spec.clusters[k], name = data.names[p.name[i]];
        return [spec.conditions[at.condition].name].concat(row(
          name.indexOf(' · ') < 0 ? at.repeat : name.split(' · ').pop(), name, p.note[i],
          String(p.y[i]),
          p.flag[i] ? 'yes' : 'no', at.marked ? 'yes' : 'no'));
      }));
  };
  function visible(node) { return node && node.offsetParent !== null; }
  window.mbShown = function (panel) {
    if (!panel) return;
    panel.querySelectorAll('.figure-block[data-spec]').forEach(function (block) {
      if (visible(block)) draw(block);
    });
  };
  window.mbRedraw = function () {
    Object.keys(drawn).forEach(function (id) { draw(drawn[id]); });
  };
  document.querySelectorAll('.figure-block[data-spec]').forEach(function (block) {
    if (visible(block)) draw(block);
  });
})();
"""

__all__ = ["PLOTLY_SCRIPT", "SCRIPT", "UNPACK_SCRIPT"]
