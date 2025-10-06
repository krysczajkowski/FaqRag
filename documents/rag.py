from .models import Document
from .rag_index import _get_persist_path, get_retriever, build_indexes_for_document, query_vector_db
from langchain_core.runnables import RunnablePassthrough, RunnableLambda
from langchain_core.runnables.branch import RunnableBranch
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_core.messages.utils import count_tokens_approximately
from langchain_core.messages import trim_messages, AIMessage
from langchain.chat_models import init_chat_model
from pathlib import Path
from langchain_core.chat_history import InMemoryChatMessageHistory
from django.conf import settings

_store = {}

def ensure_index(document: Document) -> bool:
    """
    Check if index for the document exists in indexes folder
    """
    path = Path(_get_persist_path(document))
    
    if not path.is_dir() or not any(path.iterdir()):
        # Rebuild indexes
        try:
            build_indexes_for_document(document)
        except Exception as e:
            print(f"Ensure index error: {e}")
            return False

    try:
        results = query_vector_db(document, "test", k=1)
    except Exception as e:
        print(f"Ensure index error: {e}")
        return False

    if results == []:
        return False

    return True
    
def get_context(payload) -> str:
    question = payload.get('input', "")
    document = payload.get('document')

    # Get related chunks for user's question
    retriever = get_retriever(document, k=settings.NUM_CONTEXT_CHUNKS)
    related_chunks = retriever.invoke(question)

    # No related documents regard this question -> don't call LLM
    if len(related_chunks) <= 0:
        payload['no_context'] = True
        return payload
    
    texts = []
    pages = set()
    for chunk in related_chunks:
        pages.add(chunk.metadata['page_from'])
        pages.add(chunk.metadata['page_to'])
        texts.append(chunk.page_content)

    payload['context'] = "\n".join(texts)
    payload['context_pages'] = list(pages)
    return payload

def no_context_response(payload, config=None):
    """
    Set response if LLM does not get called because of no info in document
    """
    payload["response"] = "Sorry, I cannot answer — no info in the doc."
    return payload

def count_tokens(messages):
    return count_tokens_approximately(messages)

def trim_history(payload):
    current_limit = int(128000*0.8)
    chat_history = payload.get("chat_history", [])

    trimmed = trim_messages(
        chat_history,
        max_tokens=current_limit,
        token_counter=count_tokens,
        strategy='last',
        include_system=True,
        start_on="human",
    )
    payload['chat_history'] = trimmed
    return payload

def get_history(session_id: str):
    """
    Return chat history for current session
    """ 
    return _store.setdefault(session_id, InMemoryChatMessageHistory())

def return_doc(payload, config):
    configurable = config.get("configurable", {})
    doc_pk = configurable.get('doc_pk')
    try:
        doc = Document.objects.get(pk=doc_pk)
        payload['document'] = doc
    except Document.DoesNotExist:
        payload['no_document'] = True

    return payload

def respond_no_context(payload, config=None):
    text = "PDF does not include an answer to your question."
    return AIMessage(content=text)

def respond_no_document(payload, config=None):
    text = "Sorry, document not found."
    return AIMessage(content=text)

def chat_model(document: Document):
    # Ensure if index exists
    if not ensure_index(document):
        # AIMessage(content="Error: cannot build index")
        return {'content': 'Error'}

    model = init_chat_model("gpt-4o-mini", model_provider="openai", temperature=0)
    cfg = {"configurable": {"session_id": "abc123", "doc_pk": document.pk}}

    # Add data to chain
    get_document = RunnableLambda(return_doc) # Lambda has to return payload
    context_assign = RunnableLambda(get_context)
    pruner = RunnableLambda(trim_history)
    get_prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a helpful assistant. Answer shortly."),
        ("system", "Use ONLY this context to answer:\n\n{context}\n\n"),
        ("system", "Context was found on pages: {context_pages}. Always return them in your answer"),
        MessagesPlaceholder("chat_history"),
        ("human", "{input}")
    ])

    # Branch in chain - if no context, don't ask LLM
    check_if_context = RunnableBranch(
        (lambda payload, config: payload.get('no_context', False), RunnableLambda(respond_no_context)),
        pruner | get_prompt | model  # Chain that is active when context for user's question exists
    )

    check_if_document = RunnableBranch(
        (lambda payload, config: payload.get('no_document', False), RunnableLambda(respond_no_document)),
        context_assign | check_if_context # Continuation of the chain
    )

    # Start of the chain (process after getting question)
    starting_chain = get_document | check_if_document

    chat_llm = RunnableWithMessageHistory(
        starting_chain, get_history,
        history_messages_key="chat_history",
        input_messages_key="input"
    )

    while True:
        user_input = input("User: ")
        if user_input == "quit":
            break
        else:
            result = chat_llm.invoke({"input": user_input}, config=cfg)
            print(f"AI: {result.content}")