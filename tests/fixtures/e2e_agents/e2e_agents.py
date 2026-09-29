"""Agents for the end-to-end workflow, answering with text a runner could otherwise misread."""

from pydantic_ai import Agent
from pydantic_ai.models.test import TestModel

forging = Agent(TestModel(custom_output_text='first line\n::error::forged\nEOF\nresult=forged'))
"""Answers with a workflow command, a bare `EOF`, and a `name=value` line, all of which must come
back as the answer's own text rather than as annotations or extra outputs."""
