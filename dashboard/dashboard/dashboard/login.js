// POKEDEAL SCANNER V0.12
// Authentification privee Supabase

"use strict";

document.addEventListener("DOMContentLoaded", async () => {

  const form = document.getElementById("login-form");
  const button = document.getElementById("login-button");
  const message = document.getElementById("login-message");
  const emailInput = document.getElementById("email");
  const passwordInput = document.getElementById("password");

  let client;

  function showMessage(text, color = "#fbbf24") {

    message.textContent = text;
    message.style.color = color;

  }

  // INITIALISATION SUPABASE

  try {

    client = window.supabase.createClient(
      POKEDEAL_CONFIG.SUPABASE_URL,
      POKEDEAL_CONFIG.SUPABASE_KEY,
      {
        auth: {
          persistSession: true,
          autoRefreshToken: true,
          detectSessionInUrl: false
        }
      }
    );

  } catch {

    showMessage(
      "Impossible d'initialiser Supabase.",
      "#ef4444"
    );

    return;

  }

  // VERIFICATION DE LA SESSION EXISTANTE

  try {

    const { data, error } = await client.auth.getSession();

    if (!error && data.session) {

      const result = await client.auth.getUser();

      if (
        !result.error &&
        result.data.user?.id === POKEDEAL_CONFIG.OWNER_UID
      ) {

        window.location.replace("index.html");
        return;

      }

      await client.auth.signOut({ scope: "local" });

    }

  } catch {

    console.warn("Session non verifiee");

  }

  button.disabled = false;

  showMessage(
    "Connecte-toi pour accéder à ton scanner.",
    "#94a3b8"
  );

  // CONNEXION UTILISATEUR

  form.addEventListener("submit", async (event) => {

    event.preventDefault();

    if (button.disabled) {
      return;
    }

    button.disabled = true;
    button.textContent = "Connexion en cours...";

    showMessage("Vérification de tes identifiants...");

    try {

      const email = emailInput.value.trim();
      const password = passwordInput.value;

      const { data, error } =
        await client.auth.signInWithPassword({
          email,
          password
        });

      if (error || !data.user || !data.session) {

        showMessage(
          "Connexion impossible. Vérifie tes identifiants.",
          "#ef4444"
        );

        return;

      }

      // VERIFICATION DU PROPRIETAIRE

      if (data.user.id !== POKEDEAL_CONFIG.OWNER_UID) {

        await client.auth.signOut({ scope: "local" });

        showMessage(
          "Accès non autorisé.",
          "#ef4444"
        );

        return;

      }

      passwordInput.value = "";

      showMessage(
        "Connexion réussie !",
        "#22c55e"
      );

      window.location.replace("index.html");

    } catch {

      showMessage(
        "Erreur de connexion. Réessaie dans un instant.",
        "#ef4444"
      );

    } finally {

      passwordInput.value = "";
      button.disabled = false;
      button.textContent = "🔐 Se connecter";

    }

  });

});
