const rowsEl = document.getElementById("rows");
const countEl = document.getElementById("count");
const emptyEl = document.getElementById("empty");
const connEl = document.getElementById("conn");
const pageTitleEl = document.getElementById("page-title");
const peopleGridEl = document.getElementById("people-grid");
const peopleEmptyEl = document.getElementById("people-empty");
const tabBtnAttendance = document.getElementById("tab-btn-attendance");
const tabBtnPeople = document.getElementById("tab-btn-people");
const tabAttendance = document.getElementById("tab-attendance");
const tabPeople = document.getElementById("tab-people");
const dateTodayBtn = document.getElementById("date-today-btn");
const dateDisplayLabelEl = document.getElementById("date-display-label");
const calMonthLabelEl = document.getElementById("cal-month-label");
const calDaysEl = document.getElementById("calendar-days");
const calPrevBtn = document.getElementById("cal-prev");
const calNextBtn = document.getElementById("cal-next");

function todayIso() {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

let selectedDate = todayIso();
let [calendarViewYear, calendarViewMonth] = selectedDate.split("-").map(Number);
calendarViewMonth -= 1;

function updateDateLabel() {
  const [y, m, d] = selectedDate.split("-").map(Number);
  dateDisplayLabelEl.textContent = `${y}년 ${m}월 ${d}일`;
}

function renderCalendar() {
  calMonthLabelEl.textContent = `${calendarViewYear}년 ${calendarViewMonth + 1}월`;
  calDaysEl.innerHTML = "";

  const startWeekday = new Date(calendarViewYear, calendarViewMonth, 1).getDay();
  const daysInMonth = new Date(calendarViewYear, calendarViewMonth + 1, 0).getDate();
  const today = todayIso();

  for (let i = 0; i < startWeekday; i++) {
    const filler = document.createElement("button");
    filler.className = "calendar-day other-month";
    filler.disabled = true;
    calDaysEl.appendChild(filler);
  }

  for (let day = 1; day <= daysInMonth; day++) {
    const dateStr = `${calendarViewYear}-${String(calendarViewMonth + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "calendar-day";
    btn.textContent = day;
    if (dateStr === today) btn.classList.add("today");
    if (dateStr === selectedDate) btn.classList.add("selected");
    btn.addEventListener("click", () => {
      selectedDate = dateStr;
      updateDateLabel();
      renderCalendar();
      loadAttendance();
    });
    calDaysEl.appendChild(btn);
  }
}

calPrevBtn.addEventListener("click", () => {
  calendarViewMonth -= 1;
  if (calendarViewMonth < 0) {
    calendarViewMonth = 11;
    calendarViewYear -= 1;
  }
  renderCalendar();
});

calNextBtn.addEventListener("click", () => {
  calendarViewMonth += 1;
  if (calendarViewMonth > 11) {
    calendarViewMonth = 0;
    calendarViewYear += 1;
  }
  renderCalendar();
});

updateDateLabel();
renderCalendar();

function fmtTime(iso) {
  const d = new Date(iso);
  return d.toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function fmtDuration(checkedAtIso, checkedOutAtIso) {
  if (!checkedOutAtIso) return "-";
  const minutes = Math.max(0, Math.floor((new Date(checkedOutAtIso) - new Date(checkedAtIso)) / 60000));
  const hours = Math.floor(minutes / 60);
  return `${hours}시간 ${minutes % 60}분`;
}

function updateCount() {
  const n = rowsEl.children.length;
  countEl.textContent = `${n}명 출근`;
  emptyEl.classList.toggle("hidden", n > 0);
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

function addRow(rec, isNew) {
  const tr = document.createElement("tr");
  tr.dataset.id = rec.id;
  tr.dataset.checkedAt = rec.checked_at;
  if (isNew) tr.classList.add("new-row");
  tr.innerHTML = `
    <td>${escapeHtml(rec.name)}</td>
    <td>${fmtTime(rec.checked_at)}</td>
    <td class="checkout-cell">${rec.checked_out_at ? fmtTime(rec.checked_out_at) : "-"}</td>
    <td class="duration-cell">${fmtDuration(rec.checked_at, rec.checked_out_at)}</td>
    <td>${(rec.score ?? 0).toFixed(3)}</td>`;
  rowsEl.prepend(tr);
  updateCount();
}

function applyCheckout(data) {
  const row = rowsEl.querySelector(`tr[data-id="${data.id}"]`);
  if (!row) return;
  row.querySelector(".checkout-cell").textContent = fmtTime(data.checked_out_at);
  row.querySelector(".duration-cell").textContent = fmtDuration(row.dataset.checkedAt, data.checked_out_at);
  row.classList.remove("new-row");
  void row.offsetWidth; // restart the flash animation
  row.classList.add("new-row");
}

function fmtDate(iso) {
  const d = new Date(iso);
  return d.toLocaleDateString("ko-KR", { year: "numeric", month: "2-digit", day: "2-digit" });
}

function buildPersonCard(person) {
  const card = document.createElement("div");
  card.className = "person-card";

  const avatar = document.createElement("div");
  avatar.className = "person-avatar";

  const img = document.createElement("img");
  img.src = `/api/people/${person.id}/photo`;
  img.alt = person.name;

  const fallback = document.createElement("div");
  fallback.className = "fallback";
  fallback.textContent = person.name.slice(0, 1);
  fallback.style.display = "none";

  img.addEventListener("error", () => {
    img.style.display = "none";
    fallback.style.display = "block";
  });

  avatar.appendChild(img);
  avatar.appendChild(fallback);

  const name = document.createElement("div");
  name.className = "person-name";
  name.textContent = person.name;

  const meta = document.createElement("div");
  meta.className = "person-meta";
  meta.textContent = `ID ${person.id} · 등록일 ${fmtDate(person.created_at)}`;

  const deleteBtn = document.createElement("button");
  deleteBtn.className = "delete-btn";
  deleteBtn.textContent = "삭제";
  deleteBtn.addEventListener("click", async () => {
    const ok = confirm(`${person.name}님을 삭제하시겠습니까?\n관련된 출근/퇴근 기록도 모두 함께 삭제됩니다.`);
    if (!ok) return;
    const res = await fetch(`/api/people/${person.id}`, { method: "DELETE" });
    if (res.ok) {
      card.remove();
      peopleEmptyEl.classList.toggle("hidden", peopleGridEl.children.length > 0);
    } else {
      alert("삭제에 실패했습니다.");
    }
  });

  card.appendChild(avatar);
  card.appendChild(name);
  card.appendChild(meta);
  card.appendChild(deleteBtn);
  return card;
}

async function loadPeople() {
  const res = await fetch("/api/people");
  const data = await res.json();
  peopleGridEl.innerHTML = "";
  data.forEach((person) => peopleGridEl.appendChild(buildPersonCard(person)));
  peopleEmptyEl.classList.toggle("hidden", data.length > 0);
}

function showTab(tab) {
  const isAttendance = tab === "attendance";
  tabAttendance.classList.toggle("hidden", !isAttendance);
  tabPeople.classList.toggle("hidden", isAttendance);
  tabBtnAttendance.classList.toggle("active", isAttendance);
  tabBtnPeople.classList.toggle("active", !isAttendance);
  pageTitleEl.textContent = isAttendance ? "출석 현황" : "등록 인원";
  countEl.classList.toggle("hidden", !isAttendance);
  if (!isAttendance) loadPeople();
}

tabBtnAttendance.addEventListener("click", () => showTab("attendance"));
tabBtnPeople.addEventListener("click", () => showTab("people"));

async function loadAttendance() {
  const res = await fetch(`/api/attendance?date=${selectedDate}`);
  const data = await res.json();
  rowsEl.innerHTML = "";
  data.forEach((rec) => addRow(rec, false));
  updateCount();
}

dateTodayBtn.addEventListener("click", () => {
  selectedDate = todayIso();
  const [y, m] = selectedDate.split("-").map(Number);
  calendarViewYear = y;
  calendarViewMonth = m - 1;
  updateDateLabel();
  renderCalendar();
  loadAttendance();
});

function connectWs() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${proto}://${location.host}/ws/attendance`);

  ws.onopen = () => {
    connEl.textContent = "실시간 연결됨";
    connEl.classList.add("live");
  };
  ws.onclose = () => {
    connEl.textContent = "재연결 중...";
    connEl.classList.remove("live");
    setTimeout(connectWs, 2000);
  };
  ws.onerror = () => ws.close();
  ws.onmessage = (evt) => {
    if (selectedDate !== todayIso()) return; // viewing a past date - live updates don't apply
    const data = JSON.parse(evt.data);
    if (data.type === "attendance") {
      addRow(data, true);
    } else if (data.type === "checkout") {
      applyCheckout(data);
    }
  };
}

loadAttendance();
connectWs();
