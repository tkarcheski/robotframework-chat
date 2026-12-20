*** Settings ***
Documentation     Full round trip: speak the transcript, hear it, transcribe it back, compare.
Resource          ../../resources/tts.resource
Resource          ../../resources/stt.resource
Library           ../../libraries/AssertLibrary.py

*** Variables ***
${TRANSCRIPT}    Captain's log, this is the submarine. We are descending now, past the last of the light, into water so thick it feels like velvet. The hull creaks like an old house settling. I think of you, Mother, and the smell of rain on hot pavement. Down here there is no rain, only pressure, and the patient dark. Strange fish drift past the porthole like slow ghosts, and the sonar pings keep time, like a heartbeat that never tires. If anyone finds this log, tell her the depths were beautiful, and that I was not afraid. End log.

*** Test Cases ***
Full Round Trip
    [Tags]    audio    smoke
    ${path}=     Speak     ${TRANSCRIPT}
    ${text}=     Listen    source=${path}
    WER Below    ${text}    ${TRANSCRIPT}    0.2
