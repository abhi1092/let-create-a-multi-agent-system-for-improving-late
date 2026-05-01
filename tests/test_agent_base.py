"""Tests for the agent base framework."""

import os
import tempfile
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from src.agents.base import (
    COMMON_TOOLS,
    ORCHESTRATOR_MODEL,
    SPECIALIST_MODEL,
    AgentConfig,
    make_tool_executor,
    run_agent,
)
from src.search_tree import SearchTree


class TestToolExecutor:
    def test_read_file(self, tmp_path: object) -> None:
        root = str(tmp_path)
        test_file = os.path.join(root, "test.txt")
        with open(test_file, "w") as f:
            f.write("hello world")
        executor = make_tool_executor(root)
        result = executor("read_file", {"path": "test.txt"})
        assert result == "hello world"

    def test_write_file(self, tmp_path: object) -> None:
        root = str(tmp_path)
        executor = make_tool_executor(root)
        result = executor("write_file", {"path": "out.txt", "content": "test content"})
        assert "12" in result
        with open(os.path.join(root, "out.txt")) as f:
            assert f.read() == "test content"

    def test_read_directory(self, tmp_path: object) -> None:
        root = str(tmp_path)
        open(os.path.join(root, "a.txt"), "w").close()
        open(os.path.join(root, "b.txt"), "w").close()
        executor = make_tool_executor(root)
        result = executor("read_directory", {"path": "."})
        assert "a.txt" in result
        assert "b.txt" in result

    def test_run_command(self, tmp_path: object) -> None:
        root = str(tmp_path)
        executor = make_tool_executor(root)
        result = executor("run_command", {"cmd": "echo hello"})
        assert result["returncode"] == 0
        assert "hello" in result["stdout"]

    def test_search_tree_node(self, tmp_path: object) -> None:
        root = str(tmp_path)
        tree = SearchTree()
        tree.add_node(None, "snap", "baseline", metrics={"latency_cycles": 100})
        executor = make_tool_executor(root, tree)
        result = executor("get_search_tree_node", {"node_id": 0})
        assert result["strategy_agent"] == "baseline"

    def test_search_tree_summary(self, tmp_path: object) -> None:
        root = str(tmp_path)
        tree = SearchTree()
        tree.add_node(None, "snap", "baseline", metrics={"latency_cycles": 100})
        executor = make_tool_executor(root, tree)
        result = executor("get_search_tree_summary", {})
        assert result["total_nodes"] == 1

    def test_unknown_tool_raises(self, tmp_path: object) -> None:
        root = str(tmp_path)
        executor = make_tool_executor(root)
        with pytest.raises(ValueError, match="Unknown tool"):
            executor("nonexistent_tool", {})

    def test_no_search_tree_returns_error(self, tmp_path: object) -> None:
        root = str(tmp_path)
        executor = make_tool_executor(root)
        result = executor("get_search_tree_node", {"node_id": 0})
        assert "error" in result


class TestRunAgent:
    def test_text_response(self) -> None:
        mock_text = MagicMock()
        mock_text.type = "text"
        mock_text.text = "Final answer"

        mock_response = MagicMock()
        mock_response.stop_reason = "end_turn"
        mock_response.content = [mock_text]

        mock_client = MagicMock()
        mock_client.messages.create.return_value = mock_response

        with patch("src.agents.base.anthropic.Anthropic", return_value=mock_client):
            result = run_agent(
                system_prompt="You are a test agent.",
                tools=[],
                user_message="Hello",
                tool_executor=lambda name, inp: "ok",
            )
        assert result == "Final answer"

    def test_tool_use_loop(self) -> None:
        mock_tool_block = MagicMock()
        mock_tool_block.type = "tool_use"
        mock_tool_block.name = "read_file"
        mock_tool_block.input = {"path": "test.txt"}
        mock_tool_block.id = "tool_123"

        mock_response1 = MagicMock()
        mock_response1.stop_reason = "tool_use"
        mock_response1.content = [mock_tool_block]

        mock_text = MagicMock()
        mock_text.type = "text"
        mock_text.text = "Done"

        mock_response2 = MagicMock()
        mock_response2.stop_reason = "end_turn"
        mock_response2.content = [mock_text]

        mock_client = MagicMock()
        mock_client.messages.create.side_effect = [mock_response1, mock_response2]

        call_log: list[str] = []

        def executor(name: str, inp: dict) -> str:
            call_log.append(name)
            return "file contents"

        with patch("src.agents.base.anthropic.Anthropic", return_value=mock_client):
            result = run_agent(
                system_prompt="Test",
                tools=COMMON_TOOLS,
                user_message="Read the file",
                tool_executor=executor,
            )
        assert result == "Done"
        assert "read_file" in call_log

    def test_max_iterations(self) -> None:
        mock_tool_block = MagicMock()
        mock_tool_block.type = "tool_use"
        mock_tool_block.name = "read_file"
        mock_tool_block.input = {"path": "test.txt"}
        mock_tool_block.id = "tool_loop"

        mock_response = MagicMock()
        mock_response.stop_reason = "tool_use"
        mock_response.content = [mock_tool_block]

        mock_client = MagicMock()
        mock_client.messages.create.return_value = mock_response

        with patch("src.agents.base.anthropic.Anthropic", return_value=mock_client):
            result = run_agent(
                system_prompt="Test",
                tools=COMMON_TOOLS,
                user_message="Loop forever",
                tool_executor=lambda n, i: "ok",
                max_iterations=3,
            )
        assert "max iterations" in result.lower()

    def test_tool_error_handling(self) -> None:
        mock_tool_block = MagicMock()
        mock_tool_block.type = "tool_use"
        mock_tool_block.name = "read_file"
        mock_tool_block.input = {"path": "missing.txt"}
        mock_tool_block.id = "tool_err"

        mock_response1 = MagicMock()
        mock_response1.stop_reason = "tool_use"
        mock_response1.content = [mock_tool_block]

        mock_text = MagicMock()
        mock_text.type = "text"
        mock_text.text = "Error handled"

        mock_response2 = MagicMock()
        mock_response2.stop_reason = "end_turn"
        mock_response2.content = [mock_text]

        captured_messages: list[list[dict]] = []

        def capture_create(**kwargs: Any) -> MagicMock:
            import copy
            captured_messages.append(copy.deepcopy(kwargs["messages"]))
            if len(captured_messages) == 1:
                return mock_response1
            return mock_response2

        mock_client = MagicMock()
        mock_client.messages.create.side_effect = capture_create

        def failing_executor(name: str, inp: dict) -> str:
            raise FileNotFoundError("File not found")

        with patch("src.agents.base.anthropic.Anthropic", return_value=mock_client):
            result = run_agent(
                system_prompt="Test",
                tools=COMMON_TOOLS,
                user_message="Read missing file",
                tool_executor=failing_executor,
            )
        assert result == "Error handled"
        second_call_msgs = captured_messages[1]
        tool_result_msg = second_call_msgs[-1]
        assert tool_result_msg["content"][0]["is_error"] is True


class TestAgentConfig:
    def test_config_defaults(self) -> None:
        config = AgentConfig(name="test", system_prompt="prompt", tools=[])
        assert config.model == SPECIALIST_MODEL
        assert config.max_iterations == 20

    def test_model_constants(self) -> None:
        assert ORCHESTRATOR_MODEL == "claude-opus-4-6"
        assert SPECIALIST_MODEL == "claude-sonnet-4-6"
