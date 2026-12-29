// Lets a live view be driven from another page: a part of the page that
// mvg_drum.py writes with --live (the video's own, or the scenes'). The GUI
// shows it in a frame of another origin than its own where it can, which the
// browser then runs in a process of its own: what the video needs of time
// does not hold up the settings, the pointer and the brush. Pages of two
// origins cannot call each other, so what is asked for comes as a message
// {mvg: number, what: name, args: list, layout: whether to say where the
// things are as well} and is answered by {mvg: number, value or error,
// layout, camera: where the camera has the frame, with each of live}
(function () {

    // What can be asked for, and nothing else
    const asked = ["live", "holdCamera", "paintMask"];

    window.addEventListener("message", async function (ev) {

        const data = ev.data;

        if (ev.source !== window.parent || !data || typeof data.mvg !== "number") {
            return;
        }

        const answer = { mvg: data.mvg };

        try {

            if (data.what === "ready") {
                await window.ready;
            } else if (asked.includes(data.what)) {
                answer.value = await window[data.what](...data.args);
            }

            // (where the camera has the frame shown: with each of them)
            if (data.what === "live" || data.what === "holdCamera") {
                answer.camera = window.cameraNow();
            }

            if (data.layout) {
                answer.layout = window.lightsLayout();
            }
        } catch (err) {
            answer.error = String((err && err.message) || err);
        }

        window.parent.postMessage(answer, "*");
    });

    // The page is there and hears
    window.parent.postMessage({ mvg: "here" }, "*");
}());
