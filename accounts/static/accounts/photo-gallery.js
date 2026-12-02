document.addEventListener("show.bs.modal", (event) => {
  const trigger = event.relatedTarget;
  if (trigger && trigger.dataset.galleryIndex !== undefined) {
    event.target.dataset.startIndex = trigger.dataset.galleryIndex;
  }
});

document.addEventListener("shown.bs.modal", (event) => {
  const modal = event.target;
  const carouselElement = modal.querySelector(".carousel");
  if (!carouselElement || !window.bootstrap) return;

  const index = Number(modal.dataset.startIndex || 0);
  window.bootstrap.Carousel.getOrCreateInstance(carouselElement).to(index);
});
