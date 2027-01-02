"""The HTML report's script that saves and enlarges its pictures, plots and tables.

The same small links everywhere: PDF, PNG and, for a plot, SVG and Data (CSV); Data (CSV) under a
table. The pictures of one figure block are saved as one figure, with their titles. Files are made
in the browser from what the page shows, in its light colours whatever the page's own, so the page
needs no connection and nothing leaves it. A picture is saved with its scale bar, channel and
numbers; a PDF holds one picture of the figure (the SVG is the drawing itself).
"""

from __future__ import annotations

SAVE_SCRIPT = r"""
(function () {
  function save(name, content, type) {
    var url = typeof content === 'string' && content.indexOf('data:') === 0 ? content :
      URL.createObjectURL(new Blob([content], { type: type }));
    var link = document.createElement('a');
    link.download = name; link.href = url; link.click();
    if (url !== content) setTimeout(function () { URL.revokeObjectURL(url); }, 10000);
  }
  function button(place, label, title, run) {
    var made = document.createElement('button');
    made.type = 'button'; made.className = 'dl'; made.textContent = label; made.title = title;
    made.addEventListener('click', run);
    place.append(made, ' ');
  }
  function plain(text) { return text.replace(/[^\w-]+/g, '_').slice(0, 120) || 'figure'; }
  // Every file of the page has a name of its own.
  var used = {};
  function own(name) {
    used[name] = (used[name] || 0) + 1;
    return used[name] > 1 ? own(name + '-' + used[name]) : name;
  }
  // What a table is about: the heading before it, or the line that opens it.
  function heading(node) {
    for (var at = node; at; at = at.previousElementSibling) {
      if (/^H\d$/.test(at.tagName)) return at.textContent;
    }
    var fold = node.closest('details');
    return fold && fold.closest('.card') ? fold.querySelector('summary').textContent : '';
  }
  // Run something with the page in its light colours, and put its own back.
  function light(run) {
    var root = document.documentElement, own = root.getAttribute('data-theme');
    root.setAttribute('data-theme', 'light');
    try { return run(); } finally {
      if (own) root.setAttribute('data-theme', own); else root.removeAttribute('data-theme');
    }
  }
  // An SVG plot as a file of its own: its style written into it.
  function vector(svg) {
    return light(function () {
      var copy = svg.cloneNode(true), box = svg.viewBox.baseVal;
      var from = svg.querySelectorAll('*'), to = copy.querySelectorAll('*');
      ['fill', 'stroke', 'stroke-width', 'stroke-dasharray', 'font-size', 'font-weight',
        'font-family', 'text-anchor'].forEach(function (name) {
        from.forEach(function (node, i) {
          to[i].style.setProperty(name, getComputedStyle(node).getPropertyValue(name));
        });
      });
      var back = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
      back.setAttribute('width', box.width); back.setAttribute('height', box.height);
      back.setAttribute('fill', '#ffffff');
      copy.insertBefore(back, copy.firstChild);
      copy.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
      copy.setAttribute('width', box.width); copy.setAttribute('height', box.height);
      return Promise.resolve(new XMLSerializer().serializeToString(copy));
    });
  }
  function drawing(block) {
    var svg = block.querySelector('.plot svg');
    return svg ? vector(svg) : light(function () { return window.mbPlot(block, 'svg'); });
  }
  function canvas(width, height) {
    var made = document.createElement('canvas');
    made.width = Math.round(width); made.height = Math.round(height);
    var pen = made.getContext('2d');
    pen.fillStyle = '#ffffff'; pen.fillRect(0, 0, made.width, made.height);
    return made;
  }
  function pixels(block) {
    var svg = block.querySelector('.plot svg');
    var source = svg ? vector(svg).then(function (text) {
      return 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(text);
    }) : light(function () { return window.mbPlot(block, 'png'); });
    return source.then(function (url) {
      return new Promise(function (done) {
        var image = new Image();
        image.onload = function () {
          var times = svg ? 3 : 1, made = canvas(image.width * times, image.height * times);
          made.getContext('2d').drawImage(image, 0, 0, made.width, made.height);
          done(made);
        };
        image.src = url;
      });
    });
  }
  // A picture with the words over it, as on the page.
  function picture(view) {
    var image = view.querySelector('img') || view;
    var times = Math.max(1, Math.ceil(900 / image.naturalWidth));
    var made = canvas(image.naturalWidth * times, image.naturalHeight * times);
    var pen = made.getContext('2d'), size = view.getBoundingClientRect();
    var k = made.width / size.width;
    pen.drawImage(image, 0, 0, made.width, made.height);
    view.querySelectorAll('polygon').forEach(function (edge) {
      pen.strokeStyle = '#ffd23f'; pen.lineWidth = 2 * k; pen.beginPath();
      Array.from(edge.points).forEach(function (at) {
        pen.lineTo(at.x / 100 * made.width, at.y / 100 * made.height);
      });
      pen.closePath(); pen.stroke();
    });
    view.querySelectorAll('.channel, .scale, .number').forEach(function (label) {
      var at = label.getBoundingClientRect(), bar = label.className === 'scale';
      var x = (at.left - size.left) * k, y = (at.top - size.top) * k;
      var wide = at.width * k, high = at.height * k;
      if (bar) {  // white with a dark edge: seen on a dark and on a bright image
        pen.fillStyle = '#000000';
        pen.fillRect(x - 1.5 * k, y - 1.5 * k, wide + 3 * k, 7 * k);
      }
      pen.fillStyle = bar ? '#ffffff' : 'rgba(0, 0, 0, .65)';
      pen.fillRect(x, y, wide, bar ? 4 * k : high);
      pen.fillStyle = '#ffffff'; pen.textBaseline = 'middle';
      pen.font = '600 ' + 12.5 * k + 'px system-ui, sans-serif';
      pen.textAlign = bar ? 'right' : 'center';
      var to = [label.textContent, bar ? x + wide : x + wide / 2,
        y + high / 2 + (bar ? 3 * k : 0), bar ? made.width / 2 : wide];
      if (bar) {
        pen.strokeStyle = '#000000'; pen.lineWidth = 3.5 * k; pen.lineJoin = 'round';
        pen.strokeText.apply(pen, to);
      }
      pen.fillText.apply(pen, to);
    });
    return made;
  }
  // The pictures of a figure as one: up to four in a row, each under its title.
  function sheet(block) {
    var shown = Array.from(block.querySelectorAll('figure img'));
    return Promise.all(shown.map(function (image) {
      image.loading = 'eager';
      return image.decode();
    })).then(function () {
      var tiles = shown.map(function (image) { return picture(image.closest('.view')); });
      var across = Math.ceil(tiles.length / Math.ceil(tiles.length / 4));
      var wide = Math.max.apply(null, tiles.map(function (t) { return t.width; }));
      var gap = wide / 30, head = wide / 11, high = Math.max.apply(null, tiles.map(function (t) {
        return t.height * wide / t.width;
      }));
      var rows = Math.ceil(tiles.length / across);
      var made = canvas(across * (wide + gap) - gap, rows * (high + head + gap) - gap);
      var pen = made.getContext('2d');
      pen.fillStyle = '#000000'; pen.textBaseline = 'middle';
      pen.font = '600 ' + wide / 20 + 'px system-ui, sans-serif';
      tiles.forEach(function (tile, i) {
        var x = i % across * (wide + gap), y = Math.floor(i / across) * (high + head + gap);
        var title = shown[i].closest('figure').querySelector('figcaption strong').textContent;
        pen.fillText(title, x, y + head / 2, wide);
        pen.drawImage(tile, x, y + head, wide, tile.height * wide / tile.width);
      });
      return made;
    });
  }
  // A PDF of one page that holds one picture, `wide` points wide (72 in an inch).
  function pdf(made, wide) {
    var jpeg = atob(made.toDataURL('image/jpeg', 0.95).split(',')[1]);
    var high = Math.round(wide * made.height / made.width);
    var place = 'q ' + wide + ' 0 0 ' + high + ' 0 0 cm /I Do Q';
    var parts = ['<< /Type /Catalog /Pages 2 0 R >>',
      '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
      '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ' + wide + ' ' + high +
        '] /Resources << /XObject << /I 5 0 R >> >> /Contents 4 0 R >>',
      '<< /Length ' + place.length + ' >>\nstream\n' + place + '\nendstream',
      '<< /Type /XObject /Subtype /Image /Width ' + made.width + ' /Height ' + made.height +
        ' /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ' + jpeg.length +
        ' >>\nstream\n' + jpeg + '\nendstream'];
    var text = '%PDF-1.4\n', starts = [];
    parts.forEach(function (part, i) {
      starts.push(text.length);
      text += (i + 1) + ' 0 obj\n' + part + '\nendobj\n';
    });
    var table = text.length;
    text += 'xref\n0 6\n0000000000 65535 f \n' + starts.map(function (at) {
      return String(at).padStart(10, '0') + ' 00000 n \n';
    }).join('') + 'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n' + table + '\n%%EOF\n';
    return Uint8Array.from(text, function (c) { return c.charCodeAt(0); });
  }
  // A picture is 169 mm wide. A plot has 0.2 mm for each pixel: 900 are the 180 mm of two columns
  // of a journal, and its smallest letters (11.5 pixels) are 6.5 points high.
  function both(place, name, made, plot) {
    var how = plot ? 'Save as PDF: letters of 6 points or more, up to 180 mm wide (two columns); ' +
      'a plot with many repeats is wider' : 'Save as PDF, 169 mm wide';
    button(place, 'PDF', how, function () {
      made().then(function (c) {
        var wide = plot ? Math.round(c.width / 3 * 0.567) : 480;
        save(name + '.pdf', pdf(c, wide), 'application/pdf');
      });
    });
    button(place, 'PNG', 'Save as PNG', function () {
      made().then(function (c) { save(name + '.png', c.toDataURL('image/png')); });
    });
  }
  // Data: the cells of a table, or what the page says a plot draws.
  function cell(text) { return /[",\n]/.test(text) ? '"' + text.replace(/"/g, '""') + '"' : text; }
  function lines(rows) {
    return rows.map(function (row) { return row.map(cell).join(','); }).join('\n') + '\n';
  }
  function values(table) {
    return lines(Array.from(table.rows).map(function (row) {
      return Array.from(row.cells).map(function (c) {
        var text = c.textContent.trim();
        var number = c.className === 'num' || /^\d{1,3}(,\d{3})+$/.test(text);
        return number ? text.replace(/(\d),(?=\d{3})/g, '$1') : text;
      });
    }));
  }
  function csv(place, name, content) {
    button(place, 'Data (CSV)', 'Save the values as a table', function () {
      save(name + '.csv', '\ufeff' + content(), 'text/csv');
    });
  }
  function part(table) { return table.dataset.part ? '-first-' + table.dataset.part : ''; }
  document.querySelectorAll('.figure-block').forEach(function (block) {
    var place = block.querySelector('.tools'), table = document.getElementById(block.dataset.table);
    var title = block.querySelector('.legend > summary > span');  // names the figure
    var name = own(plain(title ? title.textContent.slice(2) : 'plot'));
    if (block.dataset.spec && !window.Plotly) return;
    var pictures = block.querySelector('figure img');
    both(place, name, function () { return pictures ? sheet(block) : pixels(block); }, !pictures);
    if (!pictures) button(place, 'SVG', 'Save as SVG: a drawing to edit', function () {
      drawing(block).then(function (text) { save(name + '.svg', text, 'image/svg+xml'); });
    });
    if (block.dataset.spec) csv(place, name, function () { return lines(window.mbData(block)); });
    else if (block.dataset.csv) csv(place, name, function () { return block.dataset.csv + '\n'; });
    else if (table) csv(place, name + part(table), function () { return values(table); });
    button(place, 'Enlarge', 'Show the figure larger', function () {
      if (!pictures) { window.mbEnlarge(block); return; }
      sheet(block).then(function (made) {
        var image = new Image();
        image.onload = function () { window.mbEnlarge(block, image); };
        image.src = made.toDataURL('image/jpeg', 0.95);
      });
    });
  });
  document.querySelectorAll('figure').forEach(function (figure) {
    var image = figure.querySelector('img'), caption = figure.querySelector('figcaption');
    if (!image || !caption || figure.closest('.figure-block')) return;  // saved as one
    var place = document.createElement('span');
    place.className = 'tools'; caption.append(place);
    both(place, own(plain(image.alt)), function () {
      image.loading = 'eager';
      return image.decode().then(function () {
        return picture(figure.querySelector('.view') || image);
      });
    });
  });
  document.querySelectorAll('.saved').forEach(function (place) {
    var name = own(plain(place.textContent));
    csv(place, name, function () { return place.dataset.csv + '\n'; });
  });
  document.querySelectorAll('.table-wrap').forEach(function (wrap) {
    var next = wrap.nextElementSibling, table = wrap.querySelector('table');
    if (next && next.querySelector('a.dl')) return;
    var place = document.createElement('p'), card = wrap.closest('.card');
    place.className = 'tools'; wrap.after(place);
    var about = table.id || (card ? card.id + '-' + heading(wrap) : 'table');
    var name = own(plain(about) + part(table));
    csv(place, name, function () { return values(table); });
  });
})();
"""

__all__ = ["SAVE_SCRIPT"]
