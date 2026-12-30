document.addEventListener("DOMContentLoaded", () => {
    const shell = document.getElementById("moduleVideoShell");
    if (!shell) return;

    const videoIdEn = shell.getAttribute("data-video-id") || "";
    const videoIdHi = shell.getAttribute("data-video-id-hi") || videoIdEn;
    const thumbEn = shell.getAttribute("data-thumb-en") || "";
    const thumbHi = shell.getAttribute("data-thumb-hi") || thumbEn;
    let activeLang = shell.getAttribute("data-active-lang") || "en";
    if (activeLang !== "hi") activeLang = "en";

    const progressUrl = shell.getAttribute("data-progress-url");
    const csrfToken = shell.getAttribute("data-csrf-token");
    const isLearner = shell.getAttribute("data-is-learner") === "1";
    const initialCompleted = shell.getAttribute("data-video-completed") === "1";
    const initialWatched = parseFloat(shell.getAttribute("data-watched-seconds") || "0") || 0;
    const initialDuration = parseFloat(shell.getAttribute("data-duration-seconds") || "0") || 0;

    let currentVideoId = activeLang === "hi" ? videoIdHi : videoIdEn;
    if (!currentVideoId) return;

    const shieldEl = document.getElementById("ytVideoShield");
    const posterImg = document.getElementById("ytPosterImg");
    const posterOverlay = document.getElementById("ytPosterOverlay");
    const centerPlayBtn = document.getElementById("ytCenterPlayBtn");
    const playPauseBtn = document.getElementById("ytPlayPauseBtn");
    const rewindBtn = document.getElementById("ytRewindBtn");
    const muteBtn = document.getElementById("ytMuteBtn");
    const ccBtn = document.getElementById("ytCcBtn");
    const ccStateEl = document.getElementById("ytCcState");
    const voiceGuideBtn = document.getElementById("ytVoiceGuideBtn");
    const voiceGuideLabel = document.getElementById("ytVoiceGuideLabel");
    const langActiveNote = document.getElementById("ytLangActiveNote");
    const progressTrack = document.getElementById("ytProgressTrack");
    const progressFill = document.getElementById("ytProgressFill");
    const watchedFill = document.getElementById("ytWatchedFill");
    const timeLabel = document.getElementById("ytTimeLabel");
    const statusBadge = document.getElementById("ytWatchStatusBadge");
    const warningEl = document.getElementById("ytSkipWarning");
    const successEl = document.getElementById("ytCompleteBanner");
    const moduleStatusBadge = document.getElementById("moduleProgressBadge");
    const completeActionBtn = document.getElementById("moduleCompleteBtn");
    const completeHintEl = document.getElementById("moduleCompleteHint");

    const langBtnEn = document.getElementById("langBtnEn");
    const langBtnHi = document.getElementById("langBtnHi");
    const subtitleLangLabel = document.getElementById("subtitleLangLabel");
    const subtitleListEn = document.getElementById("subtitleListEn");
    const subtitleListHi = document.getElementById("subtitleListHi");

    let player = null;
    let duration = initialDuration;
    let maxWatched = initialWatched;
    let videoCompleted = initialCompleted;
    let subtitlesEnabled = true;
    let monitorTimer = null;
    let lastSyncedAt = 0;
    let warningTimeout = null;
    let resumeSeekTarget = 0;
    let resumeAutoPlay = false;
    let voiceGuideActive = false;

    if (voiceGuideBtn && !("speechSynthesis" in window)) {
        voiceGuideBtn.classList.add("d-none");
    }

    function formatTime(sec) {
        const s = Math.max(0, Math.floor(sec || 0));
        const m = Math.floor(s / 60);
        const rem = s % 60;
        return `${String(m).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
    }

    function showWarning(msg) {
        if (!warningEl) return;
        warningEl.textContent = msg;
        warningEl.classList.remove("d-none");
        clearTimeout(warningTimeout);
        warningTimeout = setTimeout(() => {
            warningEl.classList.add("d-none");
        }, 3500);
    }

    function hidePoster() {
        if (posterImg) posterImg.classList.add("d-none");
        if (posterOverlay) posterOverlay.classList.add("d-none");
    }

    function showPosterForLang(lang) {
        if (posterImg) {
            const nextThumb = lang === "hi" && thumbHi ? thumbHi : thumbEn;
            if (nextThumb) posterImg.src = nextThumb;
            posterImg.classList.remove("d-none");
        }
        if (posterOverlay) posterOverlay.classList.remove("d-none");
    }

    function getComputedPercent(maxPct) {
        if (videoCompleted) return 100;
        if (!duration || duration <= 0 || maxWatched <= 0) return 0;
        return Math.min(99, Math.max(1, Math.round(maxPct)));
    }

    function updateCompletionUI() {
        if (statusBadge) {
            statusBadge.className = "badge bg-success-subtle text-success fw-semibold px-3 py-2";
            statusBadge.innerHTML = '<i class="bi bi-check-circle-fill me-1"></i> Full Video Watched';
        }
        if (successEl) {
            successEl.classList.remove("d-none");
        }
        if (moduleStatusBadge) {
            moduleStatusBadge.style.background = "#E6FBF5";
            moduleStatusBadge.style.color = "#059669";
            moduleStatusBadge.innerHTML = '<i class="bi bi-check-circle-fill me-1"></i> Completed &bull; 100%';
        }
        if (completeActionBtn) {
            completeActionBtn.disabled = false;
            completeActionBtn.classList.remove("opacity-50");
            completeActionBtn.innerHTML = '<i class="bi bi-check-lg"></i> Module Completed';
        }
        if (completeHintEl) {
            completeHintEl.classList.add("d-none");
        }
    }

    function updateProgressBar(current) {
        if (!duration || duration <= 0) return;
        const pct = Math.min(100, Math.max(0, (current / duration) * 100));
        const maxPct = Math.min(100, Math.max(0, (maxWatched / duration) * 100));
        if (progressFill) progressFill.style.width = `${pct}%`;
        if (watchedFill) watchedFill.style.width = `${maxPct}%`;
        if (timeLabel) timeLabel.textContent = `${formatTime(current)} / ${formatTime(duration)}`;

        const pctRound = getComputedPercent(maxPct);
        if (statusBadge && !videoCompleted) {
            statusBadge.innerHTML = `<i class="bi bi-lock-fill me-1"></i> ${pctRound}% watched (No skip)`;
        }
        if (moduleStatusBadge && !videoCompleted) {
            moduleStatusBadge.innerHTML = `<i class="bi bi-hourglass-split me-1"></i> In Progress &bull; ${pctRound}%`;
        }
    }

    async function syncProgress(completedFlag) {
        if (!isLearner || !progressUrl) return;
        try {
            const resp = await fetch(progressUrl, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfToken || "",
                },
                body: JSON.stringify({
                    watched_seconds: Math.floor(maxWatched),
                    duration_seconds: Math.floor(duration),
                    completed: Boolean(completedFlag),
                }),
            });
            if (!resp.ok) return;
            const data = await resp.json();
            if (data.video_completed) {
                videoCompleted = true;
                updateCompletionUI();
            } else if (typeof data.progress_percent === "number" && moduleStatusBadge && !videoCompleted) {
                moduleStatusBadge.innerHTML = `<i class="bi bi-hourglass-split me-1"></i> In Progress &bull; ${data.progress_percent}%`;
            }
        } catch (err) {
            // Silent fallback; next tick will retry
        }
    }

    function setPlayingVisual(isPlaying) {
        if (isPlaying) {
            hidePoster();
        }
        if (centerPlayBtn) {
            centerPlayBtn.classList.toggle("d-none", isPlaying);
        }
        if (playPauseBtn) {
            playPauseBtn.innerHTML = isPlaying
                ? '<i class="bi bi-pause-fill"></i> Pause'
                : '<i class="bi bi-play-fill"></i> Play';
        }
    }

    function applySubtitlesState() {
        if (ccStateEl) {
            ccStateEl.textContent = subtitlesEnabled ? "ON" : "OFF";
        }
        if (ccBtn) {
            ccBtn.className = subtitlesEnabled
                ? "btn btn-sm btn-light fw-semibold"
                : "btn btn-sm btn-outline-light";
        }
        if (player && typeof player.loadModule === "function") {
            try {
                if (subtitlesEnabled) {
                    player.loadModule("captions");
                    const tracks = typeof player.getOption === "function"
                        ? player.getOption("captions", "tracklist")
                        : null;
                    if (Array.isArray(tracks) && tracks.length > 0) {
                        const direct = tracks.find(
                            (t) => t.languageCode && t.languageCode.toLowerCase().startsWith(activeLang)
                        );
                        if (direct) {
                            player.setOption("captions", "track", { languageCode: direct.languageCode });
                        } else {
                            player.setOption("captions", "track", {
                                languageCode: tracks[0].languageCode,
                                translationLanguage: { languageCode: activeLang },
                            });
                        }
                    } else {
                        player.setOption("captions", "track", { languageCode: activeLang });
                    }
                } else {
                    player.unloadModule("captions");
                }
            } catch (e) {
                // Ignore if captions track unavailable for current video
            }
        }
    }

    function stopVoiceGuide() {
        voiceGuideActive = false;
        if ("speechSynthesis" in window) {
            window.speechSynthesis.cancel();
        }
        if (voiceGuideBtn) {
            voiceGuideBtn.className = "btn btn-sm btn-outline-light";
        }
        if (voiceGuideLabel) {
            voiceGuideLabel.textContent = "Voice Guide";
        }
        if (player && typeof player.unMute === "function") {
            player.unMute();
            if (muteBtn) {
                muteBtn.innerHTML = '<i class="bi bi-volume-up-fill"></i>';
                muteBtn.title = "Mute";
            }
        }
    }

    function startVoiceGuide() {
        if (!("speechSynthesis" in window)) return;
        const listEl = activeLang === "hi" ? subtitleListHi : subtitleListEn;
        if (!listEl) return;
        const lines = Array.from(listEl.querySelectorAll("li")).map((li) => li.textContent.trim()).filter(Boolean);
        if (!lines.length) return;

        window.speechSynthesis.cancel();
        voiceGuideActive = true;
        if (voiceGuideBtn) {
            voiceGuideBtn.className = "btn btn-sm btn-info text-dark fw-semibold";
        }
        if (voiceGuideLabel) {
            voiceGuideLabel.textContent = activeLang === "hi" ? "Stop Hindi Voice" : "Stop Voice";
        }
        if (player && typeof player.mute === "function") {
            player.mute();
            if (muteBtn) {
                muteBtn.innerHTML = '<i class="bi bi-volume-mute-fill"></i>';
                muteBtn.title = "Unmute";
            }
        }

        const utterance = new SpeechSynthesisUtterance(lines.join(" "));
        utterance.lang = activeLang === "hi" ? "hi-IN" : "en-IN";
        utterance.rate = 0.96;
        utterance.onend = () => stopVoiceGuide();
        utterance.onerror = () => stopVoiceGuide();
        window.speechSynthesis.speak(utterance);
    }

    function updateLanguageChrome() {
        if (langBtnEn && langBtnHi) {
            langBtnEn.className = `btn ${activeLang === "en" ? "btn-primary" : "btn-outline-primary"} px-3`;
            langBtnHi.className = `btn ${activeLang === "hi" ? "btn-primary" : "btn-outline-primary"} px-3`;
        }
        if (subtitleLangLabel) {
            subtitleLangLabel.textContent = activeLang === "hi" ? "हिन्दी (Hindi)" : "English";
        }
        if (langActiveNote) {
            const label = activeLang === "hi" ? "हिन्दी (Hindi)" : "English";
            langActiveNote.innerHTML = `<i class="bi bi-translate me-1"></i> ${label} CC &bull; No skip`;
        }
        if (subtitleListEn && subtitleListHi) {
            subtitleListEn.classList.toggle("d-none", activeLang === "hi");
            subtitleListHi.classList.toggle("d-none", activeLang !== "hi");
        }
    }

    function switchLanguage(newLang) {
        if (newLang === activeLang) return;

        const targetVideoId = newLang === "hi" ? videoIdHi : videoIdEn;
        const isSameVideo = targetVideoId === currentVideoId;
        const wasVoiceGuideOn = voiceGuideActive;
        if (voiceGuideActive) stopVoiceGuide();

        activeLang = newLang;
        currentVideoId = targetVideoId;
        updateLanguageChrome();

        stopMonitor();

        if (isSameVideo) {
            const currentPos = (player && typeof player.getCurrentTime === "function")
                ? (player.getCurrentTime() || 0)
                : 0;
            const YTState = window.YT ? window.YT.PlayerState : null;
            resumeSeekTarget = currentPos;
            resumeAutoPlay = Boolean(
                player && YTState && typeof player.getPlayerState === "function" &&
                player.getPlayerState() === YTState.PLAYING
            );

            if (resumeSeekTarget > 0 || resumeAutoPlay) {
                hidePoster();
            }

            if (player && typeof player.destroy === "function") {
                player.destroy();
                player = null;
            }
            if (!document.getElementById("ytPlayerMount")) {
                const mount = document.createElement("div");
                mount.id = "ytPlayerMount";
                const ratioBox = shell.querySelector(".ratio");
                if (ratioBox) ratioBox.prepend(mount);
            }
            if (window.YT && typeof window.YT.Player === "function") {
                initYTPlayer();
            }
        } else {
            resumeSeekTarget = 0;
            resumeAutoPlay = false;
            maxWatched = videoCompleted ? maxWatched : 0;
            duration = 0;
            if (progressFill) progressFill.style.width = "0%";
            if (watchedFill) watchedFill.style.width = "0%";
            if (timeLabel) timeLabel.textContent = "00:00 / 00:00";
            setPlayingVisual(false);
            showPosterForLang(activeLang);

            if (player && typeof player.cueVideoById === "function") {
                player.cueVideoById({ videoId: currentVideoId, startSeconds: 0 });
            }
        }

        if (wasVoiceGuideOn) {
            startVoiceGuide();
        }
    }

    function startMonitor() {
        stopMonitor();
        monitorTimer = setInterval(() => {
            if (!player || typeof player.getCurrentTime !== "function") return;
            const d = player.getDuration() || 0;
            if (d > 0) duration = d;

            if (typeof player.getPlaybackRate === "function" && player.getPlaybackRate() > 1.25) {
                player.setPlaybackRate(1);
                showWarning("Fast-forwarding above 1.25x is disabled for training compliance.");
            }

            const current = player.getCurrentTime() || 0;

            if (!videoCompleted && current > maxWatched + 2.0) {
                player.seekTo(maxWatched, true);
                showWarning("Skipping forward is disabled. Please watch the full video.");
                updateProgressBar(maxWatched);
                return;
            }

            if (current > maxWatched) {
                maxWatched = current;
            }
            updateProgressBar(current);

            const now = Date.now();
            if (isLearner && !videoCompleted && duration > 0 && now - lastSyncedAt >= 5000) {
                lastSyncedAt = now;
                syncProgress(false);
            }
        }, 500);
    }

    function stopMonitor() {
        if (monitorTimer) {
            clearInterval(monitorTimer);
            monitorTimer = null;
        }
    }

    function togglePlay() {
        if (!player || typeof player.getPlayerState !== "function") return;
        const state = player.getPlayerState();
        if (state === window.YT.PlayerState.PLAYING) {
            player.pauseVideo();
        } else {
            hidePoster();
            player.playVideo();
        }
    }

    if (langBtnEn) langBtnEn.addEventListener("click", () => switchLanguage("en"));
    if (langBtnHi) langBtnHi.addEventListener("click", () => switchLanguage("hi"));

    if (shieldEl) {
        shieldEl.addEventListener("click", togglePlay);
        shieldEl.addEventListener("contextmenu", (e) => e.preventDefault());
    }
    if (centerPlayBtn) {
        centerPlayBtn.addEventListener("click", (e) => {
            e.stopPropagation();
            togglePlay();
        });
    }
    if (playPauseBtn) {
        playPauseBtn.addEventListener("click", togglePlay);
    }
    if (rewindBtn) {
        rewindBtn.addEventListener("click", () => {
            if (!player || typeof player.getCurrentTime !== "function") return;
            const target = Math.max(0, (player.getCurrentTime() || 0) - 10);
            player.seekTo(target, true);
            updateProgressBar(target);
        });
    }
    if (muteBtn) {
        muteBtn.addEventListener("click", () => {
            if (!player) return;
            if (player.isMuted()) {
                player.unMute();
                muteBtn.innerHTML = '<i class="bi bi-volume-up-fill"></i>';
                muteBtn.title = "Mute";
            } else {
                player.mute();
                muteBtn.innerHTML = '<i class="bi bi-volume-mute-fill"></i>';
                muteBtn.title = "Unmute";
            }
        });
    }
    if (ccBtn) {
        ccBtn.addEventListener("click", () => {
            subtitlesEnabled = !subtitlesEnabled;
            applySubtitlesState();
        });
    }
    if (voiceGuideBtn) {
        voiceGuideBtn.addEventListener("click", () => {
            if (voiceGuideActive) {
                stopVoiceGuide();
            } else {
                startVoiceGuide();
            }
        });
    }
    if (progressTrack) {
        progressTrack.addEventListener("click", (e) => {
            if (!player || !duration) return;
            const rect = progressTrack.getBoundingClientRect();
            const ratio = Math.min(1, Math.max(0, (e.clientX - rect.left) / rect.width));
            const targetTime = ratio * duration;
            if (!videoCompleted && targetTime > maxWatched) {
                showWarning("You cannot skip ahead. You may only jump back to already-watched parts.");
                return;
            }
            player.seekTo(targetTime, true);
            updateProgressBar(targetTime);
        });
    }

    function initYTPlayer() {
        const startSec = Math.floor(resumeSeekTarget || 0);
        player = new window.YT.Player("ytPlayerMount", {
            videoId: currentVideoId,
            host: "https://www.youtube-nocookie.com",
            playerVars: {
                controls: 0,
                disablekb: 1,
                fs: 0,
                rel: 0,
                modestbranding: 1,
                iv_load_policy: 3,
                cc_load_policy: 1,
                cc_lang_pref: activeLang,
                hl: activeLang,
                start: startSec > 0 ? startSec : undefined,
                playsinline: 1,
                origin: window.location.origin,
            },
            events: {
                onReady: (event) => {
                    const d = event.target.getDuration() || 0;
                    if (d > 0) duration = d;
                    if (videoCompleted && duration > 0) {
                        maxWatched = Math.max(maxWatched, duration);
                    }
                    const targetTime = resumeSeekTarget > 0 ? resumeSeekTarget : 0;
                    if (targetTime > 0) {
                        event.target.seekTo(targetTime, true);
                    }
                    updateProgressBar(targetTime);
                    applySubtitlesState();
                    if (resumeAutoPlay) {
                        hidePoster();
                        event.target.playVideo();
                    }
                    resumeSeekTarget = 0;
                    resumeAutoPlay = false;
                },
                onStateChange: (event) => {
                    const YTState = window.YT.PlayerState;
                    if (event.data === YTState.PLAYING) {
                        setPlayingVisual(true);
                        applySubtitlesState();
                        startMonitor();
                    } else if (event.data === YTState.PAUSED) {
                        setPlayingVisual(false);
                        stopMonitor();
                        if (isLearner && !videoCompleted && duration > 0) {
                            syncProgress(false);
                        }
                    } else if (event.data === YTState.ENDED) {
                        setPlayingVisual(false);
                        stopMonitor();
                        const d = event.target.getDuration() || duration;
                        if (d > 0) duration = d;

                        if (!videoCompleted && duration > 0 && maxWatched < duration - 3) {
                            event.target.seekTo(maxWatched, true);
                            event.target.playVideo();
                            showWarning("Please watch the entire video without skipping to complete the module.");
                            return;
                        }

                        if (duration > 0) {
                            maxWatched = duration;
                            updateProgressBar(duration);
                        }
                        if (isLearner) {
                            syncProgress(true);
                        } else {
                            videoCompleted = true;
                            updateCompletionUI();
                        }
                    }
                },
                onError: () => {
                    showWarning("Video could not be loaded inside the embedded player. Please check your internet connection.");
                },
            },
        });
    }

    window.addEventListener("beforeunload", () => {
        if (voiceGuideActive && "speechSynthesis" in window) {
            window.speechSynthesis.cancel();
        }
    });

    if (window.YT && typeof window.YT.Player === "function") {
        initYTPlayer();
    } else {
        const prevReady = window.onYouTubeIframeAPIReady;
        window.onYouTubeIframeAPIReady = () => {
            if (typeof prevReady === "function") prevReady();
            initYTPlayer();
        };
        if (!document.querySelector('script[src="https://www.youtube.com/iframe_api"]')) {
            const tag = document.createElement("script");
            tag.src = "https://www.youtube.com/iframe_api";
            document.head.appendChild(tag);
        }
    }
});
