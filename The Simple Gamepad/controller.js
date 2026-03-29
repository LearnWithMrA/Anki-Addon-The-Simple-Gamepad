// Simple Gamepad - controller polling script
// Runs inside Anki's webview, sends button presses to Python via bridgeCommand

let sgp_polling = null;
let sgp_index = null;
let sgp_ready = false;
let sgp_prev_buttons = null;

sgp_init();

function sgp_init() {
    if (sgp_ready) return;
    try {
        bridgeCommand("sgp::ready");
    } catch (err) {
        setTimeout(sgp_init, 1000);
        return;
    }
    window.addEventListener("gamepadconnected", sgp_on_connect);
    window.addEventListener("gamepaddisconnected", sgp_on_disconnect);
    sgp_ready = true;

    // Check if a gamepad is already connected (e.g. after page reload)
    let pads = navigator.getGamepads();
    for (let i = 0; i < pads.length; i++) {
        if (pads[i] && pads[i].connected) {
            sgp_connect(i, pads[i]);
            break;
        }
    }
}

function sgp_on_connect(e) {
    sgp_connect(e.gamepad.index, e.gamepad);
}

function sgp_connect(index, pad) {
    if (sgp_polling) clearInterval(sgp_polling);
    sgp_index = index;
    sgp_prev_buttons = new Array(pad.buttons.length).fill(false);
    bridgeCommand("sgp::connected::" + pad.id + "::" + pad.buttons.length + "::" + pad.axes.length);
    setTimeout(function() {
        sgp_polling = setInterval(sgp_poll, 50);
    }, 300);
}

function sgp_on_disconnect(e) {
    if (sgp_polling) clearInterval(sgp_polling);
    sgp_index = null;
    sgp_prev_buttons = null;
    bridgeCommand("sgp::disconnected");
}

function sgp_poll() {
    if (sgp_index === null) return;
    let pad = navigator.getGamepads()[sgp_index];
    if (!pad || !pad.connected) {
        sgp_on_disconnect(null);
        return;
    }

    let btns = pad.buttons;
    let axes = pad.axes;

    // Detect button state changes (press only, not release)
    for (let i = 0; i < btns.length; i++) {
        let pressed = btns[i].pressed;
        if (pressed && !sgp_prev_buttons[i]) {
            bridgeCommand("sgp::button::" + i);
        }
        sgp_prev_buttons[i] = pressed;
    }

    // D-pad can also appear as axes (axis 6 & 7 on some controllers, or 0 & 1)
    // Standard mapping: axes[0]=left stick X, axes[1]=left stick Y
    // Some controllers put dpad on axes 6,7 or 9
    // We check axes with large absolute values as dpad presses
    // Only send on transition from neutral to pressed
    if (axes.length > 1) {
        // Check all axes pairs that might be dpad
        // Axes 6,7 are often dpad on xinput
        let dpad_h = axes.length > 6 ? axes[6] : null;
        let dpad_v = axes.length > 7 ? axes[7] : null;

        // Also check axes 0,1 if fewer axes (some controllers)
        // We'll send axis events and let Python figure out what to do
        let msg_parts = [];
        for (let a = 0; a < axes.length; a++) {
            msg_parts.push(axes[a].toFixed(3));
        }
        bridgeCommand("sgp::axes::" + msg_parts.join(","));
    }
}
