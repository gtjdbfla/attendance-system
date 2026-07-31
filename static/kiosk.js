const mainScreen = document.getElementById("main-screen");
const enrollScreen = document.getElementById("enroll-screen");
const waitScreen = document.getElementById("wait-screen");
const resultOverlay = document.getElementById("result-overlay");
const resultName = document.getElementById("result-name");
const resultSub = document.getElementById("result-sub");
const waitStatus = document.getElementById("wait-status");
const mainStatus = document.getElementById("main-status");
const enrollStatus = document.getElementById("enroll-status");
const enrollNameInput = document.getElementById("enroll-name");
const keyboard = new VirtualKeyboard(enrollNameInput, document.getElementById("keyboard"));
const cameraPreview = document.getElementById("camera-preview");

function startCameraPreview() {
  cameraPreview.classList.remove("hidden");
  cameraPreview.src = "/api/camera/stream?t=" + Date.now();
}

function stopCameraPreview() {
  cameraPreview.src = "";
  cameraPreview.classList.add("hidden");
}

cameraPreview.addEventListener("error", () => {
  cameraPreview.classList.add("hidden");
});

function wait(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

const CAMERA_WARMUP_MS = 1000;

function showScreen(screen) {
  [mainScreen, enrollScreen, waitScreen].forEach((s) => s.classList.add("hidden"));
  screen.classList.remove("hidden");
}

function updateClock() {
  const now = new Date();
  document.getElementById("clock").textContent = now.toLocaleString("ko-KR", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  });
}
setInterval(updateClock, 1000);
updateClock();

async function runAttendanceAction(endpoint, waitingText) {
  waitStatus.textContent = "카메라를 켜는 중...";
  showScreen(waitScreen);
  startCameraPreview();
  mainStatus.textContent = "";
  try {
    await wait(CAMERA_WARMUP_MS);
    waitStatus.textContent = waitingText;
    const res = await fetch(endpoint, { method: "POST" });
    const data = await res.json();
    showResult(data);
  } catch (e) {
    stopCameraPreview();
    showScreen(mainScreen);
    mainStatus.textContent = "서버와 통신할 수 없습니다.";
  }
}

function showResult(data) {
  stopCameraPreview();
  resultOverlay.classList.remove("success", "fail");
  if (data.success) {
    resultOverlay.classList.add("success");
    resultName.textContent = data.name || "";
    resultSub.textContent = data.message || "완료!";
  } else {
    resultOverlay.classList.add("fail");
    resultName.textContent = "인식 실패";
    resultSub.textContent = data.message || "다시 시도해주세요";
  }
  resultOverlay.classList.remove("hidden");
  setTimeout(() => {
    resultOverlay.classList.add("hidden");
    showScreen(mainScreen);
  }, 2500);
}

document.getElementById("checkin-btn").addEventListener("click", () => {
  runAttendanceAction("/api/attendance/check", "얼굴을 확인하고 있습니다...");
});

document.getElementById("checkout-btn").addEventListener("click", () => {
  runAttendanceAction("/api/attendance/checkout", "얼굴을 확인하고 있습니다...");
});

document.getElementById("enroll-btn").addEventListener("click", () => {
  enrollNameInput.value = "";
  enrollStatus.textContent = "";
  showScreen(enrollScreen);
  keyboard.show();
});

enrollNameInput.addEventListener("focus", () => keyboard.show());

document.getElementById("enroll-cancel").addEventListener("click", () => {
  keyboard.hide();
  showScreen(mainScreen);
});

document.getElementById("screen-off-btn").addEventListener("click", async (e) => {
  e.stopPropagation();
  if (!confirm("화면을 끄시겠습니까?\n화면을 터치하면 다시 켜집니다.")) return;
  try {
    const res = await fetch("/api/system/screen-off", { method: "POST" });
    if (res.ok) {
      document.addEventListener("click", wakeScreen, { once: true, capture: true });
    } else {
      const err = await res.json();
      mainStatus.textContent = err.detail || "화면 끄기에 실패했습니다.";
    }
  } catch (e) {
    mainStatus.textContent = "화면 끄기에 실패했습니다.";
  }
});

async function wakeScreen() {
  try {
    await fetch("/api/system/screen-on", { method: "POST" });
  } catch (e) {
    // screen is already off and unreachable via UI feedback at this point; nothing more to show
  }
}

document.getElementById("enroll-submit").addEventListener("click", async () => {
  const name = enrollNameInput.value.trim();
  if (!name) {
    enrollStatus.textContent = "이름을 입력해주세요.";
    return;
  }
  waitStatus.textContent = "카메라를 켜는 중...";
  keyboard.hide();
  showScreen(waitScreen);
  startCameraPreview();
  try {
    await wait(CAMERA_WARMUP_MS);
    waitStatus.textContent = `${name}님, 얼굴을 3번 촬영합니다. 정면을 봐주세요...`;
    const res = await fetch("/api/people", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, shots: 3 }),
    });
    stopCameraPreview();
    if (res.ok) {
      const person = await res.json();
      resultOverlay.classList.remove("fail");
      resultOverlay.classList.add("success");
      resultName.textContent = person.name;
      resultSub.textContent = "등록 완료!";
      resultOverlay.classList.remove("hidden");
      setTimeout(() => {
        resultOverlay.classList.add("hidden");
        showScreen(mainScreen);
      }, 2000);
    } else {
      const err = await res.json();
      showScreen(enrollScreen);
      enrollStatus.textContent = err.detail || "등록에 실패했습니다.";
    }
  } catch (e) {
    stopCameraPreview();
    showScreen(enrollScreen);
    enrollStatus.textContent = "서버와 통신할 수 없습니다.";
  }
});
