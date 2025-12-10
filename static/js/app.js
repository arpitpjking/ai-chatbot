// client-side chat + voice input
// ------------------------
// Chat Box UI Helper
// ------------------------
async function appendMessage(sender, text) {
    const box = document.getElementById('chat-box');
    const div = document.createElement('div');

    div.className = 'message ' + (sender === 'You' ? 'user' : 'bot');
    div.innerHTML = `<strong>${sender}:</strong> ${text}`;

    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
}

// ------------------------
// Send Message (Online or Offline)
// ------------------------
async function sendMessage() {
    const inp = document.getElementById('msg-input');
    const txt = inp.value.trim();
    if (!txt) return;

    inp.value = "";
    appendMessage("You", txt);

    let response;

    /* -----------------------------
       PRIORITY 1: OFFLINE MODE (/get)
    --------------------------------*/
    try {
        const offline = await fetch("/get", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: txt })
        });

        const data = await offline.json();
        if (data.response && data.response !== "Sorry, I don't know that yet, but I'm learning!") {
            appendMessage("Bot", data.response);
            return;  // offline matched → stop here
        }
    } catch (e) {
        console.warn("Offline mode error:", e);
    }

    /* -----------------------------
       PRIORITY 2: ONLINE MODE (/api/send)
    --------------------------------*/
    try {
        const online = await fetch("/api/send", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: txt })
        });

        const res = await online.json();

        if (res.ok) {
            appendMessage("Bot", res.reply);
        } else {
            appendMessage("Bot", "Error: " + (res.error || "unknown"));
        }
    } catch (err) {
        appendMessage("Bot", "Bot is offline right now.");
    }
}

// ------------------------
// Button + Enter Key
// ------------------------
document.addEventListener('DOMContentLoaded', () => {
    const sendBtn = document.getElementById('send-btn');
    const input = document.getElementById('msg-input');

    if (sendBtn) sendBtn.addEventListener('click', sendMessage);
    if (input) input.addEventListener('keydown', e => {
        if (e.key === "Enter") sendMessage();
    });
});

// -------------------------
// Voice Recognition Support
// -------------------------
let recognition, recognizing = false;

if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    recognition = new SpeechRecognition();
    recognition.lang = "en-US";
    recognition.continuous = false;

    recognition.onstart = () => {
        recognizing = true;
        document.getElementById("start-voice").textContent = "Listening...";
    };

    recognition.onend = () => {
        recognizing = false;
        document.getElementById("start-voice").textContent = "Start Voice";
    };

    recognition.onresult = (event) => {
        const text = event.results[0][0].transcript;
        document.getElementById("msg-input").value = text;
        sendMessage();
    };
}

document.addEventListener("click", (e) => {
    if (e.target.id === "start-voice" && recognition && !recognizing) {
        recognition.start();
    }
});
