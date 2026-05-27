document.addEventListener("DOMContentLoaded", function () {
  bindAdminRunButton();
  initStudentPage();
  initTeacherPage();
  initAdminPage();
  initManualAdjust();
});

// =========================
// 全局状态：当前周次
// =========================
let studentCurrentWeek = 1;
let studentAllSchedules = [];
let studentMaxWeek = 5;

let teacherCurrentWeek = 1;
let teacherAllSchedules = [];
let teacherMaxWeek = 5;

let adminCurrentWeek = 1;
let adminAllSchedules = [];
let adminMaxWeek = 5;

// =========================
// 工具函数
// =========================

function parseWeeks(weeksStr) {
  if (!weeksStr) return new Set();
  const weeks = new Set();
  for (const part of weeksStr.split(',')) {
    const trimmed = part.trim();
    if (!trimmed) continue;
    if (trimmed.includes('-')) {
      const [start, end] = trimmed.split('-').map(Number);
      for (let w = start; w <= end; w++) weeks.add(w);
    } else {
      weeks.add(Number(trimmed));
    }
  }
  return weeks;
}

function getMaxWeek(schedules) {
  let maxWeek = 5;
  for (const item of schedules) {
    const weeks = parseWeeks(item.weeks);
    for (const w of weeks) {
      if (w > maxWeek) maxWeek = w;
    }
  }
  return maxWeek;
}

function filterSchedulesByWeek(schedules, week) {
  return schedules.filter(item => {
    const weeks = parseWeeks(item.weeks);
    return weeks.has(week);
  });
}

function formatWeekDay(day) {
  const map = { 1: "周一", 2: "周二", 3: "周三", 4: "周四", 5: "周五", 6: "周六", 7: "周日" };
  return map[day] || "--";
}

function countUnique(arr) {
  return new Set(arr.filter(Boolean)).size;
}

function setText(id, value) {
  const el = document.getElementById(id);
  if (el) el.textContent = value ?? "--";
}

function pickColor(index) {
  const colors = ["blue", "purple", "green", "orange", "pink"];
  return colors[index % colors.length];
}

// =========================
// 教务端 - 排课运行
// =========================

function bindAdminRunButton() {
  const runBtn = document.getElementById("runScheduleBtn");
  if (!runBtn) return;

  runBtn.addEventListener("click", async function () {
    runBtn.disabled = true;
    runBtn.textContent = "排课中...";

    try {
      const response = await fetch("/api/schedule/run", { method: "POST" });
      const data = await response.json();

      if (data.success) {
        alert(
          `排课完成！\n排课记录数: ${data.schedule_count}\n硬冲突: ${data.hard_conflicts}\n耗时: ${data.execution_time.toFixed(2)} 秒`
        );
        await initAdminPage();
      } else {
        alert("排课失败: " + (data.message || "未知错误"));
      }
    } catch (error) {
      console.error(error);
      alert("接口调用失败，请检查后端是否正常运行。");
    } finally {
      runBtn.disabled = false;
      runBtn.textContent = "开始排课";
    }
  });
}

// =========================
// 学生端
// =========================

async function initStudentPage() {
  const main = document.querySelector('[data-page="student"]');
  if (!main) return;

  const studentId = main.dataset.studentId;
  if (!studentId) return;

  try {
    const response = await fetch(`/api/student/${studentId}/schedule`);
    const data = await response.json();

    renderStudentInfo(data.student);
    studentAllSchedules = data.schedules || [];
    studentMaxWeek = getMaxWeek(studentAllSchedules);
    studentCurrentWeek = 1;

    renderStudentSchedules(studentAllSchedules);
    bindStudentWeekNavigation();
  } catch (error) {
    console.error(error);
    renderStudentLoadError();
  }
}

function bindStudentWeekNavigation() {
  const prevBtn = document.getElementById("studentPrevWeek");
  const nextBtn = document.getElementById("studentNextWeek");

  if (prevBtn) {
    prevBtn.onclick = function () {
      if (studentCurrentWeek > 1) {
        studentCurrentWeek--;
        renderStudentWeekView();
      }
    };
  }

  if (nextBtn) {
    nextBtn.onclick = function () {
      if (studentCurrentWeek < studentMaxWeek) {
        studentCurrentWeek++;
        renderStudentWeekView();
      }
    };
  }
}

function renderStudentWeekView() {
  const label = document.getElementById("studentWeekLabel");
  if (label) label.textContent = `第 ${studentCurrentWeek} 周`;

  const filtered = filterSchedulesByWeek(studentAllSchedules, studentCurrentWeek);
  renderStudentGrid(filtered);
}

function renderStudentInfo(student) {
  if (!student) return;

  setText("studentName", student.name);
  setText("studentCode", student.student_id);
  setText("studentGrade", student.grade);
  setText("studentMajor", student.major);
  setText("studentStatus", student.status);

  setText("studentProfileName", student.name);
  setText("studentProfileCode", `学号：${student.student_id}`);
  setText("studentProfileMajor", `${student.grade || ""}${student.major || ""}`);
}

function renderStudentSchedules(schedules) {
  const tbody = document.getElementById("studentCourseTableBody");
  const emptyNotice = document.getElementById("studentEmptyNotice");

  if (!tbody) return;

  tbody.innerHTML = "";

  setText("studentScheduleCount", schedules.length);
  setText("studentStatSchedule", schedules.length);
  setText("studentStatDays", countUnique(schedules.map(x => x.week_day)));
  setText("studentStatCourses", countUnique(schedules.map(x => x.course_name)));
  setText("studentStatClasses", countUnique(schedules.map(x => x.teaching_class_code || x.teaching_class_id)));

  if (!schedules.length) {
    if (emptyNotice) emptyNotice.style.display = "block";
    tbody.innerHTML = `<tr><td colspan="8" class="muted">暂无排课结果</td></tr>`;
    return;
  }

  if (emptyNotice) emptyNotice.style.display = "none";

  schedules.forEach(item => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${item.teaching_class_code || item.teaching_class_id || "--"}</td>
      <td>${item.course_name || "--"}</td>
      <td>${item.teacher_name || "--"}</td>
      <td>${item.classroom_name || "--"}</td>
      <td>${formatWeekDay(item.week_day)}</td>
      <td>${item.start_period ?? "--"}</td>
      <td>${item.duration ?? "--"}</td>
      <td>${item.weeks || "--"}</td>
    `;
    tbody.appendChild(tr);
  });

  // 默认显示第1周
  renderStudentWeekView();
}

function renderStudentGrid(schedules) {
  const grid = document.getElementById("studentScheduleGrid");
  if (!grid) return;
  grid.innerHTML = "";

  schedules.forEach((item, index) => {
    grid.appendChild(buildFullCourseBlock(item, index));
  });
}

// =========================
// 教师端
// =========================

async function initTeacherPage() {
  const main = document.querySelector('[data-page="teacher"]');
  if (!main) return;

  const teacherId = main.dataset.teacherId;
  if (!teacherId) return;

  try {
    const response = await fetch(`/api/teacher/${teacherId}/schedule`);
    const data = await response.json();

    renderTeacherInfo(data.teacher);
    teacherAllSchedules = data.schedules || [];
    teacherMaxWeek = getMaxWeek(teacherAllSchedules);
    teacherCurrentWeek = 1;

    renderTeacherSchedules(teacherAllSchedules, data.teaching_classes || []);
    bindTeacherWeekNavigation();
  } catch (error) {
    console.error(error);
    renderTeacherLoadError();
  }
}

function bindTeacherWeekNavigation() {
  const prevBtn = document.getElementById("teacherPrevWeek");
  const nextBtn = document.getElementById("teacherNextWeek");

  if (prevBtn) {
    prevBtn.onclick = function () {
      if (teacherCurrentWeek > 1) {
        teacherCurrentWeek--;
        renderTeacherWeekView();
      }
    };
  }

  if (nextBtn) {
    nextBtn.onclick = function () {
      if (teacherCurrentWeek < teacherMaxWeek) {
        teacherCurrentWeek++;
        renderTeacherWeekView();
      }
    };
  }
}

function renderTeacherWeekView() {
  const label = document.getElementById("teacherWeekLabel");
  if (label) label.textContent = `第 ${teacherCurrentWeek} 周`;

  const filtered = filterSchedulesByWeek(teacherAllSchedules, teacherCurrentWeek);
  renderTeacherGrid(filtered);
}

function renderTeacherInfo(teacher) {
  if (!teacher) return;

  setText("teacherName", teacher.name);
  setText("teacherCode", teacher.teacher_id);
  setText("teacherDepartment", teacher.department);
  setText("teacherTitle", teacher.title);
  setText("teacherStatus", teacher.status);

  setText("teacherProfileName", teacher.name);
  setText("teacherProfileCode", `工号：${teacher.teacher_id}`);
  setText("teacherProfileDept", `${teacher.department || "--"} / ${teacher.title || "--"}`);
}

function renderTeacherSchedules(schedules, teachingClasses) {
  const tbody = document.getElementById("teacherCourseTableBody");
  const emptyNotice = document.getElementById("teacherEmptyNotice");

  if (!tbody) return;

  tbody.innerHTML = "";

  setText("teacherScheduleCount", schedules.length);
  setText("teacherStatSchedule", schedules.length);
  setText("teacherStatClasses", teachingClasses.length);
  setText("teacherStatCourses", countUnique(schedules.map(x => x.course_name)));
  setText("teacherStatDays", countUnique(schedules.map(x => x.week_day)));

  if (!schedules.length) {
    if (emptyNotice) emptyNotice.style.display = "block";
    tbody.innerHTML = `<tr><td colspan="7" class="muted">暂无排课结果</td></tr>`;
    return;
  }

  if (emptyNotice) emptyNotice.style.display = "none";

  schedules.forEach(item => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${item.teaching_class_code || item.teaching_class_id || "--"}</td>
      <td>${item.course_name || "--"}</td>
      <td>${item.classroom_name || "--"}</td>
      <td>${formatWeekDay(item.week_day)}</td>
      <td>${item.start_period ?? "--"}</td>
      <td>${item.duration ?? "--"}</td>
      <td>${item.weeks || "--"}</td>
    `;
    tbody.appendChild(tr);
  });

  // 默认显示第1周
  renderTeacherWeekView();
}

function renderTeacherGrid(schedules) {
  const grid = document.getElementById("teacherScheduleGrid");
  if (!grid) return;
  grid.innerHTML = "";

  schedules.forEach((item, index) => {
    grid.appendChild(buildFullCourseBlock(item, index));
  });
}

// =========================
// 教务端
// =========================

async function initAdminPage() {
  const main = document.querySelector('[data-page="admin"]');
  if (!main) return;

  try {
    const [summaryResponse, schedulesResponse] = await Promise.all([
      fetch("/api/summary"),
      fetch("/api/schedules")
    ]);

    const summary = await summaryResponse.json();
    const schedules = await schedulesResponse.json();

    renderAdminSummary(summary);
    adminAllSchedules = schedules || [];
    adminMaxWeek = getMaxWeek(adminAllSchedules);
    adminCurrentWeek = 1;
    renderAdminSchedules(adminAllSchedules);
    bindAdminWeekNavigation();
  } catch (error) {
    console.error(error);
    renderAdminLoadError();
  }
}

function bindAdminWeekNavigation() {
  const prevBtn = document.getElementById("adminPrevWeek");
  const nextBtn = document.getElementById("adminNextWeek");

  if (prevBtn) {
    prevBtn.onclick = function () {
      if (adminCurrentWeek > 1) {
        adminCurrentWeek--;
        renderAdminWeekView();
      }
    };
  }

  if (nextBtn) {
    nextBtn.onclick = function () {
      if (adminCurrentWeek < adminMaxWeek) {
        adminCurrentWeek++;
        renderAdminWeekView();
      }
    };
  }
}

function renderAdminWeekView() {
  const label = document.getElementById("adminWeekLabel");
  if (label) label.textContent = `第 ${adminCurrentWeek} 周`;

  const filtered = filterSchedulesByWeek(adminAllSchedules, adminCurrentWeek);
  renderAdminGrid(filtered);
}

function renderAdminSummary(summary) {
  if (!summary) return;

  setText("summaryCourseCount", summary.course_count);
  setText("summaryTeachingClassCount", summary.teaching_class_count);
  setText("summaryClassroomCount", summary.classroom_count);
  setText("summaryScheduleCount", summary.schedule_count);
}

function renderAdminSchedules(schedules) {
  const tbody = document.getElementById("adminScheduleTableBody");
  const emptyNotice = document.getElementById("adminScheduleEmptyNotice");

  if (!tbody) return;

  tbody.innerHTML = "";

  if (!schedules.length) {
    if (emptyNotice) emptyNotice.style.display = "block";
    tbody.innerHTML = `<tr><td colspan="8" class="muted">暂无排课结果</td></tr>`;
    return;
  }

  if (emptyNotice) emptyNotice.style.display = "none";

  schedules.forEach(item => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${item.teaching_class_id ?? "--"}</td>
      <td>${item.course_name || "--"}</td>
      <td>${item.teacher_name || "--"}</td>
      <td>${item.classroom_name || "--"}</td>
      <td>${formatWeekDay(item.week_day)}</td>
      <td>${item.start_period ?? "--"}</td>
      <td>${item.duration ?? "--"}</td>
      <td>${item.weeks || "--"}</td>
    `;
    tbody.appendChild(tr);
  });

  // 默认显示第1周
  renderAdminWeekView();
}

function renderAdminGrid(schedules) {
  const overviewGrid = document.getElementById("adminOverviewGrid");
  if (!overviewGrid) return;
  overviewGrid.innerHTML = "";

  const cellMap = new Map();

  for (let row = 1; row <= 12; row++) {
    for (let col = 1; col <= 5; col++) {
      const key = `${row}-${col}`;
      const cell = document.createElement("div");
      cell.className = "admin-overview-cell";
      cell.style.gridColumn = String(col);
      cell.style.gridRow = String(row);

      const list = document.createElement("div");
      list.className = "admin-overview-list";
      cell.appendChild(list);

      overviewGrid.appendChild(cell);
      cellMap.set(key, list);
    }
  }

  schedules.forEach(item => {
    const col = Number(item.week_day || 1);
    const start = Number(item.start_period || 1);
    const duration = Number(item.duration || 1);

    for (let i = 0; i < duration; i++) {
      const row = start + i;
      const key = `${row}-${col}`;
      if (!cellMap.has(key)) continue;

      const entry = document.createElement("div");
      entry.className = "admin-overview-entry";
      entry.innerHTML = `
        <strong>${item.course_name || "--"}</strong>
        <span>${item.classroom_name || "--"}</span>
      `;
      cellMap.get(key).appendChild(entry);
    }
  });
}

// =========================
// 通用课表块渲染
// =========================

function buildFullCourseBlock(item, index) {
  const block = document.createElement("div");
  block.className = `course ${pickColor(index)}`;
  block.style.gridColumn = String(item.week_day || 1);

  const start = Number(item.start_period || 1);
  const duration = Number(item.duration || 1);
  block.style.gridRow = `${start} / span ${duration}`;

  block.innerHTML = `
    ${item.course_name || "--"}
    <span>${item.teacher_name || item.teaching_class_code || "--"}</span>
    <span>${item.classroom_name || "--"}</span>
    <span>${item.weeks || "--"}</span>
  `;

  return block;
}

// =========================
// 错误提示
// =========================

function renderStudentLoadError() {
  const tbody = document.getElementById("studentCourseTableBody");
  if (tbody) {
    tbody.innerHTML = `<tr><td colspan="8" class="muted">学生数据加载失败</td></tr>`;
  }
}

function renderTeacherLoadError() {
  const tbody = document.getElementById("teacherCourseTableBody");
  if (tbody) {
    tbody.innerHTML = `<tr><td colspan="7" class="muted">教师数据加载失败</td></tr>`;
  }
}

function renderAdminLoadError() {
  const tbody = document.getElementById("adminScheduleTableBody");
  if (tbody) {
    tbody.innerHTML = `<tr><td colspan="8" class="muted">教务端数据加载失败</td></tr>`;
  }
}

let manualAllSchedules = [];
let manualAllClassrooms = [];
let manualCurrentPage = 1;
let manualPageSize = 15;
let manualEditingId = null;
let manualAvailableSlots = [];
let manualConflictIds = new Set();

async function initManualAdjust() {
  await loadManualData();
  bindManualEvents();
}

async function loadManualConflictIds() {
  try {
    const resp = await fetch('/api/schedules/conflicts');
    const data = await resp.json();
    manualConflictIds = new Set();
    (data.conflicts || []).forEach(c => {
      manualConflictIds.add(c.schedule_id_1);
      manualConflictIds.add(c.schedule_id_2);
    });
  } catch (e) {
    manualConflictIds = new Set();
  }
}

async function loadManualData() {
  try {
    const [schedulesResp, classroomsResp] = await Promise.all([
      fetch('/api/schedules'),
      fetch('/api/classrooms')
    ]);
    manualAllSchedules = await schedulesResp.json();
    manualAllClassrooms = await classroomsResp.json();
    await loadManualConflictIds();
    renderManualTable();
  } catch (e) {
    console.error('加载手动调课数据失败', e);
  }
}

function getFilteredManualSchedules() {
  const keyword = (document.getElementById('manualSearchInput')?.value || '').trim().toLowerCase();
  if (!keyword) return manualAllSchedules;
  return manualAllSchedules.filter(s =>
    (s.course_name || '').toLowerCase().includes(keyword) ||
    (s.teacher_name || '').toLowerCase().includes(keyword) ||
    (s.classroom_name || '').toLowerCase().includes(keyword) ||
    (s.teaching_class_code || '').toLowerCase().includes(keyword)
  );
}

function renderManualTable() {
  const tbody = document.getElementById('manualScheduleTableBody');
  if (!tbody) return;

  const filtered = getFilteredManualSchedules();
  const totalPages = Math.ceil(filtered.length / manualPageSize) || 1;
  if (manualCurrentPage > totalPages) manualCurrentPage = totalPages;

  const start = (manualCurrentPage - 1) * manualPageSize;
  const pageData = filtered.slice(start, start + manualPageSize);

  tbody.innerHTML = '';
  if (!pageData.length) {
    tbody.innerHTML = '<tr><td colspan="9" class="muted">暂无排课记录</td></tr>';
    renderManualPagination(0);
    return;
  }

  pageData.forEach(item => {
    const hasConflict = manualConflictIds.has(item.id);
    const tr = document.createElement('tr');
    if (hasConflict) tr.className = 'row-conflict';
    tr.innerHTML = `
      <td>${item.id ?? '--'}</td>
      <td>${item.course_name || '--'}${hasConflict ? '<span class="conflict-badge">冲突</span>' : ''}</td>
      <td>${item.teacher_name || '--'}</td>
      <td>${item.classroom_name || '--'}</td>
      <td>${formatWeekDay(item.week_day)}</td>
      <td>${item.start_period ?? '--'}</td>
      <td>${item.duration ?? '--'}</td>
      <td>${item.weeks || '--'}</td>
      <td><button class="btn btn-sm btn-adjust" data-id="${item.id}">调课</button></td>
    `;
    tbody.appendChild(tr);
  });

  renderManualPagination(totalPages);

  tbody.querySelectorAll('.btn-adjust').forEach(btn => {
    btn.addEventListener('click', function () {
      openAdjustModal(Number(this.dataset.id));
    });
  });
}

function renderManualPagination(totalPages) {
  const container = document.getElementById('manualPagination');
  if (!container) return;
  container.innerHTML = '';

  if (totalPages <= 1) return;

  for (let i = 1; i <= totalPages; i++) {
    const btn = document.createElement('button');
    btn.className = 'page-btn' + (i === manualCurrentPage ? ' active' : '');
    btn.textContent = i;
    btn.addEventListener('click', function () {
      manualCurrentPage = i;
      renderManualTable();
    });
    container.appendChild(btn);
  }
}

function bindManualEvents() {
  const searchInput = document.getElementById('manualSearchInput');
  if (searchInput) {
    let debounceTimer;
    searchInput.addEventListener('input', function () {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(() => {
        manualCurrentPage = 1;
        renderManualTable();
      }, 300);
    });
  }

  const checkBtn = document.getElementById('checkConflictsBtn');
  if (checkBtn) {
    checkBtn.addEventListener('click', checkAllConflicts);
  }

  const closeBtn = document.getElementById('adjustModalClose');
  if (closeBtn) closeBtn.addEventListener('click', closeAdjustModal);

  const cancelBtn = document.getElementById('adjCancelBtn');
  if (cancelBtn) cancelBtn.addEventListener('click', closeAdjustModal);

  const saveBtn = document.getElementById('adjSaveBtn');
  if (saveBtn) saveBtn.addEventListener('click', saveAdjustment);

  const deleteBtn = document.getElementById('adjDeleteBtn');
  if (deleteBtn) deleteBtn.addEventListener('click', deleteSchedule);

  const weekDaySel = document.getElementById('adjWeekDay');
  const startPeriodSel = document.getElementById('adjStartPeriod');
  const classroomSel = document.getElementById('adjClassroom');

  if (weekDaySel) weekDaySel.addEventListener('change', onAdjustFormChange);
  if (startPeriodSel) startPeriodSel.addEventListener('change', onAdjustFormChange);
  if (classroomSel) classroomSel.addEventListener('change', onAdjustFormChange);

  document.getElementById('adjustModal')?.addEventListener('click', function (e) {
    if (e.target === this) closeAdjustModal();
  });
}

async function openAdjustModal(scheduleId) {
  manualEditingId = scheduleId;
  const schedule = manualAllSchedules.find(s => s.id === scheduleId);
  if (!schedule) return;

  document.getElementById('adjCourseName').textContent = schedule.course_name || '--';
  document.getElementById('adjTeacherName').textContent = schedule.teacher_name || '--';
  document.getElementById('adjClassName').textContent = schedule.teaching_class_code || schedule.teaching_class_id || '--';

  try {
    const detailResp = await fetch(`/api/schedule/${scheduleId}`);
    const detail = await detailResp.json();
    document.getElementById('adjClassSize').textContent = detail.actual_size ?? '--';
  } catch (e) {
    document.getElementById('adjClassSize').textContent = '--';
  }

  const classroomSel = document.getElementById('adjClassroom');
  classroomSel.innerHTML = '';
  manualAllClassrooms.forEach(r => {
    const opt = document.createElement('option');
    opt.value = r.id;
    opt.textContent = `${r.name} (${r.room_type}, 容量${r.capacity})`;
    classroomSel.appendChild(opt);
  });
  classroomSel.value = schedule.classroom_id;

  document.getElementById('adjWeekDay').value = schedule.week_day;
  document.getElementById('adjStartPeriod').value = schedule.start_period;
  document.getElementById('adjWeeks').value = schedule.weeks || '';

  document.getElementById('adjConflictWarning').style.display = 'none';
  document.getElementById('adjAvailableHint').style.display = 'none';
  document.getElementById('adjRoomWarning').style.display = 'none';

  document.getElementById('adjustModal').style.display = 'flex';

  await onAdjustFormChange();
}

function closeAdjustModal() {
  document.getElementById('adjustModal').style.display = 'none';
  manualEditingId = null;
}

async function onAdjustFormChange() {
  if (!manualEditingId) return;

  const classroomId = Number(document.getElementById('adjClassroom').value);
  const weekDay = Number(document.getElementById('adjWeekDay').value);
  const startPeriod = Number(document.getElementById('adjStartPeriod').value);

  try {
  const weeks = document.getElementById('adjWeeks').value;

  const resp = await fetch(
    `/api/schedule/${manualEditingId}/available-slots?classroom_id=${classroomId}&weeks=${encodeURIComponent(weeks)}`
  );

  const data = await resp.json();
  manualAvailableSlots = data.available_slots || [];

  const currentSlot = manualAvailableSlots.find(
    s => s.week_day === weekDay && s.start_period === startPeriod
  );

    const warningEl = document.getElementById('adjConflictWarning');
    const conflictListEl = document.getElementById('adjConflictList');
    const hintEl = document.getElementById('adjAvailableHint');
    const roomWarnEl = document.getElementById('adjRoomWarning');

    if (currentSlot) {
      const conflicts = (currentSlot.conflicts || []).map(c => {
  return `${c.type}：${c.message || c.detail || ''}`;
});

      if (conflicts.length > 0) {
        warningEl.style.display = 'block';
        conflictListEl.innerHTML = conflicts.map(c => `<li>${c}</li>`).join('');
      } else {
        warningEl.style.display = 'none';
      }
    } else {
      warningEl.style.display = 'none';
    }

    if (!data.room_type_ok) {
      roomWarnEl.textContent = '教室类型与课程要求不匹配';
      roomWarnEl.style.display = 'block';
    } else if (!data.room_capacity_ok) {
      roomWarnEl.textContent = '教室容量不足';
      roomWarnEl.style.display = 'block';
    } else {
      roomWarnEl.style.display = 'none';
    }

    hintEl.style.display = 'block';
    renderPreviewGrid(weekDay, startPeriod);
  } catch (e) {
    console.error('获取可用时段失败', e);
  }
}

function renderPreviewGrid(weekDay, startPeriod) {
  const grid = document.getElementById('adjPreviewGrid');
  if (!grid) return;
  grid.innerHTML = '';

  const schedule = manualAllSchedules.find(s => s.id === manualEditingId);
  const duration = schedule ? schedule.duration : 2;

  const daySchedules = manualAllSchedules.filter(s => s.week_day === weekDay);

  const cellMap = {};
  for (let row = 1; row <= 12; row++) {
    for (let col = 1; col <= 5; col++) {
      cellMap[`${row}-${col}`] = [];
    }
  }

  daySchedules.forEach(item => {
    for (let p = 0; p < item.duration; p++) {
      const key = `${item.start_period + p}-${weekDay}`;
      if (cellMap[key]) {
        cellMap[key].push(item);
      }
    }
  });

  const slotMap = {};
  manualAvailableSlots.forEach(s => {
    slotMap[`${s.week_day}-${s.start_period}`] = s;
  });

  const table = document.createElement('div');
  table.className = 'preview-table';

  for (let period = 1; period <= 12; period++) {
    const row = document.createElement('div');
    row.className = 'preview-row';

    const periodCell = document.createElement('div');
    periodCell.className = 'preview-period';
    periodCell.textContent = `第${period}节`;
    row.appendChild(periodCell);

    for (let day = 1; day <= 5; day++) {
      const cell = document.createElement('div');
      cell.className = 'preview-cell';

      const items = cellMap[`${period}-${day}`] || [];
      const isTargetDay = day === weekDay;
      const isTargetPeriod = period >= startPeriod && period < startPeriod + duration && isTargetDay;

      if (isTargetPeriod) {
        cell.classList.add('preview-target');
      }

      if (items.length > 0) {
        items.forEach(item => {
          if (item.id === manualEditingId) return;
          const tag = document.createElement('div');
          tag.className = 'preview-occupied';
          tag.textContent = item.course_name || '--';
          cell.appendChild(tag);
        });
      }

      const slot = slotMap[`${day}-${period}`];
      if (slot && isTargetDay && period === startPeriod) {
        cell.classList.add(slot.has_conflict ? 'preview-conflict' : 'preview-available');
      }

      row.appendChild(cell);
    }

    table.appendChild(row);
  }

  grid.appendChild(table);
}

async function saveAdjustment() {
  if (!manualEditingId) return;

  const data = {
    week_day: Number(document.getElementById('adjWeekDay').value),
    start_period: Number(document.getElementById('adjStartPeriod').value),
    classroom_id: Number(document.getElementById('adjClassroom').value),
    weeks: document.getElementById('adjWeeks').value
  };

  try {
    const resp = await fetch(`/api/schedule/${manualEditingId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data)
    });
    const result = await resp.json();

    if (result.success) {
      await loadManualData();
      await initAdminPage();
      closeAdjustModal();
      if (manualConflictIds.has(manualEditingId)) {
        alert('调课已保存，但该排课存在冲突，请在列表中查看详情！');
      } else {
        alert('调课成功！');
      }
    } else {
      alert('调课失败：' + (result.message || '未知错误'));
    }
  } catch (e) {
    console.error('保存失败', e);
    alert('保存失败，请检查网络连接');
  }
}

async function deleteSchedule() {
  if (!manualEditingId) return;
  if (!confirm('确定要删除这条排课记录吗？此操作不可恢复。')) return;

  try {
    const resp = await fetch(`/api/schedule/${manualEditingId}`, { method: 'DELETE' });
    const result = await resp.json();

    if (result.success) {
      alert('删除成功！');
      closeAdjustModal();
      await loadManualData();
      await initAdminPage();
    } else {
      alert('删除失败：' + (result.message || '未知错误'));
    }
  } catch (e) {
    console.error('删除失败', e);
    alert('删除失败，请检查网络连接');
  }
}

async function checkAllConflicts() {
  const btn = document.getElementById('checkConflictsBtn');
  btn.disabled = true;
  btn.textContent = '检测中...';

  try {
    const resp = await fetch('/api/schedules/conflicts');
    const data = await resp.json();

    const summaryCard = document.getElementById('manualConflictSummary');
    const listEl = document.getElementById('manualConflictList');
    summaryCard.style.display = 'block';

    if (data.count === 0) {
      listEl.innerHTML = '<p class="muted" style="padding:10px;">当前无冲突，排课结果良好。</p>';
    } else {
      listEl.innerHTML = `<p style="padding:10px;color:var(--primary);font-weight:600;">发现 ${data.count} 个冲突</p>`;
      const ul = document.createElement('ul');
      ul.className = 'conflict-list';
      data.conflicts.forEach(c => {
        const li = document.createElement('li');
        li.className = 'conflict-item';
        li.innerHTML = `<span class="conflict-type">${c.type}</span> ${c.detail} 
          <button class="btn btn-sm" onclick="openAdjustModal(${c.schedule_id_1})">调整 #${c.schedule_id_1}</button>
          <button class="btn btn-sm" onclick="openAdjustModal(${c.schedule_id_2})">调整 #${c.schedule_id_2}</button>`;
        ul.appendChild(li);
      });
      listEl.appendChild(ul);
    }
  } catch (e) {
    console.error('检测冲突失败', e);
    alert('检测失败');
  } finally {
    btn.disabled = false;
    btn.textContent = '检测冲突';
  }
}
