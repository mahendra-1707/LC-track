"use strict";
const feedbackForm = document.getElementById("feedback-form");
feedbackForm.addEventListener("submit", async event => {
    event.preventDefault();
    const status = document.getElementById("feedback-status");
    const button = feedbackForm.querySelector("button[type=submit]");
    const api = ["localhost", "127.0.0.1"].includes(location.hostname) ? "http://127.0.0.1:8000" : location.origin;
    const values = new FormData(feedbackForm);
    button.disabled = true;
    status.textContent = "Sending feedback…";
    try {
        const response = await fetch(api + "/api/feedback", {
            method: "POST", headers: {"Content-Type": "application/json"},
            body: JSON.stringify({name: values.get("name"), email: values.get("email") || null, message: values.get("message")})
        });
        const result = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Please check your details and try again.");
        feedbackForm.reset();
        status.textContent = result.message;
    } catch (error) {
        status.textContent = error instanceof TypeError ? "Could not connect. Please try again." : error.message;
    } finally {
        button.disabled = false;
    }
});
