/* ============ Turk Tili Kursi — frontend interaktivligi ============ */

// --- "Aloqa" pastga ochiluvchi panel ---
function toggleContactDropdown(btn){
  const panel = btn.nextElementSibling;
  const isOpen = panel.classList.contains("show");
  document.querySelectorAll(".dropdown-panel.show").forEach(p => p.classList.remove("show"));
  if(!isOpen) panel.classList.add("show");
}
document.addEventListener("click", function(e){
  if(!e.target.closest(".contact-dropdown")){
    document.querySelectorAll(".dropdown-panel.show").forEach(p => p.classList.remove("show"));
  }
});

// --- Parolni ko'rsatish/yashirish (ko'z) ---
const EYE_OPEN = `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>`;
const EYE_CLOSED = `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/></svg>`;

function togglePassword(btn){
  const input = btn.parentElement.querySelector("input");
  if(input.type === "password"){ input.type = "text"; btn.innerHTML = EYE_OPEN; }
  else { input.type = "password"; btn.innerHTML = EYE_CLOSED; }
}

// --- Modullar akkordeon ---
function toggleModule(head){
  const module = head.closest(".module");
  module.classList.toggle("open");
}

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".flash").forEach(f => {
    setTimeout(() => {
      f.style.transition="opacity .4s, transform .4s";
      f.style.opacity=0; f.style.transform="translate(-50%,-16px)";
      setTimeout(()=>f.remove(),400);
    }, 3500);
  });

  const firstActive = document.querySelector(".module-head.active");
  if(firstActive) firstActive.closest(".module").classList.add("open");
});

// --- Darsni ko'rilgan deb belgilash ---
function markDone(lessonId){
  fetch(`/lesson/${lessonId}/mark`, {method:"POST"})
    .then(r => r.json())
    .then(() => {
      const item = document.querySelector(`.lesson-item[data-lesson="${lessonId}"]`);
      if(item) item.classList.add("done");
      const btn = document.getElementById("markBtn");
      if(btn){ btn.textContent = "Ko'rildi"; btn.classList.add("green"); btn.disabled = true; }
    });
}

/* ===================================================================
   AUTENTIFIKATSIYA MODALI — ro'yxatdan o'tish / kirish (overlay)
   =================================================================== */
function openAuthModal(tab, nextUrl){
  const overlay = document.getElementById("authModal");
  if(!overlay) return;
  document.getElementById("authNextRegister").value = nextUrl || "";
  document.getElementById("authNextLogin").value = nextUrl || "";
  switchAuthTab(tab || "register");
  overlay.classList.add("show");
}
function closeAuthModal(){
  const overlay = document.getElementById("authModal");
  if(overlay) overlay.classList.remove("show");
}
function switchAuthTab(tab){
  const isReg = tab === "register";
  document.getElementById("tabRegister").classList.toggle("active", isReg);
  document.getElementById("tabLogin").classList.toggle("active", !isReg);
  document.getElementById("formRegister").style.display = isReg ? "block" : "none";
  document.getElementById("formLogin").style.display = isReg ? "none" : "block";
}
// Modal tashqarisiga bosib yopish
document.addEventListener("click", e => {
  if(e.target.id === "authModal") closeAuthModal();
});
// Telefon raqamni "+998" prefiksi bilan birlashtirish (submit oldidan)
function buildPhone(formPrefix){
  const digits = document.getElementById(formPrefix + "Phone").value.replace(/\D/g, "");
  document.getElementById(formPrefix + "Login").value = "998" + digits;
  return true;
}

/* ===================================================================
   ADMIN — modal oynalar
   =================================================================== */
function openModal(id){ const m = document.getElementById(id); if(m) m.classList.add("show"); }
function closeModal(id){ const m = document.getElementById(id); if(m) m.classList.remove("show"); }
document.addEventListener("click", e => {
  if(e.target.classList.contains("modal-bg")) e.target.classList.remove("show");
});

function fillForm(formId, data){
  const form = document.getElementById(formId);
  if(!form) return;
  for(const k in data){
    const field = form.querySelector(`[name="${k}"]`);
    if(!field) continue;
    if(field.type === "checkbox") field.checked = !!data[k];
    else field.value = data[k] ?? "";
  }
}

function editCourse(data){
  fillForm("courseForm", data);
  document.querySelector("#courseModal h3").textContent = "Bo'limni tahrirlash";
  openModal("courseModal");
}
function newCourse(){
  document.getElementById("courseForm").reset();
  document.getElementById("courseForm").querySelector('[name="id"]').value = "";
  document.querySelector("#courseModal h3").textContent = "Yangi bo'lim qo'shish";
  openModal("courseModal");
}

function editModule(data){
  fillForm("moduleForm", data);
  document.querySelector("#moduleModal h3").textContent = "Modulni tahrirlash";
  openModal("moduleModal");
}
function newModule(){
  const f = document.getElementById("moduleForm"); f.reset();
  f.querySelector('[name="id"]').value = "";
  f.querySelector('[name="course_id"]').value = window.COURSE_ID;
  document.querySelector("#moduleModal h3").textContent = "Yangi modul";
  openModal("moduleModal");
}

function editLesson(data){
  fillForm("lessonForm", data);
  document.querySelector("#lessonModal h3").textContent = "Darsni tahrirlash";
  openModal("lessonModal");
}
function newLesson(moduleId){
  const f = document.getElementById("lessonForm"); f.reset();
  f.querySelector('[name="id"]').value = "";
  f.querySelector('[name="module_id"]').value = moduleId;
  f.querySelector('[name="course_id"]').value = window.COURSE_ID;
  document.querySelector("#lessonModal h3").textContent = "Yangi dars";
  openModal("lessonModal");
}

function editUser(data){
  fillForm("userForm", data);
  document.querySelector("#userModal h3").textContent = "Foydalanuvchini tahrirlash";
  openModal("userModal");
}
function newUser(){
  const f = document.getElementById("userForm"); f.reset();
  f.querySelector('[name="id"]').value = "";
  document.querySelector("#userModal h3").textContent = "Yangi foydalanuvchi";
  openModal("userModal");
}

function confirmDelete(msg){ return confirm(msg || "Rostan ham o'chirilsinmi?"); }

/* ===================================================================
   ADMIN — imtihon konstruktori
   =================================================================== */
let examQuestions = [];
function initExam(existing){
  examQuestions = existing && existing.length ? existing : [];
  renderExam();
}
function addQuestion(){
  examQuestions.push({q:"", options:["",""], answer:0});
  renderExam();
}
function removeQuestion(i){ examQuestions.splice(i,1); renderExam(); }
function addOption(qi){ examQuestions[qi].options.push(""); renderExam(); }
function renderExam(){
  const box = document.getElementById("examBuilder");
  if(!box) return;
  box.innerHTML = examQuestions.map((q,qi) => `
    <div class="panel" style="margin-bottom:14px">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
        <b>Savol ${qi+1}</b>
        <button type="button" class="btn sm danger" onclick="removeQuestion(${qi})">O'chirish</button>
      </div>
      <div class="adm-field" style="margin-bottom:10px">
        <input value="${(q.q||'').replace(/"/g,'&quot;')}" placeholder="Savol matni"
          oninput="examQuestions[${qi}].q=this.value">
      </div>
      ${q.options.map((opt,oi)=>`
        <div style="display:flex;gap:8px;align-items:center;margin-bottom:7px">
          <input type="radio" name="ans_${qi}" ${q.answer===oi?'checked':''}
            onclick="examQuestions[${qi}].answer=${oi}">
          <input class="adm-field" style="flex:1;padding:9px 12px;border-radius:10px;background:var(--bg-soft);border:1px solid var(--border);color:var(--ink)"
            value="${(opt||'').replace(/"/g,'&quot;')}" placeholder="Variant ${oi+1}"
            oninput="examQuestions[${qi}].options[${oi}]=this.value">
        </div>`).join("")}
      <button type="button" class="btn sm ghost" onclick="addOption(${qi})">+ Variant</button>
    </div>`).join("");
  const hidden = document.getElementById("questions_json");
  if(hidden) hidden.value = JSON.stringify(examQuestions);
}
function saveExamForm(){
  document.getElementById("questions_json").value = JSON.stringify(examQuestions);
  return true;
}

// --- Foydalanuvchi imtihon yechishi ---
function checkExam(questions){
  let correct = 0;
  questions.forEach((q,i) => {
    const sel = document.querySelector(`input[name="uq_${i}"]:checked`);
    if(sel && parseInt(sel.value) === q.answer) correct++;
  });
  const res = document.getElementById("examResult");
  const pct = Math.round(correct/questions.length*100);
  res.style.display = "block";
  res.innerHTML = `<h3>Natija: ${correct}/${questions.length} (${pct}%)</h3>
    <p style="color:var(--muted)">${pct>=60 ? "Tabriklaymiz! Imtihondan o'tdingiz." : "Yana urinib ko'ring."}</p>`;
  res.scrollIntoView({behavior:"smooth"});
}
