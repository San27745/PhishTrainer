document.addEventListener("DOMContentLoaded", () => {
    const EYE_OPEN_SVG = `
        <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" fill="currentColor" viewBox="0 0 16 16" aria-hidden="true">
            <path d="M16 8s-3-5.5-8-5.5S0 8 0 8s3 5.5 8 5.5S16 8 16 8M1.173 8a13 13 0 0 1 1.66-2.043C4.12 4.668 5.88 3.5 8 3.5s3.879 1.168 5.168 2.457A13 13 0 0 1 14.828 8q-.086.13-.195.288c-.335.48-.83 1.12-1.465 1.755C11.879 11.332 10.119 12.5 8 12.5s-3.879-1.168-5.168-2.457A13 13 0 0 1 1.172 8z"/>
            <path d="M8 5.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5M4.5 8a3.5 3.5 0 1 1 7 0 3.5 3.5 0 0 1-7 0"/>
        </svg>`;

    const EYE_SLASH_SVG = `
        <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" fill="currentColor" viewBox="0 0 16 16" aria-hidden="true">
            <path d="M13.359 11.238C15.06 9.72 16 8 16 8s-3-5.5-8-5.5a7 7 0 0 0-2.79.588l.77.771A6 6 0 0 1 8 3.5c2.12 0 3.879 1.168 5.168 2.457A13 13 0 0 1 14.828 8q-.086.13-.195.288c-.335.48-.83 1.12-1.465 1.755q-.247.248-.517.486z"/>
            <path d="M11.297 9.176a3.5 3.5 0 0 0-4.474-4.474l.823.823a2.5 2.5 0 0 1 2.829 2.829zm-2.943 1.299.822.822a3.5 3.5 0 0 1-4.474-4.474l.823.823a2.5 2.5 0 0 0 2.829 2.829"/>
            <path d="M3.35 5.47q-.27.24-.518.487A13 13 0 0 0 1.172 8l.195.288c.335.48.83 1.12 1.465 1.755C4.121 11.332 5.881 12.5 8 12.5c.716 0 1.39-.133 2.02-.36l.77.772A7 7 0 0 1 8 13.5C3 13.5 0 8 0 8s.939-1.721 2.641-3.238l.708.709zm10.296 8.884-12-12 .708-.708 12 12z"/>
        </svg>`;

    // 1. Password visibility eye toggle (Register & Login)
    document.querySelectorAll(".toggle-password").forEach((button) => {
        button.innerHTML = EYE_OPEN_SVG;
        button.addEventListener("click", () => {
            const targetId = button.getAttribute("data-target");
            const input = document.getElementById(targetId);
            if (!input) return;

            const isHidden = input.type === "password";
            input.type = isHidden ? "text" : "password";
            button.innerHTML = isHidden ? EYE_SLASH_SVG : EYE_OPEN_SVG;
            button.setAttribute("aria-label", isHidden ? "Hide password" : "Show password");
            button.setAttribute("title", isHidden ? "Hide password" : "Show password");
        });
    });

    // 2. Inline validation on Login page
    const loginForm = document.getElementById("loginForm");
    if (loginForm) {
        const loginEmail = document.getElementById("loginEmail");
        const loginPassword = document.getElementById("loginPassword");
        const loginEmailErr = document.getElementById("loginEmailError");
        const loginPasswordErr = document.getElementById("loginPasswordError");

        function setFieldError(input, errEl, message) {
            if (!input || !errEl) return;
            if (message) {
                input.classList.add("is-invalid");
                errEl.textContent = message;
                errEl.classList.add("d-block");
            } else {
                input.classList.remove("is-invalid");
                errEl.textContent = "";
                errEl.classList.remove("d-block");
            }
        }

        if (loginEmail) {
            loginEmail.addEventListener("input", () => setFieldError(loginEmail, loginEmailErr, ""));
        }
        if (loginPassword) {
            loginPassword.addEventListener("input", () => setFieldError(loginPassword, loginPasswordErr, ""));
        }

        loginForm.addEventListener("submit", (event) => {
            let hasError = false;
            const emailVal = loginEmail ? loginEmail.value.trim() : "";
            const passVal = loginPassword ? loginPassword.value : "";

            if (!emailVal) {
                setFieldError(loginEmail, loginEmailErr, "Please enter your email address.");
                hasError = true;
            }
            if (!passVal) {
                setFieldError(loginPassword, loginPasswordErr, "Please enter your password.");
                hasError = true;
            } else if (passVal.length < 6) {
                setFieldError(loginPassword, loginPasswordErr, "Password must be at least 6 characters long.");
                hasError = true;
            }

            if (hasError) {
                event.preventDefault();
            }
        });
    }

    // 3. Real-time email & field validation on Register page
    const registerForm = document.getElementById("registerForm");
    const nameInput = document.getElementById("registerName");
    const nameErrEl = document.getElementById("registerNameError");
    const emailInput = document.getElementById("registerEmail");
    const feedbackEl = document.getElementById("emailLiveFeedback");
    const passwordInput = document.getElementById("registerPassword");
    const passwordErrEl = document.getElementById("registerPasswordError");
    const confirmInput = document.getElementById("registerConfirmPassword");
    const confirmErrEl = document.getElementById("registerConfirmPasswordError");

    if (!registerForm || !emailInput || !feedbackEl) {
        return;
    }

    function setRegisterError(input, errEl, message) {
        if (!input || !errEl) return;
        if (message) {
            input.classList.add("is-invalid");
            errEl.textContent = message;
            errEl.classList.add("d-block");
        } else {
            input.classList.remove("is-invalid");
            errEl.textContent = "";
            errEl.classList.remove("d-block");
        }
    }

    if (nameInput) {
        nameInput.addEventListener("input", () => setRegisterError(nameInput, nameErrEl, ""));
    }
    if (passwordInput) {
        passwordInput.addEventListener("input", () => {
            if (passwordInput.value && passwordInput.value.length < 6) {
                setRegisterError(passwordInput, passwordErrEl, "Password must be at least 6 characters long.");
            } else {
                setRegisterError(passwordInput, passwordErrEl, "");
            }
            if (confirmInput && confirmInput.value) {
                if (confirmInput.value !== passwordInput.value) {
                    setRegisterError(confirmInput, confirmErrEl, "Passwords do not match.");
                } else {
                    setRegisterError(confirmInput, confirmErrEl, "");
                }
            }
        });
    }
    if (confirmInput) {
        confirmInput.addEventListener("input", () => {
            if (passwordInput && confirmInput.value && confirmInput.value !== passwordInput.value) {
                setRegisterError(confirmInput, confirmErrEl, "Passwords do not match.");
            } else {
                setRegisterError(confirmInput, confirmErrEl, "");
            }
        });
    }

    const csrfInput = registerForm.querySelector('input[name="csrf_token"]');
    const checkUrl = registerForm.getAttribute("data-check-email-url");
    let debounceTimer = null;
    let lastCheckedEmail = "";
    let lastEmailValid = null;

    function showEmailFeedback(state, message) {
        emailInput.classList.remove("is-valid", "is-invalid");
        feedbackEl.classList.remove("text-danger", "text-success", "text-muted", "fw-semibold");

        if (state === "invalid") {
            emailInput.classList.add("is-invalid");
            feedbackEl.classList.add("text-danger", "fw-semibold");
            feedbackEl.textContent = message;
        } else if (state === "valid") {
            emailInput.classList.add("is-valid");
            feedbackEl.classList.add("text-success");
            feedbackEl.textContent = message;
        } else if (state === "checking") {
            feedbackEl.classList.add("text-muted");
            feedbackEl.textContent = message;
        } else {
            feedbackEl.classList.add("text-muted");
            feedbackEl.textContent = "We verify real email domains in real time. Do not use fake or temporary accounts.";
        }
    }

    async function validateEmailLive(force = false) {
        const value = emailInput.value.trim().toLowerCase();
        if (!value) {
            lastCheckedEmail = "";
            lastEmailValid = null;
            if (force) {
                showEmailFeedback("invalid", "Email address is required.");
                return false;
            }
            showEmailFeedback("neutral", "");
            return true;
        }

        if (!force && value === lastCheckedEmail && lastEmailValid !== null) {
            return lastEmailValid;
        }

        if (!value.includes("@") || !value.split("@")[1]?.includes(".")) {
            if (force) {
                lastCheckedEmail = value;
                lastEmailValid = false;
                showEmailFeedback("invalid", "Please enter a valid email address (e.g. name@gmail.com).");
                return false;
            }
            return null;
        }

        showEmailFeedback("checking", "Checking email domain...");

        try {
            const response = await fetch(checkUrl, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfInput ? csrfInput.value : "",
                },
                body: JSON.stringify({ email: value }),
            });
            const data = await response.json();
            lastCheckedEmail = value;
            lastEmailValid = Boolean(data.valid);
            showEmailFeedback(data.valid ? "valid" : "invalid", data.message || "");
            return lastEmailValid;
        } catch (err) {
            showEmailFeedback("neutral", "");
            return true;
        }
    }

    emailInput.addEventListener("input", () => {
        clearTimeout(debounceTimer);
        lastEmailValid = null;
        const value = emailInput.value.trim();
        if (!value) {
            showEmailFeedback("neutral", "");
            return;
        }
        debounceTimer = setTimeout(() => {
            validateEmailLive(false);
        }, 450);
    });

    emailInput.addEventListener("blur", () => {
        clearTimeout(debounceTimer);
        if (emailInput.value.trim()) {
            validateEmailLive(true);
        }
    });

    registerForm.addEventListener("submit", async (event) => {
        let hasFieldError = false;
        const nameVal = nameInput ? nameInput.value.trim() : "";
        const passVal = passwordInput ? passwordInput.value : "";
        const confVal = confirmInput ? confirmInput.value : "";

        if (!nameVal) {
            setRegisterError(nameInput, nameErrEl, "Full Name is required.");
            hasFieldError = true;
        } else if (nameVal.length < 2 || nameVal.length > 100) {
            setRegisterError(nameInput, nameErrEl, "Full Name must be between 2 and 100 characters.");
            hasFieldError = true;
        }

        if (!passVal) {
            setRegisterError(passwordInput, passwordErrEl, "Password is required.");
            hasFieldError = true;
        } else if (passVal.length < 6) {
            setRegisterError(passwordInput, passwordErrEl, "Password must be at least 6 characters long.");
            hasFieldError = true;
        }

        if (!confVal) {
            setRegisterError(confirmInput, confirmErrEl, "Please confirm your password.");
            hasFieldError = true;
        } else if (passVal && passVal !== confVal) {
            setRegisterError(confirmInput, confirmErrEl, "Passwords do not match.");
            hasFieldError = true;
        }

        if (!emailInput.value.trim()) {
            showEmailFeedback("invalid", "Email address is required.");
            hasFieldError = true;
        } else if (lastEmailValid === false) {
            hasFieldError = true;
        }

        if (hasFieldError) {
            event.preventDefault();
            return;
        }

        if (lastEmailValid === null && emailInput.value.trim()) {
            event.preventDefault();
            const ok = await validateEmailLive(true);
            if (ok) {
                registerForm.submit();
            } else {
                emailInput.focus();
            }
        }
    });
});
