# Guardian people-presence models (feature 007, research R7)

Small ONNX detectors bundled in the api image (`services/api/Dockerfile` copies the whole
service directory). They only set people presence and supply crops for the vision judge and the
skin proxy (`app/guardian/checks/code/people.py`): no identities, no embeddings. If a file is
missing or fails to load, the api logs once and treats the image as having no people.

| File | Model | Source | Version | Size (bytes) | sha256 | License |
| --- | --- | --- | --- | --- | --- | --- |
| `yunet_face.onnx` | OpenCV YuNet face detector (`face_detection_yunet_2023mar.onnx`) | https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx | 2023mar | 232589 | `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4` | MIT |
| `palm_detector.onnx` | MediaPipe palm detection (`palm_detection_mediapipe_2023feb.onnx`, 192 x 192 NHWC input) | https://github.com/opencv/opencv_zoo/raw/main/models/palm_detection_mediapipe/palm_detection_mediapipe_2023feb.onnx | 2023feb | 3905734 | `78ff51c38496b7fc8b8ebdb6cc8c1abb02fa6c38427c6848254cdaba57fcce7c` | Apache 2.0 |

Downloaded 2026-09-30. To refresh, download the same URLs, check the files are ONNX (not Git LFS
pointers) and update the size and sha256 above.
