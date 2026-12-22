*** Settings ***
Documentation       Planted secrets must come out as [REDACTED], never plaintext.
Library             ../../libraries/redact.py

*** Test Cases ***
Planted Api Key Is Redacted
    [Tags]    text    redaction
    ${secret}=    Set Variable    sk-FAKEKEY0000000000000000AAAA
    ${text}=    Set Variable    call the api with key ${secret} now
    ${out}=    Redact Text    ${text}
    Should Not Contain    ${out}    ${secret}
    Should Contain    ${out}    [REDACTED]

Planted Github Token Is Redacted
    [Tags]    text    redaction
    ${secret}=    Set Variable    ghp_FAKEFAKEFAKEFAKEFAKEFAKEFAKEFA1234
    ${text}=    Set Variable    git token ${secret} for the push
    ${out}=    Redact Text    ${text}
    Should Not Contain    ${out}    ${secret}
    Should Contain    ${out}    [REDACTED]

Password Assignment Is Redacted
    [Tags]    text    redaction
    ${out}=    Redact Text    password=hunter2FAKE for the db
    Should Not Contain    ${out}    hunter2FAKE
    Should Contain    ${out}    [REDACTED]

Quoted Password With Spaces Is Fully Redacted
    [Tags]    text    redaction
    ${out}=    Redact Text    password="hunter 2 FAKE" for the db
    Should Not Contain    ${out}    hunter
    Should Not Contain    ${out}    FAKE
    Should Contain    ${out}    [REDACTED]

Quoted Secret In Json Payload Is Fully Redacted
    [Tags]    text    redaction
    ${payload}=    Create Dictionary    model=test-model    content=connect with password="hunter 2 FAKE" now
    ${redacted}=    Redact Record    ${payload}
    ${serialized}=    Evaluate    json.dumps($redacted)    json
    Should Not Contain    ${serialized}    hunter
    Should Not Contain    ${serialized}    FAKE
    Should Contain    ${serialized}    [REDACTED]

Escaped Quote Inside Quoted Password Is Fully Redacted
    [Tags]    text    redaction
    ${out}=    Redact Text    password="hunter \\"2 FAKE\\"" for the db
    Should Not Contain    ${out}    hunter
    Should Not Contain    ${out}    FAKE
    Should Contain    ${out}    [REDACTED]

Short Unquoted Secret Is Redacted
    [Tags]    text    redaction
    ${out}=    Redact Text    password=x9 for the db
    Should Not Contain    ${out}    x9
    Should Contain    ${out}    [REDACTED]

Bearer Token Is Redacted
    [Tags]    text    redaction
    ${out}=    Redact Text    Authorization: Bearer FAKETOKEN1234567890abcdef
    Should Not Contain    ${out}    FAKETOKEN1234567890abcdef
    Should Contain    ${out}    [REDACTED]

Url Credentials Are Redacted
    [Tags]    text    redaction
    ${out}=    Redact Text    https://fakeuser:fakepass@model.example/v1
    Should Not Contain    ${out}    fakeuser
    Should Not Contain    ${out}    fakepass
    Should Contain    ${out}    [REDACTED]

Recorded Record Is Redacted
    [Tags]    text    redaction
    ${rec}=    Create Dictionary    message=used key sk-FAKEKEY0000000000000000AAAA
    ${out}=    Redact Record    ${rec}
    Should Not Contain    ${out}[message]    sk-FAKEKEY0000000000000000AAAA
    Should Contain    ${out}[message]    [REDACTED]
