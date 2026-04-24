# CP Programming Agent by PI Mono

A small experimental runtime for solving competitive programming problems with a PI-style agent loop.

The project is not a one-shot code generator. It keeps a structured problem state, grows a trunk-and-branch context tree, and routes each step through a limited action set:

- understand the problem
- form one active idea
- audit correctness and complexity before coding
- implement or patch a C++17 solution
- compile and run samples
- diagnose failures before continuing to patch
- run a boundary audit before finalizing

## Project Layout

```text
agent/      Core state, policy, executor, reducer, prompts, and runtime loop
tools/      File, compiler, runner, and LLM client helpers
skills/     Contest-agent skill guidance used by the runtime design
workspace/  Demo problem and generated solution workspace
main.py     Entry point for the MVP loop
```

## Requirements

- Python 3.10+
- `g++` available on `PATH`
- Optional: an OpenAI-compatible chat completions endpoint

The code uses only Python standard-library modules. Without an API key, the runtime uses local fallback behavior so the loop can still be exercised.

## LLM Configuration

Set one of these API key variables if you want model-backed steps:

```powershell
$env:OPENAI_API_KEY="your-key"
# or
$env:DEEPSEEK_API_KEY="your-key"
```

Optional settings:

```powershell
$env:OPENAI_BASE_URL="https://api.deepseek.com/v1"
$env:OPENAI_MODEL="deepseek-chat"
```

## Run

```powershell
python main.py
```

The runtime reads `workspace/problem.md`, writes `workspace/solution.cpp`, compiles it with `g++`, runs the sample tests, and stores run artifacts under `workspace/logs/`.

## Smoke Test

```powershell
python llm_smoke_test.py
```

This only checks whether the configured LLM endpoint can return JSON.

## Current Scope

This is an MVP for a single-active-idea competitive programming agent. Stress testing, brute-force oracles, generators, and trace tooling are intentionally not part of the core loop yet.
