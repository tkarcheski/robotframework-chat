*** Settings ***
Documentation     Video input (R2): sample frames from a video with ffmpeg and ask a
...               multimodal model what it sees.
...
...               Requirements for a full run:
...               - ``ffmpeg`` on PATH (frame extraction; macOS: ``brew install ffmpeg``)
...               - a reachable model server serving a multimodal model
...                 (a config/models.yaml entry whose modalities include ``image``)
...               - a video file at ${VIDEO} (override with the V2_VIDEO environment variable)
...
...               When any requirement is missing the test is skipped, not failed.
Library           ../../libraries/VideoLibrary.py
Library           ../../libraries/AssertLibrary.py

*** Variables ***
${MODEL}          %{V2_MODEL=qwen3.6-27b-mm}
${VIDEO}          %{V2_VIDEO=artifacts/video/sample.mp4}

*** Test Cases ***
Multimodal Model Describes Video
    [Tags]    video    multimodal
    ${ready}=    Video Input Ready    ${MODEL}    ${VIDEO}
    IF    not ${ready}
        Skip    video prerequisites missing (server, ffmpeg, or video file) — see suite documentation
    END
    ${reply}=    Send Video    ${VIDEO}    Describe what you see in this video in one short sentence.
    Match    ${reply}    .+
