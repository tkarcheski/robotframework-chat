*** Settings ***
Documentation     Text smoke suite — the first passing test.
Library           ../../libraries/ChatLibrary.py
Library           ../../libraries/AssertLibrary.py

*** Variables ***
${MODEL}          %{V2_MODEL=qwen3-30b-a3b}

*** Test Cases ***
Model Answers Simple Question
    [Tags]    text    smoke
    Start Model    ${MODEL}
    ${reply}=    Ask    What is two plus two? Answer with the number only.
    Match    ${reply}    4
    [Teardown]    Stop Model
