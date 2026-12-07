/**
 * widget.js
 * ---------
 * Embeddable floating chat widget for the Smart E-Commerce Support backend,
 * featuring voice support and exact-match interactive product suggestion cards
 * with fully aligned category images.
 */
(function () {
    "use strict";

    const config = Object.assign(
        {
            backendUrl: "http://127.0.0.1:8001",
            title: "Support Assistant",
            subtitle: "Usually replies in a few seconds",
            greeting: "Hi! Ask me anything about our products, pricing, or policies. You can type or tap the mic and speak.",
            accentColor: "#2874f0",
            voiceLang: "en-IN",
            voiceLanguages: [
                { code: "en-IN", label: "English" },
                { code: "ta-IN", label: "தமிழ் (Tamil)" },
                { code: "hi-IN", label: "हिन्दी (Hindi)" },
            ],
        },
        window.SUPPORT_WIDGET_CONFIG || {}
    );

    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    const canListen = !!SpeechRec;
    const canSpeak = "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;

    // ---------------------------------------------------------------
    // Image Mapping for Chat Mini Cards (Matches demo.html)
    // ---------------------------------------------------------------
    const IMAGE_POOL = {
        "Office Products": [
            "https://images.unsplash.com/photo-1524758631624-e2822e304c36?w=400&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1518455027359-f3f8164ba6bd?w=400&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1583847268964-b28dc8f51f92?w=400&auto=format&fit=crop&q=80"
        ],
        "Electronics": [
            "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=400&auto=format&fit=crop&q=80", // Headphones
            "https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?w=400&auto=format&fit=crop&q=80", // Phone
            "https://images.unsplash.com/photo-1496181133206-80ce9b88a853?w=400&auto=format&fit=crop&q=80"  // Laptop
        ],
        "Toys & Games": [
            "https://images.unsplash.com/photo-1596461404969-9ae70f2830c1?w=400&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1566576912321-d58ddd7a6088?w=400&auto=format&fit=crop&q=80"
        ],
        "Clothing & Accessories": [
            "https://images.unsplash.com/photo-1521572267360-ee0c2909d518?w=400&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=400&auto=format&fit=crop&q=80"
        ],
        "Books": [
            "https://images.unsplash.com/photo-1544716278-ca5e3f4abd8c?w=400&auto=format&fit=crop&q=80"
        ]
    };

    function hashOf(str) { let h = 0; for (const c of String(str)) h = (Math.imul(h, 131) + c.charCodeAt(0)) >>> 0; return h; }

    function getWidgetProductImage(product) {
        const text = `${product.name || ""} ${product.category || product.cat || ""} ${product.subcategory || ""}`.toLowerCase();
        
        // Specific keyword checks for exact visual match
        if (text.includes('phone') || text.includes('mobile') || text.includes('smartphone')) {
            return "https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?w=400&auto=format&fit=crop&q=80";
        } else if (text.includes('laptop') || text.includes('computer') || text.includes('notebook') || text.includes('book6')) {
            return "https://images.unsplash.com/photo-1496181133206-80ce9b88a853?w=400&auto=format&fit=crop&q=80";
        } else if (text.includes('headphone') || text.includes('audio') || text.includes('earphone')) {
            return "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=400&auto=format&fit=crop&q=80";
        } else if (text.includes('shoe') || text.includes('sneaker')) {
            return "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=400&auto=format&fit=crop&q=80";
        }

        const cat = product.category || product.cat || "General";
        const pool = IMAGE_POOL[cat] || [
            "https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=400&auto=format&fit=crop&q=80",
            "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=400&auto=format&fit=crop&q=80"
        ];
        return pool[hashOf(product.id || product.name) % pool.length];
    }

    // ---------------------------------------------------------------
    // Styles
    // ---------------------------------------------------------------
    const style = document.createElement("style");
    style.textContent = `
        .sw-bubble {
            position: fixed; bottom: 20px; right: 20px; width: 60px; height: 60px;
            border-radius: 50%; background: ${config.accentColor}; color: #fff;
            display: flex; align-items: center; justify-content: center; font-size: 28px;
            cursor: pointer; box-shadow: 0 4px 14px rgba(0,0,0,0.25); z-index: 999999; border: none;
            transition: transform 0.15s ease;
        }
        .sw-bubble:hover { transform: scale(1.06); }

        .sw-panel {
            position: fixed; bottom: 92px; right: 20px; width: 380px; max-width: calc(100vw - 40px);
            height: 560px; max-height: calc(100vh - 140px); background: #fff; border-radius: 12px;
            box-shadow: 0 8px 30px rgba(0,0,0,0.3); display: none; flex-direction: column;
            overflow: hidden; z-index: 999999;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
        }
        .sw-panel.sw-open { display: flex; }

        .sw-header { background: ${config.accentColor}; color: #fff; padding: 14px 16px; display: flex; justify-content: space-between; align-items: center; gap: 8px; }
        .sw-header-title { font-weight: 600; font-size: 16px; }
        .sw-header-subtitle { font-size: 12px; opacity: 0.85; margin-top: 2px; }
        .sw-header-actions { display: flex; align-items: center; gap: 2px; }
        .sw-icon-btn { background: none; border: none; color: #fff; font-size: 18px; cursor: pointer; line-height: 1; padding: 6px; border-radius: 6px; }
        .sw-icon-btn:hover { background: rgba(255,255,255,0.18); }
        .sw-close-btn { font-size: 22px; }
        .sw-lang-select { font-size: 12px; padding: 4px 6px; border-radius: 6px; border: none; background: rgba(255,255,255,0.2); color: #fff; max-width: 92px; }
        .sw-lang-select option { color: #212121; }

        .sw-messages { flex: 1; overflow-y: auto; padding: 14px; background: #f5f7fa; }
        .sw-msg-row { display: flex; margin-bottom: 12px; }
        .sw-msg-row.sw-user { justify-content: flex-end; }
        .sw-msg-bubble { max-width: 85%; padding: 10px 14px; border-radius: 14px; font-size: 13.5px; line-height: 1.4; white-space: pre-wrap; word-wrap: break-word; }
        .sw-user .sw-msg-bubble { background: ${config.accentColor}; color: #fff; border-bottom-right-radius: 4px; }
        .sw-assistant .sw-msg-bubble { background: #fff; color: #222; border: 1px solid #e2e5ea; border-bottom-left-radius: 4px; width: 100%; }

        .sw-product-cards { display: flex; flex-direction: column; gap: 8px; margin-top: 10px; width: 100%; }
        .sw-mini-card { display: flex; align-items: center; gap: 10px; background: #fafbfc; border: 1px solid #e1e4e8; border-radius: 8px; padding: 8px; }
        .sw-mini-img { width: 44px; height: 44px; border-radius: 6px; object-fit: cover; flex-shrink: 0; background: #eee; }
        .sw-mini-info { flex: 1; min-width: 0; }
        .sw-mini-title { font-weight: 600; font-size: 12.5px; color: #24292e; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .sw-mini-price { font-size: 12px; color: #388e3c; font-weight: 700; margin-top: 2px; }
        .sw-mini-add { background: #ff9f00; color: #fff; border: none; border-radius: 4px; padding: 6px 10px; font-size: 11.5px; font-weight: 700; cursor: pointer; flex-shrink: 0; }
        .sw-mini-add:hover { background: #e68f00; }

        .sw-eval { margin-top: 8px; font-size: 11px; color: #555; border-top: 1px dashed #ddd; padding-top: 6px; }
        .sw-eval summary { cursor: pointer; font-weight: 600; color: ${config.accentColor}; outline: none; }
        .sw-eval-row { display: flex; justify-content: space-between; margin-top: 4px; }

        .sw-typing { font-size: 12.5px; color: #888; font-style: italic; padding: 4px 12px; }
        .sw-note { display: none; font-size: 12px; color: #b3261e; background: #fdecea; padding: 7px 14px; }
        .sw-note.sw-show { display: block; }

        .sw-input-row { display: flex; align-items: center; border-top: 1px solid #e2e5ea; padding: 8px; background: #fff; gap: 8px; }
        .sw-input { flex: 1; min-width: 0; border: 1px solid #dfe3e8; border-radius: 20px; padding: 9px 14px; font-size: 13.5px; outline: none; }
        .sw-input:focus { border-color: ${config.accentColor}; }
        .sw-round-btn { width: 38px; height: 38px; border-radius: 50%; border: none; cursor: pointer; font-size: 16px; flex-shrink: 0; }
        .sw-send-btn { background: ${config.accentColor}; color: #fff; }
        .sw-mic-btn { background: #eef3ff; color: ${config.accentColor}; }
        .sw-mic-btn.sw-listening { background: #e53935; color: #fff; animation: sw-pulse 1.2s ease-in-out infinite; }
        .sw-round-btn:disabled { opacity: 0.5; cursor: not-allowed; }

        @keyframes sw-pulse {
            0%, 100% { box-shadow: 0 0 0 0 rgba(229,57,53,0.5); }
            50% { box-shadow: 0 0 0 8px rgba(229,57,53,0); }
        }
    `;
    document.head.appendChild(style);

    const bubble = document.createElement("button");
    bubble.className = "sw-bubble";
    bubble.setAttribute("aria-label", "Open support chat");
    bubble.innerHTML = "💬";

    const panel = document.createElement("div");
    panel.className = "sw-panel";
    panel.innerHTML = `
        <div class="sw-header">
            <div>
                <div class="sw-header-title">${escapeHtml(config.title)}</div>
                <div class="sw-header-subtitle">${escapeHtml(config.subtitle)}</div>
            </div>
            <div class="sw-header-actions">
                ${(canListen || canSpeak) ? `<select class="sw-lang-select" aria-label="Voice language">${config.voiceLanguages.map(l => `<option value="${l.code}"${l.code === config.voiceLang ? " selected" : ""}>${escapeHtml(l.label)}</option>`).join("")}</select>` : ""}
                ${canSpeak ? '<button class="sw-icon-btn sw-speak-btn" aria-pressed="false" aria-label="Read every reply aloud" title="Read every reply aloud">🔇</button>' : ""}
                <button class="sw-icon-btn sw-close-btn" aria-label="Close chat">&times;</button>
            </div>
        </div>
        <div class="sw-messages" aria-live="polite"></div>
        <div class="sw-note" role="alert"></div>
        <div class="sw-input-row">
            <input class="sw-input" type="text" placeholder="Type your question..." aria-label="Your question" />
            ${canListen ? '<button class="sw-round-btn sw-mic-btn" aria-label="Ask by voice" title="Ask by voice">🎤</button>' : ""}
            <button class="sw-round-btn sw-send-btn" aria-label="Send">&#9650;</button>
        </div>
    `;

    document.body.appendChild(bubble);
    document.body.appendChild(panel);

    const messagesEl = panel.querySelector(".sw-messages");
    const inputEl = panel.querySelector(".sw-input");
    const sendBtn = panel.querySelector(".sw-send-btn");
    const closeBtn = panel.querySelector(".sw-close-btn");
    const micBtn = panel.querySelector(".sw-mic-btn");
    const speakBtn = panel.querySelector(".sw-speak-btn");
    const langSelect = panel.querySelector(".sw-lang-select");
    const noteEl = panel.querySelector(".sw-note");

    let opened = false;
    let speakAll = false;
    let currentLang = config.voiceLang;

    if (langSelect) {
        langSelect.addEventListener("change", () => {
            currentLang = langSelect.value;
            if (listening) recognizer.abort();
        });
    }
    let recognizer = null;
    let listening = false;

    bubble.addEventListener("click", () => {
        opened = !opened;
        panel.classList.toggle("sw-open", opened);
        if (opened && messagesEl.children.length === 0) appendMessage("assistant", config.greeting, null, null);
        if (opened) inputEl.focus(); else stopAll();
    });

    closeBtn.addEventListener("click", () => {
        opened = false;
        panel.classList.remove("sw-open");
        stopAll();
    });

    sendBtn.addEventListener("click", () => sendMessage(false));
    inputEl.addEventListener("keydown", (e) => { if (e.key === "Enter") sendMessage(false); });

    if (speakBtn) {
        speakBtn.addEventListener("click", () => {
            speakAll = !speakAll;
            speakBtn.textContent = speakAll ? "🔊" : "🔇";
            speakBtn.setAttribute("aria-pressed", String(speakAll));
            if (!speakAll) stopSpeaking();
        });
    }
    if (micBtn) micBtn.addEventListener("click", toggleMic);
    window.addEventListener("beforeunload", stopAll);

    const MIC_ERRORS = {
        "not-allowed": "Microphone access is blocked.",
        "no-speech": "I didn't hear anything.",
        "audio-capture": "No microphone was found.",
        "network": "Voice input needs internet.",
    };

    function toggleMic() {
        if (listening) { recognizer.stop(); return; }
        stopSpeaking();
        hideNote();

        recognizer = new SpeechRec();
        recognizer.lang = currentLang;
        recognizer.interimResults = true;
        recognizer.continuous = false;

        let finalText = "";
        let failed = false;

        recognizer.onstart = () => { listening = true; setListening(true); inputEl.value = ""; };
        recognizer.onresult = (e) => {
            let interim = "";
            for (let i = e.resultIndex; i < e.results.length; i++) {
                const t = e.results[i][0].transcript;
                if (e.results[i].isFinal) finalText += t; else interim += t;
            }
            inputEl.value = (finalText + interim).trim();
        };
        recognizer.onerror = (e) => {
            if (e.error === "aborted") return;
            failed = true;
            showNote(MIC_ERRORS[e.error] || `Voice input failed.`);
        };
        recognizer.onend = () => {
            listening = false;
            setListening(false);
            if (!failed && inputEl.value.trim()) sendMessage(true);
        };

        try { recognizer.start(); } catch (err) { showNote("Voice input could not start."); }
    }

    function setListening(on) {
        micBtn.classList.toggle("sw-listening", on);
        micBtn.setAttribute("aria-label", on ? "Stop listening" : "Ask by voice");
        inputEl.placeholder = on ? "Listening..." : "Type your question...";
    }

    function speak(text) {
        if (!canSpeak) return;
        stopSpeaking();
        let clean = text.replace(/\s+/g, " ").trim();
        if (clean.length > 500) clean = clean.slice(0, 500);

        const voices = window.speechSynthesis.getVoices();
        const base = currentLang.split("-")[0];
        const voice = voices.find((v) => v.lang === currentLang) || voices.find((v) => v.lang.startsWith(base));

        (clean.match(/[^.!?]+[.!?]*/g) || [clean]).forEach((part) => {
            if (!part.trim()) return;
            const u = new SpeechSynthesisUtterance(part.trim());
            u.lang = currentLang;
            if (voice) u.voice = voice;
            window.speechSynthesis.speak(u);
        });
    }

    function stopSpeaking() { if (canSpeak) window.speechSynthesis.cancel(); }
    function stopAll() {
        stopSpeaking();
        if (listening && recognizer) recognizer.abort();
    }

    function sendMessage(fromVoice) {
        const text = inputEl.value.trim();
        if (!text) return;

        stopSpeaking();
        hideNote();
        appendMessage("user", text, null, null);
        inputEl.value = "";
        setInputEnabled(false);

        const typingEl = document.createElement("div");
        typingEl.className = "sw-typing";
        typingEl.textContent = "Assistant is typing...";
        messagesEl.appendChild(typingEl);
        scrollToBottom();

        fetch(`${config.backendUrl}/support/query`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ query: text }),
        })
            .then((res) => {
                if (!res.ok) throw new Error(`Server responded with ${res.status}`);
                return res.json();
            })
            .then((data) => {
                typingEl.remove();
                const reply = data.response || "Sorry, I couldn't find an answer.";
                
                let matchedProducts = data.products || [];
                if ((!matchedProducts || matchedProducts.length === 0) && typeof P !== 'undefined' && P.length > 0) {
                    matchedProducts = P.filter(p => reply.includes(p.name)).slice(0, 4);
                    if (matchedProducts.length === 0) {
                        matchedProducts = P.filter(p => reply.toLowerCase().includes(p.cat.toLowerCase())).slice(0, 3);
                    }
                }

                const evalEl = appendMessage("assistant", reply, data.eval_id ? { pending: true } : null, matchedProducts);
                if (data.eval_id) pollEvaluation(data.eval_id, evalEl);
                if (fromVoice || speakAll) speak(reply);
            })
            .catch((err) => {
                typingEl.remove();
                appendMessage("assistant", `Sorry, I couldn't reach the support service (${err.message}).`, null, null);
            })
            .finally(() => setInputEnabled(true));
    }

    function appendMessage(role, text, evaluation, products) {
        const row = document.createElement("div");
        row.className = `sw-msg-row sw-${role}`;

        const bubbleEl = document.createElement("div");
        bubbleEl.className = "sw-msg-bubble";
        bubbleEl.textContent = text;

        if (products && products.length > 0) {
            const cardsContainer = document.createElement("div");
            cardsContainer.className = "sw-product-cards";
            products.forEach(p => {
                const card = document.createElement("div");
                card.className = "sw-mini-card";
                const imgUrl = getWidgetProductImage(p);
                card.innerHTML = `
                    <img src="${imgUrl}" class="sw-mini-img" alt="">
                    <div class="sw-mini-info">
                        <div class="sw-mini-title">${escapeHtml(p.name)}</div>
                        <div class="sw-mini-price">$${Number(p.price || 0).toFixed(2)}</div>
                    </div>
                    <button class="sw-mini-add" data-id="${p.id}">Add</button>
                `;
                card.querySelector(".sw-mini-add").addEventListener("click", () => {
                    if (typeof addToCart === 'function') {
                        addToCart(p.id);
                    }
                });
                cardsContainer.appendChild(card);
            });
            bubbleEl.appendChild(cardsContainer);
        }

        row.appendChild(bubbleEl);

        let evalEl = null;
        if (evaluation) {
            evalEl = document.createElement("details");
            evalEl.className = "sw-eval";
            renderEval(evalEl, evaluation);
            bubbleEl.appendChild(evalEl);
        }

        messagesEl.appendChild(row);
        scrollToBottom();
        return evalEl;
    }

    function renderEval(evalEl, ev) {
        if (ev.pending) {
            evalEl.innerHTML = `<summary>📊 Evaluating...</summary><div class="sw-eval-row"><span>Scores appear in a few seconds</span></div>`;
        } else if (ev.failed) {
            evalEl.innerHTML = `<summary>📊 Evaluation unavailable</summary><div class="sw-eval-row"><span>The answer above is still valid</span></div>`;
        } else {
            evalEl.innerHTML = `
                <summary>📊 Evaluation</summary>
                <div class="sw-eval-row"><span>Groundedness</span><span>${formatScore(ev.groundedness)}</span></div>
                <div class="sw-eval-row"><span>Relevance</span><span>${formatScore(ev.relevance)}</span></div>
                <div class="sw-eval-row"><span>Hallucination rate</span><span>${escapeHtml(String(ev.hallucination_rate ?? "N/A"))}</span></div>
            `;
        }
    }

    function pollEvaluation(id, evalEl, tries) {
        tries = tries || 0;
        if (tries > 120) { renderEval(evalEl, { failed: true }); return; }
        fetch(`${config.backendUrl}/support/evaluation/${id}`)
            .then((r) => (r.ok ? r.json() : Promise.reject(new Error(r.status))))
            .then((ev) => {
                if (ev.status === "pending") {
                    setTimeout(() => pollEvaluation(id, evalEl, tries + 1), 2000);
                } else {
                    renderEval(evalEl, {
                        groundedness: ev.groundedness_score,
                        relevance: ev.relevance_score,
                        hallucination_rate: ev.hallucination_rate,
                    });
                }
            })
            .catch(() => renderEval(evalEl, { failed: true }));
    }

    function formatScore(value) {
        return value === undefined || value === null ? "N/A" : `${value} / 5.0`;
    }

    function setInputEnabled(enabled) {
        inputEl.disabled = !enabled;
        sendBtn.disabled = !enabled;
        if (micBtn) micBtn.disabled = !enabled;
    }

    let noteTimer;
    function showNote(msg) {
        noteEl.textContent = msg;
        noteEl.classList.add("sw-show");
        clearTimeout(noteTimer);
        noteTimer = setTimeout(hideNote, 6000);
    }
    function hideNote() { noteEl.classList.remove("sw-show"); }

    function scrollToBottom() { messagesEl.scrollTop = messagesEl.scrollHeight; }

    function escapeHtml(str) {
        const div = document.createElement("div");
        div.textContent = str;
        return div.innerHTML;
    }
})();