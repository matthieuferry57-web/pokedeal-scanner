// POKEDEAL SCANNER V0.12
// Tableau de bord connecte a Supabase

"use strict";

const $ = id => document.getElementById(id);

let db = null;

const SETTINGS_KEY = "pokedeal_preferences_v1";

// NAVIGATION

function showPage(pageId) {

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

// FORMATAGE

function formatPrice(value) {

  if (value === null || value === undefined) {
    return "--";
  }

  return new Intl.NumberFormat("fr-FR", {
    style: "currency",
    currency: "EUR"
  }).format(value);

}

function formatNumber(value) {

  if (value === null || value === undefined) {
    return "--";
  }

  return new Intl.NumberFormat("fr-FR").format(value);

}

// PREFERENCES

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

// CALCUL DES BENEFICES

function calculateProfit(lowPrice, avg30) {

  const purchase = Number(lowPrice);
  const average = Number(avg30);

  if (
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

  return {
    purchase,
    resale,
    commission,
    shipping,
    otherCosts,
    profit,
    roi: profit / purchase * 100
  };

}

// LIENS CARDMARKET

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

// STATISTIQUES SUPABASE

async function loadStatistics() {

  $("scanner-activity").textContent =
    "Chargement des données réelles...";

  try {

    const results = await Promise.all([

      db.from("cardmarket_products")
        .select("id_product", {
          count: "exact",
          head: true
        }),

      db.from("cardmarket_prices")
        .select("id_product", {
          count: "exact",
          head: true
        }),

      db.from("cardmarket_price_history")
        .select("id_product", {
          count: "exact",
          head: true
        }),

      db.from("cardmarket_prices")
        .select("updated_at")
        .order("updated_at", {
          ascending: false
        })
        .limit(1),

      db.from("cardmarket_products")
        .select("product_type")
        .limit(1)

    ]);

    for (const result of results) {

      if (result.error) {
        throw result.error;
      }

    }

    const totalProducts = results[0].count;
    const totalPrices = results[1].count;
    const totalHistory = results[2].count;

    const lastUpdate =
      results[3].data?.[0]?.updated_at;

    // IDENTIFICATION DES TYPES DE PRODUITS

    const typeSample =
      results[4].data?.[0]?.product_type;

    const possibleTypes = [
      "card",
      "sealed",
      "single",
      "nonsingle",
      "singles",
      "nonsingles"
    ];

    if (
      typeSample &&
      !possibleTypes.includes(typeSample)
    ) {
      possibleTypes.push(typeSample);
    }

    const typeResults = await Promise.all(

      possibleTypes.map(type =>

        db.from("cardmarket_products")
          .select("id_product", {
            count: "exact",
            head: true
          })
          .eq("product_type", type)

      )

    );

    const counts = {};

    typeResults.forEach((result, index) => {

      if (result.error) {
        throw result.error;
      }

      counts[possibleTypes[index]] =
        result.count || 0;

    });

    const cards =
      counts.card +
      counts.single +
      counts.singles;

    const sealed =
      counts.sealed +
      counts.nonsingle +
      counts.nonsingles;

    $("total-cards").textContent =
      cards + sealed === totalProducts
        ? formatNumber(cards)
        : "--";

    $("total-sealed").textContent =
      cards + sealed === totalProducts
        ? formatNumber(sealed)
        : "--";

    $("total-deals").textContent = "--";

    $("pending-alerts").textContent = "--";

    if (lastUpdate) {

      $("last-scan").textContent =
        "Dernière mise à jour : " +
        new Date(lastUpdate).toLocaleString("fr-FR");

    } else {

      $("last-scan").textContent =
        "Aucune mise à jour disponible";

    }

    $("scanner-activity").textContent =

      "✅ " + formatNumber(totalProducts) +
      " produits Pokémon | " +

      "💰 " + formatNumber(totalPrices) +
      " prix Cardmarket | " +

      "📚 " + formatNumber(totalHistory) +
      " relevés historiques.";

    $("supabase-status").textContent =
      "🟢 Supabase : connecté";

    $("cardmarket-status").textContent =
      "🟢 Données Cardmarket accessibles";

    $("top-deals").textContent =
      "Connexion réussie. Analyse des opportunités à configurer.";

    $("deals-list").textContent =
      "Les opportunités seront disponibles à la prochaine étape.";

    $("history-info").textContent =
      formatNumber(totalHistory) +
      " relevés historiques disponibles dans Supabase.";

    if (cards + sealed !== totalProducts) {

      console.warn(
        "Types de produits a verifier",
        counts
      );

    }

  } catch (error) {

    console.error("SUPABASE ERROR", error);

    $("scanner-activity").textContent =
      "❌ Impossible de charger les données : " +
      (error.message || "Erreur inconnue");

    $("supabase-status").textContent =
      "🔴 Supabase : erreur de lecture";

    $("top-deals").textContent =
      "Données indisponibles.";

  }

}

// INITIALISATION

async function initializeDashboard() {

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

  $("scan-button").disabled = true;
  $("filter-button").disabled = true;

  showPage("home");

  try {

    db = await window.pokedealAuth;

    if (!db) {
      return;
    }

    $("connection-status").textContent =
      "🟢 Connecté";

    $("connection-status").classList.add(
      "connected"
    );

    await loadStatistics();

  } catch (error) {

    console.error(error);

    $("scanner-activity").textContent =
      "Erreur d'initialisation du tableau de bord.";

  }

}

document.addEventListener(
  "DOMContentLoaded",
  initializeDashboard
);
