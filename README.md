# Run a Pydantic AI agent

Run a [Pydantic AI](https://pydantic.dev/docs/ai/) agent as a step in a GitHub Actions workflow:
the Harness's [`Coder`](https://pydantic.dev/docs/ai/harness/coder/) by default, or an agent of your
own, named as a `module:variable` pair or as an
[agent spec](https://pydantic.dev/docs/ai/core-concepts/agent-spec/) file. It runs one agent against
one prompt and gives you back what it said, as the step's `result` output.

```yaml
- uses: pydantic/pydantic-ai-action@v1
  with:
    model: openai:gpt-5.6-sol
    prompt: Summarize what changed in this pull request.
  env:
    OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
```

[GitHub Actions](https://pydantic.dev/docs/ai/integrations/github-actions/) in the Pydantic AI docs
covers when to use this action and when to use
[GitHub Agentic Workflows](https://pydantic.dev/docs/ai/harness/gh-aw/) instead.

## Security

> [!WARNING]
> The agent runs on the runner as the workflow user, not in a sandbox, and the default `Coder` can
> run commands. Anything the job can reach, the model can reach. Use this action where **you**
> decide what the agent is asked to do. When the prompt or the checkout can come from someone
> else — an issue, a comment, a pull request from a fork — use
> [GitHub Agentic Workflows](https://pydantic.dev/docs/ai/harness/gh-aw/), which runs the agent
> behind an egress firewall, keeps credentials out of its reach, and writes back through safe
> outputs.

In a workflow that runs this action:

- **Keep `permissions:` at the minimum** the job needs, and don't pass `GITHUB_TOKEN` to the step.
- **Check out with `persist-credentials: false`**, so the checkout doesn't leave a credential on
  disk for the agent to read.
- **Guard `pull_request` jobs to your own repository's branches.** A fork's pull request gets no
  secrets, so the step would fail anyway, and its prompt and code are the attacker's.
- **Pass the provider credential in the step's `env:`**, not an input. The action takes no API key
  input, so a key never travels through an input a failure could echo.
- **Never use `pull_request_target`** to hand this action secrets on a fork's pull request.

What the action itself guarantees:

- The agent's answer is **text, never instructions to the runner**. It is printed between a random
  `::stop-commands::` token, so a model writing `::add-mask::` or `::error::` is printed rather than
  obeyed, and the `result` output is delimited with a random token, so an answer can't end it early
  or forge a second output.
- Inputs reach the scripts **through the environment**, never through `${{ }}` in a `run:` block.
- Python runs in **isolated mode**, so files in the checkout can't stand in for pip's modules or the
  runner's.
- An agent spec file **can't import code or start processes**: a spec can only name Pydantic AI's
  built-in capabilities, and an MCP server in a spec must be an `http(s)://` URL. It can still set
  any instructions and reach any URL, so a spec from an untrusted checkout is still untrusted.

Exchanging a GitHub OIDC token for short-lived provider credentials is not implemented.

## A pull request summary

```yaml
name: Summarize the pull request

on:
  pull_request:

permissions:
  contents: read

jobs:
  summarize:
    if: github.event.pull_request.head.repo.full_name == github.repository
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6
        with:
          persist-credentials: false

      - id: agent
        uses: pydantic/pydantic-ai-action@v1
        with:
          model: openai:gpt-5.6-sol
          prompt: Summarize what changed in this pull request.
        env:
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}

      - name: Use the result
        env:
          SUMMARY: ${{ steps.agent.outputs.result }}
        run: printf '%s\n' "$SUMMARY"
```

Pin the action to a full commit SHA in anything you rely on; `@v1` moves with each `v1.x.y` release.

## Choosing the agent

Without `agent`, the action runs `pydantic_ai_harness.coder:coder_agent`, which reads and edits files
and runs commands.

To run your own [`Agent`](https://pydantic.dev/docs/ai/core-concepts/agent/), name it as
`module:variable` and install the project that defines it with `pip-install`:

```yaml
- uses: pydantic/pydantic-ai-action@v1
  with:
    agent: my_project.agents:reviewer
    model: openai:gpt-5.6-sol
    prompt: Review the current checkout.
    pip-install: .
  env:
    OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
```

An `agent` ending in `.yml`, `.yaml` or `.json` is read as an agent spec, relative to
`working-directory`. A spec can name its own model, so `model` is only needed to override it:

```yaml
- uses: pydantic/pydantic-ai-action@v1
  with:
    agent: .github/agents/reviewer.yml
    prompt-file: .github/prompts/review.md
  env:
    OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
```

`pydantic-ai-harness` is installed only when `agent` names something inside it, or when
`harness-version` is set.

## Inputs

| Input | Default | Description |
|---|---|---|
| `prompt` | | The prompt to send. Set exactly one of `prompt` and `prompt-file`. |
| `prompt-file` | | A prompt file, read relative to `working-directory`. |
| `agent` | `pydantic_ai_harness.coder:coder_agent` | A `module:variable` target, or a `.yml`, `.yaml` or `.json` agent spec file. |
| `model` | | A [model](https://pydantic.dev/docs/ai/models/overview/) such as `openai:gpt-5.6-sol`. Overrides the agent's own model; required when it has none. |
| `python-version` | `3.12` | The Python the agent runs on, 3.10 or later. |
| `pip-install` | | Extra space-separated packages, such as the project your agent lives in. |
| `pydantic-ai-version` | `>=2.44.0` | The `pydantic-ai-slim` version specifier to install. |
| `harness-version` | | An exact `pydantic-ai-harness` version, installed whatever the agent is. |
| `working-directory` | `.` | The directory packages are installed from and the agent runs in. |

`pydantic-ai-slim` is installed with the `openai`, `anthropic` and `spec` extras; any other provider
is a `pip-install` away.

## Outputs

| Output | Description |
|---|---|
| `result` | The agent's output, as text. It is also printed to the log and written to the job summary. |

## Observability

With a [Logfire](https://pydantic.dev/logfire) token in the step's `env:`, the action installs
Logfire and instruments the agent before the run starts. `OTEL_EXPORTER_OTLP_ENDPOINT` does the same
for any other OpenTelemetry backend.

```yaml
  env:
    OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
    LOGFIRE_TOKEN: ${{ secrets.LOGFIRE_TOKEN }}
```

## Runners

Linux and macOS runners. Windows is not supported.

## License

[MIT](LICENSE).
