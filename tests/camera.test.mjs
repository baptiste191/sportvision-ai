import assert from "node:assert/strict";
import { test } from "node:test";

import { recordClip } from "../src/sportvision_ai/web/assets/camera.mjs";

class FakeRecorder extends EventTarget {
  static isTypeSupported(type) {
    return type === "video/mp4";
  }

  state = "inactive";

  constructor(stream, options) {
    super();
    this.mimeType = options.mimeType;
  }

  start() {
    this.state = "recording";
  }

  stop() {
    this.state = "inactive";
    const data = Object.assign(new Event("dataavailable"), { data: new Blob(["frame"]) });
    this.dispatchEvent(data);
    this.dispatchEvent(new Event("stop"));
  }
}

test("records in a supported format and hands back the completed clip", async () => {
  const recording = recordClip({}, FakeRecorder);
  recording.stop();
  recording.stop();
  const clip = await recording.finished;
  assert.equal(clip.type, "video/mp4");
  assert.equal(await clip.text(), "frame");
});

test("ends recording automatically at its time limit", async () => {
  const recording = recordClip({}, FakeRecorder, 5);
  assert.equal(await (await recording.finished).text(), "frame");
});
