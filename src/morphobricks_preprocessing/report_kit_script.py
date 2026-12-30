"""The HTML report's scripts (``docs/developer/design/html-report.md`` section 8).

``SCRIPT`` is copied from MorphoCoverage ``8019a9ca3560b205012bf63bd69a80ba2e32f32d``,
``src/morphocoverage/workflows/_html_script.py`` (MIT, CellMigrationLab): sortable tables, tabs
with the arrow keys, the searchable picker, the light and
dark switch and figures enlarged on a click. Changed: the page marks itself ``js`` so its
fallbacks without JavaScript are hidden, tabs and pickers hide their other panels here rather
than in the markup (every panel is readable without JavaScript), the theme is kept under
``mb-theme``, the glossary drawer, which this report has not, is left out, and the downloads are
the pictures and plots of the page itself.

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
          var number = parseFloat(text.replace(/[<>≤≥%+]/g, '').replace('−', '-'));
          return isNaN(number) ? text.toLowerCase() : number;
        }
        rows.sort(function (a, b) {
          var x = key(a), y = key(b);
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
    show(0);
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
  // Under each picture and plot: a button that saves it as a file.
  function save(name, url) {
    var link = document.createElement('a');
    link.download = name; link.href = url;
    link.click();
  }
  window.mbSaver = function (place, format, title, run) {
    var button = document.createElement('button');
    button.type = 'button'; button.className = 'dl';
    button.textContent = format; button.title = title;
    button.addEventListener('click', run);
    place.append(' ', button);
  };
  document.querySelectorAll('figure').forEach(function (figure) {
    var image = figure.querySelector('img'), caption = figure.querySelector('figcaption');
    if (!image || !caption || image.src.indexOf('data:image/png') !== 0) return;
    var name = image.alt.replace(/[^\w-]+/g, '_').slice(0, 80) + '.png';
    window.mbSaver(caption, 'PNG', 'Save this picture, without the words drawn over it',
      function () { save(name, image.src); });
  });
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
    var copy = node.cloneNode(true);
    ['width', 'loading', 'tabindex'].forEach(function (name) { copy.removeAttribute(name); });
    frame.className = 'frame';
    frame.innerHTML = '';
    frame.appendChild(copy);
    var text = node.getAttribute('alt') || '';
    if (text) {
      var caption = document.createElement('p');
      caption.className = 'cap'; caption.textContent = text;
      frame.appendChild(caption);
    }
    opener = node;
    lightbox.classList.add('open');
    lightbox.querySelector('.close').focus();
  }
  function shut() {
    if (!lightbox.classList.contains('open')) return;
    lightbox.classList.remove('open');
    if (opener) opener.focus();
  }
  lightbox.addEventListener('click', shut);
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

PLOTLY_SCRIPT = r"""
(function () {
  if (typeof Plotly === 'undefined') return;
  var FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif';
  function css(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  }
  function theme() {
    return { text: css('--text'), muted: css('--text-3'), grid: css('--grid'),
      problem: css('--problem'), caution: css('--caution') };
  }
  function base(t) {
    return { font: { family: FONT, size: 14, color: t.text }, paper_bgcolor: 'rgba(0,0,0,0)',
      plot_bgcolor: 'rgba(0,0,0,0)', hoverlabel: { font: { family: FONT, size: 13 } } };
  }
  var config = { responsive: true, displaylogo: false,
    modeBarButtonsToRemove: ['autoScale2d', 'select2d', 'lasso2d'],
    toImageButtonOptions: { format: 'png', scale: 2 } };
  // Plotly reads its strings as HTML, so & < > are escaped (as MorphoCoverage does).
  function escape(text) {
    return String(text).replace(/[&<>]/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c];
    });
  }
  function merge(a, b) { for (var k in b) a[k] = b[k]; return a; }
  var store = document.getElementById('figure-data');
  var data = store ? JSON.parse(store.textContent) : { names: [], figures: [] };
  var byId = {}, drawn = {};
  data.figures.forEach(function (spec) { byId[spec.id] = spec; });
  function drawCurves(spec, plot, block) {
    var t = theme();
    var traces = spec.curves.map(function (c) {
      var k = spec.conditions[c.condition];
      return { type: 'scatter', mode: 'lines', x: c.x, y: c.y, name: escape(c.name),
        line: { color: k.colour, width: 1.6, dash: c.dash ? 'dash' : 'solid', shape: 'hv' },
        hovertemplate: '<b>' + escape(k.name) + '</b> · ' + escape(c.name) +
          (c.dash ? ' (the dimmest or the brightest repeat)' : '') +
          '<br>%{x}: %{y:.3f}<extra></extra>' };
    });
    var layout = merge(base(t), {
      height: 400, margin: { l: 70, r: 16, t: 20, b: 60 }, hovermode: 'closest',
      showlegend: false,
      xaxis: { title: { text: escape(spec.xlabel) }, gridcolor: t.grid, zeroline: false },
      yaxis: { title: { text: 'share of pixels at or below' }, range: [0, 1],
        gridcolor: t.grid, zeroline: false }
    });
    Plotly.react(plot, traces, layout, config);
    drawn[block.dataset.spec] = block;
  }
  function draw(block) {
    var spec = byId[block.dataset.spec], plot = block.querySelector('.pl-plot');
    if (!spec || !plot) return;
    if (spec.kind === 'curves') return drawCurves(spec, plot, block);
    var t = theme(), traces = [], p = spec.points, flagged = { x: [], y: [], text: [] };
    spec.conditions.forEach(function (c, ci) {
      var x = [], y = [], text = [], symbol = [];
      p.cluster.forEach(function (k, i) {
        var label = escape(data.names[p.name[i]]) + (p.note[i] ? '<br>' + escape(p.note[i]) : '');
        if (p.flag[i]) { flagged.x.push(p.x[i]); flagged.y.push(p.y[i]); flagged.text.push(label); }
        if (spec.clusters[k].condition !== ci) return;
        x.push(p.x[i]); y.push(p.y[i]); text.push(label);
        symbol.push(p.block && p.block[i] ? 'square' : 'circle');
      });
      traces.push({ type: 'scatter', mode: 'markers', x: x, y: y, text: text, name: c.name,
        marker: { color: c.colour, size: 7, opacity: 0.6, symbol: symbol },
        hovertemplate: '<b>' + escape(c.name) + '</b> · %{text}<br>' + escape(spec.ylabel) +
          ' %{y}<extra></extra>' });
    });
    if (flagged.x.length) {
      traces.push({ type: 'scatter', mode: 'markers', x: flagged.x, y: flagged.y,
        text: flagged.text, name: 'named by a warning', marker: { symbol: 'circle-open',
          size: 13, line: { width: 2.5, color: t.problem } },
        hovertemplate: '%{text}<extra>named by a warning</extra>' });
    }
    var xs = spec.clusters.map(function (k) { return k.x; });
    // The names of the repeats: slanted where they do not fit side by side, and long ones cut.
    var names = spec.clusters.map(function (k) {
      var name = k.repeat.length > 28 ? k.repeat.slice(0, 27) + '…' : k.repeat;
      return name + (k.marked ? ' ⚠' : '');
    });
    var longest = Math.max.apply(null, names.map(function (n) { return n.length; }));
    var room = (plot.clientWidth - 86) /
      (Math.max.apply(null, xs) - Math.min.apply(null, xs) + 1.4);
    var slant = longest * 7 + 6 > room;
    var layout = merge(base(t), {
      height: 420,
      margin: { l: 70, r: slant ? 5 * longest : 16, t: slant ? 30 + 4.7 * longest : 40, b: 80 },
      hovermode: 'closest', showlegend: false, dragmode: 'zoom',
      xaxis: { tickvals: spec.conditions.map(function (c) { return c.centre; }),
        ticktext: spec.conditions.map(function (c) { return escape(c.name); }),
        tickangle: spec.conditions.length > 5 ? -30 : 0, showgrid: false, zeroline: false,
        automargin: true,
        range: [Math.min.apply(null, xs) - 0.7, Math.max.apply(null, xs) + 0.7] },
      yaxis: { title: { text: escape(spec.ylabel) }, gridcolor: t.grid, zeroline: false,
        type: spec.log ? 'log' : 'linear' },
      annotations: spec.clusters.map(function (k, i) {
        return { x: k.x, y: 1, yref: 'paper', yanchor: 'bottom', showarrow: false,
          xanchor: slant ? 'left' : 'center', textangle: slant ? -40 : 0, text: escape(names[i]),
          font: { size: 12, color: k.marked ? t.caution : t.muted } };
      })
    });
    Plotly.react(plot, traces, layout, config);
    drawn[block.dataset.spec] = block;
  }
  document.querySelectorAll('.figure-block[data-spec]').forEach(function (block) {
    ['PNG', 'SVG'].forEach(function (format) {
      window.mbSaver(block.querySelector('.figure-legend'), format, 'Save this plot',
        function () {
          Plotly.downloadImage(block.querySelector('.pl-plot'),
            { format: format.toLowerCase(), scale: 2, filename: block.dataset.spec });
        });
    });
  });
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

__all__ = ["PLOTLY_SCRIPT", "SCRIPT"]
