const state = {
  students: [],
  examRecords: [],
  summary: null,
  statistics: null,
  editingId: null,
  currentUser: null,
  adminUsers: [],
  teachers: [],
  classes: [],
  subjects: [],
  gradeEntry: {
    students: [],
    edits: {},
    subject: "",
    saving: false,
  },
};

const els = {};
const motionLayer = {
  updateNavCursor: () => {},
  refreshRevealTargets: () => {},
};

document.addEventListener("DOMContentLoaded", async () => {
  cacheElements();
  try {
    state.currentUser = await apiFetch("/api/me");
  } catch {
    window.location.href = "/login.html";
    return;
  }
  // If teacher not verified, redirect to login for verification
  if (state.currentUser.role !== "admin" && !state.currentUser.verified) {
    window.location.href = "/login.html";
    return;
  }
  bindEvents();
  initMotionLayer();
  applyPermissions();
  if (state.currentUser) {
    els.currentUserLabel.textContent = state.currentUser.username;
    renderNavAvatar();
  }
  showView("overview");
  refreshAll();
});

function cacheElements() {
  Object.assign(els, {
    navItems: document.querySelectorAll(".nav-item"),
    views: document.querySelectorAll(".view"),
    todayWorkList: document.querySelector("#todayWorkList"),
    courseExceptionList: document.querySelector("#courseExceptionList"),
    teacherSubmissionList: document.querySelector("#teacherSubmissionList"),
    workflowProgressList: document.querySelector("#workflowProgressList"),
    recentChangeList: document.querySelector("#recentChangeList"),
    filterForm: document.querySelector("#filterForm"),
    queryInput: document.querySelector("#queryInput"),
    classFilter: document.querySelector("#classFilter"),
    subjectFilter: document.querySelector("#subjectFilter"),
    minScoreInput: document.querySelector("#minScoreInput"),
    studentTableBody: document.querySelector("#studentTableBody"),
    studentCountText: document.querySelector("#studentCountText"),
    emptyState: document.querySelector("#emptyState"),
    gradeEntryForm: document.querySelector("#gradeEntryForm"),
    gradeEntryClassFilter: document.querySelector("#gradeEntryClassFilter"),
    gradeEntrySubjectSelect: document.querySelector("#gradeEntrySubjectSelect"),
    gradeEntryQueryInput: document.querySelector("#gradeEntryQueryInput"),
    gradeEntryViewFilter: document.querySelector("#gradeEntryViewFilter"),
    gradeEntryTableBody: document.querySelector("#gradeEntryTableBody"),
    gradeEntryEmptyState: document.querySelector("#gradeEntryEmptyState"),
    gradeEntryDirtyCount: document.querySelector("#gradeEntryDirtyCount"),
    gradeEntryInvalidCount: document.querySelector("#gradeEntryInvalidCount"),
    gradeEntryVisibleCount: document.querySelector("#gradeEntryVisibleCount"),
    resetGradeEntriesButton: document.querySelector("#resetGradeEntriesButton"),
    saveGradeEntriesButton: document.querySelector("#saveGradeEntriesButton"),
    examFilterForm: document.querySelector("#examFilterForm"),
    examQueryInput: document.querySelector("#examQueryInput"),
    examClassFilter: document.querySelector("#examClassFilter"),
    examSubjectFilter: document.querySelector("#examSubjectFilter"),
    examTypeFilter: document.querySelector("#examTypeFilter"),
    examTermFilter: document.querySelector("#examTermFilter"),
    examMinScoreInput: document.querySelector("#examMinScoreInput"),
    examTableBody: document.querySelector("#examTableBody"),
    examCountText: document.querySelector("#examCountText"),
    examEmptyState: document.querySelector("#examEmptyState"),
    subjectStatsList: document.querySelector("#subjectStatsList"),
    rankingList: document.querySelector("#rankingList"),
    classStatsList: document.querySelector("#classStatsList"),
    studentDialog: document.querySelector("#studentDialog"),
    studentForm: document.querySelector("#studentForm"),
    studentDialogTitle: document.querySelector("#studentDialogTitle"),
    studentIdInput: document.querySelector("#studentIdInput"),
    studentNameInput: document.querySelector("#studentNameInput"),
    studentClassInput: document.querySelector("#studentClassInput"),
    studentScoresInput: document.querySelector("#studentScoresInput"),
    examDialog: document.querySelector("#examDialog"),
    examForm: document.querySelector("#examForm"),
    examStudentIdInput: document.querySelector("#examStudentIdInput"),
    examSubjectInput: document.querySelector("#examSubjectInput"),
    examScoreInput: document.querySelector("#examScoreInput"),
    examTypeInput: document.querySelector("#examTypeInput"),
    examTermInput: document.querySelector("#examTermInput"),
    toast: document.querySelector("#toast"),
    openStudentDialogButton: document.querySelector("#openStudentDialogButton"),
    exportButton: document.querySelector("#exportButton"),
    adminTab: document.querySelector("#adminTab"),
    adminUserTableBody: document.querySelector("#adminUserTableBody"),
    userCountText: document.querySelector("#userCountText"),
    logoutButton: document.querySelector("#logoutButton"),
    currentUserLabel: document.querySelector("#currentUserLabel"),
    avatarButton: document.querySelector("#avatarButton"),
    avatarLetter: document.querySelector("#avatarLetter"),
    avatarImg: document.querySelector("#avatarImg"),
    avatarDialog: document.querySelector("#avatarDialog"),
    avatarPreview: document.querySelector("#avatarPreview"),
    avatarPreviewLetter: document.querySelector("#avatarPreviewLetter"),
    avatarPreviewImg: document.querySelector("#avatarPreviewImg"),
    avatarDropZone: document.querySelector("#avatarDropZone"),
    avatarFileInput: document.querySelector("#avatarFileInput"),
    avatarUploadButton: document.querySelector("#avatarUploadButton"),
    teacherTableBody: document.querySelector("#teacherTableBody"),
    teacherCountText: document.querySelector("#teacherCountText"),
    classTableBody: document.querySelector("#classTableBody"),
    classCountText: document.querySelector("#classCountText"),
    subjectTableBody: document.querySelector("#subjectTableBody"),
    subjectCountText: document.querySelector("#subjectCountText"),
    teacherDialog: document.querySelector("#teacherDialog"),
    teacherForm: document.querySelector("#teacherForm"),
    teacherDialogTitle: document.querySelector("#teacherDialogTitle"),
    teacherIdInput: document.querySelector("#teacherIdInput"),
    teacherIdOriginal: document.querySelector("#teacherIdOriginal"),
    teacherEmployeeIdInput: document.querySelector("#teacherEmployeeIdInput"),
    teacherNameInput: document.querySelector("#teacherNameInput"),
    teacherDeptInput: document.querySelector("#teacherDeptInput"),
    teacherPhoneInput: document.querySelector("#teacherPhoneInput"),
    classDialog: document.querySelector("#classDialog"),
    classForm: document.querySelector("#classForm"),
    classDialogTitle: document.querySelector("#classDialogTitle"),
    classIdInput: document.querySelector("#classIdInput"),
    classIdOriginal: document.querySelector("#classIdOriginal"),
    classNameInput: document.querySelector("#classNameInput"),
    classGradeInput: document.querySelector("#classGradeInput"),
    classHeadTeacherInput: document.querySelector("#classHeadTeacherInput"),
    subjectDialog: document.querySelector("#subjectDialog"),
    subjectForm: document.querySelector("#subjectForm"),
    subjectDialogTitle: document.querySelector("#subjectDialogTitle"),
    subjectIdInput: document.querySelector("#subjectIdInput"),
    subjectIdOriginal: document.querySelector("#subjectIdOriginal"),
    subjectNameInput: document.querySelector("#subjectNameInput"),
    subjectCreditInput: document.querySelector("#subjectCreditInput"),
    subjectDescInput: document.querySelector("#subjectDescInput"),
    studentTeacherInput: document.querySelector("#studentTeacherInput"),
  });
}

function bindEvents() {
  els.navItems.forEach((button) => {
    button.addEventListener("click", () => showView(button.dataset.target));
  });

  els.filterForm.addEventListener("submit", (event) => {
    event.preventDefault();
    refreshStudents();
  });
  els.gradeEntryForm.addEventListener("submit", (event) => {
    event.preventDefault();
    renderGradeEntryRows({ focusFirst: true });
  });
  els.examFilterForm.addEventListener("submit", (event) => {
    event.preventDefault();
    refreshExamRecords();
  });

  els.gradeEntryClassFilter.addEventListener("change", () => renderGradeEntryRows({ focusFirst: true }));
  els.gradeEntryQueryInput.addEventListener("input", () => renderGradeEntryRows());
  els.gradeEntryViewFilter.addEventListener("change", () => renderGradeEntryRows({ focusFirst: true }));
  els.gradeEntrySubjectSelect.addEventListener("change", handleGradeEntrySubjectChange);
  els.gradeEntryTableBody.addEventListener("input", handleGradeInput);
  els.gradeEntryTableBody.addEventListener("keydown", handleGradeInputKeydown);
  els.resetGradeEntriesButton.addEventListener("click", resetGradeEntryEdits);
  els.saveGradeEntriesButton.addEventListener("click", saveGradeEntries);

  els.openStudentDialogButton.addEventListener("click", () => openStudentDialog());
  els.exportButton.addEventListener("click", exportData);
  els.logoutButton.addEventListener("click", handleLogout);
  els.avatarButton.addEventListener("click", openAvatarDialog);
  els.studentForm.addEventListener("submit", saveStudent);
  els.examForm.addEventListener("submit", saveExamRecord);
  els.teacherForm.addEventListener("submit", saveTeacher);
  els.classForm.addEventListener("submit", saveClass);
  els.subjectForm.addEventListener("submit", saveSubject);

  document.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
      const activeView = document.querySelector(".view.active");
      if (activeView?.id === "grade-entry") {
        event.preventDefault();
        saveGradeEntries();
      }
    }
  });

  document.addEventListener("click", (event) => {
    const closeButton = event.target.closest("[data-close-dialog]");
    if (closeButton) {
      closeButton.closest("dialog")?.close();
      return;
    }

    const jumpButton = event.target.closest("[data-jump-view]");
    if (jumpButton) {
      showView(jumpButton.dataset.jumpView);
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }

    const actionButton = event.target.closest("[data-action]");
    if (!actionButton) return;
    const id = actionButton.dataset.id;
    if (actionButton.dataset.action === "edit") {
      openStudentDialog(findStudent(id));
    }
    if (actionButton.dataset.action === "exam") {
      openExamDialog(id);
    }
    if (actionButton.dataset.action === "delete") {
      deleteStudent(id);
    }
    if (actionButton.dataset.action === "delete-exam-record") {
      deleteExamRecord(id, actionButton.dataset.recordId);
    }
    if (actionButton.dataset.action === "promote-user") {
      toggleUserRole(id, "admin");
    }
    if (actionButton.dataset.action === "demote-user") {
      toggleUserRole(id, "user");
    }
    if (actionButton.dataset.action === "delete-user") {
      deleteUser(id);
    }
    if (actionButton.dataset.action === "edit-teacher") {
      openTeacherDialog(findTeacher(id));
    }
    if (actionButton.dataset.action === "delete-teacher") {
      deleteTeacher(id);
    }
    if (actionButton.dataset.action === "edit-class") {
      openClassDialog(findClass(id));
    }
    if (actionButton.dataset.action === "delete-class") {
      deleteClassItem(id);
    }
    if (actionButton.dataset.action === "edit-subject") {
      openSubjectDialog(findSubject(id));
    }
    if (actionButton.dataset.action === "delete-subject") {
      deleteSubject(id);
    }
  });
}

async function refreshAll() {
  await Promise.all([refreshSummary(), refreshStudents(), refreshStatistics(), refreshExamRecords(), refreshTeachers(), refreshClasses(), refreshSubjects()]);
  await refreshGradeEntryRows();
  renderAcademicOverview();
}

async function refreshSummary() {
  state.summary = await apiFetch("/api/summary");
  syncFilterOptions();
}

async function refreshStudents() {
  const params = new URLSearchParams();
  if (els.queryInput.value.trim()) params.set("query", els.queryInput.value.trim());
  if (els.classFilter.value) params.set("class_name", els.classFilter.value);
  if (els.subjectFilter.value) params.set("subject", els.subjectFilter.value);
  if (els.minScoreInput.value) params.set("min_score", els.minScoreInput.value);

  const suffix = params.toString() ? `?${params}` : "";
  state.students = await apiFetch(`/api/students${suffix}`);
  renderStudents();
  renderAcademicOverview();
}

async function refreshGradeEntryRows() {
  const allStudents = await apiFetch("/api/students");
  // Teachers only see their own students in grade entry
  if (!isAdmin() && getTeacherId()) {
    state.gradeEntry.students = allStudents.filter((s) => s.teacher_id === getTeacherId());
  } else {
    state.gradeEntry.students = allStudents;
  }
  renderGradeEntryRows();
  renderAcademicOverview();
}

async function refreshStatistics() {
  state.statistics = await apiFetch("/api/statistics");
  renderStatistics();
  syncFilterOptions();
  renderAcademicOverview();
}

async function refreshExamRecords() {
  const params = new URLSearchParams();
  if (els.examQueryInput.value.trim()) params.set("query", els.examQueryInput.value.trim());
  if (els.examClassFilter.value) params.set("class_name", els.examClassFilter.value);
  if (els.examSubjectFilter.value) params.set("subject", els.examSubjectFilter.value);
  if (els.examTypeFilter.value) params.set("exam_type", els.examTypeFilter.value);
  if (els.examTermFilter.value) params.set("term", els.examTermFilter.value);
  if (els.examMinScoreInput.value) params.set("min_score", els.examMinScoreInput.value);

  const suffix = params.toString() ? `?${params}` : "";
  state.examRecords = await apiFetch(`/api/exam-records${suffix}`);
  renderExamRecords();
  renderAcademicOverview();
}

function renderAcademicOverview() {
  if (!els.todayWorkList || !state.summary) return;

  const todayWorkItems = buildTodayWorkItems();
  const courseExceptions = buildCourseExceptions();
  const teacherSubmissionItems = buildTeacherSubmissionItems();
  const workflowProgressItems = buildWorkflowProgressItems();
  const recentChangeItems = buildRecentChangeItems();

  renderWorkTable(els.todayWorkList, todayWorkItems, "当前成绩数据没有生成需要优先处理的记录");
  renderWorkList(els.courseExceptionList, courseExceptions, "暂未发现课程异常");
  renderWorkList(els.teacherSubmissionList, teacherSubmissionItems, "没有额外数据边界说明");
  els.workflowProgressList.innerHTML = workflowProgressItems.map(renderProgressRow).join("");
  els.recentChangeList.innerHTML =
    recentChangeItems.length > 0
      ? recentChangeItems.map(renderChangeRow).join("")
      : `<p class="empty-note">暂无重要修改记录</p>`;
}

function buildTodayWorkItems() {
  const exceptions = buildCourseExceptions().map((item) => ({
    ...item,
    status: item.severity === "high" ? "补录" : "复核",
  }));

  return exceptions.slice(0, 6);
}

function buildCourseExceptions() {
  const students = getOverviewStudents();
  const subjects = state.summary?.subjects || [];
  const exceptions = [];
  const statsBySubject = new Map((state.statistics?.subject_stats || []).map((subject) => [subject.subject, subject]));

  subjects.forEach((subject) => {
    const scores = students
      .map((student) => getStudentSubjectScore(student, subject))
      .filter((score) => score !== null);
    const missingCount = students.length - scores.length;
    const lowCount = scores.filter((score) => score < 60).length;
    const subjectStats = statsBySubject.get(subject);
    const reasons = [];

    if (missingCount > 0) reasons.push(`${missingCount} 名未录入`);
    if (lowCount > 0) reasons.push(`${lowCount} 名低于 60 分`);
    if (subjectStats?.pass_rate < 80) reasons.push(`通过率 ${formatScore(subjectStats.pass_rate)}%`);

    if (reasons.length > 0) {
      const severity = missingCount > 0 ? "high" : "warning";
      exceptions.push({
        severity,
        label: subject,
        meta: reasons.join(" / "),
        detail:
          missingCount > 0
            ? "先确认是否漏录；如课程不适用，应在课程范围中排除。"
            : "检查录入错误、缺考记录、补考安排和审核口径。",
      });
    }
  });

  return exceptions.slice(0, 7);
}

function buildTeacherSubmissionItems() {
  return [
    {
      severity: "info",
      label: "系统未接入教师提交记录",
      meta: "缺少任课教师、截止时间和提交状态字段",
      detail: "不能显示未提交教师名单，也不生成提交统计。",
      status: "未接入",
    },
    {
      severity: "info",
      label: "成绩审核流程",
      meta: "缺少审核人、审核时间和驳回原因字段",
      detail: "不能计算审核完成率，避免把录入覆盖误写成审核结果。",
      status: "未接入",
    },
  ];
}

function buildWorkflowProgressItems() {
  const students = getOverviewStudents();
  const subjects = state.summary?.subjects || [];
  const totalSlots = students.length * subjects.length;
  const filledSlots = students.reduce(
    (total, student) =>
      total + subjects.filter((subject) => getStudentSubjectScore(student, subject) !== null).length,
    0,
  );
  const entryRate = totalSlots > 0 ? Math.round((filledSlots / totalSlots) * 100) : 0;

  const examStudentCount = countStudentsWithExamRecords();
  const examCoverage = students.length > 0 ? Math.round((examStudentCount / students.length) * 100) : 0;

  return [
    {
      label: "成绩录入覆盖",
      detail: `${filledSlots} / ${totalSlots} 个学生-科目成绩已有记录`,
      percent: entryRate,
      status: entryRate === 100 ? "完整" : "未完整",
    },
    {
      label: "考试记录覆盖",
      detail: `${state.examRecords.length} 条考试记录，覆盖 ${examStudentCount} / ${students.length} 名学生`,
      percent: examCoverage,
      status: examCoverage === 100 ? "完整" : "未完整",
    },
    {
      label: "成绩审核数据",
      detail: "未接入审核人、审核时间和驳回原因",
      percent: null,
      status: "未接入",
      blocked: true,
    },
  ];
}

function buildRecentChangeItems() {
  const examChanges = (state.examRecords || []).slice(0, 7).map((record, index) => ({
    time: `#${String(index + 1).padStart(2, "0")}`,
    title: `${record.student_name} · ${record.subject}`,
    actor: record.class_name,
    detail: `${record.term} ${record.exam_type} 更新为 ${formatScore(record.score)} 分`,
  }));

  return examChanges;
}

function renderWorkTable(container, items, emptyMessage) {
  if (items.length === 0) {
    container.innerHTML = `<p class="empty-note">${escapeHTML(emptyMessage)}</p>`;
    return;
  }

  container.innerHTML = `
    <table class="ops-table">
      <thead>
        <tr>
          <th scope="col">处理项</th>
          <th scope="col">依据</th>
          <th scope="col">建议动作</th>
          <th scope="col">状态</th>
        </tr>
      </thead>
      <tbody>
        ${items
          .map(
            (item) => `
              <tr class="${escapeAttr(item.severity || "info")}">
                <td data-label="处理项">${escapeHTML(item.label)}</td>
                <td data-label="依据">${escapeHTML(item.meta || "")}</td>
                <td data-label="建议动作">${escapeHTML(item.detail || "")}</td>
                <td data-label="状态"><span class="severity ${escapeAttr(item.severity || "info")}">${escapeHTML(item.status || "关注")}</span></td>
              </tr>
            `,
          )
          .join("")}
      </tbody>
    </table>
  `;
}

function renderWorkList(container, items, emptyMessage) {
  container.innerHTML =
    items.length > 0 ? items.map(renderWorkItem).join("") : `<p class="empty-note">${escapeHTML(emptyMessage)}</p>`;
}

function renderWorkItem(item) {
  return `
    <article class="work-item ${escapeAttr(item.severity || "info")}">
      <div class="work-main">
        <strong>${escapeHTML(item.label)}</strong>
        <span class="work-meta">${escapeHTML(item.meta || "")}</span>
        <p>${escapeHTML(item.detail || "")}</p>
      </div>
      <span class="severity ${escapeAttr(item.severity || "info")}">${escapeHTML(item.status || "关注")}</span>
    </article>
  `;
}

function renderProgressRow(item) {
  const progressCell =
    item.percent === null
      ? `<span class="progress-text">${escapeHTML(item.status)}</span>`
      : `<span class="progress-number">${item.percent}%</span>`;

  return `
    <article class="progress-row ${item.blocked ? "is-blocked" : ""}">
      <div class="progress-header">
        <div>
          <strong>${escapeHTML(item.label)}</strong>
          <span>${escapeHTML(item.detail)}</span>
        </div>
        <span>${escapeHTML(item.status)}</span>
      </div>
      <div class="progress-evidence">
        ${progressCell}
      </div>
    </article>
  `;
}

function renderChangeRow(item) {
  return `
    <article class="change-row">
      <time class="change-time">${escapeHTML(item.time)}</time>
      <div>
        <strong>${escapeHTML(item.title)}</strong>
        <p>${escapeHTML(item.detail)} · ${escapeHTML(item.actor)}</p>
      </div>
    </article>
  `;
}

function getOverviewStudents() {
  return state.gradeEntry.students.length > 0 ? state.gradeEntry.students : state.students;
}

function countStudentsWithExamRecords() {
  return new Set((state.examRecords || []).map((record) => record.student_id)).size;
}

function syncFilterOptions() {
  const summary = state.summary;
  if (!summary) return;
  syncSelect(els.classFilter, "全部班级", summary.classes);
  syncSelect(els.subjectFilter, "全部科目", summary.subjects);
  syncSelect(els.gradeEntryClassFilter, "全部班级", summary.classes);
  syncSelect(els.gradeEntrySubjectSelect, "选择科目", summary.subjects);
  if (!els.gradeEntrySubjectSelect.value && summary.subjects.length > 0) {
    els.gradeEntrySubjectSelect.value = summary.subjects[0];
  }
  state.gradeEntry.subject = els.gradeEntrySubjectSelect.value;
  syncSelect(els.examClassFilter, "全部班级", summary.classes);
  syncSelect(els.examSubjectFilter, "全部科目", summary.subjects);

  const statistics = state.statistics || {};
  syncSelect(els.examTypeFilter, "全部类型", Object.keys(statistics.exam_type_counts || {}).sort());
  syncSelect(els.examTermFilter, "全部学期", Object.keys(statistics.term_counts || {}).sort());
}

function syncSelect(select, emptyLabel, values) {
  const current = select.value;
  select.innerHTML = `<option value="">${emptyLabel}</option>${values
    .map((value) => `<option value="${escapeAttr(value)}">${escapeHTML(value)}</option>`)
    .join("")}`;
  select.value = values.includes(current) ? current : "";
}

function renderStudents() {
  els.studentCountText.textContent = `${state.students.length} 条记录`;
  els.emptyState.hidden = state.students.length !== 0;
  els.studentTableBody.innerHTML = state.students.map(renderStudentRow).join("");
}

function renderGradeEntryRows(options = {}) {
  const subject = els.gradeEntrySubjectSelect.value;
  state.gradeEntry.subject = subject;

  const rows = getFilteredGradeEntryStudents().filter((student) => {
    const status = getGradeEntryStatus(student);
    if (els.gradeEntryViewFilter.value === "dirty") return status.dirty;
    if (els.gradeEntryViewFilter.value === "invalid") return status.invalid || status.warning;
    return true;
  });

  els.gradeEntryEmptyState.hidden = rows.length !== 0;
  els.gradeEntryTableBody.innerHTML = rows.map((student, index) => renderGradeEntryRow(student, index)).join("");
  updateGradeEntrySummary();

  if (options.focusFirst) {
    const firstInput = els.gradeEntryTableBody.querySelector(".grade-input:not([disabled])");
    firstInput?.focus();
    firstInput?.select();
  }
}

function getFilteredGradeEntryStudents() {
  const query = els.gradeEntryQueryInput.value.trim().toLowerCase();
  const className = els.gradeEntryClassFilter.value;

  return state.gradeEntry.students.filter((student) => {
    const matchesClass = !className || student.class_name === className;
    const haystack = `${student.student_id} ${student.name}`.toLowerCase();
    const matchesQuery = !query || haystack.includes(query);
    return matchesClass && matchesQuery;
  });
}

function renderGradeEntryRow(student, index) {
  const subject = state.gradeEntry.subject;
  const original = getStudentSubjectScore(student, subject);
  const inputValue = getGradeEntryInputValue(student, original);
  const status = getGradeEntryStatus(student);
  const rowClasses = [
    status.dirty ? "is-dirty" : "",
    status.invalid ? "is-invalid" : "",
    status.warning ? "is-warning" : "",
  ]
    .filter(Boolean)
    .join(" ");

  return `
    <tr class="${rowClasses}" data-student-id="${escapeAttr(student.student_id)}">
      <td data-label="序号">${index + 1}</td>
      <td data-label="学号">${escapeHTML(student.student_id)}</td>
      <td data-label="姓名"><strong>${escapeHTML(student.name)}</strong></td>
      <td data-label="班级">${escapeHTML(student.class_name)}</td>
      <td data-label="原成绩">${original === null ? "未录入" : formatScore(original)}</td>
      <td data-label="录入成绩">
        <input
          class="grade-input"
          type="number"
          min="0"
          max="100"
          step="0.5"
          inputmode="decimal"
          value="${escapeAttr(inputValue)}"
          data-student-id="${escapeAttr(student.student_id)}"
          aria-label="${escapeAttr(`${student.name} ${subject || "当前科目"}成绩`)}"
          ${subject ? "" : "disabled"}
        />
      </td>
      <td data-label="变化">${escapeHTML(status.deltaText)}</td>
      <td data-label="状态"><span class="status-tag ${status.tagClass}">${escapeHTML(status.label)}</span></td>
    </tr>
  `;
}

function handleGradeEntrySubjectChange(event) {
  const previousSubject = state.gradeEntry.subject;
  const nextSubject = event.target.value;
  if (previousSubject === nextSubject) return;

  if (hasUnsavedGradeEntries() && !confirm("切换科目会放弃当前未保存的录入内容，确认切换？")) {
    event.target.value = previousSubject;
    return;
  }

  state.gradeEntry.subject = nextSubject;
  state.gradeEntry.edits = {};
  renderGradeEntryRows({ focusFirst: true });
}

function handleGradeInput(event) {
  const input = event.target.closest(".grade-input");
  if (!input) return;

  const studentId = input.dataset.studentId;
  state.gradeEntry.edits[studentId] = input.value.trim();
  refreshGradeEntryRowState(input.closest("tr"), studentId);
  updateGradeEntrySummary();

  if (els.gradeEntryViewFilter.value !== "all") {
    renderGradeEntryRows();
  }
}

function handleGradeInputKeydown(event) {
  const input = event.target.closest(".grade-input");
  if (!input) return;

  if (event.key === "Enter" || event.key === "ArrowDown") {
    event.preventDefault();
    focusNextGradeInput(input, 1);
  }
  if (event.key === "ArrowUp") {
    event.preventDefault();
    focusNextGradeInput(input, -1);
  }
}

function focusNextGradeInput(currentInput, direction = 1) {
  const inputs = Array.from(els.gradeEntryTableBody.querySelectorAll(".grade-input:not([disabled])"));
  const currentIndex = inputs.indexOf(currentInput);
  if (currentIndex === -1) return;
  const nextInput = inputs[currentIndex + direction];
  nextInput?.focus();
  nextInput?.select();
}

function refreshGradeEntryRowState(row, studentId) {
  if (!row) return;
  const student = state.gradeEntry.students.find((item) => item.student_id === studentId);
  if (!student) return;

  const status = getGradeEntryStatus(student);
  row.classList.toggle("is-dirty", status.dirty);
  row.classList.toggle("is-invalid", status.invalid);
  row.classList.toggle("is-warning", status.warning);
  const cells = row.querySelectorAll("td");
  cells[6].textContent = status.deltaText;
  cells[7].innerHTML = `<span class="status-tag ${status.tagClass}">${escapeHTML(status.label)}</span>`;
}

function updateGradeEntrySummary() {
  const visibleRows = getFilteredGradeEntryStudents();
  const dirtyRows = getDirtyGradeEntries();
  const invalidRows = getInvalidGradeEntries();

  els.gradeEntryDirtyCount.textContent = String(dirtyRows.length);
  els.gradeEntryInvalidCount.textContent = String(invalidRows.length);
  els.gradeEntryVisibleCount.textContent = `${visibleRows.length} 名学生`;
  els.resetGradeEntriesButton.disabled = dirtyRows.length === 0 || state.gradeEntry.saving;
  els.saveGradeEntriesButton.disabled = dirtyRows.length === 0 || invalidRows.length > 0 || state.gradeEntry.saving;
}

function getGradeEntryStatus(student) {
  const subject = state.gradeEntry.subject;
  const original = getStudentSubjectScore(student, subject);
  const rawValue = getGradeEntryInputValue(student, original);
  const parsed = parseOptionalScore(rawValue);
  const dirty = isGradeEntryDirty(rawValue, original);

  if (!subject) {
    return {
      label: "未选科目",
      tagClass: "",
      deltaText: "-",
      dirty: false,
      invalid: false,
      warning: false,
    };
  }
  if (parsed.invalid) {
    return {
      label: "超出范围",
      tagClass: "danger",
      deltaText: "-",
      dirty: true,
      invalid: true,
      warning: false,
    };
  }
  if (parsed.empty && dirty) {
    return {
      label: "待清空",
      tagClass: "warning",
      deltaText: "清空",
      dirty: true,
      invalid: false,
      warning: true,
    };
  }
  if (parsed.empty) {
    return {
      label: "未录入",
      tagClass: "",
      deltaText: "-",
      dirty: false,
      invalid: false,
      warning: false,
    };
  }

  const delta = original === null ? null : parsed.value - original;
  const deltaText = delta === null ? "新增" : formatSignedScore(delta);
  const largeChange = delta !== null && Math.abs(delta) >= 20;
  const lowScore = parsed.value < 60;

  if (largeChange) {
    return {
      label: "波动较大",
      tagClass: "warning",
      deltaText,
      dirty,
      invalid: false,
      warning: true,
    };
  }
  if (lowScore) {
    return {
      label: "不及格",
      tagClass: "warning",
      deltaText,
      dirty,
      invalid: false,
      warning: true,
    };
  }
  if (dirty) {
    return {
      label: "已修改",
      tagClass: "info",
      deltaText,
      dirty: true,
      invalid: false,
      warning: false,
    };
  }
  return {
    label: parsed.value >= 95 ? "高分" : "未修改",
    tagClass: parsed.value >= 95 ? "success" : "",
    deltaText,
    dirty: false,
    invalid: false,
    warning: false,
  };
}

function getDirtyGradeEntries() {
  return state.gradeEntry.students
    .map((student) => ({ student, status: getGradeEntryStatus(student) }))
    .filter((item) => item.status.dirty);
}

function getInvalidGradeEntries() {
  return state.gradeEntry.students
    .map((student) => ({ student, status: getGradeEntryStatus(student) }))
    .filter((item) => item.status.invalid);
}

function hasUnsavedGradeEntries() {
  return getDirtyGradeEntries().length > 0;
}

function resetGradeEntryEdits() {
  if (!hasUnsavedGradeEntries()) return;
  if (!confirm("确认撤销当前未保存的成绩修改？")) return;
  state.gradeEntry.edits = {};
  renderGradeEntryRows();
}

async function saveGradeEntries() {
  if (state.gradeEntry.saving) return;

  const dirtyEntries = getDirtyGradeEntries();
  const invalidEntries = getInvalidGradeEntries();
  if (invalidEntries.length > 0) {
    showToast(`有 ${invalidEntries.length} 项成绩异常，请修正后再保存`);
    focusFirstInvalidGradeInput();
    return;
  }
  if (dirtyEntries.length === 0) return;

  const clearCount = dirtyEntries.filter(({ student }) => parseOptionalScore(getGradeEntryInputValue(student)).empty).length;
  const message = clearCount > 0
    ? `确认保存 ${dirtyEntries.length} 项成绩修改？其中 ${clearCount} 项会清空当前科目成绩。`
    : `确认保存 ${dirtyEntries.length} 项成绩修改？`;
  if (!confirm(message)) return;

  state.gradeEntry.saving = true;
  updateGradeEntrySummary();
  try {
    await Promise.all(dirtyEntries.map(({ student }) => saveGradeEntryStudent(student)));
    state.gradeEntry.edits = {};
    showToast(`已保存 ${dirtyEntries.length} 项成绩修改`);
    await refreshAll();
  } catch (error) {
    showToast(error.message);
  } finally {
    state.gradeEntry.saving = false;
    updateGradeEntrySummary();
  }
}

async function saveGradeEntryStudent(student) {
  const subject = state.gradeEntry.subject;
  const rawValue = getGradeEntryInputValue(student);
  const parsed = parseOptionalScore(rawValue);
  const scores = { ...(student.scores || {}) };
  if (parsed.empty) {
    delete scores[subject];
  } else {
    scores[subject] = parsed.value;
  }

  await apiFetch(`/api/students/${encodeURIComponent(student.student_id)}`, {
    method: "PUT",
    body: JSON.stringify({
      name: student.name,
      class_name: student.class_name,
      scores,
    }),
  });
}

function focusFirstInvalidGradeInput() {
  const invalidRow = els.gradeEntryTableBody.querySelector("tr.is-invalid");
  const input = invalidRow?.querySelector(".grade-input");
  input?.focus();
  input?.select();
}

function getStudentSubjectScore(student, subject) {
  if (!subject || !student.scores || student.scores[subject] === undefined) return null;
  return Number(student.scores[subject]);
}

function getGradeEntryInputValue(student, original = getStudentSubjectScore(student, state.gradeEntry.subject)) {
  if (Object.prototype.hasOwnProperty.call(state.gradeEntry.edits, student.student_id)) {
    return state.gradeEntry.edits[student.student_id];
  }
  return original === null ? "" : formatScore(original);
}

function isGradeEntryDirty(rawValue, original) {
  const parsed = parseOptionalScore(rawValue);
  if (parsed.invalid) return true;
  if (parsed.empty) return original !== null;
  return original === null || parsed.value !== original;
}

function parseOptionalScore(rawValue) {
  const value = String(rawValue ?? "").trim();
  if (!value) return { empty: true, invalid: false, value: null };
  const number = Number(value);
  if (Number.isNaN(number) || number < 0 || number > 100) {
    return { empty: false, invalid: true, value: null };
  }
  return { empty: false, invalid: false, value: number };
}

function renderExamRecords() {
  els.examCountText.textContent = `${state.examRecords.length} 条记录`;
  els.examEmptyState.hidden = state.examRecords.length !== 0;
  els.examTableBody.innerHTML = state.examRecords.map(renderExamRecordRow).join("");
}

function renderExamRecordRow(record) {
  const studentLabel = `${record.student_name}（${record.student_id}）`;
  const deleteBtn = isAdmin()
    ? `<button class="button small danger" type="button" data-action="delete-exam-record" data-id="${escapeAttr(record.student_id)}" data-record-id="${escapeAttr(record.record_id)}">删除</button>`
    : `<span class="muted" style="font-size:var(--font-size-xs)">-</span>`;
  return `
    <tr>
      <td data-label="学生">${escapeHTML(studentLabel)}</td>
      <td data-label="班级">${escapeHTML(record.class_name)}</td>
      <td data-label="科目">${escapeHTML(record.subject)}</td>
      <td data-label="类型">${escapeHTML(record.exam_type)}</td>
      <td data-label="学期">${escapeHTML(record.term)}</td>
      <td data-label="分数"><span class="average-pill">${formatScore(record.score)}</span></td>
      <td data-label="操作">${deleteBtn}</td>
    </tr>
  `;
}

function renderStudentRow(student) {
  const scores = Object.entries(student.scores || {})
    .map(
      ([subject, score]) => `
        <span class="score-chip">
          <span>${escapeHTML(subject)}</span>
          <strong>${formatScore(score)}</strong>
        </span>
      `,
    )
    .join("");

  const canEdit = canModifyStudent(student);
  const admin = isAdmin();

  let actions = "";
  if (admin) {
    actions += `<button class="button small secondary" type="button" data-action="edit" data-id="${escapeAttr(student.student_id)}">编辑</button>`;
  }
  if (canEdit) {
    actions += `<button class="button small secondary" type="button" data-action="exam" data-id="${escapeAttr(student.student_id)}">考试</button>`;
  }
  if (admin) {
    actions += `<button class="button small danger" type="button" data-action="delete" data-id="${escapeAttr(student.student_id)}">删除</button>`;
  }
  if (!actions) {
    actions = `<span class="muted" style="font-size:var(--font-size-xs)">仅查看</span>`;
  }

  return `
    <tr>
      <td data-label="学号">${escapeHTML(student.student_id)}</td>
      <td data-label="姓名">${escapeHTML(student.name)}</td>
      <td data-label="班级">${escapeHTML(student.class_name)}</td>
      <td data-label="负责教师">${escapeHTML(getTeacherName(student.teacher_id) || "-")}</td>
      <td data-label="当前成绩"><div class="score-list">${scores || "暂无成绩"}</div></td>
      <td data-label="平均分"><span class="average-pill">${formatScore(student.average)}</span></td>
      <td data-label="考试记录">${(student.exam_records || []).length} 条</td>
      <td data-label="操作"><div class="row-actions">${actions}</div></td>
    </tr>
  `;
}

function renderStatistics() {
  const statistics = state.statistics;
  if (!statistics) return;

  els.subjectStatsList.innerHTML = statistics.subject_stats
    .map(
      (subject) => `
        <article class="stat-row">
          <div>
            <strong>${escapeHTML(subject.subject)}</strong>
            <span>${subject.student_count} 人 · 及格率 ${formatScore(subject.pass_rate)}%</span>
          </div>
          <b>${formatScore(subject.average)}</b>
        </article>
      `,
    )
    .join("");

  els.rankingList.innerHTML = statistics.rankings
    .slice(0, 8)
    .map(
      (student) => `
        <article class="rank-row">
          <span>${student.rank}</span>
          <div>
            <strong>${escapeHTML(student.name)}</strong>
            <em>${escapeHTML(student.class_name)} · ${escapeHTML(student.student_id)}</em>
          </div>
          <b>${formatScore(student.average)}</b>
        </article>
      `,
    )
    .join("");

  els.classStatsList.innerHTML = statistics.class_stats
    .map(
      (item) => `
        <article class="stat-row">
          <div>
            <strong>${escapeHTML(item.class_name)}</strong>
            <span>${item.student_count} 人 · 及格率 ${formatScore(item.pass_rate)}%</span>
          </div>
          <b>${formatScore(item.average)}</b>
        </article>
      `,
    )
    .join("");
}

function openStudentDialog(student = null) {
  state.editingId = student?.student_id || null;
  els.studentDialogTitle.textContent = student ? "编辑学生" : "新增学生";
  els.studentForm.reset();
  syncTeacherSelects();
  els.studentIdInput.readOnly = Boolean(student);
  els.studentIdInput.value = student?.student_id || "";
  els.studentNameInput.value = student?.name || "";
  els.studentClassInput.value = student?.class_name || "";
  els.studentTeacherInput.value = student?.teacher_id || "";
  els.studentScoresInput.value = student ? scoresToText(student.scores) : "";
  els.studentDialog.showModal();
  els.studentNameInput.focus();
}

function openExamDialog(studentId) {
  els.examForm.reset();
  els.examStudentIdInput.value = studentId;
  els.examDialog.showModal();
  els.examSubjectInput.focus();
}

async function saveStudent(event) {
  event.preventDefault();
  try {
    const payload = {
      student_id: els.studentIdInput.value.trim(),
      name: els.studentNameInput.value.trim(),
      class_name: els.studentClassInput.value.trim(),
      teacher_id: els.studentTeacherInput.value,
      scores: parseScores(els.studentScoresInput.value),
    };
    const isEditing = Boolean(state.editingId);
    await apiFetch(isEditing ? `/api/students/${encodeURIComponent(state.editingId)}` : "/api/students", {
      method: isEditing ? "PUT" : "POST",
      body: JSON.stringify(payload),
    });
    els.studentDialog.close();
    showToast(isEditing ? "学生信息已更新" : "学生已添加");
    await refreshAll();
  } catch (error) {
    showToast(error.message);
  }
}

async function saveExamRecord(event) {
  event.preventDefault();
  const studentId = els.examStudentIdInput.value;
  try {
    await apiFetch(`/api/students/${encodeURIComponent(studentId)}/exam-records`, {
      method: "POST",
      body: JSON.stringify({
        subject: els.examSubjectInput.value.trim(),
        score: els.examScoreInput.value,
        exam_type: els.examTypeInput.value.trim(),
        term: els.examTermInput.value.trim(),
      }),
    });
    els.examDialog.close();
    showToast("考试记录已添加");
    await refreshAll();
  } catch (error) {
    showToast(error.message);
  }
}

async function deleteStudent(studentId) {
  const student = findStudent(studentId);
  if (!student) return;
  if (!confirm(`确认删除 ${student.name}（${student.student_id}）？`)) return;
  try {
    await apiFetch(`/api/students/${encodeURIComponent(studentId)}`, { method: "DELETE" });
    showToast("学生已删除");
    await refreshAll();
  } catch (error) {
    showToast(error.message);
  }
}

async function deleteExamRecord(studentId, recordId) {
  const record = state.examRecords.find((item) => item.student_id === studentId && item.record_id === recordId);
  if (!record) return;
  if (!confirm(`确认删除 ${record.student_name} 的 ${record.term} ${record.exam_type} ${record.subject} 记录？`)) return;
  try {
    await apiFetch(`/api/students/${encodeURIComponent(studentId)}/exam-records/${encodeURIComponent(recordId)}`, {
      method: "DELETE",
    });
    showToast("考试记录已删除");
    await refreshAll();
  } catch (error) {
    showToast(error.message);
  }
}

async function exportData() {
  const payload = await apiFetch("/api/export");
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "student-score-export.json";
  link.click();
  URL.revokeObjectURL(url);
}

// --- Permission-based UI ---

function isAdmin() {
  return state.currentUser && state.currentUser.role === "admin";
}

function getTeacherId() {
  return (state.currentUser && state.currentUser.teacher_id) || "";
}

function applyPermissions() {
  const admin = isAdmin();

  // Admin-only nav tabs
  els.adminTab.hidden = !admin;
  const teachersTab = document.querySelector('[data-target="teachers"]');
  const classesTab = document.querySelector('[data-target="classes"]');
  const subjectsTab = document.querySelector('[data-target="subjects"]');
  if (teachersTab) teachersTab.hidden = !admin;
  if (classesTab) classesTab.hidden = !admin;
  if (subjectsTab) subjectsTab.hidden = !admin;

  // Admin-only buttons
  if (els.openStudentDialogButton) els.openStudentDialogButton.hidden = !admin;
  const demoResetBtn = document.querySelector('[data-action="demo-reset"]');
  if (demoResetBtn) demoResetBtn.hidden = !admin;
}

function canModifyStudent(student) {
  if (isAdmin()) return true;
  const tid = getTeacherId();
  return tid && student && student.teacher_id === tid;
}

function canDeleteExamRecord() {
  return isAdmin();
}

// --- Teacher / Class / Subject functions ---

function findTeacher(id) {
  return state.teachers.find((t) => t.teacher_id === id);
}
function findClass(id) {
  return state.classes.find((c) => c.class_id === id);
}
function findSubject(id) {
  return state.subjects.find((s) => s.subject_id === id);
}
function getTeacherName(id) {
  const t = findTeacher(id);
  return t ? t.name : "";
}

async function refreshTeachers() {
  state.teachers = await apiFetch("/api/teachers");
  renderTeachers();
  syncTeacherSelects();
}

async function refreshClasses() {
  state.classes = await apiFetch("/api/classes");
  renderClasses();
}

async function refreshSubjects() {
  state.subjects = await apiFetch("/api/subjects");
  renderSubjects();
  syncFilterOptions();
}

function renderTeachers() {
  els.teacherCountText.textContent = `${state.teachers.length} 位教师`;
  // Count students per teacher
  const countMap = {};
  state.students.forEach((s) => {
    const tid = s.teacher_id;
    if (tid) countMap[tid] = (countMap[tid] || 0) + 1;
  });
  els.teacherTableBody.innerHTML = state.teachers
    .map(
      (t) => `
    <tr>
      <td data-label="教师编号">${escapeHTML(t.teacher_id)}</td>
      <td data-label="工号">${escapeHTML(t.employee_id)}</td>
      <td data-label="姓名">${escapeHTML(t.name)}</td>
      <td data-label="院系">${escapeHTML(t.department)}</td>
      <td data-label="电话">${escapeHTML(t.phone || "-")}</td>
      <td data-label="负责学生">${countMap[t.teacher_id] || 0} 人</td>
      <td data-label="操作"><div class="row-actions">
        <button class="button small secondary" type="button" data-action="edit-teacher" data-id="${escapeAttr(t.teacher_id)}">编辑</button>
        <button class="button small danger" type="button" data-action="delete-teacher" data-id="${escapeAttr(t.teacher_id)}">删除</button>
      </div></td>
    </tr>`,
    )
    .join("");
}

function renderClasses() {
  els.classCountText.textContent = `${state.classes.length} 个班级`;
  // Count students per class
  const countMap = {};
  state.students.forEach((s) => {
    if (s.class_name) countMap[s.class_name] = (countMap[s.class_name] || 0) + 1;
  });
  els.classTableBody.innerHTML = state.classes
    .map(
      (c) => `
    <tr>
      <td data-label="班级编号">${escapeHTML(c.class_id)}</td>
      <td data-label="班级名称">${escapeHTML(c.class_name)}</td>
      <td data-label="年级">${escapeHTML(c.grade)}</td>
      <td data-label="班主任">${escapeHTML(getTeacherName(c.head_teacher_id) || "-")}</td>
      <td data-label="学生人数">${countMap[c.class_name] || 0} 人</td>
      <td data-label="操作"><div class="row-actions">
        <button class="button small secondary" type="button" data-action="edit-class" data-id="${escapeAttr(c.class_id)}">编辑</button>
        <button class="button small danger" type="button" data-action="delete-class" data-id="${escapeAttr(c.class_id)}">删除</button>
      </div></td>
    </tr>`,
    )
    .join("");
}

function renderSubjects() {
  els.subjectCountText.textContent = `${state.subjects.length} 个科目`;
  els.subjectTableBody.innerHTML = state.subjects
    .map(
      (s) => `
    <tr>
      <td data-label="科目编号">${escapeHTML(s.subject_id)}</td>
      <td data-label="科目名称">${escapeHTML(s.subject_name)}</td>
      <td data-label="学分">${escapeHTML(String(s.credit))}</td>
      <td data-label="描述">${escapeHTML(s.description || "-")}</td>
      <td data-label="操作"><div class="row-actions">
        <button class="button small secondary" type="button" data-action="edit-subject" data-id="${escapeAttr(s.subject_id)}">编辑</button>
        <button class="button small danger" type="button" data-action="delete-subject" data-id="${escapeAttr(s.subject_id)}">删除</button>
      </div></td>
    </tr>`,
    )
    .join("");
}

function syncTeacherSelects() {
  const options = '<option value="">未指定</option>' + state.teachers.map((t) => `<option value="${escapeAttr(t.teacher_id)}">${escapeHTML(t.name)} (${escapeHTML(t.department)})</option>`).join("");
  if (els.studentTeacherInput) els.studentTeacherInput.innerHTML = options;
  if (els.classHeadTeacherInput) els.classHeadTeacherInput.innerHTML = options;
}

// --- Teacher CRUD ---
function openTeacherDialog(teacher) {
  const isEdit = !!teacher;
  els.teacherDialogTitle.textContent = isEdit ? "编辑教师" : "新增教师";
  els.teacherIdOriginal.value = isEdit ? teacher.teacher_id : "";
  els.teacherIdInput.value = isEdit ? teacher.teacher_id : "";
  els.teacherIdInput.disabled = isEdit;
  els.teacherEmployeeIdInput.value = isEdit ? teacher.employee_id : "";
  els.teacherNameInput.value = isEdit ? teacher.name : "";
  els.teacherDeptInput.value = isEdit ? teacher.department : "";
  els.teacherPhoneInput.value = isEdit ? teacher.phone || "" : "";
  els.teacherDialog.showModal();
}

async function saveTeacher(e) {
  e.preventDefault();
  const originalId = els.teacherIdOriginal.value;
  const payload = {
    teacher_id: els.teacherIdInput.value.trim(),
    employee_id: els.teacherEmployeeIdInput.value.trim(),
    name: els.teacherNameInput.value.trim(),
    department: els.teacherDeptInput.value.trim(),
    phone: els.teacherPhoneInput.value.trim(),
  };
  try {
    if (originalId) {
      await apiFetch(`/api/teachers/${encodeURIComponent(originalId)}`, { method: "PUT", body: JSON.stringify(payload) });
      showToast("教师信息已更新");
    } else {
      await apiFetch("/api/teachers", { method: "POST", body: JSON.stringify(payload) });
      showToast("教师已添加");
    }
    els.teacherDialog.close();
    refreshTeachers();
  } catch (err) {
    showToast(err.message);
  }
}

async function deleteTeacher(id) {
  if (!confirm("确定要删除该教师吗？")) return;
  try {
    await apiFetch(`/api/teachers/${encodeURIComponent(id)}`, { method: "DELETE" });
    showToast("教师已删除");
    refreshTeachers();
  } catch (err) {
    showToast(err.message);
  }
}

// --- Class CRUD ---
function openClassDialog(cls) {
  const isEdit = !!cls;
  els.classDialogTitle.textContent = isEdit ? "编辑班级" : "新增班级";
  els.classIdOriginal.value = isEdit ? cls.class_id : "";
  els.classIdInput.value = isEdit ? cls.class_id : "";
  els.classIdInput.disabled = isEdit;
  els.classNameInput.value = isEdit ? cls.class_name : "";
  els.classGradeInput.value = isEdit ? cls.grade : "";
  syncTeacherSelects();
  els.classHeadTeacherInput.value = isEdit ? cls.head_teacher_id || "" : "";
  els.classDialog.showModal();
}

async function saveClass(e) {
  e.preventDefault();
  const originalId = els.classIdOriginal.value;
  const payload = {
    class_id: els.classIdInput.value.trim(),
    class_name: els.classNameInput.value.trim(),
    grade: els.classGradeInput.value.trim(),
    head_teacher_id: els.classHeadTeacherInput.value,
  };
  try {
    if (originalId) {
      await apiFetch(`/api/classes/${encodeURIComponent(originalId)}`, { method: "PUT", body: JSON.stringify(payload) });
      showToast("班级信息已更新");
    } else {
      await apiFetch("/api/classes", { method: "POST", body: JSON.stringify(payload) });
      showToast("班级已添加");
    }
    els.classDialog.close();
    refreshClasses();
  } catch (err) {
    showToast(err.message);
  }
}

async function deleteClassItem(id) {
  if (!confirm("确定要删除该班级吗？")) return;
  try {
    await apiFetch(`/api/classes/${encodeURIComponent(id)}`, { method: "DELETE" });
    showToast("班级已删除");
    refreshClasses();
  } catch (err) {
    showToast(err.message);
  }
}

// --- Subject CRUD ---
function openSubjectDialog(subj) {
  const isEdit = !!subj;
  els.subjectDialogTitle.textContent = isEdit ? "编辑科目" : "新增科目";
  els.subjectIdOriginal.value = isEdit ? subj.subject_id : "";
  els.subjectIdInput.value = isEdit ? subj.subject_id : "";
  els.subjectIdInput.disabled = isEdit;
  els.subjectNameInput.value = isEdit ? subj.subject_name : "";
  els.subjectCreditInput.value = isEdit ? subj.credit : "";
  els.subjectDescInput.value = isEdit ? subj.description || "" : "";
  els.subjectDialog.showModal();
}

async function saveSubject(e) {
  e.preventDefault();
  const originalId = els.subjectIdOriginal.value;
  const payload = {
    subject_id: els.subjectIdInput.value.trim(),
    subject_name: els.subjectNameInput.value.trim(),
    credit: parseFloat(els.subjectCreditInput.value) || 0,
    description: els.subjectDescInput.value.trim(),
  };
  try {
    if (originalId) {
      await apiFetch(`/api/subjects/${encodeURIComponent(originalId)}`, { method: "PUT", body: JSON.stringify(payload) });
      showToast("科目信息已更新");
    } else {
      await apiFetch("/api/subjects", { method: "POST", body: JSON.stringify(payload) });
      showToast("科目已添加");
    }
    els.subjectDialog.close();
    refreshSubjects();
  } catch (err) {
    showToast(err.message);
  }
}

async function deleteSubject(id) {
  if (!confirm("确定要删除该科目吗？")) return;
  try {
    await apiFetch(`/api/subjects/${encodeURIComponent(id)}`, { method: "DELETE" });
    showToast("科目已删除");
    refreshSubjects();
  } catch (err) {
    showToast(err.message);
  }
}

// --- Avatar functions ---

function renderNavAvatar() {
  const user = state.currentUser;
  if (!user) return;
  const letter = (user.username || "?")[0].toUpperCase();
  if (user.avatar) {
    els.avatarImg.src = user.avatar;
    els.avatarImg.hidden = false;
    els.avatarLetter.textContent = "";
  } else {
    els.avatarImg.hidden = true;
    els.avatarLetter.textContent = letter;
  }
}

function openAvatarDialog() {
  // Reset dialog state
  els.avatarFileInput.value = "";
  els.avatarUploadButton.disabled = true;
  updateAvatarPreview();

  // Bind dialog events (only once)
  if (!els.avatarDialog._bound) {
    els.avatarDialog._bound = true;

    els.avatarDropZone.addEventListener("click", () => els.avatarFileInput.click());

    els.avatarDropZone.addEventListener("dragover", (e) => {
      e.preventDefault();
      els.avatarDropZone.classList.add("dragover");
    });
    els.avatarDropZone.addEventListener("dragleave", () => {
      els.avatarDropZone.classList.remove("dragover");
    });
    els.avatarDropZone.addEventListener("drop", (e) => {
      e.preventDefault();
      els.avatarDropZone.classList.remove("dragover");
      if (e.dataTransfer.files.length > 0) {
        els.avatarFileInput.files = e.dataTransfer.files;
        onAvatarFileSelected();
      }
    });

    els.avatarFileInput.addEventListener("change", onAvatarFileSelected);
    els.avatarUploadButton.addEventListener("click", uploadAvatar);
  }

  els.avatarDialog.showModal();
}

function onAvatarFileSelected() {
  const file = els.avatarFileInput.files[0];
  if (!file) {
    els.avatarUploadButton.disabled = true;
    return;
  }
  // Validate type
  if (!file.type.startsWith("image/")) {
    showToast("请选择图片文件");
    els.avatarUploadButton.disabled = true;
    return;
  }
  // Validate size
  if (file.size > 5 * 1024 * 1024) {
    showToast("文件大小不能超过 5MB");
    els.avatarUploadButton.disabled = true;
    return;
  }
  els.avatarUploadButton.disabled = false;
  updateAvatarPreview();
}

function updateAvatarPreview() {
  const file = els.avatarFileInput.files && els.avatarFileInput.files[0];
  const letter = state.currentUser ? (state.currentUser.username || "?")[0].toUpperCase() : "?";

  if (file) {
    const reader = new FileReader();
    reader.onload = (e) => {
      els.avatarPreviewImg.src = e.target.result;
      els.avatarPreviewImg.hidden = false;
      els.avatarPreviewLetter.textContent = "";
    };
    reader.readAsDataURL(file);
  } else if (state.currentUser && state.currentUser.avatar) {
    els.avatarPreviewImg.src = state.currentUser.avatar;
    els.avatarPreviewImg.hidden = false;
    els.avatarPreviewLetter.textContent = "";
  } else {
    els.avatarPreviewImg.hidden = true;
    els.avatarPreviewLetter.textContent = letter;
  }
}

async function uploadAvatar() {
  const file = els.avatarFileInput.files[0];
  if (!file) return;

  const formData = new FormData();
  formData.append("avatar", file);

  els.avatarUploadButton.disabled = true;
  els.avatarUploadButton.textContent = "上传中...";

  try {
    const response = await fetch("/api/avatar", {
      method: "POST",
      body: formData,
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "上传失败");

    // Update local state
    state.currentUser.avatar = data.avatar;
    renderNavAvatar();
    els.avatarDialog.close();
    showToast("头像已更新");
  } catch (err) {
    showToast(err.message);
  } finally {
    els.avatarUploadButton.disabled = false;
    els.avatarUploadButton.textContent = "上传头像";
  }
}

// --- Admin & Auth functions ---

async function handleLogout() {
  try {
    await apiFetch("/api/logout", { method: "POST" });
  } catch {
    // ignore errors, still redirect
  }
  window.location.href = "/login.html";
}

async function refreshAdminUsers() {
  if (!state.currentUser || state.currentUser.role !== "admin") return;
  try {
    state.adminUsers = await apiFetch("/api/admin/users");
    renderAdminUsers();
  } catch {
    // handled by apiFetch
  }
}

function renderAdminUsers() {
  els.userCountText.textContent = `${state.adminUsers.length} 个用户`;
  els.adminUserTableBody.innerHTML = state.adminUsers.map(renderAdminUserRow).join("");
}

function renderAdminUserRow(user) {
  const isCurrentUser = state.currentUser && user.user_id === state.currentUser.user_id;
  const roleLabel = user.role === "admin" ? "管理员" : "普通用户";
  const createdStr = user.created_at ? new Date(user.created_at).toLocaleString("zh-CN") : "-";
  const loginStr = user.last_login ? new Date(user.last_login).toLocaleString("zh-CN") : "从未登录";
  const letter = (user.username || "?")[0].toUpperCase();
  const avatarHtml = user.avatar
    ? `<span class="avatar avatar-sm"><img src="${escapeAttr(user.avatar)}" alt="" /></span>`
    : `<span class="avatar avatar-sm">${escapeHTML(letter)}</span>`;

  let actions = "";
  if (user.role !== "admin") {
    actions += `<button class="button small secondary" type="button" data-action="promote-user" data-id="${escapeAttr(user.user_id)}">设为管理员</button>`;
  } else if (!isCurrentUser) {
    actions += `<button class="button small secondary" type="button" data-action="demote-user" data-id="${escapeAttr(user.user_id)}">设为普通用户</button>`;
  }
  if (!isCurrentUser) {
    actions += `<button class="button small danger" type="button" data-action="delete-user" data-id="${escapeAttr(user.user_id)}">删除</button>`;
  } else {
    actions += `<span class="muted" style="font-size:var(--font-size-xs)">当前用户</span>`;
  }

  return `
    <tr>
      <td data-label="用户名"><div style="display:flex;align-items:center;gap:var(--space-2)">${avatarHtml}${escapeHTML(user.username)}</div></td>
      <td data-label="角色"><span class="role-badge ${escapeHTML(user.role)}">${escapeHTML(roleLabel)}</span></td>
      <td data-label="创建时间">${escapeHTML(createdStr)}</td>
      <td data-label="最后登录">${escapeHTML(loginStr)}</td>
      <td data-label="操作"><div class="row-actions">${actions}</div></td>
    </tr>
  `;
}

async function toggleUserRole(userId, newRole) {
  const label = newRole === "admin" ? "设为管理员" : "设为普通用户";
  if (!confirm(`确定要将该用户${label}吗？`)) return;
  try {
    await apiFetch(`/api/admin/users/${encodeURIComponent(userId)}`, {
      method: "PUT",
      body: JSON.stringify({ role: newRole }),
    });
    showToast("用户角色已更新");
    refreshAdminUsers();
  } catch (err) {
    showToast(err.message);
  }
}

async function deleteUser(userId) {
  if (!confirm("确定要删除该用户吗？此操作不可撤销。")) return;
  try {
    await apiFetch(`/api/admin/users/${encodeURIComponent(userId)}`, { method: "DELETE" });
    showToast("用户已删除");
    refreshAdminUsers();
  } catch (err) {
    showToast(err.message);
  }
}

function showView(target) {
  els.navItems.forEach((button) => button.classList.toggle("active", button.dataset.target === target));
  els.views.forEach((view) => view.classList.toggle("active", view.id === target));
  document.body.classList.toggle("is-overview-active", target === "overview");
  document.body.classList.toggle("is-grade-entry-active", target === "grade-entry");
  if (target === "admin") {
    refreshAdminUsers();
  }
  if (target === "teachers") {
    refreshTeachers();
  }
  if (target === "classes") {
    refreshClasses();
  }
  if (target === "subjects") {
    refreshSubjects();
  }
  motionLayer.updateNavCursor();
  requestAnimationFrame(() => {
    motionLayer.updateNavCursor();
    motionLayer.refreshRevealTargets();
  });
}

async function apiFetch(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (response.status === 401) {
    window.location.href = "/login.html";
    throw new Error("未登录");
  }
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload.error || "请求失败");
  }
  return payload;
}

function parseScores(text) {
  const scores = {};
  const trimmed = text.trim();
  if (!trimmed) return scores;

  const parts = trimmed
    .split(/[\n,，]+/)
    .map((part) => part.trim())
    .filter(Boolean);

  parts.forEach((part) => {
    const pair = part.split(/[:：]/);
    if (pair.length < 2) {
      throw new Error(`成绩格式不正确：${part}`);
    }
    const subject = pair[0].trim();
    const score = Number(pair.slice(1).join(":").trim());
    if (!subject || Number.isNaN(score) || score < 0 || score > 100) {
      throw new Error(`成绩格式不正确：${part}`);
    }
    scores[subject] = score;
  });
  return scores;
}

function scoresToText(scores = {}) {
  return Object.entries(scores)
    .map(([subject, score]) => `${subject}:${formatScore(score)}`)
    .join(", ");
}

function findStudent(studentId) {
  return state.students.find((student) => student.student_id === studentId);
}

function formatScore(value) {
  const number = Number(value || 0);
  return Number.isInteger(number) ? String(number) : number.toFixed(2);
}

function formatSignedScore(value) {
  const sign = value > 0 ? "+" : "";
  return `${sign}${formatScore(value)}`;
}

function escapeHTML(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function escapeAttr(value) {
  return escapeHTML(value);
}

let toastTimer = null;
function showToast(message) {
  clearTimeout(toastTimer);
  els.toast.textContent = message;
  els.toast.classList.add("show");
  toastTimer = setTimeout(() => els.toast.classList.remove("show"), 3600);
}

function initMotionLayer() {
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  setupNavCursor();
  setupRevealObserver(reduceMotion);

  if (!reduceMotion) {
    document.body.classList.add("motion-enabled");
    setupHeroParallax();
    setupBackgroundSpotlight();
  }
}

function setupNavCursor() {
  const nav = document.querySelector(".floating-nav");
  if (!nav) return;

  const cursor = document.createElement("span");
  cursor.className = "nav-cursor";
  cursor.setAttribute("aria-hidden", "true");
  nav.prepend(cursor);
  nav.classList.add("has-cursor");

  const update = () => {
    const activeItem = nav.querySelector(".nav-item.active");
    if (!activeItem) return;

    const navRect = nav.getBoundingClientRect();
    const itemRect = activeItem.getBoundingClientRect();
    nav.style.setProperty("--nav-cursor-x", `${itemRect.left - navRect.left}px`);
    nav.style.setProperty("--nav-cursor-y", `${itemRect.top - navRect.top}px`);
    nav.style.setProperty("--nav-cursor-width", `${itemRect.width}px`);
    nav.style.setProperty("--nav-cursor-height", `${itemRect.height}px`);
    nav.style.setProperty("--nav-cursor-opacity", "1");
  };

  motionLayer.updateNavCursor = update;
  els.navItems.forEach((button) => button.addEventListener("mouseenter", update));
  window.addEventListener("resize", update, { passive: true });
  if ("ResizeObserver" in window) {
    new ResizeObserver(update).observe(nav);
  }
  window.addEventListener("load", update, { once: true });
  requestAnimationFrame(update);
  window.setTimeout(update, 120);
}

function setupHeroParallax() {
  const hero = document.querySelector(".system-hero");
  if (!hero) return;

  let frame = null;
  const setHeroMotion = (event) => {
    const rect = hero.getBoundingClientRect();
    const x = (event.clientX - rect.left) / rect.width - 0.5;
    const y = (event.clientY - rect.top) / rect.height - 0.5;

    if (frame) cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => {
      hero.style.setProperty("--shot-primary-x", `${x * 14}px`);
      hero.style.setProperty("--shot-primary-y", `${y * -12}px`);
      hero.style.setProperty("--shot-secondary-x", `${x * -18}px`);
      hero.style.setProperty("--shot-secondary-y", `${y * 14}px`);
    });
  };

  const resetHeroMotion = () => {
    if (frame) cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => {
      hero.style.setProperty("--shot-primary-x", "0px");
      hero.style.setProperty("--shot-primary-y", "0px");
      hero.style.setProperty("--shot-secondary-x", "0px");
      hero.style.setProperty("--shot-secondary-y", "0px");
    });
  };

  hero.addEventListener("pointermove", setHeroMotion);
  hero.addEventListener("pointerleave", resetHeroMotion);
}

function setupBackgroundSpotlight() {
  let frame = null;
  document.addEventListener(
    "pointermove",
    (event) => {
      if (frame) cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        document.body.style.setProperty("--spotlight-x", `${(event.clientX / window.innerWidth) * 100}%`);
        document.body.style.setProperty("--spotlight-y", `${(event.clientY / window.innerHeight) * 100}%`);
        document.body.style.setProperty("--paper-x", `${event.clientX * -0.015}px`);
        document.body.style.setProperty("--paper-y", `${event.clientY * -0.015}px`);
      });
    },
    { passive: true },
  );
}

function setupRevealObserver(reduceMotion) {
  const selector = [
    ".system-signals article",
    ".ops-section",
    ".filter-bar",
    ".grade-entry-filter",
    ".table-wrap",
    ".analytics-panel",
    ".data-gap",
  ].join(",");

  if (reduceMotion || !("IntersectionObserver" in window)) {
    motionLayer.refreshRevealTargets = () => {};
    return;
  }

  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("is-visible");
        observer.unobserve(entry.target);
      });
    },
    { rootMargin: "0px 0px -12% 0px", threshold: 0.12 },
  );

  motionLayer.refreshRevealTargets = () => {
    document.querySelectorAll(selector).forEach((element, index) => {
      if (element.dataset.motionReady === "true") return;
      element.dataset.motionReady = "true";
      element.classList.add("reveal-on-scroll");
      element.style.setProperty("--reveal-delay", `${Math.min(index % 6, 5) * 45}ms`);
      observer.observe(element);
    });
  };

  motionLayer.refreshRevealTargets();
}
