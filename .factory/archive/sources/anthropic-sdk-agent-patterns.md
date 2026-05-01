---
tags:
  - factory
  - research
  - aes-hls-agent
  - anthropic-sdk
  - multi-agent
title: "Anthropic SDK Tool Use Patterns for Multi-Agent System"
date: 2026-05-01
source: factory-archivist
---

# Anthropic SDK Tool Use Patterns for Multi-Agent System

## Summary

Architecture for the multi-agent HLS optimization system using raw Anthropic SDK (no frameworks). Core pattern: a reusable `run_agent()` agentic loop (~30 lines) shared by all agents, with different system prompts, tools, and models.

## Core Architecture

Each agent runs `run_agent(system_prompt, tools, user_message, tool_executor, model, max_iterations)`. The loop appends messages, checks `stop_reason != "tool_use"`, processes all `tool_use` blocks, and returns tool results with `is_error` handling.

## Multi-Agent Orchestration

Orchestrator's tools are `delegate_to_X` functions that internally call `run_agent()` for sub-agents. Each sub-agent has its own isolated conversation history.

## Model Selection

| Agent | Model | Rationale |
|-------|-------|-----------|
| Orchestrator | `claude-opus-4-6` | Complex search tree reasoning, strategy selection |
| All strategy agents | `claude-sonnet-4-6` | Focused domain-specific tasks at lower cost |
| Profiler, Validator, Evaluator | `claude-sonnet-4-6` | Analytical/parsing tasks |

Cost estimate: ~$0.35/node (Sonnet agents) + ~$0.50/decision (Opus Orchestrator).

## Key SDK Patterns

- Multiple tool calls per turn — process ALL `tool_use` blocks
- `is_error: True` for error reporting in tool results
- `tool_choice`: `auto` (default), `any` (force tool use), or specific tool name
- Tool results must come first in content array before text

## Links

- [[aes-hls-agent]]
- Research file: `.factory/strategy/research-impl.md` Section 4
