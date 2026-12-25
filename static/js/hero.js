// خلفية الصفحة الرئيسية: صور متبدلة كل 5 ثوانٍ، زر تغيير الصورة، وتبديل إلى فيديو الخلفية.
// نصوص الزر تأتي من القاموس عبر data-video-label / data-stop-label في القالب.
(function () {
  var bgA = document.getElementById('heroBgA');
  var bgB = document.getElementById('heroBgB');
  if (!bgA || !bgB) return;

  var images = ['/static/images/hero1.svg', '/static/images/hero2.svg',
                '/static/images/hero3.svg', '/static/images/hero4.svg'];
  var layers = [bgA, bgB];
  var activeLayer = 0;
  var index = 0;
  var video = document.getElementById('heroVideo');
  var videoBtn = document.getElementById('heroVideoBtn');
  var videoOn = false;

  images.forEach(function (src) { var im = new Image(); im.src = src; });

  var indicators = document.getElementById('heroIndicators');
  var dots = [];
  if (indicators) {
    images.forEach(function (_, i) {
      var d = document.createElement('button');
      d.type = 'button';
      d.className = 'hero-dot' + (i === 0 ? ' active' : '');
      d.setAttribute('aria-label', 'Background ' + (i + 1));
      d.addEventListener('click', function () { show(i); restartAuto(); });
      indicators.appendChild(d);
      dots.push(d);
    });
  }

  function show(i) {
    index = ((i % images.length) + images.length) % images.length;
    var nextLayer = 1 - activeLayer;
    layers[nextLayer].style.backgroundImage = 'url("' + images[index] + '")';
    layers[nextLayer].classList.add('active');
    layers[activeLayer].classList.remove('active');
    activeLayer = nextLayer;
    dots.forEach(function (d, di) { d.classList.toggle('active', di === index); });
  }

  bgA.style.backgroundImage = 'url("' + images[0] + '")';

  var timer = null;
  function restartAuto() {
    if (timer) clearInterval(timer);
    timer = setInterval(function () { if (!videoOn) show(index + 1); }, 5000);
  }
  restartAuto();

  var changeBtn = document.getElementById('heroChangeBtn');
  if (changeBtn) {
    changeBtn.addEventListener('click', function () {
      if (videoOn && videoBtn) videoBtn.click();
      show(index + 1);
      restartAuto();
    });
  }

  var fsBtn = document.getElementById('heroFullscreenBtn');
  if (fsBtn) {
    var fullLabel = fsBtn.getAttribute('data-full-label') || 'Fullscreen';
    var stopFullLabel = fsBtn.getAttribute('data-stop-full-label') || 'Exit Fullscreen';
    function syncFsLabel() {
      var isFull = !!document.fullscreenElement;
      fsBtn.innerHTML = (isFull ? '&#9974; ' + stopFullLabel : '&#9974; ' + fullLabel);
    }
    fsBtn.addEventListener('click', function () {
      if (document.fullscreenElement) {
        document.exitFullscreen().catch(function () { /* تجاهل */ });
      } else {
        var target = document.documentElement;
        if (target.requestFullscreen) {
          target.requestFullscreen().catch(function () { /* بعض المتصفحات ترفض دون تفاعل */ });
        }
      }
    });
    document.addEventListener('fullscreenchange', syncFsLabel);
    syncFsLabel();
  }

  if (video && videoBtn) {
    var videoLabel = videoBtn.getAttribute('data-video-label') || 'Background Video';
    var stopLabel = videoBtn.getAttribute('data-stop-label') || 'Stop Video';
    videoBtn.addEventListener('click', function () {
      videoOn = !videoOn;
      video.classList.toggle('active', videoOn);
      if (videoOn) {
        video.play().catch(function () { /* الضغطة تفاعل مستخدم عادة */ });
        videoBtn.innerHTML = '&#9632; ' + stopLabel;
      } else {
        video.pause();
        videoBtn.innerHTML = '&#9654; ' + videoLabel;
      }
    });
  }
})();
