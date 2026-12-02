const latitudeInput = document.querySelector("#id_latitude");
const longitudeInput = document.querySelector("#id_longitude");
const locationStatus = document.querySelector("[data-location-status]");
const requestLocationButton = document.querySelector("[data-request-location]");
const clearLocationButton = document.querySelector("[data-clear-location]");

if (latitudeInput && longitudeInput && locationStatus && requestLocationButton) {
  requestLocationButton.addEventListener("click", () => {
    if (!navigator.geolocation) {
      locationStatus.textContent = "Location is unavailable in this browser. Same-city suggestions will be used.";
      return;
    }

    requestLocationButton.disabled = true;
    locationStatus.textContent = "Requesting your approximate location...";
    navigator.geolocation.getCurrentPosition(
      (position) => {
        latitudeInput.value = position.coords.latitude.toFixed(2);
        longitudeInput.value = position.coords.longitude.toFixed(2);
        locationStatus.textContent = "Approximate location saved.";
        requestLocationButton.disabled = false;
      },
      () => {
        locationStatus.textContent = "Location was not shared. Same-city suggestions will be used.";
        requestLocationButton.disabled = false;
      },
      { enableHighAccuracy: false, maximumAge: 300000, timeout: 10000 },
    );
  });
}

if (latitudeInput && longitudeInput && locationStatus && clearLocationButton) {
  clearLocationButton.addEventListener("click", () => {
    latitudeInput.value = "";
    longitudeInput.value = "";
    locationStatus.textContent = "Location cleared; same-city suggestions will be used.";
  });
}
