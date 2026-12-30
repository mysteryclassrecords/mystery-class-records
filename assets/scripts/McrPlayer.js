(function () {
  const players = document.querySelectorAll('.mcr-player');

  function setupTrack(track) {
    const pixelsPerSecond = 36;
    const title = document.createElement('span');
    title.textContent = track.textContent;
    track.replaceChildren(title);

    // Repeat the title visually without reading it twice to screen readers.
    const repeat = title.cloneNode(true);
    repeat.setAttribute('aria-hidden', 'true');

    const observer = new ResizeObserver(() => {
      const width = title.getBoundingClientRect().width;
      const overflows = width > track.getBoundingClientRect().width;
      track.classList.toggle('is-scrolling', overflows);
      if (overflows) {
        if (!repeat.isConnected) track.append(repeat);
        const distance = width + parseFloat(getComputedStyle(track).columnGap);
        track.style.setProperty('--scroll-duration', `${distance / pixelsPerSecond}s`);
      } else {
        repeat.remove();
      }
    });

    observer.observe(track);
    observer.observe(title);
  }

  const tracks = document.querySelectorAll('.mcr-player__audio');

  players.forEach(player => {
    const audio = player.querySelector('.mcr-player__audio');
    const btn = player.querySelector('.mcr-player__btn');
    const label = player.querySelector('.mcr-player__label');
    setupTrack(player.querySelector('.mcr-player__track'));
    audio.src = player.dataset.src;

    function updateControls() {
      const playing = !audio.paused && !audio.ended;
      player.classList.toggle('is-playing', playing);
      btn.setAttribute('aria-label', playing ? 'Pause' : 'Play');
      label.setAttribute('aria-pressed', String(playing));
    }

    function togglePlayback() {
      if (!audio.paused) {
        audio.pause();
        return;
      }

      tracks.forEach(track => {
        if (track !== audio) track.pause();
      });
      audio.play().catch(error => {
        updateControls();
        if (error.name !== 'AbortError') console.warn('Playback failed:', error);
      });
    }

    btn.addEventListener('click', togglePlayback);
    label.addEventListener('click', togglePlayback);
    audio.addEventListener('play', updateControls);
    audio.addEventListener('pause', updateControls);
    audio.addEventListener('ended', updateControls);
    updateControls();
  });
})();
