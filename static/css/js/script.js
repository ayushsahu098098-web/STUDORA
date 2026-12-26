
console.log("STUDORA JavaScript loaded!");

let elapsedSeconds = 0;
let timerInterval = null;
let isRunning = false;

function updateTimerDisplay() {
    const hours = Math.floor(elapsedSeconds / 3600);
    const minutes = Math.floor((elapsedSeconds % 3600) / 60);
    const seconds = elapsedSeconds % 60;

    const display = document.getElementById("timerDisplay");

    if (display) {
        display.textContent =
            String(hours).padStart(2, "0") + ":" +
            String(minutes).padStart(2, "0") + ":" +
            String(seconds).padStart(2, "0");
    }
}

function startTimer() {
    console.log("Start button clicked!");

    if (isRunning) return;

    isRunning = true;

    document.getElementById("startBtn").disabled = true;
    document.getElementById("pauseBtn").disabled = false;
    document.getElementById("finishBtn").disabled = false;

    timerInterval = setInterval(function () {
        elapsedSeconds++;
        updateTimerDisplay();
    }, 1000);
}

function pauseTimer() {
    if (!isRunning) return;

    clearInterval(timerInterval);
    timerInterval = null;
    isRunning = false;

    document.getElementById("startBtn").disabled = false;
    document.getElementById("pauseBtn").disabled = true;
    document.getElementById("startBtn").textContent = "▶ Resume";
}

function finishTimer() {
    if (isRunning) {
        clearInterval(timerInterval);
        timerInterval = null;
        isRunning = false;
    }

    if (elapsedSeconds < 1) {
        alert("Please study for at least one second!");
        return;
    }

    if (!confirm("Save your study session?")) return;

    document.getElementById("durationInput").value = elapsedSeconds;
    document.getElementById("saveStudyForm").submit();
}
