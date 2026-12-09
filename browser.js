const app = document.querySelector('#app');
const narrator = document.querySelector('#narrator');
const soundButton = document.querySelector('#sound');
const announcement = document.querySelector('#announcement');
const loadError = document.querySelector('#load-error');

const soundPreferenceKey = 'little-learning-club-sound';
let sound = true;
let promptAudio = app.dataset.promptAudio;
let pendingView;

try {
  sound = localStorage.getItem(soundPreferenceKey) !== 'off';
} catch {
  // Playback still works when the browser blocks storage.
}

function stopSpeech() {
  narrator.pause();
  if (narrator.readyState > 0) narrator.currentTime = 0;
}

function speak(clip) {
  stopSpeech();
  if (!sound || !clip) return;

  const source = new URL(clip, document.baseURI).href;
  if (narrator.src !== source || narrator.error) narrator.src = source;
  narrator.play().catch(error => {
    if (error.name !== 'AbortError' && error.name !== 'NotAllowedError') {
      console.warn('Unable to play narration:', error);
    }
  });
}

function updateSoundButton() {
  soundButton.setAttribute('aria-pressed', String(sound));
  soundButton.firstElementChild.textContent = sound ? '🔊' : '🔇';
  soundButton.lastElementChild.textContent = sound ? 'Sound on' : 'Sound off';
}

function setSound(enabled) {
  sound = enabled;
  updateSoundButton();
  try {
    localStorage.setItem(soundPreferenceKey, sound ? 'on' : 'off');
  } catch {
    // Keep the preference for the current page.
  }
}

function focusView(selector) {
  app.querySelector(selector)?.focus({preventScroll: selector === 'h1'});
  if (selector === 'h1') window.scrollTo(0, 0);
}

async function showView(path) {
  pendingView?.abort();
  const request = new AbortController();
  pendingView = request;
  loadError.hidden = true;
  stopSpeech();

  try {
    const response = await fetch(`api/view/${path}`, {signal: request.signal});
    if (!response.ok) throw new Error(`View request failed (${response.status})`);
    const view = await response.json();
    if (request.signal.aborted) return;

    app.innerHTML = view.html;
    promptAudio = view.prompt_audio;
    focusView(view.focus);
    announcement.textContent = view.feedback;
    speak(view.audio);
  } catch (error) {
    if (request.signal.aborted) return;
    loadError.textContent = 'We couldn’t open that activity. Please try again.';
    loadError.hidden = false;
    console.warn('Unable to load Little Learning Club view:', error);
  } finally {
    if (pendingView === request) pendingView = undefined;
  }
}

document.querySelector('#home').addEventListener('click', () => showView('home'));
soundButton.addEventListener('click', () => {
  setSound(!sound);
  speak(promptAudio);
});

app.addEventListener('click', event => {
  const button = event.target.closest('button');
  if (button?.dataset.view) {
    showView(button.dataset.view);
  } else if (button?.classList.contains('listen')) {
    if (!sound) setSound(true);
    speak(promptAudio);
  }
});

updateSoundButton();
focusView('h1');

if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('sw.js').catch(error => {
    console.warn('Little Learning Club could not set up offline access.', error);
  });
}
