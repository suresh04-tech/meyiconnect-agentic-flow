"""Base agent factory using LangChain create_react_agent."""

from langchain_openai import ChatOpenAI
from langchain.agents import AgentExecutor, create_react_agent
from langchain_core.prompts import PromptTemplate
from langchain_core.tools import BaseTool
from typing import Any

from config import get_settings

settings = get_settings()


def get_llm(temperature: float = 0.0) -> ChatOpenAI:
    """Return a configured ChatOpenAI instance."""
    return ChatOpenAI(
        model=settings.openai_model,
        temperature=temperature,
        api_key=settings.openai_api_key,
    )


def create_agent(
    system_prompt: str,
    tools: list[BaseTool],
    temperature: float = 0.0,
    max_iterations: int = 10,
    verbose: bool = True,
) -> AgentExecutor:
    """
    Factory: build a ReAct agent with the given system prompt and tools.

    Returns an AgentExecutor ready for .invoke({"input": "..."}).
    """
    llm = get_llm(temperature=temperature)

    # ReAct prompt template
    prompt = PromptTemplate.from_template(
        system_prompt
        + """

You have access to the following tools:
{tools}

Use the following format:
Question: the input question you must answer
Thought: you should always think about what to do
Action: the action to take, should be one of [{tool_names}]
Action Input: the input to the action
Observation: the result of the action
... (this Thought/Action/Action Input/Observation can repeat N times)
Thought: I now know the final answer
Final Answer: the final answer to the original input question

Question: {input}
Thought:{agent_scratchpad}"""
    )

    agent = create_react_agent(llm=llm, tools=tools, prompt=prompt)
    return AgentExecutor(
        agent=agent,
        tools=tools,
        verbose=verbose,
        max_iterations=max_iterations,
        handle_parsing_errors=True,
        return_intermediate_steps=True,
    )
