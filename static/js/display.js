// الشاشة الثانية: تعرض الصور بالتناوب كل 10 ثوانٍ أو الفيديو المختار،
// وتتحدث مباشرة (كل 3 ثوانٍ) عندما يغير المدرب الترتيب أو يضيف/يحذف من النافذة الرئيسية.
(function () {
  var stage = document.getElementById('displayStage');
  var img = document.getElementById('displayImg');
  var video = document.getElementById('displayVideo');
  var empty = document.getElementById('displayEmpty');
  var hint = document.getElementById('displaySoundHint');
  var fsBtn = document.getElementById('displayFsBtn');
  if (!stage || !img || !video) return;

  var state = {
    mode: 'images', images: [], idx: 0, seconds: 10,
    videoUrl: null, timer: null, dataKey: '', videoActive: false,
  };

  function showEmpty() {
    stopTimer();
    state.videoActive = false;
    video.pause();
    video.classList.remove('active');
    img.classList.remove('active');
    empty.style.display = 'flex';
    hint.classList.add('hidden');
  }

  function stopTimer() {
    if (state.timer) { clearInterval(state.timer); state.timer = null; }
  }

  function showSlide(i) {
    if (!state.images.length) return;
    state.idx = ((i % state.images.length) + state.images.length) % state.images.length;
    img.classList.add('fade-out');
    var target = state.images[state.idx];
    var pre = new Image();
    pre.onload = function () {
      img.src = target.url;
      img.classList.remove('fade-out');
      img.classList.add('active');
    };
    pre.onerror = function () { img.classList.remove('fade-out'); };
    pre.src = target.url;
  }

  function startSlideshow() {
    stopTimer();
    if (!state.images.length) return;
    state.timer = setInterval(function () { showSlide(state.idx + 1); }, state.seconds * 1000);
  }

  function applyVideoData(v) {
    empty.style.display = 'none';
    img.classList.remove('active');
    if (state.videoUrl !== v.url) {
      video.src = v.url;
      state.videoUrl = v.url;
      video.load();
    }
    video.classList.add('active');
    state.videoActive = true;
    stopTimer();
    // محاولة تشغيل مع الصوت؛ إن منعه المتصفح نشغّله صامتاً ونُظهر تلميحاً
    video.muted = false;
    var p = video.play();
    if (p && p.catch) {
      p.catch(function () {
        video.muted = true;
        video.play().catch(function () { /* بانتظار تفاعل المستخدم */ });
        hint.classList.remove('hidden');
      });
    }
    if (!video.paused) hint.classList.add('hidden');
  }

  function applyImagesData(list) {
    empty.style.display = 'none';
    state.videoActive = false;
    video.pause();
    video.classList.remove('active');
    hint.classList.add('hidden');
    state.images = list;
    list.slice(0, 4).forEach(function (it) { var im = new Image(); im.src = it.url; });
    if (state.idx >= list.length) state.idx = 0;
    showSlide(state.idx);
    startSlideshow();
  }

  function apply(data) {
    if (!data) return;
    state.mode = data.mode || 'images';
    state.seconds = data.seconds || 10;
    var newKey = state.mode + '|' + (data.video ? data.video.url : '') + '|' +
                 (data.images || []).map(function (i) { return i.id; }).join(',');
    var changed = newKey !== state.dataKey;
    state.dataKey = newKey;

    if (state.mode === 'video' && data.video) {
      if (changed || !state.videoActive) applyVideoData(data.video);
    } else if (data.images && data.images.length) {
      if (changed) applyImagesData(data.images);
      else if (state.videoActive || !img.classList.contains('active')) applyImagesData(data.images);
      else state.images = data.images;
    } else {
      showEmpty();
    }
  }

  function load() {
    fetch('/display/data', { credentials: 'same-origin' })
      .then(function (r) { return r.json(); })
      .then(apply)
      .catch(function () { /* يُعاد المحاولة تلقائياً */ });
  }

  stage.addEventListener('click', function () {
    if (state.videoActive) {
      video.muted = !video.muted;
      hint.classList.toggle('hidden', !video.muted);
      if (!video.muted) video.play().catch(function () { /* تجاهل */ });
    } else if (state.images.length) {
      showSlide(state.idx + 1);
      startSlideshow();
    }
  });

  if (fsBtn) {
    fsBtn.addEventListener('click', function (e) {
      e.stopPropagation();
      if (document.fullscreenElement) {
        document.exitFullscreen().catch(function () { /* تجاهل */ });
      } else if (document.documentElement.requestFullscreen) {
        document.documentElement.requestFullscreen().catch(function () { /* تجاهل */ });
      }
    });
  }

  load();
  setInterval(load, 3000);
})();
