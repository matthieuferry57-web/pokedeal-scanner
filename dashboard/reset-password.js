// POKEDEAL SCANNER V0.12
// Recuperation securisee du mot de passe

"use strict";

document.addEventListener("DOMContentLoaded", async () => {

  const form = document.getElementById("reset-form");
  const password = document.getElementById("new-password");
  const confirm = document.getElementById("confirm-password");
  const button = document.getElementById("reset-button");
  const message = document.getElementById("reset-message");

  let client;
  let authorized = false;

  function showMessage(text, color = "#94a3b8") {

    message.textContent = text;
    message.style.color = color;

  }

  function enableForm(enabled) {

    password.disabled = !enabled;
    confirm.disabled = !enabled;
    button.disabled = !enabled;

  }

  enableForm(false);

  // VERIFICATION DU LIEN DE RECUPERATION

  try {

    const params = new URLSearchParams(
      window.location.hash.substring(1)
    );

    const accessToken = params.get("access_token");
    const refreshToken = params.get("refresh_token");
    const type = params.get("type");

    if (
      params.get("error") ||
      params.get("error_code")
    ) {

      throw new Error("Lien expiré ou invalide.");

    }

    if (
      type !== "recovery" ||
      !accessToken ||
      !refreshToken
    ) {

      throw new Error(
        "Ouvre le lien de récupération reçu par e-mail."
      );

    }

    // RETRAIT DES JETONS DE L'ADRESSE

    window.history.replaceState(
      null,
      "",
      window.location.pathname
    );

    client = window.supabase.createClient(

      POKEDEAL_CONFIG.SUPABASE_URL,
      POKEDEAL_CONFIG.SUPABASE_KEY,

      {
        auth: {
          persistSession: false,
          autoRefreshToken: false,
          detectSessionInUrl: false
        }
      }

    );

    const { data, error } = await client.auth.setSession({

      access_token: accessToken,
      refresh_token: refreshToken

    });

    if (error || !data.session) {

      throw new Error(
        "Lien expiré ou invalide. Demande un nouveau lien."
      );

    }

    const result = await client.auth.getUser();

    if (
      result.error ||
      !result.data.user ||
      result.data.user.id !== POKEDEAL_CONFIG.OWNER_UID
    ) {

      await client.auth.signOut({
        scope: "local"
      });

      throw new Error("Accès non autorisé.");

    }

    authorized = true;

    enableForm(true);

    showMessage(
      "✅ Identité vérifiée. Choisis ton nouveau mot de passe.",
      "#22c55e"
    );

  } catch (error) {

    authorized = false;

    enableForm(false);

    window.history.replaceState(
      null,
      "",
      window.location.pathname
    );

    showMessage(
      error.message || "Impossible de vérifier le lien.",
      "#ef4444"
    );

  }

  // MODIFICATION DU MOT DE PASSE

  form.addEventListener("submit", async event => {

    event.preventDefault();

    if (!authorized || button.disabled) {

      return;

    }

    const newPassword = password.value;
    const confirmation = confirm.value;

    if (newPassword.length < 12) {

      showMessage(
        "Utilise au minimum 12 caractères.",
        "#ef4444"
      );

      return;

    }

    if (newPassword !== confirmation) {

      showMessage(
        "Les deux mots de passe sont différents.",
        "#ef4444"
      );

      return;

    }

    enableForm(false);

    button.textContent = "Modification en cours...";

    showMessage(
      "Enregistrement du nouveau mot de passe..."
    );

    try {

      const { error } = await client.auth.updateUser({

        password: newPassword

      });

      if (error) {

        throw error;

      }

      authorized = false;

      password.value = "";
      confirm.value = "";

      showMessage(
        "✅ Mot de passe modifié avec succès !",
        "#22c55e"
      );

      button.textContent = "Mot de passe enregistré";

      const logout = await client.auth.signOut({
        scope: "global"
      });

      if (logout.error) {

        showMessage(
          "Mot de passe modifié. Déconnexion globale non confirmée. Retourne à la connexion.",
          "#facc15"
        );

        return;

      }

      window.location.replace("/login");

    } catch (error) {

      showMessage(
        "Modification impossible. Réessaie ou demande un nouveau lien.",
        "#ef4444"
      );

      if (authorized) {

        enableForm(true);

        button.textContent =
          "🔐 Modifier mon mot de passe";

      }

    }

  });

});
