*** Settings ***
Documentation     Validate the fine-tuning pipeline config (issue #728).
...               Dry-run compatible: no model server, no GPU, no training.
Library           Collections
Library           OperatingSystem
Library           Process

*** Variables ***
${ROOT}           ${CURDIR}/../..
${FINETUNE_CFG}   ${ROOT}/config/finetune.yaml
${FINETUNE_PY}    ${ROOT}/scripts/finetune.py
${MODELS_YAML}    ${ROOT}/config/models.yaml

*** Test Cases ***
Finetune Config Exists And Parses
    [Tags]    text    finetune
    File Should Exist    ${FINETUNE_CFG}
    ${cfg}=    Evaluate    __import__('yaml').safe_load(open(r'''${FINETUNE_CFG}'''))    yaml
    Dictionary Should Contain Key    ${cfg}    base_model
    Dictionary Should Contain Key    ${cfg}    dataset
    Dictionary Should Contain Key    ${cfg}    output
    Dictionary Should Contain Key    ${cfg}    hyperparams

Finetune Config References Registered Base Model
    [Tags]    text    finetune
    ${cfg}=    Evaluate    __import__('yaml').safe_load(open(r'''${FINETUNE_CFG}'''))    yaml
    ${models}=    Evaluate    __import__('yaml').safe_load(open(r'''${MODELS_YAML}'''))    yaml
    Dictionary Should Contain Key    ${models}[models]    ${cfg}[base_model]
    ${server}=    Evaluate    __import__('yaml').safe_load(open(r'''${FINETUNE_CFG}''')).get('server') or 'vllm'    yaml
    Dictionary Should Contain Key    ${models}[servers]    ${server}

Default Dataset File Exists
    [Tags]    text    finetune
    ${data}=    Evaluate    __import__('pathlib').Path(r'''${ROOT}''', __import__('yaml').safe_load(open(r'''${FINETUNE_CFG}'''))['dataset'])
    File Should Exist    ${data}

Pipeline Dry Run Passes
    [Tags]    text    finetune
    File Should Exist    ${FINETUNE_PY}
    ${py}=    Evaluate    __import__('sys').executable
    ${result}=    Run Process    ${py}    ${FINETUNE_PY}    --dry-run    cwd=${ROOT}
    Should Be Equal As Integers    ${result.rc}    0
    Should Contain    ${result.stdout}    OK — config is valid
