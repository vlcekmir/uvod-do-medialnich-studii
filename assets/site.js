/* Zvětšení obrázku po kliknutí (zavře se kliknutím, křížkem nebo klávesou Esc). */
(function () {
  var imgs = document.querySelectorAll('main figure img');
  if (!imgs.length) return;

  var box = document.createElement('div');
  box.className = 'lightbox';
  box.hidden = true;
  box.setAttribute('role', 'dialog');
  box.setAttribute('aria-modal', 'true');
  box.setAttribute('aria-label', 'Zvětšený obrázek');
  box.innerHTML = '<button type="button" class="lb-close" aria-label="Zavřít">×</button>' +
                  '<figure><img alt=""><figcaption></figcaption></figure>';
  document.body.appendChild(box);

  var bigImg = box.querySelector('img');
  var bigCap = box.querySelector('figcaption');
  var closeBtn = box.querySelector('.lb-close');
  var opener = null;

  function open(img) {
    opener = img;
    bigImg.src = img.currentSrc || img.src;
    bigImg.alt = img.alt;
    var cap = img.closest('figure').querySelector('figcaption');
    bigCap.innerHTML = cap ? cap.innerHTML : '';
    bigCap.hidden = !cap;
    box.hidden = false;
    document.documentElement.classList.add('lb-open');
    closeBtn.focus();
  }

  function close() {
    box.hidden = true;
    document.documentElement.classList.remove('lb-open');
    bigImg.removeAttribute('src');
    if (opener) opener.focus();
  }

  imgs.forEach(function (img) {
    img.tabIndex = 0;
    img.setAttribute('role', 'button');
    img.setAttribute('aria-label', (img.alt ? img.alt + ' – ' : '') + 'zvětšit obrázek');
    img.addEventListener('click', function () { open(img); });
    img.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(img); }
    });
  });

  box.addEventListener('click', function (e) {
    if (!e.target.closest('a')) close();
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && !box.hidden) close();
  });
})();
