// Touchscreen device power controls.
(function () {

  // Send an explicitly confirmed power request.
  async function requestPowerAction(
    action,
    fetcher = fetch
  ) {

    if (!["shutdown", "restart"].includes(action)) {

      throw new Error("Invalid power action.");
    }

    const response = await fetcher(
      `/api/device/power/${action}`,
      {
        method: "POST",

        headers: {
          "X-Flight-Tracker-Power": "confirm"
        },

        credentials: "same-origin",

        cache: "no-store",

        redirect: "error",

        signal: AbortSignal.timeout(8000)
      }
    );

    if (!response.ok) {

      throw new Error(
        `Power request failed (${response.status}).`
      );
    }

    const result = await response.json();

    if (

      result.action !== action

      || !["simulated", "scheduled"].includes(
        result.status
      )

    ) {

      throw new Error("Unexpected power response.");
    }

    return result;
  }


  // Initialize the touchscreen dialog.
  async function initializePowerControls(
    doc = document,
    fetcher = fetch
  ) {

    const open = doc.getElementById("device-power-open");
    const dialog = doc.getElementById("device-power-dialog");
    const menu = doc.getElementById("device-power-menu");
    const confirm = doc.getElementById("device-power-confirm");
    const confirmText = doc.getElementById("device-power-confirm-text");
    const message = doc.getElementById("device-power-message");

    const restart = doc.getElementById("device-power-restart");
    const shutdown = doc.getElementById("device-power-shutdown");
    const execute = doc.getElementById("device-power-execute");
    const back = doc.getElementById("device-power-back");
    const close = doc.getElementById("device-power-close");

    let mode = "disabled";
    let selectedAction = null;
    let phase = "idle";


    // Return to the main device menu.
    function resetMenu() {

      selectedAction = null;

      menu.hidden = false;
      confirm.hidden = true;

      message.textContent = mode === "simulate"

        ? "Simulation mode — no real power actions."

        : "";
    }


    // Display confirmation for the selected action.
    function selectAction(action) {

      if (phase !== "idle") return;

      selectedAction = action;

      menu.hidden = true;
      confirm.hidden = false;

      confirmText.textContent = action === "shutdown"

        ? "Shut down the device? Wait until shutdown completes before disconnecting power."

        : "Restart the device? Flight tracking will reopen automatically.";
    }


    open.addEventListener("click", () => {

      if (phase !== "idle") return;

      resetMenu();

      dialog.showModal();
    });


    restart.addEventListener("click", () => {

      selectAction("restart");
    });


    shutdown.addEventListener("click", () => {

      selectAction("shutdown");
    });


    back.addEventListener("click", () => {

      if (phase === "idle") resetMenu();
    });


    close.addEventListener("click", () => {

      if (
        phase === "idle"
        || phase === "uncertain"
      ) {

        dialog.close();
      }
    });


    // Prevent closing while a power request is pending.
    dialog.addEventListener("cancel", event => {

      if (
        phase === "submitting"
        || phase === "scheduled"
      ) {

        event.preventDefault();
      }
    });


    // Execute only after explicit confirmation.
    execute.addEventListener("click", async () => {

      if (

        phase !== "idle"

        || selectedAction === null

      ) return;

      phase = "submitting";

      execute.disabled = true;
      back.disabled = true;
      close.disabled = true;

      message.textContent = "Submitting power request...";


      try {

        const result = await requestPowerAction(
          selectedAction,
          fetcher
        );


        if (result.status === "simulated") {

          phase = "idle";

          execute.disabled = false;
          back.disabled = false;
          close.disabled = false;

          resetMenu();

          message.textContent =
            "Simulation successful — no power action performed.";

          return;
        }


        phase = "scheduled";

        menu.hidden = true;
        confirm.hidden = true;

        open.disabled = true;

        message.textContent = selectedAction === "shutdown"

          ? "Shutting down. Wait for shutdown to complete before unplugging."

          : "Restarting the flight tracker...";


      } catch (error) {

        console.error(error);

        // Do not automatically retry uncertain requests.
        phase = "uncertain";

        menu.hidden = true;
        confirm.hidden = true;

        open.disabled = true;
        close.disabled = false;

        message.textContent =
          "Power request could not be confirmed. Check the device before retrying.";
      }

    });


    // Enable the button only when allowed by the backend.
    try {

      const response = await fetcher(
        "/api/device/power",
        {
          cache: "no-store",

          signal: AbortSignal.timeout(5000)
        }
      );

      if (!response.ok) return;

      const config = await response.json();

      if (

        config.enabled === true

        && ["simulate", "system"].includes(config.mode)

      ) {

        mode = config.mode;

        open.hidden = false;
      }

    } catch (error) {

      console.error(
        "Device power controls unavailable.",
        error
      );
    }
  }


  // Export helpers for automated tests.
  if (
    typeof module !== "undefined"
    && module.exports
  ) {

    module.exports = {
      requestPowerAction,
      initializePowerControls
    };

  } else {

    initializePowerControls();
  }

})();