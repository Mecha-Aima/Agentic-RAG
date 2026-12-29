from typing import TypedDict, Annotated, List, NotRequired
import operator

class AgentState(TypedDict):
    """
    The state object passed between nodes in the LangGraph.
    Tracks the conversation history and current step data.
    """
    # Using 'operator.add' means new messages are appended, not overwritten
    messages: Annotated[List[dict], operator.add] 
    
    # Context retrieved from RAG (Vector + Graph)
    documents: List[str] 
    
    # The current question being processed
    current_query: str 
    
    # Internal scratchpad for the planner
    plan: List[str]

    tool_choice: NotRequired[str]
    tool_input: NotRequired[str]

    # What the retriever searched: query variants, hits, hits kept after fusion, failed searches
    retrieval_trace: NotRequired[dict]