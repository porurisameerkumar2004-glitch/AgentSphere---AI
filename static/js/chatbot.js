document.addEventListener("DOMContentLoaded", function () {
    const chatMessages = document.getElementById("chatMessages");
    const chatInput = document.getElementById("chatInput");
    const sendButton = document.getElementById("sendButton");
    const chatStatus = document.getElementById("chatStatus");
    const providerSelect = document.getElementById("providerSelect");

    if (!chatMessages || !chatInput || !sendButton) {
        return;
    }

    function appendMessage(role, text, providerLabel) {
        const bubble = document.createElement("div");
        bubble.className = `message ${role}`;

        if (providerLabel) {
            const badge = document.createElement("div");
            badge.className = "provider-badge";
            badge.textContent = providerLabel;
            bubble.appendChild(badge);
        }

        const body = document.createElement("div");
        body.textContent = text;
        bubble.appendChild(body);

        chatMessages.appendChild(bubble);
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    async function sendMessage() {
        const message = chatInput.value.trim();
        if (!message) {
            if (chatStatus) {
                chatStatus.textContent = "Please enter a question.";
            }
            return;
        }

        const provider = providerSelect ? providerSelect.value : "auto";
        const csrfToken = document.querySelector(
            'meta[name="csrf-token"]'
        )?.content;

        appendMessage("user", message);
        chatInput.value = "";
        sendButton.disabled = true;
        chatInput.disabled = true;
        if (chatStatus) {
            chatStatus.textContent = "Generating AI response...";
        }

        try {
            const headers = {
                "Content-Type": "application/json"
            };
            if (csrfToken) {
                headers["X-CSRFToken"] = csrfToken;
            }

            const response = await fetch("/api/business-chat", {
                method: "POST",
                headers,
                body: JSON.stringify({ message, provider })
            });

            const data = await response.json();

            if (!response.ok || !data.success) {
                const errMsg = data.answer || data.message || "Unable to get a response.";
                appendMessage("bot", errMsg, "System Notice");
                if (chatStatus) {
                    chatStatus.textContent = "";
                }
                return;
            }

            appendMessage("bot", data.answer, data.provider || "AI");
            if (chatStatus) {
                chatStatus.textContent = `Answered by ${data.provider || "AI"}`;
            }
        } catch (error) {
            appendMessage(
                "bot",
                "Network or server error while contacting the AI assistant.",
                "Error"
            );
            if (chatStatus) {
                chatStatus.textContent = error.message;
            }
        } finally {
            sendButton.disabled = false;
            chatInput.disabled = false;
            chatInput.focus();
        }
    }

    sendButton.addEventListener("click", sendMessage);

    chatInput.addEventListener("keydown", function (event) {
        if (event.key === "Enter" && !event.shiftKey) {
            event.preventDefault();
            sendMessage();
        }
    });
});
