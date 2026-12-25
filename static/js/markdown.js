// معاينة ماركداون مباشرة أثناء الكتابة: نفس قواعد الخادم (utils.render_markdown)
// لكنها تعمل في المتصفح أثناء التحرير لتظهر النتيجة فوراً.
(function () {
  var source = document.querySelector('[data-md-source]');
  if (!source) return;
  var preview = document.getElementById(source.getAttribute('data-md-source'));
  if (!preview) return;

  function esc(s) {
    return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;');
  }

  function inline(text) {
    var codes = [];
    text = text.replace(/`([^`]+)`/g, function (m, c) {
      codes.push('<code>' + c + '</code>');
      return '\x00' + (codes.length - 1) + '\x00';
    });
    text = text.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+|mailto:[^\s)]+)\)/g,
      '<a href="$2" target="_blank" rel="noopener">$1</a>');
    text = text.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    text = text.replace(/__([^_]+)__/g, '<strong>$1</strong>');
    text = text.replace(/(?<!\*)\*([^*\n]+)\*(?!\*)/g, '<em>$1</em>');
    text = text.replace(/~~([^~]+)~~/g, '<del>$1</del>');
    codes.forEach(function (c, i) { text = text.replace('\x00' + i + '\x00', c); });
    return text;
  }

  function render(md) {
    if (!md.trim()) return '';
    var lines = esc(md).split('\n');
    var out = [], para = [], items = [], ordered = false, inCode = false, codeBuf = [];
    function flushPara() {
      if (para.length) { out.push('<p>' + inline(para.join('<br>')) + '</p>'); para = []; }
    }
    function flushList() {
      if (items.length) {
        var tag = ordered ? 'ol' : 'ul';
        out.push('<' + tag + '>' + items.map(function (i) {
          return '<li>' + inline(i) + '</li>';
        }).join('') + '</' + tag + '>');
        items = [];
      }
    }
    lines.forEach(function (line) {
      var s = line.trim();
      if (inCode) {
        if (s.indexOf('```') === 0) {
          out.push('<pre><code>' + codeBuf.join('\n') + '</code></pre>');
          codeBuf = []; inCode = false;
        } else { codeBuf.push(line); }
        return;
      }
      if (s.indexOf('```') === 0) { flushPara(); flushList(); inCode = true; return; }
      var h = s.match(/^(#{1,6})\s+(.*)$/);
      if (h) {
        flushPara(); flushList();
        var lvl = Math.min(h[1].length, 6);
        out.push('<h' + lvl + '>' + inline(h[2]) + '</h' + lvl + '>');
        return;
      }
      if (/^(-{3,}|\*{3,}|_{3,})$/.test(s)) { flushPara(); flushList(); out.push('<hr>'); return; }
      if (s.indexOf('&gt;') === 0) {
        flushPara(); flushList();
        out.push('<blockquote>' + inline(s.slice(4).trim()) + '</blockquote>');
        return;
      }
      var ul = s.match(/^[-*+]\s+(.*)$/);
      if (ul) {
        flushPara();
        if (ordered && items.length) flushList();
        ordered = false; items.push(ul[1]); return;
      }
      var ol = s.match(/^\d+[.)]\s+(.*)$/);
      if (ol) {
        flushPara();
        if (items.length && !ordered) flushList();
        ordered = true; items.push(ol[1]); return;
      }
      if (!s) { flushPara(); flushList(); return; }
      flushList();
      para.push(s);
    });
    if (inCode) out.push('<pre><code>' + codeBuf.join('\n') + '</code></pre>');
    flushPara(); flushList();
    return out.join('\n');
  }

  function update() { preview.innerHTML = render(source.value); }
  source.addEventListener('input', update);
  update();
})();
