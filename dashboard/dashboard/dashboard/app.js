// POKEDEAL SCANNER V0.12

"use strict";

const $ = (id) => document.getElementById(id);

// NAVIGATION

function showPage(pageId) {

  const target = document.getElementById(pageId);

  if (!target || !target.classList.contains("page")) {
    return;
  }

  document.querySelectorAll(".page").forEach(page => {

    const active = page.id === pageId;

    page.classList.toggle("active", active);
    page.hidden = !active;

  });

  document.querySelectorAll(".nav-button").forEach(button => {

    const active = button.dataset.page === pageId;

    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", String(active));

  });

  window.scrollTo(0, 0);
}

// FORMATAGE DES PRIX

function formatPrice(value) {

  if (value === null || value === undefined) {
    return "--";
  }

  const number = Number(value);

  if (!Number.isFinite(number)) {
    return "--";
  }

  return new Intl.NumberFormat("fr-FR", {
    style: "currency",
    currency: "EUR"
  }).format(number);

}

// FORMATAGE DES NOMBRES

function formatNumber(value) {

  if (value === null || value === undefined) {
    return "--";
  }

  const number = Number(value);

  if (!Number.isFinite(number)) {
    return "--";
  }

  return new Intl.NumberFormat("fr-FR").format(number);

}

// PREFERENCES LOCALES

const SETTINGS_KEY = "pokedeal_preferences_v1";

function savePreferences() {

  const preferences = {};

  document.querySelectorAll(
    '#settings input[type="checkbox"]'
  ).forEach(input => {

    const name = input.parentElement.textContent.trim();

    preferences[name] = input.checked;

  });

  try {

    localStorage.setItem(
      SETTINGS_KEY,
      JSON.stringify(preferences)
    );

  } catch {

    console.warn("Preferences non enregistrees");

  }

}

function loadPreferences() {

  try {

    const preferences = JSON.parse(
      localStorage.getItem(SETTINGS_KEY) || "{}"
    );

    document.querySelectorAll(
      '#settings input[type="checkbox"]'
    ).forEach(input => {

      const name = input.parentElement.textContent.trim();

      if (typeof preferences[name] === "boolean") {
        input.checked = preferences[name];
      }

    });

  } catch {

    console.warn("Preferences non disponibles");

  }

}

// CALCUL DE RENTABILITE

function calculateProfit(lowPrice, avg30) {

  const purchase = Number(lowPrice);
  const average = Number(avg30);

  if (
    lowPrice === null ||
    avg30 === null ||
    !Number.isFinite(purchase) ||
    !Number.isFinite(average) ||
    purchase <= 0 ||
    average <= 0
  ) {
    return null;
  }

  const resale = average * 0.90;
  const commission = resale * 0.05;
  const shipping = 5;
  const otherCosts = 2;

  const profit =
    resale -
    commission -
    purchase -
    shipping -
    otherCosts;

  const roi = (profit / purchase) * 100;

  return {
    purchase,
    resale,
    commission,
    shipping,
    otherCosts,
    profit,
    roi
  };

}

// LIEN CARDMARKET

function cardmarketLink(productId) {

  const id = String(productId);

  if (!/^\d+$/.test(id)) {
    return null;
  }

  return (
    "https://www.cardmarket.com/fr/Pokemon/Products?idProduct=" +
    id
  );

}

// ETAT INITIAL

function initializeDashboard() {

  document.querySelectorAll(".nav-button").forEach(button => {

    button.addEventListener("click", () => {

      showPage(button.dataset.page);

    });

  });

  loadPreferences();

  document.querySelectorAll(
    '#settings input[type="checkbox"]'
  ).forEach(input => {

    input.addEventListener(
      "change",
      savePreferences
    );

  });

  $("connection-status").textContent =
    "⚪ Non connecté";

  $("last-scan").textContent =
    "Dernier scan : en attente de connexion";

  $("scanner-activity").textContent =
    "Interface prête. Connexion à Supabase à configurer.";

  $("top-deals").textContent =
    "Les meilleures opportunités apparaîtront ici.";

  $("deals-list").textContent =
    "En attente des données Cardmarket.";

  $("history-info").textContent =
    "L'historique sera disponible après connexion.";

  $("scan-button").disabled = true;
  $("filter-button").disabled = true;

  showPage("home");

  console.log("POKEDEAL SCANNER V0.12 - READY");

}

document.addEventListener(
  "DOMContentLoaded",
  initializeDashboard
);
