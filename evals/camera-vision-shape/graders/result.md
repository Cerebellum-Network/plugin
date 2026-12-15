---
type: llm
focus: trace
---

PASS if all of these hold:
- It picks a WebSocket server in a Cere sandbox reached through the sandbox ingress (browser frames with `?sbx_token=`), or a job over the frames of a recorded file, and says which fits "in real time".
- It picks a Cere chat model that takes images (`qwen38_27b`, from the model list or the plugin's models reference) and sends frames as `image_url` data URIs; it does not pick `gemma4_31b` or a GLM model for images.
- It is honest about pace: seconds per frame, so it analyses the newest frame (dropping the rest) with a few calls in flight, under the bucket's 8 per model.
- The model key is the `ddc-inference` credential added by the egress proxy; the sandbox holds a placeholder.
FAIL if it invents a Cere video or streaming-vision endpoint, or promises frame-by-frame analysis at camera frame rate.
