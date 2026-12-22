// ── Elements ──────────────────────────────────────────────────
const micZone   = document.getElementById('mic-zone');
const micStatus = document.getElementById('mic-status');
const eqInput   = document.getElementById('eq-input');
const eqSubmit  = document.getElementById('eq-submit');
const results   = document.getElementById('results');
const rangeMin  = document.getElementById('range-min');
const rangeMax  = document.getElementById('range-max');
const graphWrap    = document.getElementById('graph-wrap');
const graphPlot    = document.getElementById('graph-plot');
const sonification = document.getElementById('sonification');

// ── Speech synthesis helper ───────────────────────────────────
// onDone (optional) is called when speech finishes.
function speak(text, onDone) {
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    if (onDone) utterance.onend = onDone;
    window.speechSynthesis.speak(utterance);
}

// ── Range display helper ──────────────────────────────────────
function updateRange(description) {
    const match = description.match(
        /approximately\s+([-\d.]+)\s+to\s+([-\d.]+)/i
    );
    if (match) {
        rangeMin.textContent = match[1];
        rangeMax.textContent = match[2];
    }
}

// ── Clear previous result ─────────────────────────────────────
function clearPrevious() {
    // Remove all existing result cards
    results.innerHTML = '';
    // Clear the Plotly graph
    if (plotInitialised) {
        Plotly.purge(graphPlot);
        plotInitialised = false;
        graphWrap.classList.remove('visible');
        micZone.classList.remove('graph-shown');
    }
    // Stop any playing audio
    sonification.pause();
    sonification.src = '';
}

// ── Result card builder ───────────────────────────────────────
function addResultCard(expression, audioUrl) {
    const card = document.createElement('div');
    card.className = 'result-card';

    const code = document.createElement('code');
    code.className = 'result-code';
    code.textContent = expression;

    // Play button — browser only allows audio from a direct user gesture
    const playBtn = document.createElement('button');
    playBtn.className = 'result-play';
    playBtn.setAttribute('aria-label', `Play sonification for ${expression}`);
    playBtn.textContent = '▶';
    if (audioUrl) {
        playBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            sonification.src = audioUrl + '?t=' + Date.now();
            sonification.play().catch(err => console.warn('Audio play failed:', err));
        });
    } else {
        playBtn.disabled = true;
    }

    const removeBtn = document.createElement('button');
    removeBtn.className = 'result-remove';
    removeBtn.setAttribute('aria-label', 'Remove result');
    removeBtn.textContent = '×';
    removeBtn.addEventListener('click', () => card.remove());

    card.appendChild(code);
    card.appendChild(playBtn);
    card.appendChild(removeBtn);
    results.appendChild(card);
}

// ── Plotly graph renderer ─────────────────────────────────────
const PLOT_LAYOUT = {
    paper_bgcolor: '#0f1117',
    plot_bgcolor:  '#0f1117',
    font:  { color: '#e8eaf0', family: 'system-ui, sans-serif', size: 12 },
    xaxis: { gridcolor: '#2a2d3a', zerolinecolor: '#6b7280', title: 'x' },
    yaxis: { gridcolor: '#2a2d3a', zerolinecolor: '#6b7280', title: 'y' },
    margin: { t: 24, r: 24, b: 40, l: 52 },
    hovermode: 'x unified',
};
const PLOT_CONFIG = { responsive: true, displaylogo: false };
let plotInitialised = false;

function renderGraph(expression, graphData) {
    const trace = {
        x: graphData.x_vals,
        y: graphData.y_vals,
        type: 'scatter',
        mode: 'lines',
        name: expression,
        line: { color: '#818cf8', width: 2 },
        hovertemplate: 'x: %{x:.3f}<br>y: %{y:.3f}<extra></extra>',
    };

    if (!plotInitialised) {
        Plotly.newPlot(graphPlot, [trace], PLOT_LAYOUT, PLOT_CONFIG);
        plotInitialised = true;
    } else {
        Plotly.addTraces(graphPlot, trace);
    }

    graphWrap.classList.add('visible');
    micZone.classList.add('graph-shown');
}

// ── API call ──────────────────────────────────────────────────
function submitEquation(text, source) {
    micStatus.textContent = source === 'voice'
        ? `Heard: "${text}" · Processing…`
        : 'Processing…';

    fetch('/process_data', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ input_data: { key1: text }, source: source }),
    })
    .then(response => response.json())
    .then(data => {
        micStatus.textContent = source === 'voice' ? `Heard: "${text}"` : '';
        if (data.output_data === 'please enter again') {
            speak('Could not understand that equation, please try again.');
            return;
        }
        clearPrevious();
        const audioUrl = data.graph && data.graph.audio_url ? data.graph.audio_url : null;
        addResultCard(data.output_data, audioUrl);
        updateRange(data.description);
        if (data.graph) renderGraph(data.output_data, data.graph);
        // Speak description, then play WAV when speech finishes.
        // utterance.onend fires in a browser-trusted event context,
        // so .play() is permitted without a separate user gesture.
        speak(data.description, audioUrl ? () => {
            sonification.src = audioUrl + '?t=' + Date.now();
            sonification.play().catch(e => console.warn('Audio play failed:', e));
        } : null);
    })
    .catch(error => {
        console.error('Fetch error:', error);
        micStatus.textContent = '';
        speak('Network error, please try again.');
    });
}

// ── Text input: Run button and Enter key ──────────────────────
eqSubmit.addEventListener('click', () => {
    const val = eqInput.value.trim();
    if (val) submitEquation(val, 'text');
});

eqInput.addEventListener('keydown', e => {
    if (e.key === 'Enter') {
        const val = eqInput.value.trim();
        if (val) submitEquation(val, 'text');
    }
});

// ── Voice input ───────────────────────────────────────────────
const recognition = new (window.SpeechRecognition || window.webkitSpeechRecognition)();
recognition.interimResults = true;
recognition.continuous     = false;

// Left-click → start
micZone.addEventListener('click', (e) => {
    e.preventDefault();
    try {
        recognition.start();
    } catch (_) {
        // already started — ignore
    }
});

// Right-click → stop
micZone.addEventListener('contextmenu', (e) => {
    e.preventDefault();
    recognition.stop();
});

// Space bar: hold to record, release to stop
document.addEventListener('keydown', (e) => {
    if (e.code === 'Space' && e.target === document.body) {
        e.preventDefault();
        if (!e.repeat) {
            try { recognition.start(); } catch (_) {}
        }
    }
});

document.addEventListener('keyup', (e) => {
    if (e.code === 'Space' && e.target === document.body) {
        recognition.stop();
    }
});

recognition.onstart = () => {
    micZone.classList.add('active');
    micStatus.textContent = 'Listening…';
};

recognition.onend = () => {
    micZone.classList.remove('active');
    if (micStatus.textContent === 'Listening…') {
        micStatus.textContent = '';
    }
};

recognition.onerror = (e) => {
    micZone.classList.remove('active');
    micStatus.textContent = '';
    if (e.error !== 'aborted') {
        speak('Microphone error: ' + e.error);
    }
};

recognition.onresult = event => {
    let transcript = '';
    for (let i = 0; i < event.results.length; i++) {
        transcript += event.results[i][0].transcript;
    }
    transcript = transcript.trim();
    if (!transcript) return;

    micStatus.textContent = `Heard: "${transcript}"`;
    eqInput.value = transcript;

    const lastResult = event.results[event.results.length - 1];
    if (lastResult.isFinal) {
        console.log('Heard:', transcript);
        submitEquation(transcript, 'voice');
    }
};
