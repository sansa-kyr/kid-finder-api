"use strict";
const printButton = document.getElementById("flyer-print");
const fileInput = document.getElementById("flyer-file");
const status = document.getElementById("flyer-file-status");
const placeholder = document.getElementById("flyer-placeholder");


for (const id of ["name","age","gender","date","place","clothes","details"]) {
  const input = document.getElementById("flyer-" + id);
  const output = document.getElementById("preview-" + id);
  input.addEventListener("input", () => { output.textContent = input.value.trim() || "—"; });
}


const dropZone = document.getElementById("flyer-drop");
const gallery = document.getElementById("flyer-images");
const clearButton = document.getElementById("flyer-clear");
const imageTypes = new Set(["image/png", "image/jpeg", "image/webp"]);
const photoLimit = 4;
let photos = [];
let selection = 0;

function renderPhotos() {
  gallery.replaceChildren(...photos.map(({ image }, index) => {
    image.alt = "전단지 사진 " + (index + 1);
    return image;
  }));
  gallery.dataset.count = String(photos.length);
  gallery.hidden = photos.length === 0;
  placeholder.hidden = photos.length > 0;
  clearButton.hidden = photos.length === 0;
}

async function decodePhoto(file) {
  const url = URL.createObjectURL(file);
  const image = new Image();
  image.src = url;
  try {
    await image.decode();
    return { image, url };
  } catch {
    URL.revokeObjectURL(url);
    return null;
  }
}

async function addPhotos(files) {
  const currentSelection = ++selection;
  const supported = files.filter((file) => imageTypes.has(file.type));
  const remaining = photoLimit - photos.length;
  const decoded = await Promise.all(supported.slice(0, remaining).map(decodePhoto));
  const usable = decoded.filter(Boolean);
  if (currentSelection !== selection) {
    usable.forEach(({ url }) => URL.revokeObjectURL(url));
    return;
  }
  photos.push(...usable);
  renderPhotos();
  const messages = [];
  if (photos.length) messages.push(photos.length + " / " + photoLimit + "장 추가됨");
  if (supported.length > remaining) messages.push("사진은 최대 4장까지 넣을 수 있어요.");
  if (supported.length < files.length) messages.push("PNG, JPG 또는 WebP만 추가할 수 있어요.");
  if (usable.length < decoded.length) messages.push("열 수 없는 사진을 건너뛰었어요.");
  status.textContent = messages.join(" · ");
}

fileInput.addEventListener("change", () => {
  const files = Array.from(fileInput.files);
  fileInput.value = "";
  if (files.length) addPhotos(files);
});

for (const eventName of ["dragenter", "dragover"]) {
  dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropZone.classList.add("is-dragging");
  });
}
dropZone.addEventListener("dragleave", (event) => {
  if (!dropZone.contains(event.relatedTarget)) dropZone.classList.remove("is-dragging");
});
dropZone.addEventListener("drop", (event) => {
  event.preventDefault();
  dropZone.classList.remove("is-dragging");
  const files = Array.from(event.dataTransfer.files);
  if (files.length) addPhotos(files);
});

clearButton.addEventListener("click", () => {
  selection++;
  photos.forEach(({ url }) => URL.revokeObjectURL(url));
  photos = [];
  status.textContent = "";
  renderPhotos();
  fileInput.focus();
});
printButton.disabled = false;
printButton.addEventListener("click", () => window.print());

{
  const input = document.getElementById("flyer-date");
  const trigger = document.getElementById("flyer-date-open");
  const dialog = document.getElementById("flyer-calendar");
  const year = document.getElementById("calendar-year");
  const month = document.getElementById("calendar-month");
  const days = document.getElementById("calendar-days");
  const previous = document.getElementById("calendar-prev");
  const next = document.getElementById("calendar-next");
  const today = new Date();
  let viewYear;
  let viewMonth;

  function dateKey(y, m, d) {
    return [String(y).padStart(4, "0"), String(m + 1).padStart(2, "0"), String(d).padStart(2, "0")].join("-");
  }

  function renderCalendar() {
    year.value = viewYear;
    month.value = viewMonth;
    previous.disabled = viewYear === 1 && viewMonth === 0;
    next.disabled = viewYear === 9999 && viewMonth === 11;
    const first = new Date();
    first.setFullYear(viewYear, viewMonth, 1);
    const last = new Date(first);
    last.setMonth(viewMonth + 1, 0);
    const todayKey = dateKey(today.getFullYear(), today.getMonth(), today.getDate());
    days.replaceChildren();
    for (let day = 1; day <= last.getDate(); day++) {
      const key = dateKey(viewYear, viewMonth, day);
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = day;
      button.setAttribute("aria-label", viewYear + "년 " + (viewMonth + 1) + "월 " + day + "일");
      button.setAttribute("aria-pressed", String(key === input.value));
      if (key === todayKey) button.setAttribute("aria-current", "date");
      if (day === 1) button.style.gridColumnStart = first.getDay() + 1;
      button.addEventListener("click", () => {
        input.value = key;
        input.dispatchEvent(new Event("input", { bubbles: true }));
        dialog.close();
      });
      days.append(button);
    }
  }

  function moveMonth(step) {
    const offset = viewYear * 12 + viewMonth + step;
    viewYear = Math.floor(offset / 12);
    viewMonth = offset % 12;
    renderCalendar();
  }

  trigger.addEventListener("click", () => {
    const [selectedYear, selectedMonth] = input.value.split("-").map(Number);
    viewYear = selectedYear || today.getFullYear();
    viewMonth = selectedMonth ? selectedMonth - 1 : today.getMonth();
    renderCalendar();
    dialog.showModal();
    days.querySelector('[aria-pressed="true"], [aria-current="date"]')?.focus();
  });
  previous.addEventListener("click", () => moveMonth(-1));
  next.addEventListener("click", () => moveMonth(1));
  month.addEventListener("change", () => { viewMonth = Number(month.value); renderCalendar(); });
  year.addEventListener("change", () => {
    if (year.value && year.validity.valid) viewYear = Number(year.value);
    renderCalendar();
  });

  if (typeof dialog.showModal === "function") {
    trigger.hidden = false;
    input.closest(".flyer-date-field").classList.add("is-enhanced");
  }
}
(async()=>{let raw;try{raw=sessionStorage.getItem("kid-finder-flyer");sessionStorage.removeItem("kid-finder-flyer")}catch{return}if(!raw)return;try{const d=JSON.parse(raw);if(Date.now()-d.created>300000)return;for(const [id,value] of Object.entries({name:d.name,age:d.age,gender:d.gender,date:d.date,place:d.place,clothes:d.clothes})){const input=document.getElementById("flyer-"+id);input.value=String(value??"").slice(0,input.maxLength>0?input.maxLength:100);input.dispatchEvent(new Event("input",{bubbles:true}))}document.getElementById("flyer-source").hidden=false;document.getElementById("flyer-import-status").textContent="경찰청 공개 정보를 불러왔습니다. 배포 전 최신 정보와 일치하는지 확인해 주세요.";if(typeof d.photo==="string"&&/^data:image\/(jpeg|png|webp);base64,/.test(d.photo)){const blob=await (await fetch(d.photo)).blob();await addPhotos([new File([blob],"public-photo",{type:blob.type})])}}catch{document.getElementById("flyer-import-status").textContent="일부 정보를 불러오지 못했습니다. 직접 입력해 주세요."}})();
