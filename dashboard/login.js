// POKEDEAL SCANNER V0.12
// Authentification et recuperation du mot de passe

"use strict";

document.addEventListener("DOMContentLoaded", async () => {

  const form = document.getElementById("login-form");
  const button = document.getElementById("login-button");
  const message = document.getElementById("login-message");
  const emailInput = document.getElementById("email");
  const passwordInput = document.getElementById("password");

  let client;
  let busy = true;

  function showMessage(text, color = "#94a3b8") {
    message.textContent = text;
    message.style.color = color;
  }

  // BOUTON MOT DE PASSE OUBLIE

  const forgotButton = document.createElement("button");

  forgotButton.type = "button";
  forgotButton.textContent = "🔑 Mot de passe oublié ?";
  forgotButton.disabled = true;

  Object.assign(forgotButton.style, {
    display: "block",
    width: "100%",
    marginTop: "15px",
    padding: "12px",
    background: "transparent",
    color: "#facc15",
    border: "1px solid #475569",
    borderRadius: "12px",
    fontSize: "15px",
    cursor: "pointer"
  });

  form.appendChild(forgotButton);

  function setBusy(value) {
    busy = value;
    button.disabled = value;
    forgotButton.disabled = value;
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
          detectSessionInUrl: false,
          flowType: "implicit"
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

  // VERIFICATION DE LA SESSION

  try {

    const { data, error } =
      await client.auth.getSession();

    if (!error && data.session) {

      const result = await client.auth.getUser();

      if (
        !result.error &&
        result.data.user?.id ===
        POKEDEAL_CONFIG.OWNER_UID
      ) {

        window.location.replace("/");
        return;

      }

      await client.auth.signOut({
        scope: "local"
      });

    }

  } catch {

    console.warn("Session non verifiee");

  }

  setBusy(false);

  showMessage(
    "Connecte-toi pour accéder à ton scanner."
  );

  // CONNEXION PRIVEE

  form.addEventListener("submit", async event => {

    event.preventDefault();

    if (busy) return;

    setBusy(true);

    button.textContent = "Connexion en cours...";

    showMessage(
      "Vérification de tes identifiants..."
    );

    try {

      const { data, error } =
        await client.auth.signInWithPassword({

          email: emailInput.value.trim(),
          password: passwordInput.value

        });

      if (error || !data.user || !data.session) {

        showMessage(
          "Connexion impossible. Vérifie tes identifiants.",
          "#ef4444"
        );

        return;

      }

      if (
        data.user.id !== POKEDEAL_CONFIG.OWNER_UID
      ) {

        await client.auth.signOut({
          scope: "local"
        });

        showMessage(
          "Accès non autorisé.",
          "#ef4444"
        );

        return;

      }

      passwordInput.value = "";

      showMessage(
        "✅ Connexion réussie !",
        "#22c55e"
      );

      window.location.replace("/");

    } catch {

      showMessage(
        "Erreur de connexion. Réessaie.",
        "#ef4444"
      );

    } finally {

      passwordInput.value = "";

      setBusy(false);

      button.textContent = "🔐 Se connecter";

    }

  });

  // ENVOI DU LIEN DE RECUPERATION

  forgotButton.addEventListener("click", async () => {

    if (busy) return;

    const email = emailInput.value.trim();

    if (!email || !emailInput.checkValidity()) {

      showMessage(
        "Renseigne ton adresse e-mail.",
        "#facc15"
      );

      emailInput.focus();

      return;

    }

    setBusy(true);

    forgotButton.textContent = "Envoi en cours...";

    showMessage(
      "Demande de récupération en cours..."
    );

    try {

      const { error } =
        await client.auth.resetPasswordForEmail(
          email,
          {
            redirectTo:
              "https://pokedeal-scanner.matthieuferry57.workers.dev/reset-password"
          }
        );

      if (error) {

        showMessage(
          "Envoi impossible. Patiente avant de réessayer.",
          "#ef4444"
        );

        return;

      }

      showMessage(
        "📧 Si cette adresse est autorisée, tu recevras un lien de récupération. Vérifie aussi tes spams.",
        "#22c55e"
      );

    } catch {

      showMessage(
        "Erreur réseau. Réessaie plus tard.",
        "#ef4444"
      );

    } finally {

      setBusy(false);

      forgotButton.textContent =
        "🔑 Mot de passe oublié ?";

    }

  });

});
