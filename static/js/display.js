// الشاشة الثانية: وضعان للعرض يتحكم بهما المدرب من الصفحة الرئيسية،
// وتتحدث مباشرة (كل 3 ثوانٍ) عندما يغيّر الترتيب أو يضيف/يحذف ملفات:
//   - الصور: تتبدل كل 10 ثوانٍ بالترتيب المختار.
//   - الفيديو: يُشغَّل كاملاً حتى نهايته (لا يُتخطى أبداً بالوقت)،
//     ثم ينتقل تلقائياً إلى الفيديو الذي بعده في قائمة التشغيل.
(function () {
  var stage = document.getElementById('displayStage');
  var img = document.getElementById('displayImg');
  var video = document.getElementById('displayVideo');
  var empty = document.getElementById('displayEmpty');
  var hint = document.getElementById('displaySoundHint');
  var fsBtn = document.getElementById('displayFsBtn');
  if (!stage || !img || !video) return;

  var S = {
    mode: 'images',
    images: [],          // قائمة الصور مرتبة
    videos: [],          // قائمة تشغيل الفيديوهات مرتبة
    seconds: 10,         // مدة بقاء كل صورة (ثوانٍ) — من الخادم
    imgIndex: 0,
    videoIndex: 0,
    currentVideoId: null,
    soundOn: false,      // هل فعّل المستخدم الصوت بالضغط؟
    timer: null,         // مؤقت تبديل الصور فقط (لا يمسّ الفيديو)
    dataKey: '',
    showingVideo: false,
  };

  function stopImageTimer() {
    if (S.timer) { clearInterval(S.timer); S.timer = null; }
  }

  function showEmpty() {
    stopImageTimer();
    S.showingVideo = false;
    video.pause();
    video.classList.remove('active');
    img.classList.remove('active');
    empty.style.display = 'flex';
    hint.classList.add('hidden');
  }

  // ---------- الصور ----------
  function showSlide(i) {
    if (!S.images.length) return;
    S.imgIndex = ((i % S.images.length) + S.images.length) % S.images.length;
    var target = S.images[S.imgIndex];
    var pre = new Image();
    pre.onload = function () {
      img.src = target.url;
      img.classList.add('active');
    };
    pre.onerror = function () { /* صورة مكسورة: نتخطاها في الدورة التالية */ };
    pre.src = target.url;
  }

  function startSlideshow() {
    stopImageTimer();
    if (!S.images.length) return;
    S.timer = setInterval(function () { showSlide(S.imgIndex + 1); }, S.seconds * 1000);
  }

  function applyImages(list) {
    empty.style.display = 'none';
    S.showingVideo = false;
    video.pause();
    video.classList.remove('active');
    hint.classList.add('hidden');
    S.images = list;
    list.slice(0, 4).forEach(function (it) { var im = new Image(); im.src = it.url; });
    if (S.imgIndex >= list.length) S.imgIndex = 0;
    showSlide(S.imgIndex);
    startSlideshow();
  }

  // ---------- الفيديو: تشغيل كامل ثم التالي ----------
  function playVideoAt(index) {
    if (!S.videos.length) { showEmpty(); return; }
    S.videoIndex = ((index % S.videos.length) + S.videos.length) % S.videos.length;
    var current = S.videos[S.videoIndex];
    S.currentVideoId = current.id;
    S.showingVideo = true;
    stopImageTimer();
    empty.style.display = 'none';
    img.classList.remove('active');

    if (video.dataset.mediaId !== String(current.id)) {
      video.src = current.url;
      video.dataset.mediaId = String(current.id);
      video.load();
    } else {
      video.currentTime = 0;
    }
    video.classList.add('active');

    // نحاول مع الصوت إن كان المستخدم قد فعّله سابقاً، وإلا صامتاً مع تلميح
    video.muted = !S.soundOn;
    var played = video.play();
    if (played && played.catch) {
      played.catch(function () {
        video.muted = true;
        video.play().catch(function () { /* بانتظار تفاعل المستخدم */ });
        hint.classList.remove('hidden');
      });
    }
    updateHint();
  }

  function updateHint() {
    hint.classList.toggle('hidden', !(S.showingVideo && video.muted));
  }

  // عند انتهاء الفيديو الحالي كاملاً: مرّر للفيديو الذي بعده في القائمة
  video.addEventListener('ended', function () {
    if (S.showingVideo && S.videos.length) playVideoAt(S.videoIndex + 1);
  });

  function applyVideos(list, activeId) {
    var hadCurrent = S.videos.some(function (v) { return v.id === S.currentVideoId; });
    S.videos = list;
    // إن بقي الفيديو الحالي موجوداً بعد التحديث نكمل من عنده،
    // وإلا نبدأ من الفيديو المفعَّل من اللوحة، أو الأول في القائمة
    if (!hadCurrent || !S.currentVideoId) {
      var startIdx = list.findIndex(function (v) { return v.id === activeId; });
      S.videoIndex = startIdx >= 0 ? startIdx : 0;
    } else {
      S.videoIndex = list.findIndex(function (v) { return v.id === S.currentVideoId; });
    }
    if (!S.showingVideo || video.dataset.mediaId !== String(S.videos[S.videoIndex].id)) {
      playVideoAt(S.videoIndex);
    }
  }

  // ---------- تطبيق بيانات الخادم ----------
  function apply(data) {
    if (!data) return;
    S.mode = data.mode || 'images';
    S.seconds = data.seconds || 10;
    var images = data.images || [];
    var videos = data.videos || (data.video ? [data.video] : []);
    var activeId = data.video ? data.video.id : null;
    var key = S.mode + '|' + images.map(function (i) { return i.id; }).join(',') + '|' +
              videos.map(function (v) { return v.id; }).join(',') + '|' + activeId;
    var changed = key !== S.dataKey;
    S.dataKey = key;

    if (S.mode === 'video' && videos.length) {
      if (changed || !S.showingVideo) applyVideos(videos, activeId);
    } else if (images.length) {
      if (changed || S.showingVideo) applyImages(images);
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
    if (S.showingVideo) {
      // ضغطة على الشاشة أثناء الفيديو: تشغيل/كتم الصوت فقط، دون تخطي الفيديو
      S.soundOn = !video.muted ? false : true;
      video.muted = !S.soundOn;
      if (S.soundOn) video.play().catch(function () { /* تجاهل */ });
      updateHint();
    } else if (S.images.length) {
      showSlide(S.imgIndex + 1);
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
