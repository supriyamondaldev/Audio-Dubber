// ----------------------------------------------------
// STATE VARIABLES & DOM NODES
// ----------------------------------------------------
let websocket = null;
let audioContext = null;
let mediaStream = null;
let processorNode = null;
let sourceNode = null;
let isRecording = false;
let recordStartTime = 0;
let timerInterval = null;

// Target and Source Language Configurations
let targetLanguages = [];
let sourceLanguages = [];

// DOM Elements
const selectTargetLang = document.getElementById("select-target-lang");
const selectSourceLang = document.getElementById("select-source-lang");
const connectionStatus = document.getElementById("connection-status");
const statusLabel = connectionStatus.querySelector(".status-label");

// Live Mic Controls
const btnToggleMic = document.getElementById("btn-toggle-mic");
const micStatusHint = document.getElementById("mic-status-hint");
const recordingTime = document.getElementById("recording-time");
const consoleLogs = document.getElementById("console-logs");
const btnClearLogs = document.getElementById("btn-clear-logs");
const transcriptsContainer = document.getElementById("live-transcripts-container");
const historyPlaceholder = document.getElementById("history-placeholder");
const canvas = document.getElementById("waveform-canvas");
const canvasCtx = canvas.getContext("2d");

// Audio Playback Node (HTML Audio)
const audioPlayback = document.getElementById("audio-playback");

// ----------------------------------------------------
// APP INITIALIZATION & UTILITIES
// ----------------------------------------------------
window.addEventListener("DOMContentLoaded", () => {
    // 1. Fetch languages list
    fetchLanguages();
    
    // 2. Set Canvas Resolution
    resizeCanvas();
    window.addEventListener("resize", resizeCanvas);
    drawStaticWaveform();
    
    // 3. Register Event Handlers
    registerEvents();
    
    // 4. Connect WebSocket initially
    connectWebSocket();
});

// Resize canvas correctly
function resizeCanvas() {
    canvas.width = canvas.clientWidth * window.devicePixelRatio;
    canvas.height = canvas.clientHeight * window.devicePixelRatio;
}

// Fetch lists of languages
async function fetchLanguages() {
    try {
        const response = await fetch("/api/languages");
        const data = await response.json();
        
        targetLanguages = data.target_languages;
        sourceLanguages = data.source_languages;
        
        // Populate Target Dropdown
        selectTargetLang.innerHTML = "";
        targetLanguages.forEach(lang => {
            const option = document.createElement("option");
            option.value = lang.code;
            option.textContent = lang.name;
            if (lang.code === "es") option.selected = true; // default Spanish
            selectTargetLang.appendChild(option);
        });
        
        // Populate Source Dropdown
        selectSourceLang.innerHTML = "";
        sourceLanguages.forEach(lang => {
            const option = document.createElement("option");
            option.value = lang.code;
            option.textContent = lang.name;
            if (lang.code === "auto") option.selected = true; // default Auto Detect
            selectSourceLang.appendChild(option);
        });
    } catch (e) {
        logConsole("system", "Error loading languages configuration.");
    }
}

// Register events
function registerEvents() {
    // Live Mic Toggle
    btnToggleMic.addEventListener("click", toggleRecording);
    
    // Clear logs
    btnClearLogs.addEventListener("click", () => {
        consoleLogs.innerHTML = "";
        logConsole("system", "Console cleared.");
    });
}

// ----------------------------------------------------
// WEBSOCKET PIPELINE CONTROLLER (LIVE MIC)
// ----------------------------------------------------
function connectWebSocket() {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const host = window.location.host;
    const wsUrl = `${protocol}//${host}/ws/live-dub`;
    
    console.log(`[WS] Connecting to ${wsUrl}`);
    websocket = new WebSocket(wsUrl);
    
    websocket.onopen = () => {
        consoleStatus("online", "Streaming Connected");
        logConsole("system", "Speech translation socket pipeline connected.");
        sendWebSocketConfig();
    };
    
    websocket.onclose = () => {
        consoleStatus("offline", "Disconnected");
        logConsole("error", "Socket connection closed. Reconnecting in 5s...");
        setTimeout(connectWebSocket, 5000);
    };
    
    websocket.onerror = (e) => {
        console.error("[WS] WebSocket error", e);
        consoleStatus("offline", "Socket Error");
    };
    
    websocket.onmessage = (event) => {
        const data = JSON.parse(event.data);
        handleWebSocketMessage(data);
    };
}

// Send layout state details to WebSocket
function sendWebSocketConfig() {
    if (websocket && websocket.readyState === WebSocket.OPEN) {
        const target = selectTargetLang.value;
        const source = selectSourceLang.value;
        websocket.send(`config::${target}:${source}`);
    }
}

// Listen to language changes and update active socket settings
selectTargetLang.addEventListener("change", sendWebSocketConfig);
selectSourceLang.addEventListener("change", sendWebSocketConfig);

// Handle messages from the websocket translation server
function handleWebSocketMessage(data) {
    switch (data.type) {
        case "status":
            logConsole("system", data.message);
            break;
            
        case "transcription":
            // Render transcription in console
            logConsole("speech", `Original (${data.detected_lang.toUpperCase()}): "${data.text}"`);
            
            // Insert parent transcript block to timeline history panel
            createTranscriptBlock(data.text, data.detected_lang);
            break;
            
        case "translation":
            // Render translation in console
            logConsole("trans", `Translation: "${data.text}"`);
            
            // Overlay translation content to current block in history
            appendTranslationToBlock(data.text);
            break;
            
        case "audio":
            // Play received dubbed cloned speech segment
            playDubbedAudio(data.audio);
            break;
            
        case "error":
            logConsole("error", `Error: ${data.message}`);
            break;
    }
}

// Helper to push stylized lines to custom text console terminal
function logConsole(type, msg) {
    const timestamp = new Date().toLocaleTimeString();
    const line = document.createElement("div");
    line.className = `console-line ${type}`;
    line.innerHTML = `<span class="timestamp">[${timestamp}]</span> ${msg}`;
    
    consoleLogs.appendChild(line);
    consoleLogs.scrollTop = consoleLogs.scrollHeight;
}

// Render dynamic connection status pill elements
function consoleStatus(state, label) {
    connectionStatus.className = `status-pill ${state}`;
    statusLabel.textContent = label;
}

// ----------------------------------------------------
// WEB AUDIO API MICROPHONE RECORDER
// ----------------------------------------------------
async function toggleRecording() {
    if (isRecording) {
        stopRecording();
    } else {
        await startRecording();
    }
}

async function startRecording() {
    try {
        historyPlaceholder.style.display = "none";
        mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
        
        audioContext = new (window.AudioContext || window.webkitAudioContext)({
            sampleRate: 16000
        });
        
        sourceNode = audioContext.createMediaStreamSource(mediaStream);
        
        const bufferSize = 2048;
        processorNode = audioContext.createScriptProcessor(bufferSize, 1, 1);
        
        sourceNode.connect(processorNode);
        processorNode.connect(audioContext.destination);
        
        processorNode.onaudioprocess = (e) => {
            if (!isRecording) return;
            
            const inputData = e.inputBuffer.getChannelData(0);
            drawLiveWaveform(inputData);
            
            const pcmBuffer = floatTo16BitPCM(inputData);
            
            if (websocket && websocket.readyState === WebSocket.OPEN) {
                websocket.send(pcmBuffer);
            }
        };
        
        isRecording = true;
        btnToggleMic.className = "record-btn recording";
        micStatusHint.textContent = "Listening... Speak clearly.";
        logConsole("system", "Live microphone stream pipeline active. Speak...");
        
        recordStartTime = Date.now();
        recordingTime.textContent = "00:00";
        timerInterval = setInterval(updateRecordTimer, 1000);
        
    } catch (e) {
        console.error("Microphone capture failure:", e);
        logConsole("error", `Microphone Access Denied: ${e.message}`);
        stopRecording();
    }
}

function stopRecording() {
    isRecording = false;
    btnToggleMic.className = "record-btn";
    micStatusHint.textContent = "Click to start live speech translation";
    logConsole("system", "Microphone pipeline stopped.");
    
    clearInterval(timerInterval);
    recordingTime.textContent = "00:00";
    
    if (processorNode) {
        processorNode.disconnect();
        processorNode = null;
    }
    if (sourceNode) {
        sourceNode.disconnect();
        sourceNode = null;
    }
    if (mediaStream) {
        mediaStream.getTracks().forEach(track => track.stop());
        mediaStream = null;
    }
    if (audioContext) {
        audioContext.close();
        audioContext = null;
    }
    
    drawStaticWaveform();
}

function floatTo16BitPCM(floatArray) {
    const buffer = new ArrayBuffer(floatArray.length * 2);
    const view = new DataView(buffer);
    let offset = 0;
    
    for (let i = 0; i < floatArray.length; i++, offset += 2) {
        let s = Math.max(-1, Math.min(1, floatArray[i]));
        view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
    }
    
    return buffer;
}

function updateRecordTimer() {
    const diff = Date.now() - recordStartTime;
    const sec = Math.floor(diff / 1000) % 60;
    const min = Math.floor(diff / 60000);
    
    const padSec = sec.toString().padStart(2, '0');
    const padMin = min.toString().padStart(2, '0');
    
    recordingTime.textContent = `${padMin}:${padSec}`;
}

function playDubbedAudio(base64Data) {
    try {
        const byteCharacters = atob(base64Data);
        const byteNumbers = new Array(byteCharacters.length);
        for (let i = 0; i < byteCharacters.length; i++) {
            byteNumbers[i] = byteCharacters.charCodeAt(i);
        }
        const byteArray = new Uint8Array(byteNumbers);
        const blob = new Blob([byteArray], { type: "audio/mp3" });
        const audioUrl = URL.createObjectURL(blob);
        
        audioPlayback.src = audioUrl;
        audioPlayback.play().catch(e => {
            console.warn("Autoplay was blocked. Interaction needed.", e);
        });
    } catch (e) {
        console.error("Audio playback error:", e);
    }
}

// ----------------------------------------------------
// CANVAS WAVEFORM RENDERERS (STATIC & LIVE)
// ----------------------------------------------------
function drawStaticWaveform() {
    canvasCtx.clearRect(0, 0, canvas.width, canvas.height);
    canvasCtx.strokeStyle = "rgba(139, 92, 246, 0.1)";
    canvasCtx.lineWidth = 1;
    
    canvasCtx.beginPath();
    canvasCtx.moveTo(0, canvas.height / 2);
    canvasCtx.lineTo(canvas.width, canvas.height / 2);
    canvasCtx.stroke();
    
    for (let i = 0; i < canvas.width; i += 40) {
        canvasCtx.beginPath();
        canvasCtx.moveTo(i, 0);
        canvasCtx.lineTo(i, canvas.height);
        canvasCtx.stroke();
    }
    
    canvasCtx.strokeStyle = "rgba(139, 92, 246, 0.25)";
    canvasCtx.lineWidth = 2;
    canvasCtx.beginPath();
    canvasCtx.moveTo(0, canvas.height / 2);
    canvasCtx.lineTo(canvas.width, canvas.height / 2);
    canvasCtx.stroke();
}

function drawLiveWaveform(inputData) {
    canvasCtx.clearRect(0, 0, canvas.width, canvas.height);
    
    canvasCtx.strokeStyle = "rgba(255, 255, 255, 0.03)";
    canvasCtx.lineWidth = 1;
    for (let i = 0; i < canvas.width; i += 40) {
        canvasCtx.beginPath();
        canvasCtx.moveTo(i, 0);
        canvasCtx.lineTo(i, canvas.height);
        canvasCtx.stroke();
    }
    canvasCtx.beginPath();
    canvasCtx.moveTo(0, canvas.height / 2);
    canvasCtx.lineTo(canvas.width, canvas.height / 2);
    canvasCtx.stroke();
    
    canvasCtx.strokeStyle = "rgba(16, 185, 129, 0.85)"; 
    canvasCtx.lineWidth = 3;
    canvasCtx.lineCap = "round";
    canvasCtx.beginPath();
    
    const sliceWidth = canvas.width / inputData.length;
    let x = 0;
    
    for (let i = 0; i < inputData.length; i++) {
        const y = (inputData[i] * canvas.height * 0.7) + (canvas.height / 2);
        
        if (i === 0) {
            canvasCtx.moveTo(x, y);
        } else {
            canvasCtx.lineTo(x, y);
        }
        
        x += sliceWidth;
    }
    
    canvasCtx.lineTo(canvas.width, canvas.height / 2);
    canvasCtx.stroke();
    
    canvasCtx.shadowBlur = 10;
    canvasCtx.shadowColor = "rgba(16, 185, 129, 0.5)";
}

// ----------------------------------------------------
// TIMELINE HISTORY ROW RENDERERS
// ----------------------------------------------------
let activeTranscriptBlock = null;

function createTranscriptBlock(origText, lang) {
    activeTranscriptBlock = document.createElement("div");
    activeTranscriptBlock.className = "transcript-block";
    
    const targetName = selectTargetLang.options[selectTargetLang.selectedIndex].text;
    
    activeTranscriptBlock.innerHTML = `
        <div class="block-row">
            <div class="block-avatar avatar-orig">${lang.toUpperCase()}</div>
            <div class="block-text">
                <span>Original Speech (${lang.toUpperCase()})</span>
                <p>${origText}</p>
            </div>
        </div>
        <div class="block-row translation-row" style="display:none">
            <div class="block-avatar avatar-trans"><i class="fa-solid fa-volume-high"></i></div>
            <div class="block-text">
                <span>Translated Output (${targetName})</span>
                <p class="translated-content">Translating...</p>
            </div>
        </div>
    `;
    
    transcriptsContainer.prepend(activeTranscriptBlock);
}

function appendTranslationToBlock(transText) {
    if (activeTranscriptBlock) {
        const transRow = activeTranscriptBlock.querySelector(".translation-row");
        const transContent = activeTranscriptBlock.querySelector(".translated-content");
        
        transContent.textContent = transText;
        transRow.style.display = "flex";
    }
}
