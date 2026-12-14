// POKEDEAL SCANNER V0.12
// Protection du tableau de bord

"use strict";

window.pokedealAuth = (async () => {

  let client;

  function redirectToLogin() {

    document.body.hidden = true;
    window.location.replace("login.html");

  }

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

    // VERIFICATION DE L'UTILISATEUR

    const { data, error } =
      await client.auth.getUser();

    if (
      error ||
      !data.user ||
      data.user.id !== POKEDEAL_CONFIG.OWNER_UID
    ) {

      await client.auth.signOut({
        scope: "local"
      });

      redirectToLogin();

      return null;

    }

    // UTILISATEUR AUTORISE

    const status = document.getElementById(
      "connection-status"
    );

    status.textContent = "🟢 Connecté";
    status.classList.add("connected");

    const logoutButton = document.getElementById(
      "logout-button"
    );

    logoutButton.hidden = false;

    // DECONNEXION

    logoutButton.addEventListener("click", async () => {

      logoutButton.disabled = true;

      try {

        const { error } = await client.auth.signOut({
          scope: "local"
        });

        if (error) {
          throw error;
        }

        redirectToLogin();

      } catch {

        logoutButton.disabled = false;

        alert(
          "Déconnexion impossible. Réessaie."
        );

      }

    });

    // SURVEILLANCE DE LA SESSION

    client.auth.onAuthStateChange((event, session) => {

      if (
        event === "SIGNED_OUT" ||
        !session ||
        session.user.id !== POKEDEAL_CONFIG.OWNER_UID
      ) {

        redirectToLogin();

      }

    });

    document.body.hidden = false;

    return client;

  } catch {

    redirectToLogin();

    return null;

  }

})();
