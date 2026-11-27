const menu = document.querySelector(".mobile");
menu?.addEventListener("click", () => {
  const open = document.body.classList.toggle("nav-open");
  menu.setAttribute("aria-expanded", String(open));
});
for (const form of document.querySelectorAll("form")) {
  form.addEventListener("submit", event => {
    if (form.dataset.confirm && !window.confirm(form.dataset.confirm)) event.preventDefault();
    if (!event.defaultPrevented && form.method === "post") form.setAttribute("aria-busy","true");
  });
}
for(const card of document.querySelectorAll("[data-deal]")){
  card.addEventListener("dragstart",event=>event.dataTransfer.setData("text/plain",card.dataset.deal));
}
for(const lane of document.querySelectorAll("[data-stage]")){
  lane.addEventListener("dragover",event=>event.preventDefault());
  lane.addEventListener("drop",event=>{
    event.preventDefault();
    const id=event.dataTransfer.getData("text/plain");
    if(!/^\d+$/.test(id))return;
    const form=document.querySelector('[data-deal="'+id+'"] form');
    if(form){form.elements.stage.value=lane.dataset.stage;form.requestSubmit();}
  });
}
